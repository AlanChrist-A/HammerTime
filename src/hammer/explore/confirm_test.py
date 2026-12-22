"""
WHAT: the Phase 1 confirmation test (pre-registration 2). On three unseen tracks it sets a "normal
      slowdown" bar from the 2024 cars, then checks that many 2026 laps go above it and almost no 2023 laps do.
WHY: the first (Suzuka) rule failed because its bar was only measurement noise. This test is the final K4 verdict.
     The rules were written first in docs/results/phase1/PREREGISTRATION_2.md.
USED BY: cli.py (`hammer confirm-test`), tests/test_confirm_test.py.
USES: explore/noise_test.py (the same lap measurement), numpy, pandas, matplotlib.
SAFE TO CHANGE: the chart look. CAREFUL: the LOCKED numbers are pre-registered; do not change them quietly.
"""

import json  # Saves the result file.

import matplotlib  # Charting library.

matplotlib.use("Agg")  # Draw to files, no window.
import matplotlib.pyplot as plt  # Drawing commands. Imported after .use(), as matplotlib requires.
import pandas as pd  # Tables.

from hammer.explore.noise_test import PHASE1_DIR, measure_session  # Results folder and the per-lap measurement from the first test.

TRACKS = ("Melbourne", "Silverstone", "Baku")  # LOCKED: unseen tracks that ran in 2023, 2024 and 2026.
SESSIONS = ("Q", "R")  # LOCKED: Qualifying and Race.
BAR_YEAR, TEST_YEAR, CHECK_YEAR = 2024, 2026, 2023  # LOCKED: 2024 sets the bar, 2026 must go above it, 2023 must not.
BAR_PERCENTILE = 0.99  # LOCKED: the bar is the 99th percentile of 2024 laps.
GLITCH_KW = 1000.0  # LOCKED: laps with lost power above this are data glitches and are dropped.
MIN_TEST_SHARE = 0.20  # LOCKED: at least 20 % of 2026 laps must show the signature...
MIN_TEST_LAPS = 3  # LOCKED: ...and at least 3 laps.
MAX_CHECK_SHARE = 0.05  # LOCKED: at most 5 % of 2023 laps may show it.
MIN_TRACKS = 2  # LOCKED: K4 passes if at least 2 of the 3 tracks pass.


def drop_glitches(laps: pd.DataFrame):  # Removes impossible laps. Returns (clean laps, how many were dropped).
    bad = laps["lost_kw"] > GLITCH_KW  # True for laps with impossible lost power.
    return laps[~bad], int(bad.sum())  # Keep the rest; count the dropped ones.


def bars(bar_laps: pd.DataFrame) -> dict:  # The 2024 "normal slowdown" bars for one track.
    return {  # One bar per measure.
        "lost_kmh": float(bar_laps["lost_kmh"].quantile(BAR_PERCENTILE)),  # 99 % of 2024 laps lose less speed than this.
        "lost_kw": float(bar_laps["lost_kw"].quantile(BAR_PERCENTILE)),  # Same for lost power.
    }


def above_bars(laps: pd.DataFrame, bar: dict) -> pd.Series:  # True for laps above BOTH bars.
    return (laps["lost_kmh"] > bar["lost_kmh"]) & (laps["lost_kw"] > bar["lost_kw"])  # Both measures must be above.


def judge_track(laps: pd.DataFrame) -> dict:  # Applies the rule to one track's laps (all years).
    bar = bars(laps[laps["year"] == BAR_YEAR])  # Bar from 2024.
    test = above_bars(laps[laps["year"] == TEST_YEAR], bar)  # 2026 laps above it.
    check = above_bars(laps[laps["year"] == CHECK_YEAR], bar)  # 2023 laps above it.
    signal_ok = test.mean() >= MIN_TEST_SHARE and test.sum() >= MIN_TEST_LAPS  # Signal test.
    absence_ok = check.mean() <= MAX_CHECK_SHARE  # Absence test.
    return {  # The numbers and verdict for this track.
        "bar_kmh": round(bar["lost_kmh"], 1), "bar_kw": round(bar["lost_kw"], 1),  # The bars.
        "share_2026": round(float(test.mean()), 3), "laps_2026": int(test.size),  # 2026 share above, out of how many.
        "share_2023": round(float(check.mean()), 3), "laps_2023": int(check.size),  # 2023 share above, out of how many.
        "signal_test": "PASS" if signal_ok else "FAIL",  # First test.
        "absence_test": "PASS" if absence_ok else "FAIL",  # Second test.
        "track": "PASS" if (signal_ok and absence_ok) else "FAIL",  # Both needed.
    }


