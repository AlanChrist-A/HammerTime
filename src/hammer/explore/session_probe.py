"""
WHAT: downloads one F1 session from OpenF1 and measures what the data really looks like:
      how often readings arrive (sample rate), the smallest step between speed values (resolution),
      strange values, how much disk and RAM one session needs, and which columns exist.
WHY: Phase 0 rule: measure before we design. These numbers decide the distance-alignment step,
     the RAM budget, the disk plan and the Phase 1 noise test.
USED BY: cli.py (`hammer probe`).
USES: sources/openf1.py, pandas (tables), polars (to measure compressed Parquet size), psutil (memory), config.py.
SAFE TO CHANGE: what gets measured. Add a new key to the `report` dict in probe_session().
"""

import json  # Saves the report as a JSON file.
import time  # Measures how long the download takes.

import pandas as pd  # pandas = table library (a table is called a DataFrame).
import polars as pl  # polars = a faster table library; here we only use it to write Parquet files.
import psutil  # Reads this program's memory use.

from hammer.config import CACHE_DIR, DATA_DIR, PHASE0_DIR, SESSION_NAMES  # Folders and session-name mapping.

EXTRA_ENDPOINTS = ("laps", "stints", "pit", "weather", "race_control", "position", "intervals")  # Per-session tables we also check.


def folder_size_mb(folder) -> float:  # Adds up the size of every file in a folder, in megabytes.
    if not folder.exists():  # No folder yet means nothing is stored.
        return 0.0  # So the size is zero.
    total = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())  # rglob("*") finds every file in all subfolders.
    return round(total / 1_000_000, 1)  # Bytes to megabytes (1 MB = 1,000,000 bytes), rounded to 1 decimal.


def sample_intervals_ms(times: pd.Series) -> dict:  # Measures the gap between readings, in milliseconds.
    gaps = times.sort_values().diff().dropna()  # Sort the timestamps, take each gap to the next one, drop the first (it has none).
    gaps_ms = gaps.dt.total_seconds() * 1000  # Convert each gap from a time span to milliseconds.
    gaps_ms = gaps_ms[gaps_ms > 0]  # Ignore zero gaps (duplicate timestamps), which would hide the real rate.
    if gaps_ms.empty:  # No usable gaps at all.
        return {"median_ms": None, "p95_ms": None, "approx_hz": None}  # Report "unknown" instead of crashing.
    median = float(gaps_ms.median())  # Median = the middle value; it ignores rare huge gaps better than the average.
    return {  # Pack the results.
        "median_ms": round(median, 1),  # The typical gap between readings.
        "p95_ms": round(float(gaps_ms.quantile(0.95)), 1),  # p95 = 95% of gaps are shorter than this. Shows occasional long gaps.
        "approx_hz": round(1000 / median, 2),  # Hz = readings per second. A 270 ms gap means about 3.7 per second.
    }


def value_resolution(values: pd.Series) -> float | None:  # Finds the smallest step between different values.
    unique = pd.Series(values.dropna().unique()).sort_values()  # The distinct values, smallest to largest, ignoring blanks.
    steps = unique.diff().dropna()  # The gap between each value and the next one up.
    steps = steps[steps > 0]  # Keep only real steps.
    return None if steps.empty else round(float(steps.min()), 4)  # The smallest step is the resolution, e.g. 1 km/h.


def parse_dates(rows: list[dict]) -> pd.DataFrame:  # Turns API rows into a table with real timestamps.
    df = pd.DataFrame(rows)  # One row per dictionary, one column per key.
    if "date" in df.columns:  # Most OpenF1 tables have a "date" text column.
        df["date"] = pd.to_datetime(df["date"], format="ISO8601", utc=True)  # Text like "2024-09-01T13:00:00.123+00:00" -> timestamp.
    return df  # The table.


def parquet_size_mb(rows: list[dict], name: str) -> float:  # Writes rows to a compressed Parquet file and returns its size.
    folder = DATA_DIR / "phase0_parquet"  # A scratch folder inside data/ (git-ignored), used only for this measurement.
    folder.mkdir(parents=True, exist_ok=True)  # Create it if missing.
    path = folder / f"{name}.parquet"  # The file to write.
    pl.DataFrame(rows, infer_schema_length=None).write_parquet(path, compression="zstd")  # zstd = a strong, fast compression method. infer_schema_length=None = look at all rows to pick column types.
    return round(path.stat().st_size / 1_000_000, 2)  # File size in MB.


