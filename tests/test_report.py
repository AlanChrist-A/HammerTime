"""
WHAT: tests for Phase 6: the ablation groups, the failure-cause rules, and the locked-test guard
      (it must refuse when already opened or when a locked race has not run). No real data or network is used.
RUN: `uv run pytest tests/test_report.py`.
"""

import polars as pl  # Tables.

from hammer.model import locked_test as LT  # The locked-test guard.
from hammer.model import report as R  # The report code.
from hammer.model import walk_forward as W  # Feature lists.


def test_ablation_sets_drop_exactly_one_group():  # Each variant is M1 minus one group, nothing else.
    m1, sets = set(W.MODEL_FEATURES["M1"]), R.ablation_sets()  # All M1 features, and the variants.
    assert len(sets) == 8  # 6 measurements + fingerprint + recent.
    assert m1 - set(sets["M1_no_coasting_share"]) == {"fp_coasting_share", "recent_coasting_share"}  # Both views of one measurement.
    assert m1 - set(sets["M1_no_fingerprint"]) == {f for f in m1 if f.startswith("fp_")}  # Every fingerprint, nothing more.
    assert all(set(W.MODEL_FEATURES["M0"]) <= set(v) for v in sets.values())  # Base features always stay.


def test_causes_first_rule_wins():  # Rain beats big jump beats skipped laps beats traffic.
    rows = pl.DataFrame({"rain": [True, False, False, False, False], "target": [9.0, 9.0, 0.1, 0.1, 0.1],  # Five made-up laps.
                         "laps_since_last_clean": [3, 3, 3, 1, 1], "gap_ahead_s": [0.5, 0.5, 0.5, 0.5, 2.0]})  # Laps since a clean lap, and gap to the car ahead.
    assert R.causes(rows).to_list() == ["rain nearby", "big jump (> 5 s)", "non-clean laps in between",  # One cause each.
                                        "traffic (< 1 s behind a car)", "normal lap"]  # The causes we expect, in order.


def session(rnd: int, code: str, end: str) -> dict:  # A made-up calendar entry.
    return {"season": 2026, "round": rnd, "session": code, "session_key": rnd * 10, "date_end": end}  # Same keys as season_sessions().


def test_locked_guard_refuses_unfinished_race(tmp_path, monkeypatch):  # A locked race in the future stops the test.
    monkeypatch.setattr(LT, "LOCKED_FILE", tmp_path / "locked_test.json")  # Not opened yet.
    cal = [session(18, "R", "2026-10-25T21:00:00+00:00"), session(23, "R", "2999-12-06T15:00:00+00:00")]  # Round 23 "not run".
    problems = LT.check_ready(cal, {(2026, 18), (2026, 23)})  # Check.
    assert len(problems) == 1 and "round 23 R has not finished" in problems[0]  # Exactly that reason.


def test_locked_guard_refuses_second_opening(tmp_path, monkeypatch):  # Once opened, never again.
    done = tmp_path / "locked_test.json"  # Pretend the result exists.
    done.write_text("{}", encoding="utf-8")  # Pretend the locked test has run.
    monkeypatch.setattr(LT, "LOCKED_FILE", done)  # Use it.
    problems = LT.check_ready([session(18, "R", "2026-10-25T21:00:00+00:00")], {(2026, 18)})  # Everything else ready.
    assert len(problems) == 1 and problems[0].startswith("already opened")  # Refused.
