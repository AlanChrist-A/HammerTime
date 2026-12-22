"""
WHAT: downloads every Race, Qualifying and Sprint session from OpenF1 and saves each raw table as a Parquet file (the "bronze" layer).
WHY: Parquet is about 30x smaller than the JSON cache and fast to read, so later phases never need the internet again.
     Bronze keeps the data exactly as received; fixing types and units is Phase 4 (silver).
HOW IT STAYS SAFE TO RE-RUN (idempotent): each finished session gets a small "manifest" file. A session with a manifest is skipped,
     and files are overwritten, never appended, so running twice never adds rows.
USED BY: cli.py (`hammer ingest`) and orchestration/definitions.py (the Dagster asset).
USES: sources/openf1.py (downloads), config.py (folders, seasons), config/locked_races.toml (weekends we must not touch yet).
SAFE TO CHANGE: SESSION_TABLES (add or remove an OpenF1 table). Do not add "location" without asking: it doubles download time.
"""

import json  # Writes the small manifest files.
import tomllib  # Reads the locked races file. tomllib is built into Python 3.11+.
from datetime import UTC, datetime  # To skip sessions that have not finished yet.

import polars as pl  # Fast table library; writes Parquet.

from hammer.config import BRONZE_DIR, LOCKED_RACES_FILE, SESSION_NAMES  # Folders and session codes.
from hammer.sources import openf1  # The polite, cached OpenF1 client.

SESSION_TABLES = ("drivers", "laps", "stints", "pit", "weather", "race_control", "position", "intervals", "session_result")  # One download each per session.
SEASON_TABLES = ("sessions", "meetings")  # Calendar tables: one download per season, not per session. They hold no lap data, so locked weekends listed there leak nothing.
PER_DRIVER_TABLES = ("car_data",)  # Too big to download in one go, so OpenF1 is asked once per driver.
CODE_BY_NAME = {name: code for code, name in SESSION_NAMES.items()}  # Reverse lookup: "Race" -> "R", "Sprint" -> "S".


def locked_rounds() -> set[tuple[int, int]]:  # The (season, round) pairs locked for the final test (docs/adr/0004).
    data = tomllib.loads(LOCKED_RACES_FILE.read_text(encoding="utf-8"))  # Read the TOML file into a dictionary.
    return {(data["season"], race["round"]) for race in data["races"]}  # e.g. {(2026, 18), (2026, 19), ...}.


def has_finished(session: dict) -> bool:  # True if the session's end time is in the past.
    end = datetime.fromisoformat(session["date_end"])  # OpenF1 dates are ISO text with a time zone, e.g. 2024-09-01T15:00:00+00:00.
    return end < datetime.now(UTC)  # Compare with "now" in UTC so time zones cannot confuse it.


def season_sessions(season: int) -> list[dict]:  # Every R, Q and S session of a season, with its round number.
    rounds = {race["meeting_key"]: i for i, race in enumerate(openf1.race_calendar(season), start=1)}  # Weekend id -> round, counting held races only (same numbering as locked.py).
    found = []  # The sessions we will return.
    for s in openf1.get("sessions", year=season):  # Every session of the season (practice too), from the cache if possible.
        code = CODE_BY_NAME.get(s["session_name"])  # "R", "Q", "S", or None for practice / sprint qualifying.
        if code is None or s.get("is_cancelled") or s["meeting_key"] not in rounds:  # Not one we keep, cancelled, or a weekend with no race (e.g. testing).
            continue  # Skip it.
        found.append({"season": season, "round": rounds[s["meeting_key"]], "session": code,  # Where it goes in the lake.
                      "session_key": s["session_key"], "date_end": s["date_end"]})  # How to download it, and when it ended.
    return sorted(found, key=lambda x: (x["round"], x["date_end"]))  # Date order: Q/Sprint before Race within a weekend.


def partition_dir(table: str, s: dict):  # The folder for one table of one session, e.g. bronze/laps/season=2024/round=16/session=R.
    return BRONZE_DIR / table / f"season={s['season']}" / f"round={s['round']:02d}" / f"session={s['session']}"  # :02d writes 7 as "07" so folders sort correctly.


def manifest_file(s: dict):  # The "done" marker for one session.
    return BRONZE_DIR / "_manifest" / f"{s['season']}_{s['round']:02d}_{s['session']}.json"  # e.g. bronze/_manifest/2024_16_R.json.


def to_frame(rows: list[dict]) -> pl.DataFrame:  # Turns API rows into a table.
    return pl.DataFrame(rows, infer_schema_length=None, strict=False)  # Look at every row to pick types; strict=False = a column mixing numbers and text becomes text instead of crashing.


def write_table(df: pl.DataFrame, table: str, s: dict) -> int:  # Saves one table and returns its row count.
    if df.is_empty():  # Some tables are empty for some sessions (e.g. no intervals in qualifying).
        return 0  # Write nothing; the manifest records 0 rows.
    folder = partition_dir(table, s)  # Where it goes.
    folder.mkdir(parents=True, exist_ok=True)  # Make the folders if needed.
    tmp = folder / "data.parquet.tmp"  # Write to a temporary name first...
    df.write_parquet(tmp, compression="zstd")  # ...compressed with zstd...
    tmp.replace(folder / "data.parquet")  # ...then rename. A crash mid-write never leaves a half file named data.parquet.
    return df.height  # height = number of rows.


