"""
WHAT: turns the 2000-2022 downloads (ingest/history.py) into the same silver tables a modern race has.
WHY: gold, the API and the website then need no special code: an old race is just a race with fewer tables.
HOW OLD LAPS GET A CLOCK: the sources before 2018 give lap TIMES, not clock times. All cars start together, so adding up a car's lap
     times says when it crossed the line. Checked: the order this gives matches the official one on 99.7 % or more of laps in every season.
WHAT IS MISSING BEFORE 2018: sectors, tyres, weather, flags and telemetry (left empty, never guessed). Pit stops start in 2011.
USED BY: clean/silver.py build_session(), for sessions whose marker has a "source".
SAFE TO CHANGE: TEAM_COLOURS.
"""

import unicodedata  # Removes accents, for three-letter codes.
from datetime import timedelta  # A length of time.
from functools import lru_cache  # Remembers files already read.

import polars as pl  # Tables.

from hammer.clean import rules  # The same cleaning rules as modern races.
from hammer.ingest import history as H  # The downloaded files.

TEAM_COLOURS = {  # CHANGE ME: main car colour per team before 2018, as hex without "#". Chosen by hand to be readable on black.
    "Arrows": "f28c28", "BAR": "d8d8d8", "BMW Sauber": "5b8bd0", "Benetton": "2fa4e0", "Brawn": "d7f205", "Caterham": "0b9a4b", "Ferrari": "e8002d",  # A-F.
    "Force India": "f58020", "HRT": "a6904f", "Haas F1 Team": "b6babd", "Honda": "f2f2f2", "Jaguar": "0c8a57",  # F-J.
    "Jordan": "ffdd00", "Lotus": "3fae5a", "Lotus F1": "c9a24b", "MF1": "e0523a", "Manor Marussia": "ff5a36",  # J-M.
    "Marussia": "c8102e", "McLaren": "c0c5ca", "Mercedes": "00d2be", "Minardi": "f7e463", "Prost": "3355dd", "Red Bull": "3671c6", "Renault": "ffd800",  # M-R.
    "Sauber": "4aa3a2", "Spyker": "ff7a1a", "Spyker MF1": "ff7a1a", "Super Aguri": "e6483d", "Toro Rosso": "6070d8", "Toyota": "ee4a4a",  # S-T.
    "Virgin": "cc1133", "Williams": "4f86f7",  # V-W.
}
LAPS = {"driver_number": pl.Int64, "lap_number": pl.Int64, "duration_sector_1": pl.Float64, "duration_sector_2": pl.Float64, "duration_sector_3": pl.Float64,  # Every silver lap column
        "i1_speed": pl.Int64, "i2_speed": pl.Int64, "is_pit_out_lap": pl.Boolean, "lap_duration": pl.Float64, "st_speed": pl.Int64,  # and its type, the same as
        "start": pl.Datetime("ms", "UTC"), "end": pl.Datetime("ms", "UTC"), "is_pit_in_lap": pl.Boolean, "raw_length_m": pl.Float64,  # a modern race. Columns the
        "max_power_kw": pl.Float64, "track_length_m": pl.Float64, "frozen_samples": pl.Int64, "has_glitch": pl.Boolean}  # source lacks stay empty.


def shape_laps(laps: pl.DataFrame) -> pl.DataFrame:  # Adds the missing columns (empty) and puts every column in its silver type.
    laps = laps.with_columns(pl.lit(0).alias("frozen_samples"), pl.lit(False).alias("has_glitch"))  # Glitches can only be measured on raw telemetry, which these sources do not have.
    return laps.with_columns(pl.lit(None).alias(c) for c in LAPS if c not in laps.columns).select(pl.col(c).cast(t) for c, t in LAPS.items())  # Fixed columns and types.


def plain(name: str) -> str:  # "Häkkinen" -> "HAKKINEN".
    text = unicodedata.normalize("NFKD", name)  # Splits letters from their accents.
    return "".join(c for c in text if c.isascii() and c.isalpha()).upper()  # Keeps plain letters.


