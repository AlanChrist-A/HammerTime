"""
WHAT: builds the silver layer: for each session already in bronze, reads its raw tables, cleans them (rules.py),
      checks them (checks.py) and saves tidy Parquet files in data/lake/silver/.
WHY: silver is "clean and typed": real timestamps, units fixed, bad rows removed, telemetry aligned every 10 m.
     The gold tables (dbt, in the dbt/ folder) are built from silver only.
HOW IT STAYS SAFE TO RE-RUN: like bronze, each session gets a manifest. A session is skipped if its silver manifest is newer
     than its bronze manifest, unless force=True.
USED BY: build.py (`hammer build`) and orchestration/definitions.py (Dagster asset silver_session_tables).
USES: rules.py, checks.py, history.py (races before 2023), config.py.
SAFE TO CHANGE: the list of copied tables in SIMPLE_TABLES.
"""

import json  # Manifest files.

import polars as pl  # Tables.

from hammer.clean import checks, history, rules  # Quality checks, races before 2023, cleaning rules.
from hammer.config import BRONZE_DIR, SILVER_DIR  # Where bronze is and where silver goes.

SIMPLE_TABLES = {  # Tables that only need typed times and duplicates removed. Table -> columns that make a row unique.
    "weather": ["date"],  # One reading per moment.
    "position": ["driver_number", "date"],  # Race order changes.
    "intervals": ["driver_number", "date"],  # Gaps to the leader and to the car ahead.
    "pit": ["driver_number", "lap_number"],  # One stop per car per lap.
    "stints": ["driver_number", "stint_number"],  # One row per car per stint.
    "drivers": ["driver_number"],  # One row per car.
    "session_result": ["driver_number"],  # One row per car.
}


def bronze_sessions() -> list[dict]:  # Every session that has finished bronze ingest, read from the bronze manifests.
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((BRONZE_DIR / "_manifest").glob("*.json"))]  # Each manifest holds season, round, session...


def part(s: dict) -> str:  # The partition folder path for one session.
    return f"season={s['season']}/round={s['round']:02d}/session={s['session']}"  # Same layout as bronze.


def read_bronze(table: str, s: dict) -> pl.DataFrame:  # One bronze table of one session, or an empty table if it has none.
    path = BRONZE_DIR / table / part(s) / "data.parquet"  # Where it would be.
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()  # Empty tables were never written in Phase 3.


def tidy(table: str, df: pl.DataFrame) -> tuple[pl.DataFrame, int]:  # Types times, fixes mixed columns and removes duplicates. Returns the table and rows dropped.
    if df.is_empty():  # Nothing to do.
        return df, 0  # Unchanged.
    for col in ("duration", "gap_to_leader"):  # Qualifying results hold a list (Q1, Q2, Q3); races hold one value.
        if col in df.columns and isinstance(df.schema[col], pl.List):  # A list column?
            df = df.with_columns(pl.col(col).list.drop_nulls().list.last())  # Keep the last phase reached (e.g. Q3 time for the top 10).
    for col in ("interval", "gap_to_leader"):  # Gaps arrive as numbers or text like "+1 LAP".
        if col in df.columns:  # If this table has the column...
            df = df.with_columns(rules.to_number(col))  # ...numbers stay, text becomes empty (a lapped car has no gap in seconds).
    if "date" in df.columns:  # Text times -> real timestamps.
        df = df.with_columns(rules.parse_time("date"))  # UTC, millisecond precision.
    before = df.height  # Rows before removing duplicates.
    df = df.unique(subset=SIMPLE_TABLES[table], keep="first", maintain_order=True)  # Remove repeated rows.
    return df, before - df.height  # Clean table and how many duplicates were removed.


