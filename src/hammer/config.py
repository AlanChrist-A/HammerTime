"""
WHAT: one place for every folder path and project-wide setting.
WHY: if a path or setting lives in one file, changing it here changes it everywhere.
USED BY: sources/openf1.py, locked.py, ingest/bronze.py, clean/*.py, build.py, explore/*.py and cli.py.
SAFE TO CHANGE: the values marked CHANGE ME. Do not rename the constants without updating every file that imports them.
"""
from datetime import date  # Today's date, to know the current season.
from pathlib import Path  # Path is Python's tool for building file paths that work on Windows and Linux.

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # This file is src/hammer/config.py, so two folders up is the repo root.
DATA_DIR = PROJECT_ROOT / "data"  # All data lives here; git ignores it (see .gitignore).
CACHE_DIR = DATA_DIR / "cache"  # Raw OpenF1 downloads are saved here. Disposable: we can always download again.
CONFIG_DIR = PROJECT_ROOT / "config"  # Small settings files that ARE committed, like the locked races list.
RESULTS_DIR = PROJECT_ROOT / "docs" / "results"  # Measured results and charts we publish in the repo.
PHASE0_DIR = RESULTS_DIR / "phase0"  # Results of the Phase 0 data check.
LOCKED_RACES_FILE = CONFIG_DIR / "locked_races.toml"  # The final-test races, opened only once (see docs/adr/0004).
LAKE_DIR = DATA_DIR / "lake"  # Our own Parquet tables (bronze, silver, gold) live under here. Git-ignored like all of data/.
BRONZE_DIR = LAKE_DIR / "bronze"  # Bronze = raw OpenF1 tables saved as Parquet, exactly as received (Phase 3).
SILVER_DIR = LAKE_DIR / "silver"  # Silver = cleaned, typed tables, telemetry aligned every 10 m (Phase 4).
WAREHOUSE_FILE = DATA_DIR / "warehouse.duckdb"  # Gold tables, built by dbt into this DuckDB database file (Phase 4).
DBT_DIR = PROJECT_ROOT / "dbt"  # The dbt project: SQL files that build the gold tables from silver.

SEASONS = range(2023, date.today().year + 1)  # OpenF1's seasons (2000-2022 come from ingest/history.py): 2023 up to this year, so a new year is picked up by itself. range() stops before the end number.
SESSION_TYPES = ("R", "Q", "S")  # CHANGE ME: R = Race, Q = Qualifying, S = Sprint. Practice is left out to save space.
LOCKED_SEASON = 2026  # The season whose last races are locked for the final test.
LOCKED_COUNT = 6  # CHANGE ME: how many final races are locked. More = a stronger final test, less training data.

OPENF1_BASE_URL = "https://api.openf1.org/v1"  # The free OpenF1 web API. Historical data from 2023 needs no account.
OPENF1_MIN_SECONDS_BETWEEN_CALLS = 2.1  # CAREFUL: the free tier allows 30 requests per minute (one every 2 s). Lower = risk of being blocked.
SESSION_NAMES = {"R": "Race", "Q": "Qualifying", "S": "Sprint"}  # Our short codes -> the session names OpenF1 uses.
