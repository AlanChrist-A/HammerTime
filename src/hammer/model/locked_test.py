"""
WHAT: `hammer locked-test`: opens the 6 locked weekends (config/locked_races.toml) ONCE and scores the frozen models on them.
      Steps: refuse if already opened or if any locked session has not finished -> download them -> silver -> gold ->
      features (locked weekends included) -> check that every locked Race has prediction rows -> train B1/M0/M1 once on
      everything before the first locked weekend -> score -> save phase6/locked_test.json -> re-write the report.
WHY: question.md section 8: the final, never-seen test, reported as it comes out.
USED BY: cli.py (`hammer locked-test`).
USES: ingest/bronze.py, clean/silver.py, build.py (dbt), features.py, walk_forward.py, report.py.
CAREFUL: run it only when you are ready. After it writes locked_test.json it refuses to run again, and nothing
         (features, settings, models) may be changed because of what it shows.
"""

import json  # Read settings, save the result.
from datetime import date  # The day it was opened.

import numpy as np  # Arrays.
import polars as pl  # Tables.

from hammer.ingest.bronze import has_finished, locked_rounds, season_sessions  # Locked list and the session calendar.
from hammer.model import walk_forward as W  # Frozen settings, models, bootstrap.
from hammer.model.report import LOCKED_FILE  # Where the one-time result goes.


def check_ready(sessions: list[dict], locked: set[tuple[int, int]]) -> list[str]:  # Problems that must stop the test; empty = ready.
    problems = []  # Reasons not to open.
    if LOCKED_FILE.exists():  # Already opened once.
        problems.append(f"already opened: {LOCKED_FILE} exists. The locked test is run once only.")  # The test was already run once.
    mine = [s for s in sessions if (s["season"], s["round"]) in locked]  # The locked sessions.
    if {(s["season"], s["round"]) for s in mine if s["session"] == "R"} != locked:  # Every locked weekend must have a Race in the calendar.
        problems.append("the calendar does not list a Race for every locked round")  # A locked round is missing from the calendar.
    problems += [f"{s['season']} round {s['round']} {s['session']} has not finished yet" for s in mine if not has_finished(s)]  # Not run yet.
    return problems  # For the caller.


def score(df: pl.DataFrame, locked: set[tuple[int, int]], params: dict) -> dict:  # Train once on the past, predict the locked weekends.
    is_locked = pl.struct("season", "round").map_elements(lambda r: (r["season"], r["round"]) in locked, return_dtype=pl.Boolean)  # Row in a locked weekend?
    df = df.with_columns(is_locked.alias("locked"))  # Mark them.
    test = df.filter("locked")  # The locked rows.
    train = df.filter(~pl.col("locked") & (pl.col("session_start") < test["session_start"].min()))  # CAREFUL: only sessions before the first locked weekend.
    vocab = W.make_vocab(df)  # Category numbers.
    preds = {"B0": np.zeros(test.height), "B1": W.b1_predict(train, test),  # Baselines...
             "M0": W.fit_predict(train, test, W.MODEL_FEATURES["M0"], params, vocab),  # ...the base model...
             "M1": W.fit_predict(train, test, W.MODEL_FEATURES["M1"], params, vocab)}  # ...and the style model, same settings.
    pred = test.select("season", "round", "meeting_key", "target").with_columns(*[pl.Series(f"pred_{m}", p) for m, p in preds.items()])  # Truth + predictions.
    return {"opened_on": date.today().isoformat(), "rows": pred.height, "train_rows": train.height,  # Size.
            "mae": {m: W.mae(pred, m) for m in preds},  # Error per model.
            "mae_by_round": {str(r): {m: W.mae(g, m) for m in preds} for (r,), g in sorted(pred.group_by("round"), key=lambda x: x[0][0])},  # Per weekend.
            "gain": W.bootstrap_gain(pred), "params": params, "code": W.git_version()}  # Style gain with its range, settings, code version.


def run_locked_test(log=print) -> dict:  # The whole one-time test.
    from hammer.build import run_dbt  # Imported here: slow imports.
    from hammer.clean.silver import build_silver  # Imported inside: these modules are heavy.
    from hammer.ingest.bronze import ingest  # Downloads.
    from hammer.model.features import build_features, check_no_future, load_inputs  # Feature building and the no-future-data check.
    from hammer.model.report import run_report  # Re-writes the report at the end.

    locked = locked_rounds()  # e.g. {(2026, 18), ..., (2026, 23)}.
    season = next(iter(locked))[0]  # 2026.
    problems = check_ready(season_sessions(season), locked)  # Ready?
    if problems:  # Not ready: stop before touching anything.
        raise RuntimeError("locked test not run: " + "; ".join(problems))  # Stop: not ready.
    for _, rnd in sorted(locked):  # Download each locked weekend.
        ingest(season, rnd, include_locked=True, log=log)  # CAREFUL: the only place include_locked=True is used.
    build_silver(season, log=log)  # Clean them.
    failed = [r for r in run_dbt() if r["status"] in ("fail", "error")]  # Rebuild gold with them.
    if failed:  # Broken gold: stop before scoring.
        raise RuntimeError(f"dbt build failed: {failed}")  # Stop: the gold tables failed a check.
    df = build_features(load_inputs(include_locked=True))  # Features with the locked weekends.
    if check_no_future(df):  # Same rule as always.
        raise RuntimeError("features use future data; locked test not scored")  # Stop: a feature peeks at the future.
    have = {(r["season"], r["round"]) for r in df.filter(pl.col("session") == "R").select("season", "round").unique().to_dicts()}  # Rounds with Race rows.
    if missing := sorted(locked - have):  # OpenF1 may not have a race yet: stop BEFORE any score is seen, so a re-run stays honest.
        raise RuntimeError(f"no Race prediction rows yet for {missing}; try again later")  # Stop: OpenF1 has not published the laps yet.
    params = json.loads(W.PARAMS_FILE.read_text(encoding="utf-8"))["params"]  # CAREFUL: the frozen settings.
    result = score(df, locked, params)  # Train once and score.
    LOCKED_FILE.parent.mkdir(parents=True, exist_ok=True)  # Folder.
    LOCKED_FILE.write_text(json.dumps(result, indent=2), encoding="utf-8")  # Save it: from now on this command refuses to run.
    run_report(log=log)  # Put the score into core_result.md.
    return result  # For the caller.
