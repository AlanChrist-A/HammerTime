"""
WHAT: builds `ml_features`: one row per prediction in docs/results/question.md. A prediction pairs a driver's LAST clean lap (L)
      with their NEXT clean lap (N) in the same tyre stint, and the target is lap time(N) - lap time(L) in seconds.
WHY: the models (walk_forward.py) only read this table, so every "no future data" rule lives in one place.
USED BY: cli.py (`hammer features`), walk_forward.py, Dagster asset ml_features, tests/test_features.py.
USES: gold tables in data/warehouse.duckdb (fct_lap, fct_lap_style, fct_weather, dim_session) and silver intervals.
SAFE TO CHANGE: RECENT_LAPS, the feature lists. CAREFUL: every feature must be "as of" the start of lap N (see check_no_future).

The no-future rule, in plain words: a row for lap N may only use
  - the same driver's laps with a SMALLER lap number (they finished before N started),
  - other drivers' laps, weather and gaps whose time is BEFORE N started,
  - whole earlier sessions that ended before this session started.
"""

import duckdb  # Reads the gold tables.
import polars as pl  # Tables.

from hammer.config import LAKE_DIR, SEASONS, SILVER_DIR, WAREHOUSE_FILE  # Paths, and the seasons the ML question covers.
from hammer.ingest.bronze import locked_rounds  # The final-test rounds, which must never be used here.

FEATURES_FILE = LAKE_DIR / "gold" / "ml_features.parquet"  # Where the table is saved (also loaded into the warehouse).
RECENT_LAPS = 5  # CHANGE ME: "this race, recent" style = average over this many of the driver's latest clean laps (question.md).
STYLE = ("brake_point_m", "throttle_pickup_m", "coasting_share",  # The six style measurements from fct_lap_style,
         "full_throttle_share", "throttle_wobble", "min_corner_speed_kmh")  # in question.md order.
BASE_FEATURES = ("compound", "tyre_age_laps", "lap_in_stint", "race_lap", "session", "circuit",  # Both models get these.
                 "track_temperature", "gap_ahead_s", "prev_change_1", "prev_change_2", "laps_since_last_clean")  # (question.md 4 + one Change).
STYLE_FEATURES = tuple(f"fp_{s}" for s in STYLE) + tuple(f"recent_{s}" for s in STYLE)  # Only M1 gets these: fingerprint + recent.
CATEGORICAL = ("compound", "session", "circuit")  # Text features; the model treats them as categories, not numbers.


def load_inputs(include_locked: bool = False) -> dict[str, pl.DataFrame]:  # Reads everything the features need from the warehouse, Race and Sprint only.
    locked = [] if include_locked else [f"{season}-{rnd}" for season, rnd in locked_rounds()]  # e.g. ["2026-18", ...]. CAREFUL: include_locked=True is for the Phase 6 locked test only.
    with duckdb.connect(str(WAREHOUSE_FILE)) as db:  # Normal mode, not read_only: in `hammer locked-test` dbt still holds a connection in this program, and DuckDB refuses a second one with different settings. This step only reads.
        db.execute("set TimeZone = 'UTC'")  # Return times in UTC (otherwise DuckDB uses this computer's time zone).
        laps = db.sql(f"""  -- Every lap with what we know about it.
            select l.session_key, l.season, l.round, l.session, s.meeting_key, s.circuit_short_name as circuit,  -- which race and where
                   s.date_start as session_start, s.date_end as session_end,  -- when the session began and ended
                   l.driver_number, l.lap_number, l.lap_start, l.lap_end, l.lap_duration, l.is_clean,  -- which car and lap, its times, and whether it was clean
                   l.stint_number, l.compound, l.tyre_age_laps, l.lap_in_stint  -- its tyres
            from fct_lap as l join dim_session as s using (session_key)  -- the session's details come from a second table
            where l.session in ('R', 'S') and l.season >= {SEASONS.start}""").pl()  # Every Race and Sprint lap with its session facts. .pl() = as a Polars table. CAREFUL: races before 2023 are on the website only; question.md fixed the ML question to 2023-2026.
        style = db.sql("select * from fct_lap_style").pl()  # Raw style per lap.
        weather = db.sql("select session_key, minute, track_temperature from fct_weather").pl()  # Track temperature per minute.
    intervals = pl.read_parquet(SILVER_DIR / "intervals" / "**" / "*.parquet", hive_partitioning=True)  # Gap to the car ahead (silver; no gold table needed).
    intervals = intervals.select("session_key", "driver_number", "date", pl.col("interval").alias("gap_ahead_s"))  # Only what we use.
    week = pl.format("{}-{}", "season", "round")  # The same "season-round" text for every lap.
    laps = laps.filter(~week.is_in(locked))  # CAREFUL: drop locked rounds even if they were ever ingested.
    return to_utc_all({"laps": laps, "style": style, "weather": weather, "intervals": intervals})  # One dictionary for build_features().


