"""
WHAT: the Phase 6 evaluation report (docs/results/question.md section 10): error with 95 % ranges, the style gain split by
      season, compound, session and track, the ablation (style groups removed one at a time), the worst-predicted laps
      with grouped causes, and the locked-test score once it exists. Writes docs/results/core_result.md + charts.
WHY: an honest answer to the question, with how we know and where it fails.
USED BY: cli.py (`hammer report`), locked_test.py (re-writes the report after the locked test).
USES: Phase 5 predictions, ml_features, walk_forward.py (walk, bootstrap), gold fct_weather (rain check), matplotlib.
SAFE TO CHANGE: TOP_N, BIG_JUMP_S, the cause rules in causes(), chart looks. CAREFUL: the ablation reuses the FROZEN settings.
"""

import json  # Results files.

import duckdb  # Reads rain from the warehouse.
import matplotlib  # Charts.

matplotlib.use("Agg")  # Draw to files, not a window.
import matplotlib.pyplot as plt  # noqa: E402  The plotting functions (imported after choosing "Agg").
import numpy as np  # noqa: E402  Arrays.
import polars as pl  # noqa: E402  Tables.

from hammer.config import LAKE_DIR, RESULTS_DIR, WAREHOUSE_FILE  # noqa: E402  Paths.
from hammer.model import walk_forward as W  # noqa: E402  Walk-forward pieces.
from hammer.model.features import FEATURES_FILE, STYLE  # noqa: E402  Features.

PHASE6_DIR = RESULTS_DIR / "phase6"  # Charts and raw numbers.
CORE_FILE = RESULTS_DIR / "core_result.md"  # The main report.
ABLATION_FILE = LAKE_DIR / "gold" / "ablation_phase6.parquet"  # Ablation predictions (not committed).
LOCKED_FILE = PHASE6_DIR / "locked_test.json"  # Written ONCE by locked_test.py.
TOP_N = 20  # CHANGE ME: how many worst laps to list.
BIG_JUMP_S = 5.0  # CHANGE ME: a lap-time change bigger than this (seconds) counts as a "big jump".
NAMES = {"B0": "B0 no change", "B1": "B1 tyre average", "M0": "M0 base", "M1": "M1 base + style"}  # Labels.


def ablation_sets() -> dict[str, list[str]]:  # M1 with one style group removed. Same settings, same laps.
    m1 = W.MODEL_FEATURES["M1"]  # All M1 features.
    sets = {f"M1_no_{s}": [f for f in m1 if f not in (f"fp_{s}", f"recent_{s}")] for s in STYLE}  # Drop one measurement (both views of it).
    sets["M1_no_fingerprint"] = [f for f in m1 if not f.startswith("fp_")]  # Drop every long-term fingerprint.
    sets["M1_no_recent"] = [f for f in m1 if not f.startswith("recent_")]  # Drop every "this race, recent" feature.
    return sets  # 8 variants.


def run_ablation(log=print) -> pl.DataFrame:  # Walk-forward for the 8 variants (about 20-30 min). Saved to ABLATION_FILE.
    df = pl.read_parquet(FEATURES_FILE)  # Features.
    params = json.loads(W.PARAMS_FILE.read_text(encoding="utf-8"))["params"]  # CAREFUL: the frozen settings, never re-tuned.
    sets = ablation_sets()  # Variants.
    weeks = W.weekends(df).filter(pl.col("season") >= W.FIRST_TEST_SEASON)  # Same test weekends as Phase 5.
    pred = W.walk(df, weeks, list(sets), params, log=log, feature_sets=sets)  # Train and predict.
    ABLATION_FILE.parent.mkdir(parents=True, exist_ok=True)  # Folder.
    pred.write_parquet(ABLATION_FILE)  # Save.
    mlflow = W.mlflow_setup()  # Log one run per variant.
    for v in sets:  # Each variant.
        with mlflow.start_run(run_name=f"ablation_{v}"):  # Start.
            mlflow.log_params({"model": v, "dropped": ",".join(sorted(set(W.MODEL_FEATURES["M1"]) - set(sets[v]))), **params})  # What was removed.
            mlflow.log_metric("mae_all", W.mae(pred, v))  # Its error.
            mlflow.set_tags({"stage": "ablation", "code": W.git_version(), "data": W.data_version()})  # Versions.
    return pred  # For the caller.