def identities(entries: pl.DataFrame) -> dict[int, tuple[int, str]]:  # One season: driver id -> (car number, three-letter code), each unique in the season.
    counts = entries.group_by("driver_id", "number", "first", "last", "code").len().sort(["len", "driver_id", "number"], descending=[True, False, False])  # Most races first.
    out, numbers, codes = {}, set(), set()  # Results, and what is taken.
    for r in counts.iter_rows(named=True):  # Each driver and number.
        if r["driver_id"] in out:  # A driver who changed car number keeps the one used most.
            continue  # Done already.
        number = r["number"]  # The real car number.
        while number in numbers:  # Before 2014 a stand-in took over the car AND its number, but our tables need one driver per number.
            number += 100  # So the second driver of car 3 is stored as 103; the website shows the last two digits.
        last, first = plain(r["last"]), plain(r["first"])  # Names without accents.
        options = [r["code"], last[:3], first[:1] + last[:2], first[:2] + last[:1]]  # The official code, or SUR, or FSU, or FFS.
        code = next(c for c in options if c and c not in codes)  # The first one nobody has.
        out[r["driver_id"]] = (number, code)  # Decided.
        numbers.add(number); codes.add(code)  # Now taken.
    return out  # Every driver of the season.


@lru_cache(maxsize=2)  # Races are cleaned season by season.
def season_entries(season: int) -> pl.DataFrame:  # Every car in every race of one season, with its number and code decided.
    e = H.jolpica()["entries"].filter(pl.col("season") == season)  # This season.
    who = identities(e)  # Unique numbers and codes.
    return e.with_columns(pl.col("driver_id").replace_strict({d: n for d, (n, _) in who.items()}, return_dtype=pl.Int64).alias("driver_number"),  # Number.
                          pl.col("driver_id").replace_strict({d: c for d, (_, c) in who.items()}, return_dtype=pl.String).alias("name_acronym"))  # Code.


def one_clock(laps: pl.DataFrame, t0) -> pl.DataFrame:  # Puts one car's laps after another on the race clock, where the source's own start time is missing or wrong. t0 = lights out.
    out = []  # The laps with a trusted start.
    for (_,), own in laps.sort("driver_number", "lap_number").group_by(["driver_number"], maintain_order=True):  # Car by car.
        expected, number = t0, 1  # Where lap 1 begins.
        for lap in own.iter_rows(named=True):  # In lap order.
            if lap["lap_number"] == number and expected is not None and (lap["start"] is None or (number > 1 and abs((lap["start"] - expected).total_seconds()) > 5)):  # No start time (2018 Bahrain), or one that does not join up with the lap before (2020 Monza dates a lap 25 minutes late: the red flag).
                lap["start"] = expected  # A lap begins where the last one ended.
            expected = lap["start"] + timedelta(milliseconds=lap["lap_ms"]) if lap["start"] is not None and lap["lap_ms"] else None  # Where the next one should begin.
            number = lap["lap_number"] + 1  # And its number.
            out.append(lap)  # Keep it.
    return pl.DataFrame(out, schema=laps.schema)  # Same columns as before.


def positions(laps: pl.DataFrame, places: pl.DataFrame, entries: pl.DataFrame) -> pl.DataFrame:  # Race order over time: one row per change, like OpenF1.
    ends = laps.select("driver_number", "lap_number", "start", "end").join(places, on=["driver_number", "lap_number"])  # When each place was taken.
    order = pl.DataFrame({"driver_number": entries["driver_number"], "grid": entries["grid"], "final": entries["position"]})  # Official start and finish places.
    t0 = laps["start"].min()  # The start of the race.
    grid = order.select("driver_number", pl.lit(t0).alias("date"), pl.col("grid").alias("position"))  # On the grid.
    during = ends.select("driver_number", pl.col("end").alias("date"), "position")  # At the end of every lap.
    last = laps.group_by("driver_number").agg(pl.max_horizontal("start", "end").max().alias("date"))  # Each car's last known moment.
    final = order.join(last, on="driver_number").select("driver_number", pl.col("date") + pl.duration(milliseconds=1), pl.col("final").alias("position"))  # The official result, so a retired car drops down the order and penalties count.
    out = pl.concat([t.cast({"date": pl.Datetime("ms", "UTC"), "position": pl.Int64}) for t in (grid, during, final)])  # Together.
    out = out.filter((pl.col("position") > 0) & pl.col("date").is_not_null() & pl.col("driver_number").is_in(laps["driver_number"].unique().to_list()))  # Grid 0 = started from the pit lane. Cars with no lap are left out.
    out = out.sort("driver_number", "date")  # In time order per car.
    return out.filter(pl.col("position").ne_missing(pl.col("position").shift(1).over("driver_number")))  # Keep only the changes.


