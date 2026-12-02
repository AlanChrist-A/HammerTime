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


@app.command()  # The command `hammer build` (Phase 4).
def build(force: bool = typer.Option(False, help="Rebuild silver for every session, not only new or changed ones.")) -> None:  # --force is off by default.
    """Bronze -> silver (Polars + Pandera) -> gold (dbt + DuckDB), then save the data-quality summary."""  # Help text.
    from hammer.build import run_build  # Imported inside for speed.

    run_build(force=force)  # Do it all; progress lines are printed. Stops with an error if any quality check fails.
    typer.echo("summary: docs/results/phase4/data_quality.md")  # Where to look.


@app.command("lock-races")  # The command `hammer lock-races`. The name is given because Python names cannot contain "-".
def lock_races(force: bool = typer.Option(False, help="CAREFUL: overwrite an existing lock.")) -> None:  # --force is off by default.
    """Write config/locked_races.toml: the final-test races, opened once in Phase 6."""  # Help text.
    from hammer.locked import write_locked_file  # Imported inside for speed.

    races = write_locked_file(date.today(), force=force)  # Pick and save the locked races.
    for race in races:  # Print each locked race.
        typer.echo(f"locked: round {race.round_number} {race.name} ({race.race_date})")  # One line per race.


if __name__ == "__main__":  # True only when this file is run directly with `python cli.py`.
    app()  # Start the command tool.
