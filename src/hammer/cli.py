"""
WHAT: the `hammer` command-line tool. Each command is one short word you type in a terminal.
WHY: daily jobs should be one command, for example `uv run hammer probe 2024 16 R`.
USED BY: you, in the terminal. pyproject.toml maps the word `hammer` to the `app` object below.
USES: Typer (turns Python functions into terminal commands), locked.py, ingest/bronze.py, build.py, explore/*.py.
SAFE TO CHANGE: add a new command by writing a new function with @app.command() above it.
"""

import json  # Prints reports in a readable format.
from datetime import date  # Today's date, written into the locked races file.

import typer  # Typer reads the function's arguments and makes them into terminal arguments and options.

app = typer.Typer(help="Hammer Time: F1 data engineering and ML.", no_args_is_help=True)  # The command group. no_args_is_help shows help if you type just `hammer`.


@app.command()  # This decorator turns the function below into the command `hammer probe`.
def probe(year: int, location: str, session_type: str = "R") -> None:  # Arguments become `hammer probe YEAR LOCATION [--session-type R]`, e.g. `hammer probe 2024 Monza`.
    """Load one session and measure sample rate, resolution, RAM and disk."""  # Typer shows this line in `hammer probe --help`.
    from hammer.explore.session_probe import probe_session  # Imported inside, so `hammer --help` stays fast.

    report = probe_session(year, location, session_type)  # Run the measurement.
    short = {k: v for k, v in report.items() if k != "columns"}  # Leave the long column lists out of the screen print.
    typer.echo(json.dumps(short, indent=2, default=str))  # Print it. typer.echo is a print that works well in every terminal.


@app.command()  # The command `hammer compare`.
def compare(  # Arguments: year, location, then optional settings.
    year: int,  # Season.
    location: str,  # Circuit, city or country, e.g. Monza.
    session_type: str = "R",  # Session type, default Race.
    d1: str = typer.Option(None, help="First driver code, e.g. VER. Default: winner."),  # Optional --d1.
    d2: str = typer.Option(None, help="Second driver code. Default: second place."),  # Optional --d2.
) -> None:  # The closing bracket of the argument list; "-> None" means the command returns nothing.
    """Chart two drivers' fastest laps: speed, throttle and brake vs distance."""  # Help text.
    from hammer.explore.compare_chart import compare_fastest_laps  # Imported inside for speed.

    out = compare_fastest_laps(year, location, session_type, d1, d2)  # Draw and save the chart.
    typer.echo(f"saved {out}")  # Tell the user where it went.


@app.command("noise-test")  # The command `hammer noise-test` (Phase 1).
def noise_test() -> None:  # No arguments: the case (Suzuka 2026 vs 2024) is fixed in the pre-registration.
    """Phase 1 K4 test: is clipping visible above the noise? Prints PASS or FAIL."""  # Help text.
    from hammer.explore.noise_test import run_noise_test  # Imported inside for speed.

    result = run_noise_test()  # Download (cached), measure, decide, save.
    typer.echo(json.dumps(result, indent=2, default=str))  # Print the result.


@app.command("confirm-test")  # The command `hammer confirm-test` (Phase 1, second pre-registered test).
def confirm_test() -> None:  # No arguments: tracks and rules are fixed in PREREGISTRATION_2.md.
    """Phase 1 final K4 test on Melbourne, Silverstone and Baku. Prints PASS or FAIL."""  # Help text.
    from hammer.explore.confirm_test import run_confirm_test  # Imported inside for speed.

    typer.echo(json.dumps(run_confirm_test(), indent=2))  # Run, save and print the result.


@app.command()  # The command `hammer ingest` (Phase 3).
def ingest(  # Arguments: season, then an optional round.
    season: int,  # e.g. 2024.
    round_number: int = typer.Argument(None, help="Only this round. Default: the whole season."),  # Optional second argument.
) -> None:  # Returns nothing; progress is printed.
    """Download R, Q and S sessions to bronze Parquet. Safe to re-run: finished sessions are skipped."""  # Help text.
    from hammer.ingest.bronze import ingest as run_ingest  # Imported inside for speed. Renamed so it does not clash with this function's name.

    results = run_ingest(season, round_number)  # Do the work; one line is printed per session.
    typer.echo(f"done: {sum(not r['skipped'] for r in results)} written, {sum(r['skipped'] for r in results)} already done")  # Summary.


@app.command()  # The command `hammer history`.
def history() -> None:  # No arguments: always every race from 2000 to 2022.
    """Download the races before 2023 (about 330 MB). Run once, then `hammer build`, `hammer tracks` and `hammer export`."""  # Help text.
    from hammer.ingest.history import ingest_history  # Imported inside for speed.

    typer.echo(f"new races ready to clean: {ingest_history()}")  # Do it and say how many were new.


@app.command()  # The command `hammer build` (Phase 4).
def build(force: bool = typer.Option(False, help="Rebuild silver and gold for every session, not only new or changed ones.")) -> None:  # --force is off by default.
    """Bronze -> silver (Polars + Pandera) -> gold (dbt + DuckDB), then save the data-quality summary."""  # Help text.
    from hammer.build import run_build  # Imported inside for speed.

    run_build(force=force)  # Do it all; progress lines are printed. Stops with an error if any quality check fails.
    typer.echo("summary: docs/results/phase4/data_quality.md")  # Where to look.


