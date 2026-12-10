"""
WHAT: `hammer sync` copies the data lake (data/lake: bronze, silver, gold, tracks) to a PRIVATE Hugging Face dataset.
      Hugging Face fingerprints every file, so files it already has are skipped and only new or changed ones upload.
WHY: the lake is ~800 MB and lives only on this laptop. Hugging Face keeps a free second copy (no card needed).
USED BY: cli.py (`hammer sync`); tests/test_sync.py tests lake_summary().
NEEDS: HF_TOKEN in .env (see .env.example): a "Write" token from huggingface.co -> Settings -> Access Tokens.
SAFE TO CHANGE: REPO_NAME. Nothing here deletes files on Hugging Face, so a mistake can only add files, never lose them.
"""

import os  # Reads the token from the environment.
from pathlib import Path  # File paths that work on Windows and Linux.

from hammer.config import LAKE_DIR, PROJECT_ROOT  # The folder we copy, and where .env lives.

REPO_NAME = "hammer-time-lake"  # CHANGE ME: the dataset's name under your Hugging Face username.


def lake_summary(root: Path = LAKE_DIR) -> dict:  # How many files and megabytes the lake holds.
    files = [p for p in root.rglob("*") if p.is_file()]  # Every file in every sub-folder.
    return {"files": len(files), "megabytes": round(sum(p.stat().st_size for p in files) / 1024**2, 1)}  # Count and size.


def token() -> str:  # Reads HF_TOKEN from the environment or .env.
    env_file = PROJECT_ROOT / ".env"  # Our git-ignored secrets file.
    if not os.environ.get("HF_TOKEN") and env_file.exists():  # A real environment variable wins over .env.
        for line in env_file.read_text().splitlines():  # Each line looks like NAME=value.
            name, _, value = line.partition("=")  # Split at the first "=".
            if name.strip() == "HF_TOKEN":  # The only line we need.
                os.environ["HF_TOKEN"] = value.strip()  # Remember it for this run.
    if not os.environ.get("HF_TOKEN"):  # Still missing: stop with a clear message.
        raise SystemExit("Missing HF_TOKEN in .env (see .env.example)")
    return os.environ["HF_TOKEN"]  # The token.


def run_sync(dry_run: bool = False) -> dict:  # The whole `hammer sync`. Returns a short summary.
    from huggingface_hub import HfApi  # Hugging Face's library. Imported here because it is slow to import.

    api = HfApi(token=token())  # A logged-in connection.
    repo_id = f"{api.whoami()['name']}/{REPO_NAME}"  # e.g. AlanChrist-A/hammer-time-lake.
    summary = {"repo": f"https://huggingface.co/datasets/{repo_id}", **lake_summary(), "dry_run": dry_run}  # What we report.
    if dry_run:  # --dry-run: only show where it would go and how big it is.
        return summary
    api.create_repo(repo_id, repo_type="dataset", private=True, exist_ok=True)  # Make the private dataset once; later runs reuse it.
    commit = api.upload_folder(repo_id=repo_id, repo_type="dataset", folder_path=LAKE_DIR,  # Send the lake folder...
                               commit_message="hammer sync: lake update")  # ...as one commit (unchanged files are skipped).
    return {**summary, "commit": str(commit)}  # Summary plus the commit link.
