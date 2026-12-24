"""
WHAT: the Phase 5 model ladder from docs/results/question.md section 5, tested walk-forward race by race:
      B0 (next change = 0), B1 (average change for this compound and tyre age), M0 (LightGBM, base features),
      M1 (LightGBM, base + style features). Every run is logged to MLflow; a summary is saved to docs/results/phase5/.
WHY: the headline question is whether M1 beats M0 on races the model has never seen.
USED BY: cli.py (`hammer train`), Dagster asset walk_forward.
USES: data/lake/gold/ml_features.parquet (features.py), LightGBM, MLflow.
SAFE TO CHANGE: GRID (before tuning only), N_BOOT. CAREFUL: never change PARAMS_FILE by hand after tuning;
      question.md says settings are tuned on 2023 + 2024 only and then frozen.

Walk-forward, in plain words: for each race weekend from 2024 round 1 onwards, train on every weekend BEFORE it,
predict that weekend's Race + Sprint, then move one weekend forward (the training set grows each time).
"""

import hashlib  # Fingerprint of the data file, logged so a run can be tied to its exact data.
import json  # Save settings and results.
import subprocess  # Ask git for the code version.

import lightgbm as lgb  # The gradient-boosted trees model.
import numpy as np  # Arrays.
import polars as pl  # Tables.

from hammer.config import CONFIG_DIR, DATA_DIR, LAKE_DIR, PROJECT_ROOT, RESULTS_DIR  # Paths.
from hammer.model.features import BASE_FEATURES, CATEGORICAL, FEATURES_FILE, STYLE_FEATURES  # The feature lists.

PHASE5_DIR = RESULTS_DIR / "phase5"  # Committed results.
PARAMS_FILE = CONFIG_DIR / "lgbm_params.json"  # The frozen LightGBM settings (written once by tuning).
PREDICTIONS_FILE = LAKE_DIR / "gold" / "predictions_phase5.parquet"  # Every test prediction (not committed: data/ is ignored).
MLFLOW_URI = f"sqlite:///{(DATA_DIR / 'mlflow.db').as_posix()}"  # MLflow keeps its run log in this one SQLite file.
EXPERIMENT = "driver-dna-walk-forward"  # The MLflow experiment name (a folder of runs).
FIRST_TEST_SEASON = 2024  # 2023 is training only (question.md section 8).
TUNE_SEASONS = (2024,)  # Settings are scored on 2024 test weekends (training uses 2023 + earlier 2024), then frozen.
N_BOOT = 2000  # Bootstrap resamples (question.md section 6).
SEED = 7  # Fixed randomness, so every run gives the same numbers.
FIXED = {"objective": "l1",  # Train to make the average absolute error small, the same thing we measure (MAE).
         "min_data_in_leaf": 50,  # A tree leaf needs at least 50 laps, so it cannot learn from a few odd laps.
         "feature_fraction": 0.9,  # Each tree looks at a random 90 % of the features (a little variety helps).
         "seed": SEED, "deterministic": True, "force_col_wise": True,  # Same result every run.
         "num_threads": 4, "verbose": -1}  # Use 4 CPU cores; print nothing.
GRID = [{"num_leaves": nl, "learning_rate": lr, "num_boost_round": n}  # The small fixed grid you chose: 12 combinations of
        for nl in (15, 31, 63) for lr in (0.03, 0.1) for n in (200, 500)]  # tree size, step size and number of trees.
MODEL_FEATURES = {"M0": list(BASE_FEATURES), "M1": list(BASE_FEATURES + STYLE_FEATURES)}  # The ONLY difference between M0 and M1.


def weekends(df: pl.DataFrame) -> pl.DataFrame:  # One row per race weekend, in date order.
    return (df.group_by("meeting_key", "season", "round").agg(pl.col("session_start").min().alias("start"))  # When the weekend's first R/S session started.
            .sort("start"))  # Oldest first.


def encode(df: pl.DataFrame, cols: list[str], vocab: dict[str, dict]) -> np.ndarray:  # Table -> number matrix for LightGBM.
    parts = [pl.col(c).replace_strict(vocab[c], default=None).cast(pl.Float64) if c in vocab  # Text -> its category number...
             else pl.col(c).cast(pl.Float64) for c in cols]  # ...numbers stay numbers. Empty values become NaN, which LightGBM handles.
    return df.select(parts).to_numpy()  # Rows x features.


def make_vocab(df: pl.DataFrame) -> dict[str, dict]:  # A fixed number for every text value, e.g. {"compound": {"HARD": 0, ...}}.
    return {c: {v: i for i, v in enumerate(sorted(df[c].drop_nulls().unique().to_list()))} for c in CATEGORICAL}  # Just labels, so using all rows leaks nothing.