def stints_from_stops(laps: pl.DataFrame) -> pl.DataFrame:  # Pit stops -> stints. Which tyre was fitted is unknown, so compound stays empty.
    rows = []  # One per stint.
    for (driver,), g in laps.sort("lap_number").group_by(["driver_number"], maintain_order=True):  # Each car.
        ends = sorted({*g.filter("is_pit_in_lap")["lap_number"], g["lap_number"].max()})  # A stint ends with a stop or the end of the race.
        for i, end in enumerate(ends):  # Each stint.
            rows.append({"driver_number": driver, "stint_number": i + 1, "lap_start": ends[i - 1] + 1 if i else 1, "lap_end": end})  # From the lap after the last stop.
    return pl.DataFrame(rows).with_columns(pl.lit(None, pl.String).alias("compound"), pl.lit(None, pl.Int64).alias("tyre_age_at_start"))  # Unknown, not guessed.


def from_jolpica(s: dict, entries: pl.DataFrame) -> dict[str, pl.DataFrame]:  # A race with lap times only.
    source = H.jolpica()  # The database.
    ids = entries.select("entry_id", "driver_number")  # Which car is which.
    laps = source["laps"].join(ids, on="entry_id").sort("driver_number", "lap_number")  # This race's laps.
    t0 = H.start_time(entries.select("start", "date").row(0, named=True))  # Lights out.
    usual = laps.group_by("lap_number").agg(pl.col("lap_duration").median().alias("usual"))  # A typical time for each lap of this race.
    every = laps.group_by("driver_number").agg(pl.int_ranges(1, pl.col("lap_number").max() + 1).alias("lap_number")).explode("lap_number")  # Every lap each car must have driven. The source misses a few (e.g. 2008 Spain, car 14, lap 5).
    laps = every.join(laps, on=["driver_number", "lap_number"], how="left").join(usual, on="lap_number", how="left").sort("driver_number", "lap_number")  # The missing ones get an empty row...
    end_ms = (pl.coalesce("lap_duration", "usual", 0.0).cum_sum().over("driver_number") * 1000).round().cast(pl.Int64)  # ...and count as a typical lap, or every later lap would be too early. Milliseconds from the start to the end of each lap.
    laps = laps.with_columns((pl.lit(t0) + pl.duration(milliseconds=end_ms)).alias("end"))  # Clock time at the line...
    laps = laps.with_columns(pl.col("end").shift(1).over("driver_number").fill_null(t0).alias("start"))  # ...which is also where the next lap starts.
    laps = laps.filter(pl.col("lap_duration").is_not_null())  # Only real laps stay in the table.
    stops = source["stops"].join(ids, on="entry_id").select("driver_number", "lap_number").unique().with_columns(pl.lit(True).alias("is_pit_in_lap"))  # Laps that ended in the pits.
    laps = laps.join(stops, on=["driver_number", "lap_number"], how="left", maintain_order="left").with_columns(pl.col("is_pit_in_lap").fill_null(False))  # No stop = False.
    laps = laps.with_columns(pl.col("is_pit_in_lap").shift(1).over("driver_number").fill_null(False).alias("is_pit_out_lap"))  # The lap after a stop.
    tables = {"laps": shape_laps(laps), "position": positions(laps, laps.select("driver_number", "lap_number", "position"), entries)}  # Laps and order.
    if stops.height:  # Pit stops are recorded from 2011.
        tables["stints"] = stints_from_stops(laps)  # Before that: no stints at all, rather than "nobody stopped".
    return tables  # Everything this source knows.


@lru_cache(maxsize=8)  # One season's tables are used by about 21 races in a row.
def lab_table(table: str, season: int) -> pl.DataFrame:  # One f1-lab-data table for one season.
    return pl.read_parquet(H.lab(f"sessions/{table}/{season}.parquet"))  # Read once.


