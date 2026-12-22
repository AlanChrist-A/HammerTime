"""
WHAT: tests for ingest/bronze.py with a fake OpenF1 (no internet) and a temporary lake folder.
WHY: Phase 3 is done only if re-running adds no rows, locked weekends are skipped and the cache is freed.
RUN: `uv run pytest`.
"""

from datetime import UTC, datetime  # Today's year.

import polars as pl  # Reads the Parquet files back.
import pytest  # Test runner; gives us the monkeypatch and tmp_path helpers.

from hammer.ingest import bronze  # The code under test.

SESSIONS = [  # A fake season: round 1 has Q and R, round 2 has R, plus a practice session that must be ignored.
    {"session_key": 11, "session_name": "Qualifying", "meeting_key": 1, "date_end": "2024-03-01T16:00:00+00:00"},  # Round 1 Q.
    {"session_key": 12, "session_name": "Race", "meeting_key": 1, "date_end": "2024-03-02T17:00:00+00:00"},  # Round 1 R.
    {"session_key": 10, "session_name": "Practice 1", "meeting_key": 1, "date_end": "2024-02-28T12:00:00+00:00"},  # Ignored.
    {"session_key": 22, "session_name": "Race", "meeting_key": 2, "date_end": "2024-03-09T17:00:00+00:00"},  # Round 2 R.
]


@pytest.fixture  # A fixture is setup code that pytest runs before each test that names it.
def fake(monkeypatch, tmp_path):  # monkeypatch swaps real functions for fakes; tmp_path is a new empty folder.
    calls, forgotten = [], []  # Record every download and every cache delete.

    def fake_get(endpoint, **params):  # Stands in for openf1.get.
        calls.append((endpoint, params))  # Remember the call.
        if endpoint == "meetings":  # The season's race weekends.
            return [{"meeting_key": 1}, {"meeting_key": 2}]  # Two weekends.
        if endpoint == "sessions":  # The season's session list.
            return SESSIONS  # Our fake season.
        if endpoint == "drivers":  # Two drivers in every session.
            return [{"driver_number": 1, "session_key": params["session_key"]}, {"driver_number": 44, "session_key": params["session_key"]}]  # Two rows.
        if endpoint == "car_data":  # Three readings per driver.
            return [{"speed": v, "driver_number": params["driver_number"]} for v in (100, 200, 300)]  # Three rows.
        if endpoint == "intervals":  # Mixed numbers and text, as OpenF1 really sends ("+1 LAP").
            return [{"gap_to_leader": 1.5}, {"gap_to_leader": "+1 LAP"}]  # Must not crash.
        return [] if endpoint == "pit" else [{"session_key": params["session_key"]}]  # Pit empty; other tables one row.

    monkeypatch.setattr(bronze.openf1, "get", fake_get)  # Swap in the fake download.
    monkeypatch.setattr(bronze.openf1, "race_calendar", lambda season: [{"meeting_key": 1}, {"meeting_key": 2}])  # Two races.
    monkeypatch.setattr(bronze.openf1, "forget", lambda endpoint, **params: forgotten.append(endpoint))  # Record cache deletes.
    monkeypatch.setattr(bronze, "BRONZE_DIR", tmp_path)  # Write to the temporary folder, not the real lake.
    monkeypatch.setattr(bronze, "locked_rounds", lambda: {(2024, 2)})  # Pretend round 2 is locked.
    return calls, forgotten, tmp_path  # Hand the recorders to the test.


def test_ingest_writes_partitions_and_skips_locked(fake):  # Rounds, codes and folders are right; locked round 2 is untouched.
    _, _, lake = fake  # The temporary lake folder.
    results = bronze.ingest(2024, log=lambda msg: None)  # log=... silences printing.
    assert [(r["round"], r["session"]) for r in results] == [(1, "Q"), (1, "R")]  # Practice dropped, round 2 locked.
    car = pl.read_parquet(lake / "car_data" / "season=2024" / "round=01" / "session=R" / "data.parquet")  # Read one file back.
    assert car.height == 6  # 2 drivers x 3 readings.
    assert not (lake / "pit").exists()  # Empty tables write no file.
    assert not (lake / "laps" / "season=2024" / "round=02").exists()  # Nothing from the locked round.


def test_second_run_adds_nothing(fake):  # Idempotent: a re-run downloads nothing and adds no rows.
    calls, _, lake = fake  # Recorders.
    bronze.ingest(2024, log=lambda msg: None)  # First run.
    before = len(calls)  # Downloads so far.
    again = bronze.ingest(2024, log=lambda msg: None)  # Second run.
    assert all(r["skipped"] for r in again)  # Every session already done.
    assert len(calls) - before == 3  # Only the season's calendar tables (sessions twice, meetings once) are read again; no session data.
    assert pl.read_parquet(lake / "car_data" / "**" / "*.parquet").height == 12  # Still 2 sessions x 6 rows.


def test_cache_is_freed_after_each_session(fake):  # Every downloaded table's JSON is deleted.
    _, forgotten, _ = fake  # The record of deletes.
    bronze.ingest(2024, 1, log=lambda msg: None)  # Round 1 only: 2 sessions.
    per_session = len(bronze.SESSION_TABLES) + 2  # Each small table, plus car_data for 2 drivers.
    assert len(forgotten) == 2 * per_session  # Both sessions cleaned up.


def test_include_locked_for_phase_6(fake):  # Phase 6 can open the locked round on purpose.
    results = bronze.ingest(2024, 2, include_locked=True, log=lambda msg: None)  # Ask for round 2 explicitly.
    assert [(r["round"], r["session"]) for r in results] == [(2, "R")]  # It is ingested.


def test_current_calendar_is_downloaded_again(fake, monkeypatch):  # This season's calendar must never come from an old saved copy.
    _, forgotten, lake = fake  # The record of deletes, and the lake.
    year = datetime.now(UTC).year  # This season.
    monkeypatch.setattr(bronze.openf1, "get", lambda endpoint, **params: [])  # Early January: OpenF1 has no calendar yet.
    assert bronze.ingest_calendar(year) == {"sessions": 0, "meetings": 0}  # Nothing to save, and no crash.
    assert forgotten == ["sessions", "sessions", "meetings"]  # All three saved copies were thrown away first.
    assert not (lake / "sessions").exists()  # No empty file, which would break silver.
    bronze.ingest_calendar(year - 1)  # A finished season...
    assert len(forgotten) == 3  # ...keeps its saved copy.
