"""
WHAT: tests for `hammer sync` (Phase 9): only new or changed files are copied, and a second run copies nothing.
      Temporary folders stand in for the lake and the Google Drive folder.
RUN: `uv run pytest tests/test_sync.py`.
"""

import pytest  # "Expect an error" checks.

from hammer import sync as S  # The module under test.


def test_copies_new_then_nothing_then_changed(tmp_path):  # The full life of a sync.
    lake, drive = tmp_path / "lake", tmp_path / "drive" / "copy"  # Fake lake and fake Drive folder.
    (lake / "silver").mkdir(parents=True)  # A sub-folder like the real lake.
    (drive.parent).mkdir()  # The "My Drive" folder exists.
    (lake / "silver" / "a.parquet").write_bytes(b"one")  # Two files.
    (lake / "b.json").write_bytes(b"{}")
    first = S.run_sync(src=lake, dst=drive)  # First run: both are new.
    assert first["copied"] == 2 and (drive / "silver" / "a.parquet").read_bytes() == b"one"  # Copied with folders.
    assert S.run_sync(src=lake, dst=drive)["copied"] == 0  # Second run: nothing changed.
    (lake / "b.json").write_bytes(b'{"x": 1}')  # Change one file (new size).
    assert S.plan_copies(lake, drive) == [S.Path("b.json")]  # Only that one is planned.


def test_missing_drive_stops_clearly(tmp_path):  # No Drive folder -> a clear message, not a crash.
    with pytest.raises(SystemExit, match="Google Drive"):  # Expect the stop message.
        S.run_sync(src=tmp_path, dst=tmp_path / "no_such" / "copy")