def fix_stints(tables: dict, dropped: dict) -> None:  # Drops tyre stints that cannot be right, and counts them.
    if "stints" not in tables or tables["stints"].is_empty():  # No stints for this session.
        return  # Nothing to fix.
    # OpenF1 sometimes lists a stint that ends before it starts (lap 1 to lap 0: no lap driven).
    bad = tables["stints"]["lap_end"] < tables["stints"]["lap_start"]  # True for those rows.
    dropped["stints_end_before_start"] = int(bad.sum())  # Count them...
    tables["stints"] = tables["stints"].filter(~bad.fill_null(False))  # ...and drop them. Unknown ends are kept.
    st = tables["stints"].sort("driver_number", "stint_number")  # In order per car.
    overlap = (st["lap_end"] >= st.select(pl.col("lap_start").shift(-1).over("driver_number"))["lap_start"]).fill_null(False)  # Ends on or after the car's NEXT stint starts.
    dropped["stints_overlapping_next"] = int(overlap.sum())  # Count them (e.g. 2025 Australia: stints 2 and 4 both cover lap 2)...
    tables["stints"] = st.filter(~overlap)  # ...and drop the earlier one; the later record is taken as the correction.


def openf1_tables(s: dict) -> tuple[dict, dict]:  # Every silver table of one modern session, and the rows dropped per rule.
    dropped = {}  # Rule -> rows dropped.
    tables = {}  # Silver table name -> table.
    for name in SIMPLE_TABLES:  # The simple tables first; pit is needed by the lap rules.
        tables[name], dropped[f"{name}_duplicate"] = tidy(name, read_bronze(name, s))  # Clean and count.

    raw_car = read_bronze("car_data", s)  # Raw telemetry.
    laps_raw = read_bronze("laps", s)  # Raw laps.
    if raw_car.is_empty() or laps_raw.is_empty():  # E.g. 2025 round 17 Qualifying has no laps in OpenF1.
        dropped["sessions_without_laps_or_telemetry"] = 1  # Note it in the quality summary.
        laps = pl.DataFrame()  # No laps,
        tele = corners = pl.DataFrame()  # no aligned telemetry, no corners.
    else:  # The normal case.
        before = laps_raw.height  # Rows before removing duplicate laps.
        laps = rules.lap_windows(laps_raw, tables["pit"])  # Typed laps with start, end and pit-in flag.
        dropped["laps_duplicate"] = before - laps.height  # Duplicate laps removed.
        frozen_rows = raw_car.filter(pl.col("throttle") > 100).with_columns(rules.parse_time("date"))  # The 104 placeholder readings...
        frozen = rules.attach_laps(frozen_rows.sort("driver_number", "date"), laps).group_by("driver_number", "lap_number").len("frozen_samples")  # ...counted per lap (before they are dropped).
        car, counts = rules.clean_car_data(raw_car)  # Drop bad telemetry rows, counted per rule.
        dropped |= counts  # Add those counts. |= merges one dictionary into another.
        car_laps = rules.attach_laps(car, laps)  # Each reading labelled with its lap.
        dropped["car_data_outside_timed_laps"] = car.height - car_laps.height  # Before the start, in the garage, or in untimed laps. Not errors, just not used.
        tele, facts, counts = rules.align_by_distance(car_laps, laps)  # 10 m telemetry, plus per-lap length and max power.
        dropped |= counts  # Add the count of laps that could not be aligned.
        laps = laps.join(facts, on=["driver_number", "lap_number"], how="left").join(frozen, on=["driver_number", "lap_number"], how="left")  # Add per-lap facts.
        laps = laps.with_columns(pl.col("frozen_samples").fill_null(0).cast(pl.Int64))  # Laps with no frozen readings get 0.
        laps = laps.with_columns(((pl.col("frozen_samples") > 0) | (pl.col("max_power_kw") > rules.MAX_POWER_KW).fill_null(False)).alias("has_glitch"))  # The question.md glitch rule.
        corners = rules.corner_metrics(tele, rules.find_corners(tele)) if not tele.is_empty() else pl.DataFrame()  # Corner measurements.

    rc = read_bronze("race_control", s)  # Steward messages.
    session_end = laps["end"].max() if not laps.is_empty() else None  # When the last lap ended; closes any period still running.
    tables["track_status"] = rules.track_status_periods(rc, session_end) if not rc.is_empty() else pl.DataFrame()  # Yellow/SC/VSC/red periods.
    tables["race_event"] = rules.race_events(rc) if not rc.is_empty() else pl.DataFrame()  # Blue flags, black and white flags, restarts.
    tables |= {"laps": laps, "telemetry_dist": tele, "corners": corners}  # Add the lap-based tables.
    return tables, dropped  # For build_session().


