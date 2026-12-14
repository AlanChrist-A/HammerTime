"""
WHAT: tests for model/features.py: lap pairs, and the NO-FUTURE rule from docs/results/question.md section 4.
HOW THE NO-FUTURE TEST WORKS: build the features, then change everything that happens AFTER a cut-off time
  (lap times, style, weather, gaps), build again, and check that every row starting at or before the cut-off is unchanged.
  If a feature secretly used the future, its value would change.
RUN: `uv run pytest tests/test_features.py`.
"""

from datetime import datetime, timedelta, timezone  # Test times.

import numpy as np  # Random numbers.
import polars as pl  # Tables.
import pytest  # Test runner.

from hammer.model import features as F  # The code under test.

T0 = datetime(2024, 3, 2, 15, 0, tzinfo=timezone.utc)  # Start of the first made-up session.
LAP = 90.0  # Every made-up lap lasts about 90 s.


def make_inputs(seed: int = 0) -> dict[str, pl.DataFrame]:  # Two sessions a day apart, three drivers, 10 laps each.
    rng = np.random.default_rng(seed)  # Fixed random numbers, so the test is repeatable.
    laps, style, weather, gaps = [], [], [], []  # Rows for each table.
    for key, start in ((1, T0), (2, T0 + timedelta(days=1))):  # Session 1, then session 2 the next day.
        for drv in (1, 2, 3):  # Three cars.
            t = start + timedelta(seconds=drv)  # Each car starts its lap a second apart.
            for lap in range(1, 11):  # Laps 1-10.
                dur = LAP + rng.normal(0, 0.5)  # Lap time with some noise.
                laps.append({"session_key": key, "season": 2024, "round": key, "session": "R", "meeting_key": key, "circuit": "X",  # Session facts.
                             "session_start": start, "session_end": start + timedelta(hours=1), "driver_number": drv, "lap_number": lap,  # Who.
                             "lap_start": t, "lap_end": t + timedelta(seconds=dur), "lap_duration": dur,  # When and how long.
                             "is_clean": lap not in (1, 5, 6, 7),  # Lap 1, a yellow on lap 5, pit in on 6 and pit out on 7 are not clean.
                             "stint_number": 1 if lap <= 6 else 2, "compound": "SOFT" if lap <= 6 else "HARD",  # Pit stop after lap 6.
                             "tyre_age_laps": lap if lap <= 6 else lap - 7, "lap_in_stint": lap if lap <= 6 else lap - 6})  # Tyre facts.
                style.append({"session_key": key, "driver_number": drv, "lap_number": lap,  # Style per lap,
                              **{s: float(rng.normal()) for s in F.STYLE}})  # random values.
                t += timedelta(seconds=dur)  # The next lap starts when this one ends.
        for m in range(0, 20):  # Weather every minute.
            weather.append({"session_key": key, "minute": start + timedelta(minutes=m), "track_temperature": 30 + m * 0.1})  # Warming track.
        for drv in (1, 2, 3):  # Gap readings every 20 s.
            for k in range(0, 50):  # 50 laps per stint.
                gaps.append({"session_key": key, "driver_number": drv, "date": start + timedelta(seconds=20 * k + 7), "gap_ahead_s": float(rng.uniform(0, 3))})  # Random gaps.
    return {"laps": pl.DataFrame(laps), "style": pl.DataFrame(style), "weather": pl.DataFrame(weather), "intervals": pl.DataFrame(gaps)}  # Same shape as load_inputs().


def after_cutoff(inputs: dict[str, pl.DataFrame], cut: datetime) -> dict[str, pl.DataFrame]:  # Changes everything that is not finished by `cut`.
    laps = inputs["laps"]  # Short name.
    late = laps.filter(pl.col("lap_end") > cut).select("session_key", "driver_number", "lap_number").with_columns(late=pl.lit(True))  # Laps not over by the cut-off.
    style = inputs["style"].join(late, on=["session_key", "driver_number", "lap_number"], how="left")  # Mark their style rows...
    style = style.with_columns(pl.when(pl.col("late")).then(pl.col(s) * 3 + 7).otherwise(pl.col(s)).alias(s) for s in F.STYLE).drop("late")  # ...and change them.
    laps = laps.with_columns(pl.when(pl.col("lap_end") > cut).then(pl.col("lap_duration") + 5).otherwise(pl.col("lap_duration")).alias("lap_duration"))  # Late lap times +5 s.
    weather = inputs["weather"].with_columns(  # Minutes not over by the cut-off get +10 degrees.
        pl.when(pl.col("minute") + pl.duration(minutes=1) > cut).then(pl.col("track_temperature") + 10).otherwise(pl.col("track_temperature")).alias("track_temperature"))  # Change the weather after the cut-off.
    gaps = inputs["intervals"].with_columns(  # Gap readings at or after the cut-off get +3 s.
        pl.when(pl.col("date") >= cut).then(pl.col("gap_ahead_s") + 3).otherwise(pl.col("gap_ahead_s")).alias("gap_ahead_s"))  # Change the gaps after the cut-off.
    return {"laps": laps, "style": style, "weather": weather, "intervals": gaps}  # The changed world.


def test_pairs_same_stint_only():  # Pairs skip non-clean laps but never cross a pit stop.
    rows = F.pairs(make_inputs()["laps"]).filter((pl.col("session_key") == 1) & (pl.col("driver_number") == 1))  # One driver, one session.
    got = list(zip(rows["last_lap_number"].to_list(), rows["lap_number"].to_list()))  # (L, N) pairs.
    assert got == [(2, 3), (3, 4), (8, 9), (9, 10)]  # 4 -> 8 is NOT a pair: lap 8 is on new tyres (stint 2). Lap 5 is skipped.
    assert rows["laps_since_last_clean"].to_list() == [1, 1, 1, 1]  # All back-to-back here.
    assert rows["prev_change_1"][0] is None and rows["prev_change_1"][1] == pytest.approx(rows["target"][0])  # The previous change in the stint.


def test_no_future_data():  # The key test of Phase 5 (question.md: "A test checks this").
    inputs = F.to_utc_all(make_inputs())  # Made-up data with UTC times.
    base = F.build_features(inputs)  # Features on the original data.
    assert F.check_no_future(base) == 0  # The built-in check finds nothing.
    cols = list(F.BASE_FEATURES + F.STYLE_FEATURES)  # Everything the models see.
    for cut in base["lap_start"].to_list():  # Try every prediction's start time as the cut-off.
        changed = F.build_features(after_cutoff(inputs, cut))  # Features after changing the future.
        before = lambda df: df.filter(pl.col("lap_start") <= cut).select(["session_key", "driver_number", "lap_number"] + cols)  # Rows that start by the cut-off.
        assert before(changed).equals(before(base)), f"a feature changed when only data after {cut} changed"  # Must be identical.