def fit_predict(train: pl.DataFrame, test: pl.DataFrame, cols: list[str], params: dict, vocab: dict) -> np.ndarray:  # Train LightGBM, predict test.
    cats = [i for i, c in enumerate(cols) if c in CATEGORICAL]  # Positions of the text features.
    data = lgb.Dataset(encode(train, cols, vocab), train["target"].to_numpy(), feature_name=cols, categorical_feature=cats)  # Training data.
    settings = {**FIXED, **{k: v for k, v in params.items() if k != "num_boost_round"}}  # Fixed + tuned settings.
    model = lgb.train(settings, data, num_boost_round=params["num_boost_round"])  # Build the trees.
    return model.predict(encode(test, cols, vocab))  # One prediction per test row.


def b1_predict(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:  # B1: average change for this compound and tyre age, from training data.
    by_age = train.group_by("compound", "tyre_age_laps").agg(pl.col("target").mean().alias("b1"), pl.len().alias("n")).filter(pl.col("n") >= 20)  # Only groups with 20+ laps.
    by_compound = train.group_by("compound").agg(pl.col("target").mean().alias("b1_c"))  # Fallback 1: compound average.
    out = (test.with_row_index("row").join(by_age, on=["compound", "tyre_age_laps"], how="left")  # Add the age average...
           .join(by_compound, on="compound", how="left").sort("row"))  # ...and the compound average, then put rows back in test order.
    return out.select(pl.coalesce("b1", "b1_c", pl.lit(train["target"].mean()))).to_series().to_numpy()  # First one that exists; fallback 2: overall average.


def walk(df: pl.DataFrame, test_weeks: pl.DataFrame, models: list[str], params: dict, log=print,  # The walk-forward loop.
         feature_sets: dict[str, list[str]] | None = None) -> pl.DataFrame:  # feature_sets: extra models by name (Phase 6 ablation), e.g. {"M1_no_fp": [...]}.
    sets = {**MODEL_FEATURES, **(feature_sets or {})}  # M0, M1 and any extra models.
    vocab, out = make_vocab(df), []  # Category numbers, and one table of predictions per weekend.
    for wk in test_weeks.iter_rows(named=True):  # Each test weekend, oldest first.
        train = df.filter(pl.col("session_start") < wk["start"])  # CAREFUL: only sessions that started before this weekend began.
        test = df.filter(pl.col("meeting_key") == wk["meeting_key"])  # This weekend's Race + Sprint.
        preds = {}  # Predictions per model.
        for m in models:  # Each rung of the ladder.
            if m == "B0":  # B0: no change.
                preds[m] = np.zeros(test.height)  # Always 0 seconds.
            elif m == "B1":  # B1: tyre-wear average.
                preds[m] = b1_predict(train, test)  # B1 baseline prediction.
            else:  # M0, M1 or an extra model.
                preds[m] = fit_predict(train, test, sets[m], params, vocab)  # Same settings for all; only the feature list differs.
        out.append(test.select("season", "round", "meeting_key", "session", "session_key", "driver_number", "lap_number", "compound", "target")  # Keys + truth...
                   .with_columns(*[pl.Series(f"pred_{m}", p) for m, p in preds.items()]))  # ...+ predictions.
        log(f"{wk['season']} R{wk['round']:02d}: train {train.height:,} test {test.height:,} " +  # Progress line.
            " ".join(f"{m}={np.mean(np.abs(test['target'].to_numpy() - p)):.3f}" for m, p in preds.items()))  # MAE per model this weekend.
    return pl.concat(out)  # All test weekends in one table.


def mae(pred: pl.DataFrame, m: str) -> float:  # Mean absolute error of model m over all rows.
    return float((pred["target"] - pred[f"pred_{m}"]).abs().mean())  # Average size of the miss, in seconds.


def bootstrap_gain(pred: pl.DataFrame, a: str = "M0", b: str = "M1", n: int = N_BOOT) -> dict:  # Gain = MAE(a) - MAE(b), with a 95 % range by race.
    per = pred.group_by("meeting_key").agg((pl.col("target") - pl.col(f"pred_{a}")).abs().sum().alias("ea"),  # Total error of a per weekend,
                                           (pl.col("target") - pl.col(f"pred_{b}")).abs().sum().alias("eb"), pl.len().alias("n")).sort("meeting_key")  # of b, and the row count. Sorted, so the same seed always gives the same range.
    ea, eb, cnt = per["ea"].to_numpy(), per["eb"].to_numpy(), per["n"].to_numpy()  # As arrays.
    idx = np.random.default_rng(SEED).integers(0, len(cnt), size=(n, len(cnt)))  # n resamples of whole weekends, drawn with replacement.
    gains = (ea[idx].sum(1) - eb[idx].sum(1)) / cnt[idx].sum(1)  # The gain in each resample.
    return {"gain": float((ea.sum() - eb.sum()) / cnt.sum()), "low": float(np.percentile(gains, 2.5)),  # The real gain, and the middle 95 %
            "high": float(np.percentile(gains, 97.5)), "weekends": int(len(cnt))}  # of the resampled gains.


def git_version() -> str:  # The current commit, plus "+changes" if files were edited since.
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PROJECT_ROOT, capture_output=True, text=True).stdout.strip()  # e.g. 58c62a8.
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=PROJECT_ROOT, capture_output=True, text=True).stdout.strip()  # Empty if nothing changed.
    return sha + ("+changes" if dirty else "")  # Logged with every run.