def build_session(s: dict) -> dict:  # Cleans one session, checks it and saves it; returns row counts and rows dropped per rule.
    tables, dropped = history.build_tables(s) if s.get("source") else openf1_tables(s)  # Races before 2023 come from other sources (clean/history.py).
    fix_stints(tables, dropped)  # The same rule for every source.
    rows = {}  # Table -> rows written.
    for name, df in tables.items():  # Check and save each table.
        df = checks.validate(name, df)  # CAREFUL: raises (stops the build) if any quality rule fails.
        rows[name] = write(name, df, s)  # Save.
    manifest = SILVER_DIR / "_manifest" / f"{s['season']}_{s['round']:02d}_{s['session']}.json"  # The "done" marker.
    manifest.parent.mkdir(parents=True, exist_ok=True)  # Make its folder.
    manifest.write_text(json.dumps({**s, "rows": rows, "dropped": dropped}, indent=2, default=str), encoding="utf-8")  # Written last.
    return {"rows": rows, "dropped": dropped}  # For the summary.


def write(name: str, df: pl.DataFrame, s: dict) -> int:  # Saves one silver table of one session; returns its rows.
    folder = SILVER_DIR / name / part(s)  # Where it goes.
    target = folder / "data.parquet"  # The file.
    if df.is_empty():  # Nothing to save.
        target.unlink(missing_ok=True)  # Remove an old file if a rebuild made the table empty.
        return 0  # No rows.
    folder.mkdir(parents=True, exist_ok=True)  # Make the folders.
    tmp = folder / "data.parquet.tmp"  # Temporary name first...
    df.write_parquet(tmp, compression="zstd")  # ...compressed...
    tmp.replace(target)  # ...then renamed, so a crash never leaves half a file.
    return df.height  # Rows written.


def is_current(s: dict) -> bool:  # True if silver for this session is newer than its bronze, so it can be skipped.
    name = f"{s['season']}_{s['round']:02d}_{s['session']}.json"  # Manifest file name.
    silver, bronze = SILVER_DIR / "_manifest" / name, BRONZE_DIR / "_manifest" / name  # Both manifests.
    return silver.exists() and silver.stat().st_mtime >= bronze.stat().st_mtime  # st_mtime = when the file was last changed.


def build_calendar() -> int:  # Silver copies of the season calendars, plus an index of every ingested session. Cheap, so rebuilt every run.
    sessions = bronze_sessions()  # Season, round, session code and session_key of every ingested session.
    index = pl.DataFrame([{k: s[k] for k in ("season", "round", "session", "session_key")} for s in sessions])  # One row per session.
    (SILVER_DIR / "session_index").mkdir(parents=True, exist_ok=True)  # Its folder.
    index.write_parquet(SILVER_DIR / "session_index" / "data.parquet")  # Gold uses it to give every session its round number.
    for path in sorted(BRONZE_DIR.glob("*/season=*/data.parquet")):  # The per-season calendar files (sessions, meetings).
        df = pl.read_parquet(path).with_columns(rules.parse_time("date_start"), rules.parse_time("date_end"))  # Text dates -> timestamps.
        out = SILVER_DIR / path.relative_to(BRONZE_DIR)  # Same relative path under silver.
        out.parent.mkdir(parents=True, exist_ok=True)  # Its folder.
        df.write_parquet(out, compression="zstd")  # Overwrite; same input gives the same file.
    return index.height  # Sessions indexed.


def build_silver(season: int | None = None, force: bool = False, log=print) -> list[dict]:  # Builds silver for every bronze session (or one season).
    log(f"calendar: {build_calendar()} sessions indexed")  # Calendar and session index first.
    results = []  # One entry per session.
    for s in bronze_sessions():  # Every ingested session.
        if season is not None and s["season"] != season:  # Only the season asked for.
            continue  # Skip others.
        label = f"{s['season']} round {s['round']:02d} {s['session']}"  # e.g. "2024 round 16 R".
        if not force and is_current(s):  # Already built from this bronze?
            results.append({**s, "skipped": True})  # Note it.
            continue  # Skip; this keeps re-runs fast.
        result = build_session(s)  # Do the work.
        log(f"{label}: {result['rows'].get('telemetry_dist', 0)} telemetry rows, {result['rows'].get('corners', 0)} corner rows")  # Progress line.
        results.append({**s, "skipped": False, **result})  # Keep it.
    return results  # Every session handled.
