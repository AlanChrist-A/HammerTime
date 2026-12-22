"""
WHAT: tests for the incremental gold build (build.py + dbt/models/gold/fct_lap_style.sql) and the published dbt docs.
WHY: an incremental table can quietly go wrong: old rows left behind, rows added twice, or a changed session missed.
RUN: `uv run pytest tests/test_build.py`. Runs real dbt on a tiny made-up lake, so it takes a little longer than the other tests.
"""

import json  # dbt variables and the state file.
import os  # Sets file times.

import duckdb  # Reads the built table back.
import polars as pl  # Writes the tiny silver files.
from dbt.cli.main import dbtRunner  # Runs dbt from Python.

from hammer import build as B  # The code under test.


def save_session(silver, key: int, throttle: float) -> None:  # One made-up session: one car, one lap, three telemetry points, one corner.
    part = f"season=2024/round={key:02d}/session=R/data.parquet"  # The same folder names as the real lake.
    lap = {"driver_number": 1, "lap_number": 2}  # Which car and lap.
    tele = [{**lap, "distance_m": d, "speed": 200.0, "throttle": throttle, "brake": 0, "n_gear": 5, "rpm": 9000, "drs": 0} for d in (0, 10, 20)]  # Three points.
    corner = {**lap, "corner": 1, "corner_distance_m": 10, "min_speed_kmh": 90.0, "min_speed_offset_m": 0, "brake_start_m": -50, "full_throttle_m": 40}  # One corner.
    types = {"drs": pl.Int16, "rpm": pl.Int32, "corner_distance_m": pl.Int32, "min_speed_offset_m": pl.Int32, "full_throttle_m": pl.Int32}  # The real files' small number types.
    for table, rows in (("telemetry_dist", tele), ("corners", [corner])):  # The two tables the model needs.
        path = silver / table / part  # Where it goes.
        path.parent.mkdir(parents=True, exist_ok=True)  # Make the folders.
        df = pl.DataFrame(rows)  # Rows -> table.
        if table == "corners":  # Corner files use small whole numbers for the car and lap too.
            types |= {"driver_number": pl.Int32, "lap_number": pl.Int32}  # Same as the real ones.
        df.with_columns(pl.col(c).cast(t) for c, t in types.items() if c in df.columns).write_parquet(path)  # Save.


def test_incremental_table_matches_a_full_rebuild(tmp_path, monkeypatch):  # New sessions are added, changed ones replaced, others left alone.
    silver = tmp_path / "silver"  # The tiny lake.
    monkeypatch.setenv("HAMMER_WAREHOUSE", (tmp_path / "w.duckdb").as_posix())  # A temporary database.

    def dbt(sessions, changed=(), full=False) -> list:  # Builds the table and returns its rows.
        (silver / "session_index").mkdir(parents=True, exist_ok=True)  # The list of sessions.
        pl.DataFrame([{"season": 2024, "round": k, "session": "R", "session_key": k} for k in sessions]).write_parquet(silver / "session_index" / "data.parquet")  # One row each.
        args = ["run", "--select", "+fct_lap_style", "--project-dir", str(B.DBT_DIR), "--profiles-dir", str(B.DBT_DIR), "--target-path", str(tmp_path / "target"),  # Only this table and what it reads.
                "--vars", json.dumps({"silver": silver.as_posix(), "changed_sessions": list(changed)})]  # The tiny lake, and what changed.
        result = dbtRunner().invoke(args + (["--full-refresh"] if full else []))  # Run dbt.
        assert result.success, result.exception or [r.message for r in result.result.results]  # It must work.
        with duckdb.connect(str(tmp_path / "w.duckdb")) as db:  # Read the table back.
            return db.execute("select session_key, full_throttle_share, brake_point_m from fct_lap_style order by all").fetchall()  # Its rows.

    save_session(silver, 1, throttle=100.0)  # Session 1: flat out.
    assert dbt([1]) == [(1, 1.0, -50.0)]  # The first build makes everything.
    save_session(silver, 1, throttle=50.0)  # Session 1 is cleaned again and is now half throttle...
    save_session(silver, 2, throttle=100.0)  # ...and session 2 is new.
    assert dbt([1, 2]) == [(1, 1.0, -50.0), (2, 1.0, -50.0)]  # Without being told, only the new session is added: old work is not repeated.
    fixed = dbt([1, 2], changed=[1])  # Now say that session 1 changed.
    assert fixed == [(1, 0.0, -50.0), (2, 1.0, -50.0)]  # Replaced, not added twice.
    assert dbt([1, 2], full=True) == fixed  # A rebuild from zero gives the same rows.


def test_changed_sessions(tmp_path, monkeypatch):  # Which sessions are redone.
    monkeypatch.setattr(B, "SILVER_DIR", tmp_path)  # A temporary lake.
    (tmp_path / "_manifest").mkdir()  # The "done" markers.
    for key, cleaned_at in ((1, 100), (2, 300)):  # Session 1 was cleaned before the last build, session 2 after it.
        path = tmp_path / "_manifest" / f"{key}.json"  # Its marker.
        path.write_text(json.dumps({"session_key": key}), encoding="utf-8")  # Its session id.
        os.utime(path, (cleaned_at, cleaned_at))  # When it was cleaned.
    assert B.changed_sessions({"started": 200, "sql": B.sql_fingerprint()}) == [2]  # Only the later one.
    assert B.changed_sessions({"started": 200, "sql": "old"}) is None  # The SQL changed: redo everything.
    assert B.changed_sessions({}) is None  # Never built: redo everything.


def test_published_docs_are_safe_to_host(tmp_path):  # The docs page must obey the site's security rules and hold nothing private.
    (tmp_path / "index.html").write_text('<head><script defer="defer">let a = "<script>";</script></head>', encoding="utf-8")  # A page with its code inside it.
    (tmp_path / "manifest.json").write_text(json.dumps({"metadata": {"user_id": "secret-id"}, "path": B.PROJECT_ROOT.as_posix()}), encoding="utf-8")  # Private bits.
    (tmp_path / "catalog.json").write_text("{}", encoding="utf-8")  # Nothing special.
    out = tmp_path / "out"  # Where the public copy goes.
    B.publish_docs(tmp_path, out)  # Make it.
    assert (out / "index.html").read_text(encoding="utf-8") == '<head><script defer src="docs.js"></script></head>'  # The code moved out of the page...
    assert (out / "docs.js").read_text(encoding="utf-8") == 'let a = "<script>";'  # ...into its own file, unchanged.
    manifest = (out / "manifest.json").read_text(encoding="utf-8")  # The table descriptions.
    assert "secret-id" not in manifest and B.PROJECT_ROOT.as_posix() not in manifest  # No user id, no folder on this laptop.