def data_version() -> str:  # A short fingerprint of ml_features.parquet: same data = same text.
    return hashlib.sha256(FEATURES_FILE.read_bytes()).hexdigest()[:12]  # First 12 characters of the SHA-256 hash.


def mlflow_setup():  # Points MLflow at data/mlflow.db and our experiment. Returns the mlflow module.
    import mlflow  # Imported here because it is slow to import.
    mlflow.set_tracking_uri(MLFLOW_URI)  # Where runs are recorded.
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:  # First time only:
        mlflow.create_experiment(EXPERIMENT, artifact_location=(DATA_DIR / "mlartifacts").as_uri())  # keep any files MLflow saves under data/ too.
    mlflow.set_experiment(EXPERIMENT)  # Use it.
    return mlflow  # For the caller.


def tune(df: pl.DataFrame, log=print) -> dict:  # Scores every GRID setting on 2024 with M0, saves the best to PARAMS_FILE.
    mlflow = mlflow_setup()  # Logging.
    weeks = weekends(df)  # All weekends.
    test_weeks = weeks.filter(pl.col("season").is_in(TUNE_SEASONS))  # Only 2024 is scored.
    scores = []  # (MAE, settings) per combination.
    for params in GRID:  # Each of the 12 combinations.
        pred = walk(df.filter(pl.col("season") <= max(TUNE_SEASONS)), test_weeks, ["M0"], params, log=lambda _: None)  # CAREFUL: 2025-2026 rows are removed first.
        score = mae(pred, "M0")  # Lower is better.
        scores.append({"mae_M0_2024": score, **params})  # Remember it.
        with mlflow.start_run(run_name="tune"):  # One MLflow run per combination.
            mlflow.log_params(params)  # The settings.
            mlflow.log_metric("mae_M0_2024", score)  # The score.
            mlflow.set_tags({"stage": "tuning", "code": git_version(), "data": data_version()})  # Code and data version.
        log(f"tune {params}: MAE {score:.4f}")  # Progress.
    best = min(scores, key=lambda s: s["mae_M0_2024"])  # Smallest error wins. Tuned on M0, so any bias favours M0, not the style model.
    params = {k: v for k, v in best.items() if k != "mae_M0_2024"}  # Just the settings.
    PARAMS_FILE.write_text(json.dumps({"frozen_on": "Phase 5", "tuned_on": "2024 test weekends (train 2023 + earlier 2024), model M0",  # Freeze them.
                                       "params": params, "fixed": FIXED}, indent=2), encoding="utf-8")  # Readable JSON.
    PHASE5_DIR.mkdir(parents=True, exist_ok=True)  # Results folder.
    (PHASE5_DIR / "tuning.json").write_text(json.dumps(sorted(scores, key=lambda s: s["mae_M0_2024"]), indent=2), encoding="utf-8")  # Every score, best first.
    return params  # For run_phase5().


def summarise(pred: pl.DataFrame, models: list[str], params: dict) -> dict:  # The numbers for the summary file.
    per_season = {str(s): {m: mae(g, m) for m in models} | {"rows": g.height}  # MAE per model per season.
                  for (s,), g in sorted(pred.group_by("season"), key=lambda x: x[0])}  # Seasons in order.
    untuned = pred.filter(pl.col("season") > max(TUNE_SEASONS))  # 2025-2026: weekends never used to choose settings.
    return {"rows": pred.height, "weekends": pred["meeting_key"].n_unique(), "params": params,  # Size and settings.
            "mae": {m: mae(pred, m) for m in models}, "mae_by_season": per_season,  # Errors.
            "gain_all": bootstrap_gain(pred), "gain_2025_2026": bootstrap_gain(untuned),  # M0 - M1 with 95 % ranges.
            "code": git_version(), "data": data_version()}  # Versions.