def to_utc_all(inputs: dict[str, pl.DataFrame]) -> dict[str, pl.DataFrame]:  # to_utc() on every table, so time comparisons work.
    return {name: to_utc(df) for name, df in inputs.items()}  # Same names, fixed tables.


def to_utc(df: pl.DataFrame) -> pl.DataFrame:  # Makes every date-time column "microseconds, UTC". Mixed forms cannot be compared.
    return df.with_columns(pl.col(c).cast(pl.Datetime("us", "UTC")) for c, t in df.schema.items() if isinstance(t, pl.Datetime))  # Only date-time columns.


def running_mean(col: str, group: str | list[str]) -> pl.Expr:  # Average of all values so far in the group, skipping empty values.
    total = pl.col(col).fill_null(0).cum_sum().over(group)  # Sum so far (empty counts as 0)...
    count = pl.col(col).is_not_null().cum_sum().over(group)  # ...divided by how many real values so far.
    return pl.when(count > 0).then(total / count)  # Empty while there is nothing to average yet.


def pairs(laps: pl.DataFrame) -> pl.DataFrame:  # Turns clean laps into (last clean lap L, next clean lap N) pairs inside one stint.
    clean = laps.filter(pl.col("is_clean") & pl.col("lap_duration").is_not_null() & pl.col("stint_number").is_not_null())  # Clean, timed laps that know their stint.
    stint = ["session_key", "driver_number", "stint_number"]  # One group = one driver's one tyre set in one session.
    clean = clean.sort(stint + ["lap_number"])  # Lap order inside each stint.
    clean = clean.with_columns(  # Look one clean lap back inside the stint (shift(1) = the row above).
        pl.col("lap_number").shift(1).over(stint).alias("last_lap_number"),  # L's lap number.
        pl.col("lap_duration").shift(1).over(stint).alias("last_lap_duration"))  # L's lap time.
    out = clean.filter(pl.col("last_lap_number").is_not_null())  # The first clean lap of a stint has no L, so no prediction.
    out = out.with_columns((pl.col("lap_duration") - pl.col("last_lap_duration")).alias("target"),  # What we predict: N - L in seconds.
                           (pl.col("lap_number") - pl.col("last_lap_number")).alias("laps_since_last_clean"),  # 1 = back-to-back laps.
                           pl.col("lap_number").alias("race_lap"))  # Lap number in the race, a stand-in for fuel load (a copy, so the key column stays separate).
    return out.with_columns(pl.col("target").shift(1).over(stint).alias("prev_change_1"),  # The change before this one (L minus the clean lap before it).
                            pl.col("target").shift(2).over(stint).alias("prev_change_2"))  # And the one before that. Empty early in a stint.


def fingerprint(laps: pl.DataFrame, style: pl.DataFrame) -> pl.DataFrame:  # Long-term style: the driver's average from EARLIER sessions only.
    clean = laps.filter("is_clean").join(style, on=["session_key", "driver_number", "lap_number"], how="inner")  # Clean laps with style values.
    per_driver = clean.group_by("session_key", "session_start", "session_end", "driver_number").agg(pl.col(s).mean() for s in STYLE)  # Driver average per session.
    field = clean.group_by("session_key").agg(pl.col(s).mean().alias(f"field_{s}") for s in STYLE)  # Field average per session.
    rel = per_driver.join(field, on="session_key").with_columns(  # Driver minus field = "relative to the field",
        (pl.col(s) - pl.col(f"field_{s}")).alias(s) for s in STYLE)  # so tracks with long braking zones do not look like "late brakers".
    rel = rel.sort("driver_number", "session_start")  # Each driver's sessions in time order.
    rel = rel.with_columns(running_mean(s, "driver_number").alias(f"upto_{s}") for s in STYLE)  # Average up to AND including this session.
    out = rel.with_columns(*[pl.col(f"upto_{s}").shift(1).over("driver_number").alias(f"fp_{s}") for s in STYLE],  # Moved down one row: a session only sees EARLIER sessions.
                           pl.col("session_end").shift(1).over("driver_number").alias("fp_input_end"))  # When the latest session used ended (for the check).
    return out.select("session_key", "driver_number", "fp_input_end", *[f"fp_{s}" for s in STYLE])  # One row per driver per session.