def mae_ci(pred: pl.DataFrame, m: str, n: int = W.N_BOOT) -> dict:  # MAE of one model with a 95 % range (whole weekends resampled).
    per = pred.group_by("meeting_key").agg((pl.col("target") - pl.col(f"pred_{m}")).abs().sum().alias("e"), pl.len().alias("n")).sort("meeting_key")  # Per weekend.
    e, cnt = per["e"].to_numpy(), per["n"].to_numpy()  # Arrays.
    idx = np.random.default_rng(W.SEED).integers(0, len(cnt), size=(n, len(cnt)))  # Resampled weekends.
    boot = e[idx].sum(1) / cnt[idx].sum(1)  # MAE in each resample.
    return {"mae": float(e.sum() / cnt.sum()), "low": float(np.percentile(boot, 2.5)), "high": float(np.percentile(boot, 97.5))}  # Value + range.


def rain_near(rows: pl.DataFrame) -> pl.Series:  # True if it rained within 5 minutes of the lap start (report only; not a model feature).
    with duckdb.connect(str(WAREHOUSE_FILE)) as db:  # Gold, normal mode (see features.py: dbt may hold a connection in this program). Only reads.
        db.execute("set TimeZone = 'UTC'")  # UTC times.
        wet = db.sql("select session_key, minute from fct_weather where rainfall > 0").pl()  # Minutes with rain.
    wet = wet.with_columns(pl.col("minute").cast(pl.Datetime("us", "UTC")))  # Same time form as the features.
    keys = rows.select("session_key", "driver_number", "lap_number", pl.col("lap_start").cast(pl.Datetime("us", "UTC"))).with_row_index("row")  # Each lap.
    hits = keys.join(wet, on="session_key").filter((pl.col("minute") - pl.col("lap_start")).abs() <= pl.duration(minutes=5))  # Rain minutes near the lap.
    return keys.with_columns(pl.col("row").is_in(hits["row"].implode()).alias("rain")).sort("row")["rain"]  # One true/false per row, in order.


def causes(rows: pl.DataFrame) -> pl.Series:  # One likely cause per lap; the FIRST rule that matches wins.
    return rows.select(pl.when(pl.col("rain")).then(pl.lit("rain nearby"))  # Rain changes lap times a lot.
                       .when(pl.col("target").abs() > BIG_JUMP_S).then(pl.lit(f"big jump (> {BIG_JUMP_S:.0f} s)"))  # Something unusual (a slow car ahead, a mistake, a problem).
                       .when(pl.col("laps_since_last_clean") > 1).then(pl.lit("non-clean laps in between"))  # A yellow or similar between L and N.
                       .when(pl.col("gap_ahead_s") < 1.0).then(pl.lit("traffic (< 1 s behind a car)"))  # Dirty air and DRS.
                       .otherwise(pl.lit("normal lap")).alias("cause")).to_series()  # Everything else.


def load_joined() -> pl.DataFrame:  # Phase 5 predictions + ablation predictions + the feature columns, one row per prediction.
    keys = ["session_key", "driver_number", "lap_number"]  # The row key.
    pred = pl.read_parquet(W.PREDICTIONS_FILE)  # B0, B1, M0, M1.
    abl = pl.read_parquet(ABLATION_FILE).select(keys + [c for c in pl.read_parquet_schema(ABLATION_FILE) if c.startswith("pred_")])  # Ablation predictions.
    feats = pl.read_parquet(FEATURES_FILE).select(keys + ["circuit", "lap_start", "laps_since_last_clean", "gap_ahead_s", "tyre_age_laps"])  # Context.
    out = pred.join(abl, on=keys, how="left").join(feats, on=keys, how="left")  # Everything together.
    out = out.with_columns(rain_near(out).alias("rain"))  # Rain flag.
    return out.with_columns(causes(out), (pl.col("target") - pl.col("pred_M1")).abs().alias("err_M1"))  # Cause and M1 error.


