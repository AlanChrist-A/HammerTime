"""
WHAT: tests for explore/noise_test.py, using small made-up telemetry so no internet is needed.
WHY: the Phase 1 verdict depends on these maths being right, so each piece is checked on a case with a known answer.
RUN: `uv run pytest`.
"""

import numpy as np  # Number arrays.
import pandas as pd  # Tables.

from hammer.explore import noise_test as nt  # The code under test, shortened to "nt".


def make_tel(speeds_kmh, throttle=100, brake=0, step_s=0.25):  # Builds a fake telemetry table, one reading every step_s seconds.
    n = len(speeds_kmh)  # Number of readings.
    dates = pd.Timestamp("2026-03-29T05:00:00Z") + pd.to_timedelta(np.arange(n) * step_s, unit="s")  # Evenly spaced times.
    return pd.DataFrame({"date": dates, "speed": speeds_kmh, "throttle": throttle, "brake": brake})  # The table.


def test_rolling_fit_finds_slope_of_a_straight_line():  # On a perfect line, the fit must return its exact slope.
    t = np.arange(0, 10, 0.25)  # 0, 0.25, ..., 9.75 seconds.
    mean, slope = nt.rolling_fit(t, 2.0 * t + 5.0, window_s=1.0)  # v = 2t + 5, so the slope is 2 everywhere.
    assert np.allclose(slope, 2.0)  # Every slope is 2.
    assert np.allclose(mean[4:-4], 2.0 * t[4:-4] + 5.0)  # Away from the edges, the centred mean equals the line itself.


def test_robust_std_ignores_a_few_outliers():  # A couple of huge values must not inflate the spread.
    rng = np.random.default_rng(0)  # Random numbers with a fixed seed, so the test always gives the same numbers.
    x = np.concatenate([rng.normal(0, 1, 2000), [500.0, -500.0]])  # Normal noise with std 1, plus two outliers.
    assert 0.9 < nt.robust_std(x) < 1.1  # Still about 1.


def test_find_straights_splits_on_brake_placeholder_and_length():  # Only long, clean full-throttle runs count.
    tel = make_tel([300] * 60)  # 60 readings = 15 s at full throttle.
    tel.loc[20, "brake"] = 100  # Brake at reading 20 splits it: 0-19 (4.75 s, too short) and 21-59 (9.5 s).
    tel.loc[45, "throttle"] = 104  # The 104 placeholder must not count as full throttle: splits 21-44 (5.75 s, too short) and 46-59 (3.25 s).
    assert nt.find_straights(tel) == []  # No piece reaches 6 s.
    assert len(nt.find_straights(make_tel([300] * 60))) == 1  # Without the breaks: one 14.75 s straight.


def test_straight_signal_sees_slowdown_at_full_throttle():  # A car losing 40 km/h at full throttle must give a clear signal.
    speeds = list(np.linspace(250, 320, 24)) + list(np.linspace(320, 280, 24))  # 6 s speeding up, then 6 s slowing down.
    s = nt.straight_signal(make_tel(speeds))  # Measure it.
    assert 35 < s["lost_kmh"] < 41  # About 40 km/h lost (smoothing trims the ends a little).
    assert 100 < s["lost_kw"] < 150  # 40 km/h in 6 s = -1.85 m/s2; x 800 kg x about 85 m/s = about 126 kW.
    flat = nt.straight_signal(make_tel(list(np.linspace(250, 320, 48))))  # Speeding up the whole time.
    assert flat["lost_kmh"] == 0 and flat["lost_kw"] == 0  # No slowdown, so no signal.


def test_decide_needs_both_tests():  # K4 passes only with 3+ signal laps AND at most 10 % control laps.
    test = pd.DataFrame({"shows_signature": [True, True, True, False]})  # 3 laps with the signature.
    clean = pd.DataFrame({"shows_signature": [False] * 19 + [True]})  # 5 % of control laps.
    dirty = pd.DataFrame({"shows_signature": [False] * 3 + [True]})  # 25 % of control laps.
    assert nt.decide(test, clean)["K4"] == "PASS"  # Both pass.
    assert nt.decide(test, dirty)["K4"] == "FAIL"  # Absence test fails.
    assert nt.decide(test.iloc[1:], clean)["K4"] == "FAIL"  # Only 2 signal laps.
