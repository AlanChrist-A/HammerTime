"""
WHAT: tests for `hammer sync` (Phase 9): the rclone command is safe (copy, never sync/delete) and --dry-run is passed on.
      rclone itself is not run.
RUN: `uv run pytest tests/test_sync.py`.
"""

from hammer import sync as S  # The module under test.


def test_command_copies_and_never_deletes():  # "copy" uploads only; "sync" would delete files in Drive.
    cmd = S.rclone_command("lake", "gdrive:hammer-time-lake", dry_run=False)  # A normal run.
    assert cmd[:4] == ["rclone", "copy", "lake", "gdrive:hammer-time-lake"]  # Copy from the lake to Drive.
    assert "sync" not in cmd and "--dry-run" not in cmd  # No deleting command, and a real run.


def test_dry_run_flag_passed():  # --dry-run reaches rclone.
    assert S.rclone_command("lake", "gdrive:x", dry_run=True)[-1] == "--dry-run"  # Last item.