def split_gain(pred: pl.DataFrame, col: str) -> list[dict]:  # The style gain for each value of a column (season, compound, ...).
    out = []  # One entry per value.
    for (v,), g in sorted(pred.group_by(col), key=lambda x: str(x[0][0])):  # Each value, sorted.
        out.append({col: v, "rows": g.height, **W.bootstrap_gain(g)})  # Gain and range within that slice (weekends resampled).
    return out  # List of dictionaries.


def summarise(j: pl.DataFrame) -> dict:  # Every number in the report.
    sets = ablation_sets()  # Variant names.
    total = j["err_M1"].sum()  # Total M1 error, for "share of error".
    by_cause = (j.group_by("cause").agg(pl.len().alias("rows"), pl.col("err_M1").sum().alias("err"),  # Rows and error per cause,
                                        (pl.col("target") - pl.col("pred_M0")).abs().mean().alias("mae_M0"), pl.col("err_M1").mean().alias("mae_M1"))  # MAE of both models.
                .with_columns((pl.col("rows") / j.height).alias("share_rows"), (pl.col("err") / total).alias("share_error")).sort("err", descending=True))  # Shares.
    top_cut = j["err_M1"].quantile(0.99)  # The error of the worst 1 % of laps.
    worst = (j.sort("err_M1", descending=True).head(TOP_N)  # The worst laps.
             .select("season", "round", "circuit", "session", "driver_number", "lap_number", "compound", "tyre_age_laps", "laps_since_last_clean",  # The columns shown for the worst laps...
                     "gap_ahead_s", "target", "pred_M0", "pred_M1", "err_M1", "cause"))  # ...continued.
    normal = j.filter(pl.col("target").abs() <= BIG_JUMP_S)  # Without big jumps, to see the "normal racing" picture.
    return {  # Every number the report needs.
        "rows": j.height, "weekends": j["meeting_key"].n_unique(),  # Size.
        "mae": {m: mae_ci(j, m) for m in NAMES},  # Error with a range, per model.
        "gain_all": W.bootstrap_gain(j), "gain_2025_2026": W.bootstrap_gain(j.filter(pl.col("season") >= 2025)),  # Headline gains.
        "gain_without_big_jumps": W.bootstrap_gain(normal), "rows_without_big_jumps": normal.height,  # Sensitivity check.
        "by_season": split_gain(j, "season"), "by_compound": split_gain(j, "compound"), "by_session": split_gain(j, "session"),  # Splits with ranges.
        "by_circuit": sorted(({"circuit": c, "rows": g.height, "weekends": g["meeting_key"].n_unique(),  # Per track: too few weekends for a range,
                               "gain": W.mae(g, "M0") - W.mae(g, "M1")} for (c,), g in j.group_by("circuit")), key=lambda d: d["gain"]),  # so the gain only.
        "ablation": {v: {"mae": W.mae(j, v), **W.bootstrap_gain(j, a=v, b="M1")} for v in sets},  # gain here = MAE(without group) - MAE(M1): positive = the group helped.
        "causes": by_cause.to_dicts(),  # Grouped causes.
        "top1pct_share_error": float(j.filter(pl.col("err_M1") >= top_cut)["err_M1"].sum() / total),  # How much error the worst 1 % causes.
        "worst": worst.to_dicts(),  # The list.
        "code": W.git_version(), "data": W.data_version(),  # Versions.
    }