def ingest_session(s: dict, keep_cache: bool = False) -> dict:  # Downloads one session and writes all its bronze tables.
    if manifest_file(s).exists():  # Already done on an earlier run?
        return {"skipped": True}  # Then do nothing. This is what makes re-runs safe.
    key = s["session_key"]  # OpenF1's id for this session.
    counts = {}  # Rows written per table.
    for table in SESSION_TABLES:  # The small tables: one request each.
        counts[table] = write_table(to_frame(openf1.get(table, session_key=key)), table, s)  # Download (or read cache), save, count.
    drivers = [d["driver_number"] for d in openf1.get("drivers", session_key=key)]  # Car numbers in this session.
    for table in PER_DRIVER_TABLES:  # The big tables: one request per driver.
        parts = [to_frame(openf1.get(table, session_key=key, driver_number=n)) for n in drivers]  # One table per driver.
        parts = [p for p in parts if not p.is_empty()]  # Drop drivers with no data (e.g. a car that never left the garage).
        df = pl.concat(parts, how="diagonal_relaxed") if parts else pl.DataFrame()  # Stack them; "diagonal_relaxed" copes with a column missing or typed differently for one driver.
        counts[table] = write_table(df, table, s)  # Save and count.
    manifest_file(s).parent.mkdir(parents=True, exist_ok=True)  # Make the _manifest folder if needed.
    manifest_file(s).write_text(json.dumps({**s, "rows": counts}, indent=2), encoding="utf-8")  # CAREFUL: written LAST, so it only exists if every table saved.
    if not keep_cache:  # Free the disk: bronze now holds this data (ARCHITECTURE 5.1 says the JSON cache is disposable).
        for table in SESSION_TABLES:  # Each small table's cached JSON...
            openf1.forget(table, session_key=key)  # ...is deleted.
        for table in PER_DRIVER_TABLES:  # Each per-driver cached JSON...
            for n in drivers:  # ...for every driver...
                openf1.forget(table, session_key=key, driver_number=n)  # ...is deleted.
    return {"skipped": False, "rows": counts}  # Report what was written.


def ingest_calendar(season: int) -> dict:  # Saves the season's session and meeting (race weekend) lists. Small, so rewritten every run.
    counts = {}  # Table -> rows written.
    if season >= datetime.now(UTC).year:  # This season's calendar can still change (races added, moved or cancelled)...
        openf1.forget("sessions", year=season)  # ...so throw away the saved copies and download them again.
        openf1.forget("sessions", year=season, session_name="Race")  # The races-only list used for round numbers.
        openf1.forget("meetings", year=season)  # The race weekends.
    for table in SEASON_TABLES:  # "sessions" and "meetings".
        df = to_frame(openf1.get(table, year=season))  # One request each (cached), e.g. every session of 2024.
        counts[table] = df.height  # Rows saved.
        if df.is_empty():  # Early January: next season's calendar is not published yet.
            continue  # Write no file; an empty one has no columns and would break silver.
        folder = BRONZE_DIR / table / f"season={season}"  # One file per season, not per session.
        folder.mkdir(parents=True, exist_ok=True)  # Make the folder.
        df.write_parquet(folder / "data.parquet", compression="zstd")  # Overwrite: re-running gives the same file, never extra rows.
    return counts  # e.g. {"sessions": 120, "meetings": 25}.


def ingest(season: int, round_number: int | None = None, include_locked: bool = False, log=print) -> list[dict]:  # Ingests a season, or one round of it.
    locked = set() if include_locked else locked_rounds()  # CAREFUL: locked weekends are skipped unless Phase 6 asks for them.
    log(f"{season} calendar: {ingest_calendar(season)}")  # Names, circuits and dates of every session and weekend (needed by gold dim_event / dim_session).
    results = []  # One entry per session.
    for s in season_sessions(season):  # Every R/Q/S session, in date order.
        label = f"{s['season']} round {s['round']:02d} {s['session']}"  # Readable name for the log, e.g. "2024 round 16 R".
        if round_number is not None and s["round"] != round_number:  # The user asked for one round and this is not it.
            continue  # Skip.
        if (s["season"], s["round"]) in locked:  # A locked final-test weekend.
            log(f"{label}: locked, skipped")  # Say so, so nobody wonders where it went.
            continue  # Skip.
        if not has_finished(s):  # Not run yet (or still running).
            log(f"{label}: not finished yet, skipped")  # Say so.
            continue  # Skip.
        result = ingest_session(s)  # Do the work.
        log(f"{label}: {'already done' if result['skipped'] else result['rows']}")  # One progress line per session.
        results.append({**s, **result})  # Keep it for the caller (the Dagster asset counts these).
    return results  # Every session handled.
