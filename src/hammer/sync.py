"""
WHAT: `hammer sync` copies the data lake (data/lake: bronze, silver, gold, tracks) into your Google Drive folder.
      Google Drive for desktop (Google's app) then uploads that folder to Drive by itself.
      Only new or changed files are copied: "changed" = a different size or a newer modified time.
WHY: the lake is ~800 MB and lives only on this laptop. Drive keeps a free second copy (15 GB free, no card).
USED BY: cli.py (`hammer sync`); tests/test_sync.py tests plan_copies() and run_sync().
NEEDS: Google Drive for desktop installed and signed in (it adds a "G:" drive with "My Drive" inside).
SAFE TO CHANGE: DEFAULT_TARGET, or set HAMMER_DRIVE_DIR in .env. Nothing in Drive is ever deleted by this code.
"""

import os  # Reads HAMMER_DRIVE_DIR.
import shutil  # Copies files, keeping their modified time.
from pathlib import Path  # File paths that work on Windows and Linux.

from hammer.config import LAKE_DIR, PROJECT_ROOT  # The folder we copy, and where .env lives.

DEFAULT_TARGET = Path("G:/My Drive/hammer-time-lake")  # CHANGE ME: where the copy goes if .env does not say.


def target_dir() -> Path:  # Where the copy goes: HAMMER_DRIVE_DIR from the environment or .env, else the default.
    env_file = PROJECT_ROOT / ".env"  # Our git-ignored settings file.
    if not os.environ.get("HAMMER_DRIVE_DIR") and env_file.exists():  # A real environment variable wins over .env.
        for line in env_file.read_text().splitlines():  # Each line looks like NAME=value.
            name, _, value = line.partition("=")  # Split at the first "=".
            if name.strip() == "HAMMER_DRIVE_DIR" and value.strip():  # The only line we need, if filled in.
                os.environ["HAMMER_DRIVE_DIR"] = value.strip()  # Remember it for this run.
    return Path(os.environ.get("HAMMER_DRIVE_DIR", DEFAULT_TARGET))  # The folder.


def plan_copies(src: Path, dst: Path) -> list[Path]:  # Which lake files are new or changed (paths relative to src).
    todo = []  # Filled below.
    for f in sorted(src.rglob("*")):  # Every file in every sub-folder.
        if not f.is_file():  # Skip folders themselves.
            continue
        rel = f.relative_to(src)  # e.g. silver/laps/2024_16.parquet
        old = dst / rel  # The copy in Drive, if any.
        a = f.stat()  # Size and modified time of the lake file.
        if not old.exists() or old.stat().st_size != a.st_size or old.stat().st_mtime < a.st_mtime - 1:  # Missing, other size, or older (1 s slack).
            todo.append(rel)  # Needs copying.
    return todo  # The list.


def run_sync(dry_run: bool = False, src: Path = LAKE_DIR, dst: Path | None = None) -> dict:  # The whole `hammer sync`.
    dst = dst or target_dir()  # Where to copy.
    if not dst.parent.exists():  # e.g. no "G:/My Drive": the Drive app is not running or not signed in.
        raise SystemExit(f"{dst.parent} not found. Start Google Drive for desktop, or set HAMMER_DRIVE_DIR in .env")
    todo = plan_copies(src, dst)  # What changed.
    size = sum((src / r).stat().st_size for r in todo)  # Bytes to copy.
    if not dry_run:  # --dry-run only reports.
        for i, rel in enumerate(todo, 1):  # Copy each changed file.
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)  # Make its folder if needed.
            shutil.copy2(src / rel, dst / rel)  # copy2 also copies the modified time, so the next run sees it as unchanged.
            print(f"[{i}/{len(todo)}] {rel.as_posix()}")  # Progress line.
    return {"target": str(dst), "to_copy": len(todo), "copied": 0 if dry_run else len(todo),
            "megabytes": round(size / 1024**2, 1), "dry_run": dry_run}  # The summary.