def realign(laps: pl.DataFrame) -> pl.DataFrame:  # Repairs cars whose sector times and pit stops slid one lap early because the source lost a lap (5 cars in Bahrain 2018).
    columns = ["s1_ms", "s2_ms", "s3_ms", "i1_kph", "i2_kph", "st_kph", "is_pit_out", "is_pit_in"]  # What slid. The lap times themselves are right.
    laps = laps.sort("driver", "lap")  # In lap order.
    total = pl.col("s1_ms") + pl.col("s2_ms") + pl.col("s3_ms")  # The three sectors together should equal the lap time.
    same = lambda a, b: ((a - b).abs() < 50).fill_null(False)  # Equal to within 0.05 s.
    fits = same(total, pl.col("lap_ms"))  # The sectors belong to this lap.
    laps = laps.with_columns((~fits & same(total.shift(1).over("driver"), pl.col("lap_ms"))).alias("late"), fits.alias("fits"))  # Late = this lap's sectors stand one row too early.
    slid = pl.col("late").sum().over("driver") >= 10  # A few can match by chance; ten or more cannot.
    after = slid & (pl.col("late").cum_sum().over("driver") > 0)  # From the first late lap on...
    lost = slid & ~after & ~pl.col("fits") & pl.col("late").shift(-1).over("driver").fill_null(False)  # ...and the lost lap just before it.
    return laps.with_columns(pl.when(lost).then(None).when(after).then(pl.col(c).shift(1).over("driver")).otherwise(pl.col(c)).alias(c) for c in columns).drop("late", "fits")  # Move them back; the lost lap has no sectors.


def from_lab(s: dict, entries: pl.DataFrame) -> tuple[dict[str, pl.DataFrame], dict]:  # A 2018-2022 race: laps, tyres, weather, flags and telemetry.
    key = f"{s['season']}-{s['round']:02d}-R"  # How this source names the race.
    raw = {t: lab_table(t, s["season"]).filter(pl.col("session_id") == key) for t in H.LAB_TABLES}  # Its rows of every table.
    time = lambda col: rules.parse_time(col)  # Text -> time, same rule as OpenF1.
    number = raw["drivers"].select("driver", pl.col("driver_number").cast(pl.Int64))  # Code -> car number.
    laps = realign(raw["laps"]).drop("driver_number").join(number, on="driver").rename({"lap": "lap_number", "i1_kph": "i1_speed", "i2_kph": "i2_speed", "st_kph": "st_speed",  # Our names.
                                                                             "is_pit_out": "is_pit_out_lap", "is_pit_in": "is_pit_in_lap"})  # More of our names.
    laps = laps.unique(["driver_number", "lap_number"], keep="first", maintain_order=True).with_columns(  # No lap twice.
        time("start_utc").alias("start"), (pl.col("lap_ms") / 1000).alias("lap_duration"), pl.col("is_pit_in_lap", "is_pit_out_lap").fill_null(False),  # Times in seconds.
        *[(pl.col(f"s{i}_ms") / 1000).alias(f"duration_sector_{i}") for i in (1, 2, 3)])  # Sector times.
    green = raw["race_control"].filter(pl.col("message") == "GREEN LIGHT - PIT EXIT OPEN").select(time("date_utc").alias("date"))["date"].min()  # Race control sends this at lights out (within a second of lap 1 in all other races).
    laps = one_clock(laps, laps.filter(pl.col("lap_number") == 1)["start"].min() or green)  # Repair start times that are missing or do not join up.
    laps = laps.with_columns((pl.col("start") + pl.duration(milliseconds="lap_ms")).alias("end"))  # When each lap ended.
    laps = laps.with_columns(pl.when(pl.col("lap_duration") > 0).then("lap_duration").alias("lap_duration"))  # A zero time means "not timed".
    tables = {"position": positions(laps, laps.select("driver_number", "lap_number", "position").drop_nulls(), entries)}  # Race order.
    info = pl.read_parquet(H.lab("dim/sessions.parquet")).filter(pl.col("session_id") == key).row(0, named=True)  # What it says about this race.
    dropped = {}  # Rows left out, per rule.
    if info["has_telemetry"]:  # All but two of its races.
        tele = pl.read_parquet(H.lab(info["telemetry_path"])).join(number, on="driver")  # Already one row per 10 m, like ours.
        tele = tele.select(pl.col("driver_number", "lap").cast(pl.Int32), pl.col("d_m").cast(pl.Int32), pl.col("speed_kph", "throttle").cast(pl.Float64),  # Our types.
                           pl.col("brake", "gear", "drs").cast(pl.Int16), pl.col("rpm").cast(pl.Int32)).rename(  # Our names:
            {"lap": "lap_number", "d_m": "distance_m", "speed_kph": "speed", "gear": "n_gear"})  # the same four renames for every race.
        good = pl.col("throttle").is_between(0, 100) & pl.col("speed").is_between(0, rules.MAX_SPEED_KMH) & pl.col("n_gear").is_between(0, 8)  # The same limits as modern races.
        dropped["lab_telemetry_out_of_range"] = tele.height - tele.filter(good).height  # Count what breaks them...
        tele = tele.filter(good)  # ...and drop it.
        tables |= {"telemetry_dist": tele, "corners": rules.corner_metrics(tele, rules.find_corners(tele))}  # Corners found the same way.
        laps = laps.with_columns(pl.lit(float(info["ref_length_m"])).alias("track_length_m"))  # Lap length in metres.
    tables["laps"] = shape_laps(laps)  # Tidy laps.
    tables["stints"] = raw["stints"].join(number, on="driver").select("driver_number", pl.col("stint").cast(pl.Int64).alias("stint_number"), "compound",  # Tyres.
                                                                      pl.col("lap_start", "lap_end").cast(pl.Int64), pl.col("tyre_age_start").cast(pl.Int64).alias("tyre_age_at_start"))  # And their laps.
    tables["pit"] = raw["pit"].join(number, on="driver").select(time("date_utc").alias("date"), (pl.col("lane_ms") / 1000).alias("lane_duration"),  # Stops.
                                                                "driver_number", pl.col("lap").cast(pl.Int64).alias("lap_number"))  # Which car and lap.
    tables["weather"] = raw["weather"].select(time("date_utc").alias("date"), *[pl.col(a).cast(pl.Float64).alias(b) for a, b in (  # Weather, in our names:
        ("air_temp_c", "air_temperature"), ("track_temp_c", "track_temperature"), ("humidity_pct", "humidity"), ("pressure_mbar", "pressure"),  # temperatures and air,
        ("wind_speed_ms", "wind_speed"))], pl.col("wind_dir_deg").cast(pl.Int64).alias("wind_direction"), pl.col("rainfall").cast(pl.Int64))  # wind and rain.
    if raw["race_control"].height:  # Steward messages -> safety car, VSC, yellow and red periods, by the same rule as modern races.
        tables["track_status"] = rules.track_status_periods(raw["race_control"].rename({"date_utc": "date"}), laps["end"].max())  # Same text times.
        tables["race_event"] = rules.race_events(raw["race_control"].rename({"date_utc": "date"}))  # Blue flags, black and white flags, restarts.
    tables["drivers"] = raw["drivers"].select(pl.col("driver_number").cast(pl.Int64), pl.col("driver").alias("name_acronym"), "full_name", "team_name", "team_colour")  # Who drove.
    return tables, dropped  # Everything.