def charts(s: dict) -> None:  # Three PNG charts in docs/results/phase6/.
    PHASE6_DIR.mkdir(parents=True, exist_ok=True)  # Folder.
    seasons = [str(d["season"]) for d in s["by_season"]]  # e.g. ["2024", "2025", "2026"].
    by_season = json.loads((W.PHASE5_DIR / "walk_forward.json").read_text(encoding="utf-8"))["mae_by_season"]  # MAE per model per season (Phase 5).
    fig, ax = plt.subplots(figsize=(8, 4))  # Chart 1: MAE per model per season.
    for i, m in enumerate(NAMES):  # One bar group per model.
        ax.bar(np.arange(len(seasons)) + (i - 1.5) * 0.2, [by_season[y][m] for y in seasons], width=0.2, label=NAMES[m])  # Bars side by side.
    ax.set_xticks(range(len(seasons)), seasons); ax.set_ylabel("MAE (s), lower is better"); ax.legend(fontsize=8)  # Labels.
    ax.set_title("Prediction error by season (walk-forward)"); fig.tight_layout(); fig.savefig(PHASE6_DIR / "mae_by_season.png", dpi=120); plt.close(fig)  # Save.

    def ci_chart(items: list[tuple[str, dict]], title: str, xlabel: str, file: str) -> None:  # Horizontal bars with 95 % ranges.
        fig, ax = plt.subplots(figsize=(8, 0.45 * len(items) + 1.2))  # Height grows with the rows.
        y = np.arange(len(items))  # Row positions.
        g = np.array([d["gain"] for _, d in items]) * 1000  # In milliseconds, easier to read.
        err = np.array([[d["gain"] - d["low"], d["high"] - d["gain"]] for _, d in items]).T * 1000  # Distance to each end of the range.
        ax.barh(y, g, xerr=err, color=["tab:green" if d["low"] > 0 else "tab:gray" for _, d in items], capsize=3)  # Green = range above 0.
        ax.axvline(0, color="black", lw=0.8); ax.set_yticks(y, [k for k, _ in items]); ax.set_xlabel(xlabel); ax.set_title(title)  # Zero line and labels.
        fig.tight_layout(); fig.savefig(PHASE6_DIR / file, dpi=120); plt.close(fig)  # Save.

    # Every split: by season and compound, plus the ones below.
    splits = [(f"season {d['season']}", d) for d in s["by_season"]] + [(f"{d['compound']}", d) for d in s["by_compound"]] + \
             [(f"session {d['session']}", d) for d in s["by_session"]]  # Every slice with a range.
    ci_chart(splits, "Style gain MAE(M0) - MAE(M1), 95 % range", "milliseconds (positive = style helped)", "gain_by_split.png")  # Chart 2.
    abl = sorted(s["ablation"].items(), key=lambda kv: kv[1]["gain"])  # Ablation, smallest first.
    ci_chart([(k.replace("M1_no_", "without "), d) for k, d in abl], "Ablation: error added when a style group is removed",  # Chart 3.
             "milliseconds (positive = the group helped)", "ablation.png")  # Chart axis title and file name.


def locked_section() -> list[str]:  # The locked-test part of the report.
    if not LOCKED_FILE.exists():  # Not opened yet.
        return ["## Locked test (2026 rounds 18-23)", "",  # Title of this part.
                "**Not opened yet.** Round 23 (Abu Dhabi) is on 2026-12-06. After it has run and OpenF1 has its data, "  # Text shown before the locked test...
                "`uv run hammer locked-test` opens all 6 locked weekends once, with the frozen M0 and M1 trained on everything before round 18.", ""]  # ...continued.
    r = json.loads(LOCKED_FILE.read_text(encoding="utf-8"))  # The one-time result.
    g = r["gain"]  # Short name.
    lines = ["## Locked test (2026 rounds 18-23), opened once on " + r["opened_on"], "",  # Title with the day it was opened.
             f"{r['rows']:,} predictions on {g['weekends']} weekends. Frozen settings, trained on everything before round 18.", "",  # Size of the locked test.
             "| Model | MAE (s) |", "|---|---|"] + [f"| {NAMES[m]} | {v:.4f} |" for m, v in r["mae"].items()]  # Table head, then one row per model.
    lines += ["", f"**Style gain:** {g['gain']:+.4f} s (95 % range {g['low']:+.4f} to {g['high']:+.4f}). "  # The headline gain with its range...
              f"**Meets the success rule:** {'yes' if g['gain'] > 0 and g['low'] > 0 else 'no'}.", ""]  # ...and whether it passes the success rule.
    return lines  # Markdown lines.