def recent(laps: pl.DataFrame, style: pl.DataFrame, rows: pl.DataFrame) -> pl.DataFrame:  # "This race, recent" style for every prediction row.
    clean = laps.filter("is_clean").join(style, on=["session_key", "driver_number", "lap_number"], how="inner").sort("lap_end")  # Clean laps with style, in time order.
    field = clean.sort("session_key", "lap_end").with_columns(  # The field's running average in each session, lap by lap in time order.
        *[running_mean(s, "session_key").alias(f"field_{s}") for s in STYLE])  # Average of every clean lap that has ended so far in the session.
    field = field.select("session_key", pl.col("lap_end").alias("field_input_end"), *[f"field_{s}" for s in STYLE])  # Keep the time and the averages.
    driver = clean.sort("session_key", "driver_number", "lap_number").with_columns(  # The driver's own last RECENT_LAPS clean laps...
        *[pl.col(s).rolling_mean(RECENT_LAPS, min_samples=1).over("session_key", "driver_number").alias(f"drv_{s}") for s in STYLE])  # ...average, including this lap.
    driver = driver.select("session_key", "driver_number", pl.col("lap_number").alias("recent_input_lap"), *[f"drv_{s}" for s in STYLE])  # Keyed by the latest lap it used.
    out = rows.sort("lap_number").join_asof(driver.sort("recent_input_lap"), left_on="lap_number", right_on="recent_input_lap",  # For lap N, take the latest clean lap...
                                            by=["session_key", "driver_number"], strategy="backward", allow_exact_matches=False, check_sortedness=False)  # ...with a SMALLER lap number (exact match = N itself, not allowed).
    out = out.sort("lap_start").join_asof(field.sort("field_input_end"), left_on="lap_start", right_on="field_input_end",  # The field average from laps that ended...
                                          by="session_key", strategy="backward", allow_exact_matches=False, check_sortedness=False)  # ...strictly BEFORE lap N started.
    return out.with_columns(*[(pl.col(f"drv_{s}") - pl.col(f"field_{s}")).alias(f"recent_{s}") for s in STYLE]).drop(  # Driver minus field.
        [f"drv_{s}" for s in STYLE] + [f"field_{s}" for s in STYLE])  # Drop the helper columns.


def build_features(inputs: dict[str, pl.DataFrame]) -> pl.DataFrame:  # The whole table, from the inputs of load_inputs().
    laps, style = inputs["laps"], inputs["style"]  # Short names.
    rows = pairs(laps)  # One row per prediction.
    rows = recent(laps, style, rows)  # Add "this race, recent" style.
    rows = rows.join(fingerprint(laps, style), on=["session_key", "driver_number"], how="left")  # Add the long-term fingerprint.
    weather = inputs["weather"].with_columns((pl.col("minute") + pl.duration(minutes=1)).alias("weather_input_end"))  # A minute's average is only known when the minute is over.
    rows = rows.sort("lap_start").join_asof(weather.sort("weather_input_end").drop("minute"), left_on="lap_start", right_on="weather_input_end",  # Latest finished minute...
                                            by="session_key", strategy="backward", check_sortedness=False)  # ...at or before lap N started.
    gaps = inputs["intervals"].filter(pl.col("date").is_not_null()).rename({"date": "gap_input_time"})  # Gap readings and their times.
    rows = rows.sort("lap_start").join_asof(gaps.sort("gap_input_time"), left_on="lap_start", right_on="gap_input_time",  # Latest gap reading...
                                            by=["session_key", "driver_number"], strategy="backward", allow_exact_matches=False, check_sortedness=False)  # ...strictly before lap N started.
    keys = ["season", "round", "meeting_key", "session_key", "session_start", "driver_number", "lap_number", "lap_start"]  # Who and when ("session" is a feature, so it is not repeated here).
    checks = ["last_lap_number", "recent_input_lap", "field_input_end", "weather_input_end", "gap_input_time", "fp_input_end"]  # Proof columns for check_no_future().
    return rows.select(*keys, "target", *BASE_FEATURES, *STYLE_FEATURES, *checks).sort("session_start", "driver_number", "lap_number")  # Final column order.


def check_no_future(df: pl.DataFrame) -> int:  # Counts rows that break the no-future rule. Must be 0. Returns the count.
    bad = df.filter(  # A row is bad if ANY input is from lap N or later.
        (pl.col("last_lap_number") >= pl.col("lap_number"))  # L must be an earlier lap...
        | (pl.col("recent_input_lap") >= pl.col("lap_number"))  # ...so must the recent laps...
        | (pl.col("field_input_end") >= pl.col("lap_start"))  # ...other drivers' laps must have ended before N started...
        | (pl.col("weather_input_end") > pl.col("lap_start"))  # ...the weather minute must be over...
        | (pl.col("gap_input_time") >= pl.col("lap_start"))  # ...the gap reading must be earlier...
        | (pl.col("fp_input_end") > pl.col("session_start")))  # ...and fingerprint sessions must have ended before this session began.
    return bad.height  # Number of bad rows.


def write_features() -> pl.DataFrame:  # `hammer features`: build, check, save as Parquet and as a warehouse table.
    df = build_features(load_inputs())  # Build.
    bad = check_no_future(df)  # Check.
    if bad:  # CAREFUL: never save a table that sees the future.
        raise RuntimeError(f"ml_features: {bad} rows use data from the future")  # Stop loudly.
    FEATURES_FILE.parent.mkdir(parents=True, exist_ok=True)  # Make data/lake/gold/.
    df.write_parquet(FEATURES_FILE)  # Save.
    with duckdb.connect(str(WAREHOUSE_FILE)) as db:  # Also put it next to the other gold tables, so SQL can read it.
        db.execute(f"create or replace table ml_features as select * from read_parquet('{FEATURES_FILE.as_posix()}')")  # Replace the old copy.
    return df  # For the caller.