def decide(track_results: dict) -> str:  # Final K4 verdict from the per-track verdicts.
    passed = sum(r["track"] == "PASS" for r in track_results.values())  # How many tracks passed.
    return "PASS" if passed >= MIN_TRACKS else "FAIL"  # At least 2 of 3.


def draw_chart(laps: pd.DataFrame, results: dict):  # One histogram panel per track, with the 2024 bar.
    fig, axes = plt.subplots(1, len(TRACKS), figsize=(15, 4.5))  # Panels side by side.
    colours = {CHECK_YEAR: "#2ca02c", BAR_YEAR: "#1f77b4", TEST_YEAR: "#d62728"}  # 2023 green, 2024 blue, 2026 red.
    for ax, track in zip(axes, TRACKS, strict=True):  # One panel per track. zip pairs each panel with a track.
        for year, colour in colours.items():  # Each year.
            values = laps.loc[(laps["track"] == track) & (laps["year"] == year), "lost_kmh"]  # That year's speed losses.
            ax.hist(values, bins=40, range=(0, 100), color=colour, alpha=0.5, label=str(year))  # Histogram, same range for all.
        ax.axvline(results[track]["bar_kmh"], color="black", linestyle="--")  # The 2024 bar (km/h).
        ax.set_title(f"{track}: {results[track]['track']}")  # Track name and verdict.
        ax.set_xlabel("Speed lost at full throttle per lap (km/h); dashed = 2024 bar")  # Axis label.
        ax.set_ylabel("Laps")  # Axis label.
        ax.legend()  # Which colour is which year.
    fig.text(0.99, 0.005, "Data: OpenF1 (CC BY-NC-SA 4.0). Unofficial, not associated with Formula 1.", ha="right", fontsize=7)  # Credit.
    fig.tight_layout()  # Tidy.
    path = PHASE1_DIR / "confirm_tracks_speed_lost.png"  # File name.
    fig.savefig(path, dpi=110)  # Save.
    plt.close(fig)  # Free memory.
    return path  # Where it went.


def run_confirm_test() -> dict:  # Runs the whole confirmation test and saves results.
    tables = []  # Every lap of every session.
    for track in TRACKS:  # Each track...
        for year in (CHECK_YEAR, BAR_YEAR, TEST_YEAR):  # ...each year...
            for session_type in SESSIONS:  # ...each session.
                table, _ = measure_session(year, session_type, track)  # Measure (download is cached). "_" = noise, not used here.
                tables.append(table)  # Keep.
    laps, dropped = drop_glitches(pd.concat(tables, ignore_index=True))  # One table, glitches removed.
    results = {t: judge_track(laps[laps["track"] == t]) for t in TRACKS}  # Verdict per track.
    out = {  # Everything we publish.
        "K4": decide(results),  # Final verdict.
        "tracks": results,  # Per-track numbers.
        "glitch_laps_dropped": dropped,  # How many impossible laps were removed.
        "median_kmh": laps.groupby(["track", "year"])["lost_kmh"].median().round(1).unstack().to_dict("index"),  # Typical lap per track and year.
        "chart": draw_chart(laps, results).name,  # Draw the chart.
    }
    laps.drop(columns=["shows_signature"]).round(2).to_csv(PHASE1_DIR / "confirm_laps.csv", index=False)  # Every lap, for rechecking. The first test's column is not used here.
    (PHASE1_DIR / "confirm_test_result.json").write_text(json.dumps(out, indent=2), encoding="utf-8")  # Save the result.
    return out  # Hand back.