def write_report(s: dict) -> None:  # docs/results/core_result.md + phase6/report.json.
    PHASE6_DIR.mkdir(parents=True, exist_ok=True)  # Folder.
    (PHASE6_DIR / "report.json").write_text(json.dumps(s, indent=2, default=str), encoding="utf-8")  # Raw numbers.
    ms = lambda d: f"{d['gain'] * 1000:+.1f} ms ({d['low'] * 1000:+.1f} to {d['high'] * 1000:+.1f})"  # A gain as milliseconds with its range.
    ok = lambda d: d["gain"] > 0 and d["low"] > 0  # question.md section 7.
    ga, g25 = s["gain_all"], s["gain_2025_2026"]  # Headline gains.
    abl = sorted(s["ablation"].items(), key=lambda kv: kv[1]["gain"], reverse=True)  # Most helpful group first.
    helped = [k.replace("M1_no_", "") for k, d in abl if d["low"] > 0]  # Groups whose removal clearly hurt.
    L = ["# Core result: Driver DNA", "",  # The report starts with its title.
         "The question, target, models and success rule were locked before modelling: [question.md](question.md). "  # Where the question and raw numbers are.
         "Raw numbers: [phase6/report.json](phase6/report.json). Built by `uv run hammer report`.", "",  # ...continued.
         "## Answer in one paragraph", "",  # The short answer first.
         f"Across {s['weekends']} unseen race weekends (2024 round 1 to 2026 round 17, {s['rows']:,} predictions), LightGBM beats the simple baselines "  # Summary sentence 1: size and baselines...
         f"(MAE {s['mae']['M0']['mae']:.3f} s for M0 against {s['mae']['B0']['mae']:.3f} s for 'no change'). Adding the driving-style features changes the error by "  # ...the numbers...
         f"**{ms(ga)}** per lap over all weekends, which {'meets' if ok(ga) else 'does not meet'} the success rule, and by **{ms(g25)}** on 2025-2026, "  # ...the style gain over all weekends...
         f"the weekends never used to choose settings, which {'meets' if ok(g25) else 'does not meet'} it. "  # ...and on the never-tuned weekends.
         "Either way the effect is a few thousandths of a second, far smaller than the typical miss of about half a second.", ""]  # What the size means.
    L += locked_section()  # The locked test section.
    L += ["## Error per model (95 % range, whole weekends resampled 2,000 times)", "", "| Model | MAE (s) | 95 % range |", "|---|---|---|"]  # Title and table head.
    L += [f"| {NAMES[m]} | {d['mae']:.4f} | {d['low']:.4f} to {d['high']:.4f} |" for m, d in s["mae"].items()]  # One table row per model.
    L += ["", "![MAE by season](phase6/mae_by_season.png)", "",  # The season chart.
          "## Where the style features help (gain = MAE(M0) - MAE(M1))", "",  # Next part: where it helps.
          "![Gain by split](phase6/gain_by_split.png)", "", "| Slice | Rows | Gain, 95 % range | Above 0? |", "|---|---|---|---|"]  # Chart, then the table head.
    for key, col in (("by_season", "season"), ("by_compound", "compound"), ("by_session", "session")):  # Each split.
        L += [f"| {col} {d[col]} | {d['rows']:,} | {ms(d)} | {'yes' if d['low'] > 0 else 'no'} |" for d in s[key]]  # One table row per group (season or tyre).
    L += [f"| without big jumps (abs change <= {BIG_JUMP_S:.0f} s) | {s['rows_without_big_jumps']:,} | {ms(s['gain_without_big_jumps'])} | "  # Row: laps without big jumps...
          f"{'yes' if s['gain_without_big_jumps']['low'] > 0 else 'no'} |"]  # ...continued.
    L += ["", "**By track** (1-3 weekends each, so no range; treat as a hint only). Most helped: " +  # By track: the 5 most helped...
          ", ".join(f"{d['circuit']} {d['gain'] * 1000:+.1f} ms" for d in s["by_circuit"][::-1][:5]) + ". Most hurt: " +  # ...listed here...
          ", ".join(f"{d['circuit']} {d['gain'] * 1000:+.1f} ms" for d in s["by_circuit"][:5]) + ".", ""]  # ...and the 5 most hurt.
    L += ["## Ablation: remove one style group at a time", "",  # Next part: what each group adds.
          "Each row is M1 retrained walk-forward without that group (same frozen settings). Positive = M1 is better with the group, so it helped.", "",  # What the ablation table means.
          "![Ablation](phase6/ablation.png)", "", "| Removed | MAE (s) | Error added, 95 % range |", "|---|---|---|"]  # Chart, then the table head.
    L += [f"| {k.replace('M1_no_', '')} | {d['mae']:.4f} | {ms(d)} |" for k, d in abl]  # One row per group removed.
    L += ["", f"Groups that clearly helped (range above 0): {', '.join(helped) if helped else 'none'}.", "",  # Groups that clearly helped.
          "## Where the model fails", "",  # Next part: the mistakes.
          f"The worst 1 % of laps cause {s['top1pct_share_error']:.0%} of all M1 error. Each lap is given the first cause that matches "  # How much the worst 1 % of laps matter...
          "(rain within 5 min, a change over 5 s, non-clean laps in between, under 1 s behind a car, otherwise normal):", "",  # ...and the cause rules, in order.
          "| Cause | Share of laps | Share of error | MAE M0 | MAE M1 |", "|---|---|---|---|---|"]  # Table head.
    L += [f"| {c['cause']} | {c['share_rows']:.1%} | {c['share_error']:.1%} | {c['mae_M0']:.3f} | {c['mae_M1']:.3f} |" for c in s["causes"]]  # One row per cause.
    L += ["", f"**The {TOP_N} worst-predicted laps (M1):**", "",  # The worst laps table.
          "| Race | Session | Car | Lap | Tyre (age) | Actual change | M1 predicted | Miss | Likely cause |", "|---|---|---|---|---|---|---|---|---|"]  # Table head.
    L += [f"| {w['season']} R{w['round']} {w['circuit']} | {w['session']} | {w['driver_number']} | {w['lap_number']} | {w['compound']} ({w['tyre_age_laps']}) | "  # One row per worst lap...
          f"{w['target']:+.2f} s | {w['pred_M1']:+.2f} s | {w['err_M1']:.2f} s | {w['cause']} |" for w in s["worst"]]  # ...continued.
    L += ["", "## How we know", "",  # Next part: why you can trust this.
          "- **Walk-forward:** every prediction comes from a model trained only on weekends that started earlier (tested in `tests/test_walk_forward.py`).",  # How we know: walk-forward.
          "- **No future data in features:** a test changes everything after a cut-off and checks that earlier rows do not change (`tests/test_features.py`).",  # How we know: no future data.
          "- **Fair comparison:** M0 and M1 use the same frozen settings, laps and seeds; settings were tuned on M0 and on 2024 only.",  # How we know: fair comparison.
          "- **Ranges:** whole race weekends are resampled 2,000 times, so one odd race cannot decide the result.",  # How we know: confidence ranges.
          "- **Locked test:** 6 weekends were set aside on 2026-11-29 and are opened once.", "",  # How we know: the locked test.
          "## What this does not show", "",  # Last part: the limits.
          "See [question.md section 9](question.md): no causes, no claims about driver quality, only Race + Sprint in 2023-2026, "  # Limits of the result...
          "and only what 4 Hz throttle, on/off brake and speed can show.", "",  # ...continued.
          f"Code `{s['code']}`, data `{s['data']}`."]  # Code and data versions, so the report can be reproduced.
    CORE_FILE.write_text("\n".join(L) + "\n", encoding="utf-8")  # Save.


def run_report(ablation: bool = True, log=print) -> dict:  # `hammer report`.
    if ablation and not ABLATION_FILE.exists():  # The ablation is slow, so it runs only once.
        run_ablation(log=log)  # 8 walk-forwards.
    s = summarise(load_joined())  # Numbers.
    charts(s)  # PNGs.
    write_report(s)  # Markdown.
    return s  # For the caller.