def probe_session(year: int, location: str, session_type: str) -> dict:  # Downloads one session and measures it.
    from hammer.sources import openf1  # Imported here so the small math functions above can be tested without internet.

    process = psutil.Process()  # A handle to this running program, so we can read its memory.
    ram_before_mb = process.memory_info().rss / 1_000_000  # RSS = memory this program really uses right now, in MB.
    cache_before_mb = folder_size_mb(CACHE_DIR)  # Cache size before, to see how much one session adds.
    started = time.perf_counter()  # A precise stopwatch start.

    session = openf1.find_session(year, location, SESSION_NAMES[session_type])  # Find the session, e.g. 2024 Monza Race.
    key = session["session_key"]  # OpenF1's ID for this session; every other request filters by it.
    drivers = openf1.get("drivers", session_key=key)  # The drivers in this session (number, code, team, team colour...).

    car_rows, pos_rows = [], []  # Lists that will hold every driver's car and position rows.
    car_by_driver, pos_by_driver = [], []  # Sample-rate results per driver.
    for d in drivers:  # One driver at a time (the API is per driver for these big tables).
        car = openf1.get("car_data", session_key=key, driver_number=d["driver_number"])  # Speed, throttle, brake, gear, rpm, DRS.
        pos = openf1.get("location", session_key=key, driver_number=d["driver_number"])  # x, y, z position on track.
        car_rows += car  # Add this driver's car rows to the big list.
        pos_rows += pos  # Same for positions.
        if car:  # Only measure drivers who have data.
            car_by_driver.append(sample_intervals_ms(parse_dates(car)["date"]))  # Measure per driver; mixing drivers would mix timestamps.
        if pos:  # Same for position data.
            pos_by_driver.append(sample_intervals_ms(parse_dates(pos)["date"]))  # Position sample rate.
    extras = {name: openf1.get(name, session_key=key) for name in EXTRA_ENDPOINTS}  # The smaller per-session tables.

    download_seconds = round(time.perf_counter() - started, 1)  # How long all downloads took (0-ish if cached).
    car_df = parse_dates(car_rows)  # All car rows as one table.
    ram_after_mb = process.memory_info().rss / 1_000_000  # Memory after loading everything.

    report = {  # Everything we measured, as a dictionary (name -> value).
        "session": f"{year} {session['country_name']} - {session['circuit_short_name']} {SESSION_NAMES[session_type]}",  # Readable name.
        "session_key": key,  # OpenF1 ID.
        "download_seconds": download_seconds,  # Time to download (rate-limited to about 1 call per 2 s).
        "ram_added_mb": round(ram_after_mb - ram_before_mb, 1),  # Extra memory this one session needed in pandas.
        "raw_json_cache_added_mb": round(folder_size_mb(CACHE_DIR) - cache_before_mb, 1),  # Disk used by raw downloads (0 if cached already).
        "parquet_car_mb": parquet_size_mb(car_rows, f"{key}_car"),  # The same car data as compressed Parquet.
        "parquet_pos_mb": parquet_size_mb(pos_rows, f"{key}_pos"),  # The same position data as compressed Parquet.
        "drivers": len(drivers),  # Number of drivers.
        "car_rows": len(car_rows),  # Car telemetry rows, all drivers.
        "pos_rows": len(pos_rows),  # Position rows, all drivers.
        "extra_rows": {name: len(rows) for name, rows in extras.items()},  # Row count of each smaller table.
        "car_sample_first_driver": car_by_driver[0] if car_by_driver else None,  # Sample rate of the first driver's car data.
        "car_median_ms_per_driver": sorted(d["median_ms"] for d in car_by_driver if d["median_ms"]),  # Typical gap per driver, to check they agree.
        "pos_sample_first_driver": pos_by_driver[0] if pos_by_driver else None,  # Sample rate of position data.
        "speed_resolution_kmh": value_resolution(car_df["speed"]),  # Smallest speed step, in km/h.
        "speed_max_kmh": float(car_df["speed"].max()),  # Top speed recorded.
        "throttle_over_100_rows": int((car_df["throttle"] > 100).sum()),  # Rows with impossible throttle (over 100%), i.e. bad data.
        "brake_values": sorted(int(v) for v in car_df["brake"].dropna().unique()),  # Distinct brake values (expected 0 and 100).
        "drs_values": sorted(int(v) for v in car_df["drs"].dropna().unique()),  # Distinct DRS codes (DRS = the opening rear wing).
        "drs_null_rows": int(car_df["drs"].isna().sum()),  # Rows with no DRS value (DRS was removed from the 2026 rules).
        "rows_outside_session_window": int(  # Rows timestamped more than 2 hours before the session starts (stray data).
            (car_df["date"] < pd.Timestamp(session["date_start"]) - pd.Timedelta(hours=2)).sum()  # Compare each row's time with the start.
        ),
        "columns": {  # Column names of each table, for the data dictionary.
            "car_data": list(car_rows[0].keys()) if car_rows else [],  # Car telemetry columns.
            "location": list(pos_rows[0].keys()) if pos_rows else [],  # Position columns.
            "drivers": list(drivers[0].keys()) if drivers else [],  # Driver columns.
            **{name: (list(rows[0].keys()) if rows else []) for name, rows in extras.items()},  # The other tables' columns. ** merges dictionaries.
        },
    }
    PHASE0_DIR.mkdir(parents=True, exist_ok=True)  # Make sure docs/results/phase0 exists.
    out_file = PHASE0_DIR / f"probe_{year}_{session['circuit_short_name'].replace(' ', '_')}_{session_type}.json"  # e.g. probe_2024_Monza_R.json.
    out_file.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")  # Save. default=str turns odd values into text.
    return report  # Return the report so the CLI can print it.
