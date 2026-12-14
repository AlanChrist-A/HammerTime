"""
WHAT: `hammer sync` copies the data lake (data/lake: bronze, silver, gold, tracks) to your Google Drive with rclone.
      rclone is a free tool that talks to Google Drive over the internet after a one-time "Sign in with Google".
      `rclone copy` uploads only files that are new or changed (other size or newer time); it never deletes in Drive.
WHY: the lake is ~800 MB and lives only on this laptop. Drive keeps a free second copy (15 GB free, no card).
USED BY: cli.py (`hammer sync`); tests/test_sync.py tests rclone_command().
NEEDS: rclone installed (`winget install Rclone.Rclone`) and a remote named "gdrive" (one-time: see docs/STUDY_GUIDE.md).
SAFE TO CHANGE: REMOTE and FOLDER, or set HAMMER_DRIVE_TARGET in .env (e.g. gdrive:backups/lake).
"""

import os  # Reads HAMMER_DRIVE_TARGET.
import shutil  # Finds the rclone program.
import subprocess  # Runs rclone.

from hammer.config import LAKE_DIR  # The folder we copy.

REMOTE = "gdrive"  # CHANGE ME: the rclone remote name you made with `rclone config`.
FOLDER = "hammer-time-lake"  # CHANGE ME: the folder inside My Drive.


def rclone_command(src, target: str, dry_run: bool) -> list[str]:  # The exact rclone command we run.
    cmd = ["rclone", "copy", str(src), target,  # copy = upload new/changed files only; never delete on the other side.
           "--transfers", "4",  # Up to 4 files at once.
           "--stats-one-line", "--stats", "15s", "-v"]  # A one-line progress report every 15 s.
    return cmd + ["--dry-run"] if dry_run else cmd  # --dry-run: only list what would be uploaded.


def run_sync(dry_run: bool = False) -> dict:  # The whole `hammer sync`.
    if not shutil.which("rclone"):  # rclone missing: stop with a clear message.
        raise SystemExit("rclone not found. Install it: winget install Rclone.Rclone (then open a new terminal)")  # rclone is not installed.
    target = os.environ.get("HAMMER_DRIVE_TARGET", f"{REMOTE}:{FOLDER}")  # e.g. gdrive:hammer-time-lake
    result = subprocess.run(rclone_command(LAKE_DIR, target, dry_run))  # Run it; its progress prints straight to the terminal.
    if result.returncode != 0:  # rclone failed (no remote, no internet, ...).
        raise SystemExit(f"rclone failed (code {result.returncode}). Is the '{REMOTE}' remote set up? Run: rclone config")  # rclone ran but failed.
    return {"target": target, "dry_run": dry_run, "ok": True}  # The summary.
