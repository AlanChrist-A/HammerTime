"""
WHAT: tests for model/walk_forward.py on tiny made-up tables: the B1 baseline, the bootstrap gain, and that training
      never includes the weekend being tested.
RUN: `uv run pytest tests/test_walk_forward.py`.
"""

from datetime import datetime, timedelta, timezone  # Test times.

import polars as pl  # Tables.
import pytest  # Test runner.

from hammer.model import walk_forward as W  # The code under test.


def test_b1_uses_age_then_compound_then_overall():  # B1 falls back step by step when a group is too small.
    train = pl.DataFrame({"compound": ["SOFT"] * 20 + ["HARD"] * 5, "tyre_age_laps": [3] * 20 + [9] * 5,  # 20 SOFT laps at age 3, only 5 HARD laps.
                          "target": [0.1] * 20 + [0.5] * 5})  # Their changes.
    test = pl.DataFrame({"compound": ["SOFT", "HARD", "WET"], "tyre_age_laps": [3, 9, 1]})  # One row for each case.
    got = W.b1_predict(train, test).tolist()  # Run it.
    assert got == pytest.approx([0.1, 0.5, (0.1 * 20 + 0.5 * 5) / 25])  # Age group; compound average (5 < 20 laps); overall average.


def test_bootstrap_gain_sign_and_range():  # If M1 is always closer than M0, the gain and its whole range are above 0.
    pred = pl.DataFrame({"meeting_key": [1, 1, 2, 2, 3, 3], "target": [1.0] * 6,  # Three weekends, truth = 1 s.
                         "pred_M0": [0.0] * 6, "pred_M1": [0.5] * 6})  # M0 misses by 1 s, M1 by 0.5 s.
    g = W.bootstrap_gain(pred, n=200)  # Run it.
    assert g["gain"] == pytest.approx(0.5) and g["low"] == pytest.approx(0.5) and g["weekends"] == 3  # Always exactly 0.5 better.


def test_walk_never_trains_on_test_weekend(monkeypatch):  # Every training row must come from a weekend that started earlier.
    t0 = datetime(2024, 3, 1, tzinfo=timezone.utc)  # First weekend.
    df = pl.DataFrame({"meeting_key": [1, 1, 2, 2, 3, 3], "season": 2024, "round": [1, 1, 2, 2, 3, 3],  # Three weekends...
                       "session_start": [t0 + timedelta(days=7 * (k - 1)) for k in (1, 1, 2, 2, 3, 3)],  # ...a week apart.
                       "session": "R", "session_key": [1, 1, 2, 2, 3, 3], "driver_number": 1, "lap_number": [2, 3] * 3,  # Session, driver and lap numbers for the fake laps.
                       "compound": "SOFT", "circuit": "X", "tyre_age_laps": 2, "target": [0.1] * 6})  # Columns walk() reads.
    seen = []  # (test weekend, latest training start) for each call.
    def fake_fit(train, test, cols, params, vocab):  # Stands in for LightGBM: records what it was given.
        seen.append((test["session_start"].min(), train["session_start"].max()))  # Test start, newest training row.
        return [0.0] * test.height  # Any predictions.
    monkeypatch.setattr(W, "fit_predict", fake_fit)  # Swap it in for this test only.
    W.walk(df, W.weekends(df).filter(pl.col("meeting_key") > 1), ["M0"], {}, log=lambda _: None)  # Test weekends 2 and 3.
    assert all(newest < test_start for test_start, newest in seen) and len(seen) == 2  # Training is always strictly older.
