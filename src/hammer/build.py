"""
WHAT: `hammer build` in one function: bronze -> silver (Polars + Pandera), then silver -> gold (dbt + DuckDB),
      then a data-quality summary saved to docs/results/phase4/.
WHY: one command rebuilds everything after bronze, so anyone can reproduce the gold tables from the raw data.
USED BY: cli.py (`hammer build`) and orchestration/definitions.py (Dagster asset gold_tables).
USES: clean/silver.py, dbt (the dbt/ folder), duckdb (to count rows for the summary).
SAFE TO CHANGE: GOLD_TABLES (when you add a gold model), and the summary text in write_summary().
"""

import json  # Summary file and dbt variables.
import os  # Sets the environment variable that tells dbt where the database is.
from collections import Counter  # A dictionary that adds numbers up, used to total the dropped rows.

import duckdb  # Reads the gold tables to count rows.

from hammer.clean.silver import build_silver  # Bronze -> silver.
from hammer.config import DBT_DIR, RESULTS_DIR, SILVER_DIR, WAREHOUSE_FILE  # Folders.

PHASE4_DIR = RESULTS_DIR / "phase4"  # Where the quality summary goes (committed, so reviewers can see it).
GOLD_TABLES = ("dim_event", "dim_session", "dim_driver", "fct_lap", "fct_stint", "fct_telemetry_dist",  # Every gold model,
               "fct_position", "fct_corner", "fct_weather", "fct_track_status", "fct_lap_style")  # in the order shown in the summary.


def run_dbt() -> list[dict]:  # Runs `dbt build` (build every model, then test it). Returns one line per model or test.
    from dbt.cli.main import dbtRunner  # Imported here because dbt is slow to import.

    os.environ["HAMMER_WAREHOUSE"] = WAREHOUSE_FILE.as_posix()  # profiles.yml reads this: the database file, as a full path.
    args = ["build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR),  # Which dbt project and connection settings.
            "--vars", json.dumps({"silver": SILVER_DIR.as_posix()})]  # Tell the SQL where silver is (full path, forward slashes).
    result = dbtRunner().invoke(args)  # The same as typing `dbt build ...` in a terminal.
    if result.result is None:  # dbt could not even start (e.g. a broken SQL file).
        raise RuntimeError(f"dbt failed to start: {result.exception}")  # Stop with dbt's own message.
    return [{"name": r.node.name, "type": r.node.resource_type, "status": str(r.status)} for r in result.result.results]  # name, model/test, pass/warn/fail/error/success.


def summarise() -> dict:  # Collects the numbers for the quality summary.
    dropped, sessions = Counter(), 0  # Rows dropped per rule (all sessions), and the session count.
    for path in sorted((SILVER_DIR / "_manifest").glob("*.json")):  # Every silver manifest.
        dropped.update(json.loads(path.read_text(encoding="utf-8"))["dropped"])  # Add its counts to the totals.
        sessions += 1  # One more session.
    with duckdb.connect(str(WAREHOUSE_FILE)) as db:  # Open the gold database (normal mode: dbt may still hold a connection in this same program, and DuckDB refuses a second one with different settings).
        rows = {t: db.execute(f"select count(*) from {t}").fetchone()[0] for t in GOLD_TABLES}  # Row count per gold table.
        clean = db.execute("select session, count(*) filter (where is_clean), count(*) from fct_lap group by session order by session").fetchall()  # Clean laps per session type.
    return {"silver_sessions": sessions, "dropped_rows": dict(sorted(dropped.items())), "gold_rows": rows,  # Plain dictionaries for JSON.
            "clean_laps": {s: {"clean": c, "all": n} for s, c, n in clean}}  # e.g. {"R": {"clean": 80000, "all": 95000}}.


def write_summary(summary: dict, dbt_results: list[dict]) -> None:  # Saves the summary as JSON (for code) and Markdown (for people).
    PHASE4_DIR.mkdir(parents=True, exist_ok=True)  # Make the folder.
    tests = Counter(r["status"] for r in dbt_results if r["type"] == "test")  # pass / warn / fail counts.
    problems = [r for r in dbt_results if r["status"] not in ("pass", "success")]  # Anything that is not a clean pass.
    (PHASE4_DIR / "data_quality.json").write_text(json.dumps({**summary, "dbt_tests": dict(tests), "dbt_problems": problems}, indent=2), encoding="utf-8")  # Raw numbers.
    lines = ["# Phase 4 data-quality summary", "",  # Title.
             "Written by `uv run hammer build`. Raw numbers: [data_quality.json](data_quality.json).", "",  # Where it comes from.
             f"**Sessions cleaned:** {summary['silver_sessions']} · **dbt tests:** " + ", ".join(f"{n} {s}" for s, n in sorted(tests.items())), "",  # Headline.
             "## Rows dropped or set aside in silver", "", "| Rule | Rows |", "|---|---|"]  # Table header.
    lines += [f"| {rule} | {n:,} |" for rule, n in summary["dropped_rows"].items()]  # One line per rule. :, adds thousands commas.
    lines += ["", "`car_data_outside_timed_laps` is not an error: it is telemetry from before the start, in the garage or on untimed laps, which no gold table uses.", "",  # Explain the biggest number.
              "## Gold tables", "", "| Table | Rows |", "|---|---|"]  # Next table.
    lines += [f"| {t} | {n:,} |" for t, n in summary["gold_rows"].items()]  # One line per gold table.
    lines += ["", "## Clean laps (question.md rule)", "", "| Session | Clean | All | Share |", "|---|---|---|---|"]  # Next table.
    lines += [f"| {s} | {v['clean']:,} | {v['all']:,} | {v['clean'] / v['all']:.0%} |" for s, v in summary["clean_laps"].items()]  # :.0% = as a whole percentage.
    lines += ["", "## dbt warnings and failures", ""]  # Last section.
    lines += [f"- {p['type']} `{p['name']}`: {p['status']}" for p in problems] or ["None."]  # Each problem, or "None."
    (PHASE4_DIR / "data_quality.md").write_text("\n".join(lines) + "\n", encoding="utf-8")  # Save.


def run_build(force: bool = False, log=print) -> dict:  # The whole of `hammer build`.
    build_silver(force=force, log=log)  # Bronze -> silver. Raises if a Pandera check fails.
    results = run_dbt()  # Silver -> gold, with tests.
    failed = [r for r in results if r["status"] in ("fail", "error")]  # Real failures (warnings are allowed).
    if not failed:  # Only count rows if the tables were all built.
        summary = summarise()  # Numbers.
        write_summary(summary, results)  # Save them.
        log(f"gold: {summary['gold_rows']}")  # Short screen report.
        return summary  # For the caller.
    raise RuntimeError(f"dbt build failed: {failed}")  # CAREFUL: stop loudly; gold is not trustworthy.