@app.command()  # The command `hammer features` (Phase 5).
def features() -> None:  # No arguments.
    """Build ml_features from gold (Race + Sprint lap pairs), check the no-future rule, save it."""  # Help text.
    from hammer.model.features import FEATURES_FILE, write_features  # Imported inside for speed.

    df = write_features()  # Build, check and save. Stops with an error if any row uses future data.
    typer.echo(f"ml_features: {df.height:,} rows -> {FEATURES_FILE}")  # Where it went.


@app.command()  # The command `hammer train` (Phase 5).
def train(retune: bool = typer.Option(False, help="CAREFUL: tune again and overwrite the frozen settings.")) -> None:  # --retune is off by default.
    """Walk-forward B0, B1, M0 and M1 from 2024 round 1 to 2026 round 17, logged to MLflow."""  # Help text.
    from hammer.model.walk_forward import run_phase5  # Imported inside for speed.

    s = run_phase5(retune=retune)  # Tune once if needed, then walk forward. Progress lines are printed.
    typer.echo(f"MAE {s['mae']} | gain M0-M1 {s['gain_all']}")  # Short result.
    typer.echo("summary: docs/results/phase5/walk_forward.md")  # Where to look.


@app.command()  # The command `hammer report` (Phase 6).
def report(ablation: bool = typer.Option(True, help="Run the ablation first if it has not been run (about 20-30 min).")) -> None:  # --no-ablation skips it.
    """Write docs/results/core_result.md: errors with ranges, splits, ablation, worst laps, locked-test score if opened."""  # Help text.
    from hammer.model.report import CORE_FILE, run_report  # Imported inside for speed.

    s = run_report(ablation=ablation)  # Build the numbers, charts and report.
    typer.echo(f"gain M0-M1 {s['gain_all']} -> {CORE_FILE}")  # Short result.


@app.command("locked-test")  # The command `hammer locked-test` (Phase 6, run ONCE).
def locked_test() -> None:  # No arguments.
    """CAREFUL: open the 6 locked weekends once and score the frozen models. Refuses if not all have run, or if already opened."""  # Help text.
    from hammer.model.locked_test import run_locked_test  # Imported inside for speed.

    r = run_locked_test()  # Do it (or stop with the reason).
    typer.echo(json.dumps({"mae": r["mae"], "gain": r["gain"]}, indent=2))  # The score.


@app.command("lock-races")  # The command `hammer lock-races`. The name is given because Python names cannot contain "-".
def lock_races(force: bool = typer.Option(False, help="CAREFUL: overwrite an existing lock.")) -> None:  # --force is off by default.
    """Write config/locked_races.toml: the final-test races, opened once in Phase 6."""  # Help text.
    from hammer.locked import write_locked_file  # Imported inside for speed.

    races = write_locked_file(date.today(), force=force)  # Pick and save the locked races.
    for race in races:  # Print each locked race.
        typer.echo(f"locked: round {race.round_number} {race.name} ({race.race_date})")  # One line per race.


@app.command()  # The command `hammer serve` (Phase 7).
def serve(port: int = typer.Option(8000, help="Port to listen on."),  # --port, default 8000.
          host: str = typer.Option("127.0.0.1", help="127.0.0.1 = this computer only. Docker uses 0.0.0.0."),  # --host.
          reload: bool = typer.Option(False, help="Restart when code changes (for development).")) -> None:  # --reload.
    """Run the local API at http://127.0.0.1:PORT (open /docs for the endpoint list)."""  # Help text.
    import uvicorn  # The web server. Imported inside for speed.

    uvicorn.run("hammer.api.app:app", host=host, port=port, reload=reload)  # Start the server on that address and port.


@app.command()  # The command `hammer tracks` (Phase 8).
def tracks(force: bool = typer.Option(False, help="Fetch every circuit again, not only missing ones.")) -> None:  # --force.
    """Download one circuit outline per track from OpenF1 positions into data/lake/tracks/ (about 2 minutes the first time)."""  # Help text.
    from hammer.api.queries import connect  # Imported inside for speed.
    from hammer.api.track import add_sectors, fetch_all, write_old_outlines  # Imported inside for speed.
    from hammer.ingest.history import RAW  # Where the races before 2023 are.

    con = connect()  # The gold database.
    typer.echo(f"new outlines: {fetch_all(con, force=force)}")  # Fetch and list what was new.
    if RAW.exists():  # `hammer history` was run.
        typer.echo(f"outlines of races before 2023: {write_old_outlines(con)}")  # Each with that year's layout.
    typer.echo(f"outlines with marshal sectors: {add_sectors(con)}")  # For yellow flags on the map.


