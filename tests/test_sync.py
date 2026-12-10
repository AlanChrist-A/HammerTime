"""
WHAT: tests for `hammer sync` (Phase 9): the lake size summary and the missing-token message.
      No real Hugging Face call is made.
RUN: `uv run pytest tests/test_sync.py`.
"""

import pytest  # "Expect an error" checks.

from hammer import sync as S  # The module under test.


def test_lake_summary_counts_files_in_subfolders(tmp_path):  # Files in sub-folders are counted.
    (tmp_path / "silver").mkdir()  # A sub-folder like the real lake.
    (tmp_path / "silver" / "x.parquet").write_bytes(b"a" * 1024 * 1024)  # A 1 MB file.
    (tmp_path / "y.json").write_bytes(b"{}")  # A tiny file at the top.
    assert S.lake_summary(tmp_path) == {"files": 2, "megabytes": 1.0}  # Two files, about 1 MB.


def test_missing_token_stops_clearly(tmp_path, monkeypatch):  # No token anywhere -> a clear message, not a crash.
    monkeypatch.delenv("HF_TOKEN", raising=False)  # No token in the environment.
    monkeypatch.setattr(S, "PROJECT_ROOT", tmp_path)  # A folder with no .env.
    with pytest.raises(SystemExit, match="HF_TOKEN"):  # Expect the stop message.
        S.token()
