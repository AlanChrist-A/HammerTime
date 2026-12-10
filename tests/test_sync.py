"""
WHAT: tests for `hammer sync` (Phase 9): which files get uploaded, and how lake files are named in the bucket.
      No real R2 is used; only the parts that decide what to upload are tested.
RUN: `uv run pytest tests/test_sync.py`.
"""

from hammer import sync as S  # The module under test.


def test_plan_uploads_only_new_or_changed():  # The core rule.
    local = {"lake/a": "1", "lake/b": "2", "lake/c": "3"}  # Three local files with made-up fingerprints.
    remote = {"lake/a": "1", "lake/b": "OLD", "lake/z": "9"}  # a is the same, b changed, c is missing, z is only in R2.
    assert S.plan_uploads(local, remote) == ["lake/b", "lake/c"]  # Upload b and c; never touch z.


def test_local_index_keys_and_md5(tmp_path):  # Keys use "/" and the prefix; MD5 matches a known value.
    (tmp_path / "silver").mkdir()  # A sub-folder like the real lake.
    (tmp_path / "silver" / "x.parquet").write_bytes(b"abc")  # A tiny file.
    idx = S.local_index(tmp_path)  # Build the index.
    assert list(idx) == ["lake/silver/x.parquet"]  # One key, with the prefix and a forward slash.
    assert S.md5(idx["lake/silver/x.parquet"]) == "900150983cd24fb0d6963f7d28e17f72"  # The well-known MD5 of "abc".