@app.command()  # The command `hammer export` (Phase 7).
def export() -> None:  # No arguments: exports every race session.
    """Write gzip JSON for the public site to web/public/data/ (races only)."""  # Help text.
    from hammer.api.export import run_export  # Imported inside for speed.

    typer.echo(json.dumps(run_export(), indent=2))  # Write the files and print the summary.


@app.command()  # The command `hammer askdb`: the data behind the Ask page.
def askdb(refresh: bool = typer.Option(True, help="Download this season's official results again.")) -> None:  # --no-refresh uses the saved copy.
    """Write web/public/data/ask.db.gz: every race, official results, laps and tyres in one small SQLite file."""
    from hammer.api import askdb as D  # Imported inside for speed.
    from hammer.api.queries import connect  # Opens the gold database.
    from hammer.config import SEASONS  # Our seasons.

    if refresh:  # New races, or penalties given after a race.
        D.official(SEASONS[-1], refresh=True)  # Only the current season still changes.
    typer.echo(json.dumps(D.build(connect()), indent=2))  # Write the file and print the row counts.


@app.command()  # The command `hammer recaps` (Phase 20).
def recaps(force: bool = typer.Option(False, help="Write every recap again, not only missing ones.")) -> None:  # --force.
    """Write an AI race recap for every race since 2023 with Gemini (or local Ollama); every number and name is checked against the race facts."""
    from hammer.api import queries as Q  # Imported inside for speed.
    from hammer.api import recap as R  # The recap writer.
    from hammer.api.export import EXPORT_DIR, write  # Same folder and file format as `hammer export`.

    con = Q.connect()  # The gold database.
    for key in Q.race_sessions(con):  # Each race.
        if key > 1_000_000:  # Our own ids for races before 2023 (ingest/history.py): 433 LLM calls would take hours.
            continue  # No recap for those.
        path = EXPORT_DIR / "sessions" / str(key) / "recap.json.gz"  # Its recap file.
        if path.exists() and not force:  # Already written: skip (an LLM call takes ~20 s).
            continue  # Skip it.
        r = R.write_recap(con, key)  # Facts -> LLM -> number check.
        write(path, r)  # Save for the website.
        typer.echo(f"{key}: {r['source']} after {r['tries']} tries")  # Progress.


@app.command()  # The command `hammer update`: the weekly job that adds new races.
def update(deploy: bool = typer.Option(True, help="Upload the website at the end.")) -> None:  # --no-deploy skips the upload.
    """Add new races: download this season and last season, rebuild, export, write recaps, deploy the site, back up the lake."""
    import subprocess  # Runs `npm run deploy` in the web folder.

    from hammer.config import PROJECT_ROOT, SEASONS  # Project folder; seasons up to this year.
    from hammer.ingest.bronze import ingest as run_ingest  # Same download as `hammer ingest`.

    new = sum(not r["skipped"] for s in SEASONS[-2:] for r in run_ingest(s))  # Last 2 seasons, so December races are caught in January. Finished sessions are skipped.
    if not new:  # Nothing new since last time.
        typer.echo("no new sessions: nothing to do")  # Say so...
        return  # ...and stop.
    typer.echo(f"{new} new sessions")  # Progress.
    build(force=False)  # Bronze -> silver -> gold, new sessions only. Pass the value: a Typer default is not a plain False.
    try:  # The results website can be down; the old Ask data then stays in place.
        askdb(refresh=True)  # The Ask page's data. First, because it downloads the official results that the next steps show.
    except Exception as e:  # No connection, or an unexpected answer.
        typer.echo(f"ask data skipped: {e}")  # Say why, and carry on.
    try:  # New circuits, and where yellow flags are on the map. The old maps stay in place if a website is down.
        tracks(force=False)  # Only downloads what is missing.
    except Exception as e:  # No connection.
        typer.echo(f"tracks skipped: {e}")  # Say why, and carry on.
    export()  # Gold -> website files.
    try:  # Recaps need Gemini or Ollama; the rest of the update must not fail without it.
        recaps(force=False)  # Only races without a recap.
    except Exception as e:  # No connection, or Ollama not running.
        typer.echo(f"recaps skipped: {e}")  # Say why, and carry on.
    if deploy:  # Upload the website to Cloudflare.
        subprocess.run("npm run deploy", shell=True, cwd=PROJECT_ROOT / "web", check=True)  # check=True: stop with an error if the upload fails.
    try:  # Back up the lake to Google Drive; skipped if rclone is not set up.
        sync(dry_run=False)  # Upload new or changed files only.
    except Exception as e:  # rclone missing or not logged in.
        typer.echo(f"backup skipped: {e}")  # Say why, and carry on.


@app.command()  # The command `hammer sync` (Phase 9).
def sync(dry_run: bool = typer.Option(False, help="Only list what would be uploaded.")) -> None:  # --dry-run.
    """Upload new or changed lake files to Google Drive with rclone (never deletes anything in Drive)."""  # Help text.
    from hammer.sync import run_sync  # Imported inside for speed.

    typer.echo(json.dumps(run_sync(dry_run=dry_run), indent=2))  # Upload and print the summary.


if __name__ == "__main__":  # True only when this file is run directly with `python cli.py`.
    app()  # Start the command tool.
