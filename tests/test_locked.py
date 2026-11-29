"""
WHAT: tests for locked.py, the code that picks and writes the final-test races.
WHY: if this logic is wrong, the final honest test could use the wrong races, or be silently overwritten.
HOW TO RUN: `uv run pytest` from the repo root.
USES: pytest (each function starting with test_ is one test), locked.py. No internet needed.
"""

from datetime import date  # Calendar days for fake races.

import pytest  # The test runner; pytest.raises checks that an error happens.

from hammer import locked  # The code under test.
from hammer.locked import Race, pick_locked, to_toml  # The pieces we test directly.


def make_season(n: int) -> list[Race]:  # Builds a fake season of n races, so tests need no internet.
    return [Race(i, f"Race {i}", date(2026, 3, 1 + i)) for i in range(1, n + 1)]  # Race 1 on 2 March, race 2 on 3 March, ...


def test_picks_the_last_six_by_round_number():  # The lock must hold the final 6 rounds.
    season = make_season(23)  # A 23-race season, like 2026.
    season.reverse()  # Shuffle the order (reverse it) to prove the code sorts by round itself.
    picked = pick_locked(season, 6)  # Pick 6.
    assert [r.round_number for r in picked] == [18, 19, 20, 21, 22, 23]  # assert = "this must be true, or the test fails".


def test_refuses_zero_or_too_many():  # Bad counts must fail loudly, never lock nothing.
    with pytest.raises(ValueError):  # The code inside must raise ValueError.
        pick_locked(make_season(5), 0)  # Zero races: invalid.
    with pytest.raises(ValueError):  # Same check for too many.
        pick_locked(make_season(5), 6)  # 6 races from a 5-race season: invalid.


def test_toml_marks_future_races_not_yet_run():  # Races after "today" must be labelled "not yet run".
    races = [Race(22, "Qatar", date(2026, 11, 29)), Race(23, "Abu Dhabi", date(2026, 12, 6))]  # One race today, one next week.
    text = to_toml(2026, races, today=date(2026, 11, 29))  # Build the file text with a fixed "today".
    assert 'status_when_locked = "run"' in text  # The race on "today" counts as run.
    assert 'status_when_locked = "not yet run"' in text  # The race next week does not.
    assert "count = 2" in text  # The count is written.


def test_refuses_to_overwrite_existing_lock(tmp_path, monkeypatch):  # CAREFUL: the lock file must never be silently replaced.
    lock_file = tmp_path / "locked_races.toml"  # tmp_path = a fresh temporary folder pytest gives each test.
    lock_file.write_text("existing", encoding="utf-8")  # Pretend a lock already exists.
    monkeypatch.setattr(locked, "LOCKED_RACES_FILE", lock_file)  # monkeypatch = swap a value for this test only: point the code at our temp file.
    with pytest.raises(FileExistsError):  # Writing again must fail.
        locked.write_locked_file(date(2026, 11, 29))  # Try to write without force.
    assert lock_file.read_text(encoding="utf-8") == "existing"  # And the old content must be untouched.