def write_summary(s: dict) -> None:  # Saves the summary as JSON and Markdown.
    PHASE5_DIR.mkdir(parents=True, exist_ok=True)  # Folder.
    (PHASE5_DIR / "walk_forward.json").write_text(json.dumps(s, indent=2), encoding="utf-8")  # Raw numbers.
    verdict = lambda g: "yes" if g["gain"] > 0 and g["low"] > 0 else "no"  # question.md section 7: gain > 0 AND the whole range above 0.
    lines = ["# Phase 5 walk-forward results", "",  # Title.
             "Written by `uv run hammer train`. Raw numbers: [walk_forward.json](walk_forward.json). Settings: [lgbm_params.json](../../../config/lgbm_params.json).", "",  # Where the numbers and settings are.
             f"**Test rows:** {s['rows']:,} predictions on {s['weekends']} race weekends (2024 round 1 to 2026 round 17). "  # Size.
             f"Code `{s['code']}`, data `{s['data']}`.", "",  # Versions.
             "## Error (MAE, seconds, lower is better)", "", "| Model | All | " + " | ".join(s["mae_by_season"]) + " |",  # Table header.
             "|---|---|" + "---|" * len(s["mae_by_season"])]  # Separator.
    names = {"B0": "B0 no change", "B1": "B1 tyre average", "M0": "M0 LightGBM base", "M1": "M1 LightGBM base + style"}  # Row labels.
    lines += [f"| {names[m]} | {v:.4f} | " + " | ".join(f"{d[m]:.4f}" for d in s["mae_by_season"].values()) + " |" for m, v in s["mae"].items()]  # One row per model.
    lines += ["", "## Gain of the style features: MAE(M0) - MAE(M1)", "",  # Headline.
              "Positive = the style features helped. The range is a 95 % bootstrap by race weekend (2,000 resamples).", "",  # What "positive" means.
              "| Test weekends | Gain (s) | 95 % range | Meets question.md success rule? |", "|---|---|---|---|"]  # Table head.
    for label, key in (("2024-2026 (all)", "gain_all"), ("2025-2026 (never used for tuning)", "gain_2025_2026")):  # Two rows.
        g = s[key]  # Short name.
        lines.append(f"| {label}, {g['weekends']} weekends | {g['gain']:+.4f} | {g['low']:+.4f} to {g['high']:+.4f} | {verdict(g)} |")  # The row.
    lines += ["", "This is the Phase 5 walk-forward. Phase 6 adds failure cases, the ablation and the one-time locked test (2026 rounds 18-23)."]  # What comes next.
    (PHASE5_DIR / "walk_forward.md").write_text("\n".join(lines) + "\n", encoding="utf-8")  # Save.


def run_phase5(retune: bool = False, log=print) -> dict:  # `hammer train`: tune once (if needed), then the full walk-forward.
    df = pl.read_parquet(FEATURES_FILE)  # The features table.
    if retune or not PARAMS_FILE.exists():  # Tune only once; afterwards the settings are frozen.
        params = tune(df, log=log)  # Scores the grid on 2024.
    else:  # Already tuned.
        params = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))["params"]  # Use the frozen settings.
    models = ["B0", "B1", "M0", "M1"]  # The ladder.
    weeks = weekends(df)  # All weekends.
    pred = walk(df, weeks.filter(pl.col("season") >= FIRST_TEST_SEASON), models, params, log=log)  # Walk forward from 2024 round 1.
    PREDICTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)  # Folder.
    pred.write_parquet(PREDICTIONS_FILE)  # Keep every prediction for Phase 6.
    s = summarise(pred, models, params)  # Numbers.
    write_summary(s)  # Files.
    mlflow = mlflow_setup()  # Logging.
    for m in models:  # One MLflow run per model, so they can be compared side by side in `mlflow ui`.
        with mlflow.start_run(run_name=f"walk_forward_{m}"):  # Start the run.
            mlflow.log_params({"model": m, "features": ",".join(MODEL_FEATURES.get(m, [])) or "none", **(params if m.startswith("M") else {})})  # What it was.
            mlflow.log_metrics({"mae_all": s["mae"][m], **{f"mae_{season}": v[m] for season, v in s["mae_by_season"].items()}})  # Its errors.
            for i, (_week, g) in enumerate(sorted(pred.group_by("meeting_key"), key=lambda x: x[1]["season"][0] * 100 + x[1]["round"][0])):  # Each weekend in order...
                mlflow.log_metric("mae_weekend", mae(g, m), step=i)  # ...as a line over time.
            mlflow.set_tags({"stage": "walk_forward", "code": s["code"], "data": s["data"]})  # Versions.
    return s  # For the caller.
