"""
WHAT: `hammer sync` copies the data lake (data/lake: bronze, silver, gold, tracks) to a Cloudflare R2 bucket.
      Only new or changed files are uploaded; a file is "changed" when its MD5 fingerprint differs from R2's copy.
WHY: the lake is ~800 MB and lives only on this laptop. R2 keeps a second copy off the laptop, free up to 10 GB.
USED BY: cli.py (`hammer sync`); tests/test_sync.py tests plan_uploads().
NEEDS: four values in .env (see .env.example): R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET.
SAFE TO CHANGE: PREFIX. Nothing here ever deletes a file in R2, so a mistake can only add files, never lose them.
"""

import hashlib  # Makes MD5 fingerprints of files.
import os  # Reads the R2 settings from environment variables.
from pathlib import Path  # File paths that work on Windows and Linux.

from hammer.config import LAKE_DIR, PROJECT_ROOT  # The folder we copy, and where .env lives.

PREFIX = "lake/"  # CHANGE ME: every file goes under this folder name inside the bucket.
NO_MULTIPART = 5 * 1024**3  # 5 GB: upload each file in one piece, so R2's ETag equals the file's MD5 (see remote_index).


def md5(path: Path) -> str:  # The MD5 fingerprint of one file, as hex text.
    h = hashlib.md5()  # An empty fingerprint maker.
    with path.open("rb") as f:  # Open the file as raw bytes.
        for chunk in iter(lambda: f.read(1024 * 1024), b""):  # Read 1 MB at a time, so big files do not fill RAM.
            h.update(chunk)  # Feed each piece in.
    return h.hexdigest()  # The finished fingerprint.


def local_index(root: Path = LAKE_DIR) -> dict[str, Path]:  # Every file in the lake: bucket key -> file on disk.
    return {PREFIX + p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*")) if p.is_file()}  # as_posix: "/" even on Windows.


def remote_index(client, bucket: str) -> dict[str, str]:  # Every file already in R2: bucket key -> its MD5.
    found = {}  # Filled below.
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=PREFIX):  # R2 lists 1,000 at a time.
        for obj in page.get("Contents", []):  # Each file on this page (an empty bucket has no "Contents").
            found[obj["Key"]] = obj["ETag"].strip('"')  # The ETag is the MD5 in quotes, because we never use multipart.
    return found  # Key -> MD5.


def plan_uploads(local: dict[str, str], remote: dict[str, str]) -> list[str]:  # Which keys need uploading.
    """local and remote both map key -> MD5. A key is uploaded if R2 lacks it or holds a different version."""
    return sorted(k for k, digest in local.items() if remote.get(k) != digest)  # Missing gives None, which never equals an MD5.


def settings() -> dict[str, str]:  # Reads the four R2 values from .env or the environment.
    env_file = PROJECT_ROOT / ".env"  # Our git-ignored secrets file.
    if env_file.exists():  # Read it only if the user made one.
        for line in env_file.read_text().splitlines():  # Each line looks like NAME=value.
            name, _, value = line.partition("=")  # Split at the first "=".
            if name.strip() and not name.startswith("#"):  # Skip blank lines and comments.
                os.environ.setdefault(name.strip(), value.strip())  # A real environment variable wins over .env.
    names = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"]  # What we need.
    missing = [n for n in names if not os.environ.get(n)]  # Which are empty.
    if missing:  # Stop with a clear message instead of a confusing R2 error.
        raise SystemExit(f"Missing in .env: {', '.join(missing)} (see .env.example)")
    return {n: os.environ[n] for n in names}  # Name -> value.


def run_sync(dry_run: bool = False) -> dict:  # The whole `hammer sync`. Returns a short summary.
    import boto3  # Amazon's S3 library; R2 speaks the same language. Imported here because it is slow to import.
    from boto3.s3.transfer import TransferConfig  # Upload settings.

    s = settings()  # The four R2 values.
    client = boto3.client(  # A connection to R2.
        "s3",  # The S3 protocol.
        endpoint_url=f"https://{s['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",  # Your account's R2 address.
        aws_access_key_id=s["R2_ACCESS_KEY_ID"],  # The key id from the R2 "API token" page.
        aws_secret_access_key=s["R2_SECRET_ACCESS_KEY"],  # Its secret.
        region_name="auto",  # R2 picks the region itself.
    )
    files = local_index()  # Key -> local file.
    todo = plan_uploads({k: md5(p) for k, p in files.items()}, remote_index(client, s["R2_BUCKET"]))  # What changed.
    one_piece = TransferConfig(multipart_threshold=NO_MULTIPART)  # Never split a file (keeps ETag = MD5).
    if not dry_run:  # --dry-run only lists what would happen.
        for i, key in enumerate(todo, 1):  # Upload each changed file.
            client.upload_file(str(files[key]), s["R2_BUCKET"], key, Config=one_piece)  # Send it.
            print(f"[{i}/{len(todo)}] {key}")  # Progress line.
    size = sum(files[k].stat().st_size for k in todo)  # Bytes uploaded (or to upload).
    return {"files_in_lake": len(files), "uploaded": 0 if dry_run else len(todo), "to_upload": len(todo),
            "megabytes": round(size / 1024**2, 1), "dry_run": dry_run}  # The summary.
