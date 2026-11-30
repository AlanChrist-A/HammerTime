"""
WHAT: tests for explore/confirm_test.py on made-up lap tables, so no internet is needed.
WHY: the final K4 verdict depends on the bar, the shares and the 2-of-3 rule being right.
RUN: `uv run pytest`.
"""

import pandas as pd  # Tables.

from hammer.explore import confirm_test as ct  # The code under test.


def make_laps(year, kmh_values, kw=200.0):  # Builds a fake lap table for one year.
    return pd.DataFrame({"year": year, "lost_kmh": kmh_values, "lost_kw": kw})  # One row per lap.


def test_drop_glitches_removes_impossible_laps():  # Laps over 1,000 kW are dropped and counted.
    laps = pd.DataFrame({"lost_kw": [100.0, 1500.0, 999.0]})  # One glitch.
    clean, dropped = ct.drop_glitches(laps)  # Run it.
    assert dropped == 1 and len(clean) == 2  # One removed, two kept.


def test_above_bars_needs_both_measures():  # A lap must beat the km/h bar AND the kW bar.
    laps = pd.DataFrame({"lost_kmh": [30, 30, 5], "lost_kw": [300, 50, 300]})  # Both, km/h only, kW only.
    assert ct.above_bars(laps, {"lost_kmh": 10, "lost_kw": 100}).tolist() == [True, False, False]  # Only the first.


def test_judge_track_pass_and_fail():  # Clear 2026 signal with a clean 2023 passes; a dirty 2023 fails.
    bar_year = make_laps(2024, list(range(0, 100)), kw=50.0)  # 2024: losses 0-99 km/h, low power, so the kW bar is 50.
    test = make_laps(2026, [150] * 30 + [0] * 70, kw=300.0)  # 2026: 30 % of laps far above.
    clean = make_laps(2023, [1] * 100, kw=10.0)  # 2023: nothing above.
    dirty = make_laps(2023, [150] * 10 + [1] * 90, kw=300.0)  # 2023: 10 % above.
    assert ct.judge_track(pd.concat([bar_year, test, clean]))["track"] == "PASS"  # Signal and absence both fine.
    assert ct.judge_track(pd.concat([bar_year, test, dirty]))["track"] == "FAIL"  # 10 % > 5 %.


def test_decide_needs_two_of_three():  # K4 needs at least 2 passing tracks.
    assert ct.decide({"a": {"track": "PASS"}, "b": {"track": "PASS"}, "c": {"track": "FAIL"}}) == "PASS"  # 2 of 3.
    assert ct.decide({"a": {"track": "PASS"}, "b": {"track": "FAIL"}, "c": {"track": "FAIL"}}) == "FAIL"  # 1 of 3.