def build_tables(s: dict) -> tuple[dict[str, pl.DataFrame], dict]:  # Every silver table of one old race, and the rows dropped per rule.
    entries = season_entries(s["season"]).filter(pl.col("round") == s["round"])  # The cars in this race.
    if s["source"] == "lab":  # Full data.
        tables, dropped = from_lab(s, entries)  # 2018-2022.
    else:  # Lap times only.
        tables, dropped = from_jolpica(s, entries), {}  # 2000-2017, and the odd later race.
        tables["drivers"] = entries.filter(pl.col("driver_number").is_in(tables["laps"]["driver_number"].unique().to_list())).select(  # Who drove...
            "driver_number", "name_acronym", (pl.col("first") + " " + pl.col("last")).alias("full_name"), pl.col("team").alias("team_name"),  # ...for which team...
            pl.col("team").replace_strict(TEAM_COLOURS, default=None, return_dtype=pl.String).alias("team_colour"))  # ...in which colour.
    ids = [pl.lit(s["session_key"]).cast(pl.Int64).alias("session_key"), pl.lit(H.keys(s["season"], s["round"])[0]).cast(pl.Int64).alias("meeting_key")]  # Our ids.
    keyless = ("telemetry_dist", "corners", "track_status", "race_event")  # These tables find their session by folder name, like modern ones.
    return {n: t if n in keyless else t.with_columns(ids) for n, t in tables.items()}, dropped  # Labelled and ready to check.
