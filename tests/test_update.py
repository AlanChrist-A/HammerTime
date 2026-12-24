"""
WHAT: tests for `hammer update`, the weekly job that adds new races.
WHY: it runs alone every week, so it must do nothing when there is nothing new, and run every step in order when there is.
USES: pytest's monkeypatch (swaps real functions for fakes, so no download, build or upload really happens).
"""

from hammer import cli  # The command tool under test.


def fake_ingest(results):  # Makes a fake download that returns the given per-session results.
    return lambda season: results  # One season in -> the same list out.


def test_update_does_nothing_without_new_races(monkeypatch):  # Every session already downloaded.
    monkeypatch.setattr("hammer.ingest.bronze.ingest", fake_ingest([{"skipped": True}]))  # Nothing new.
    calls = []  # Records which steps ran.
    monkeypatch.setattr(cli, "build", lambda **k: calls.append("build"))  # Fake build.
    cli.update(deploy=False)  # Run it.
    assert calls == []  # No rebuild when nothing is new.


def test_update_runs_every_step_when_a_race_is_new(monkeypatch):  # One new session.
    monkeypatch.setattr("hammer.ingest.bronze.ingest", fake_ingest([{"skipped": False}]))  # Something new.
    calls = []  # Records which steps ran, in order.
    for step in ("build", "export", "askdb", "tracks", "recaps", "sync"):  # Swap each step for a recorder.
        monkeypatch.setattr(cli, step, lambda step=step, **k: calls.append(step))  # step=step keeps each name.
    cli.update(deploy=False)  # Run it without uploading.
    assert calls == ["build", "askdb", "tracks", "export", "recaps", "sync"]  # All steps, in order: official results before the pages that show them.
