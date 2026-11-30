# Hammer Time: Study Guide

**What this is:** your map of the codebase. It explains how to study it, what every file does, how the files connect, how to review code and how to change things.
**Updated:** every phase. Last update: Phase 3 (2026-11-30).

---

## 1. How to study this codebase

Every code line has a comment saying what it does. Use them like a textbook.

1. **Start with the "why".** Read [ARCHITECTURE.md](ARCHITECTURE.md) §1-3 and the decision records in [adr/](adr/). They tell you what we are building and why we chose each tool.
2. **Follow one command end to end.** Pick a command, for example `hammer probe 2024 Monza`. Open `src/hammer/cli.py`, find `probe`, and follow each function it calls into the next file. This is called **tracing**.
3. **Read the file summary first.** Every file starts with a block saying WHAT, WHY, USED BY, USES and SAFE TO CHANGE. Read that before reading the code.
4. **Read the tests next.** Files in `tests/` show what each function is supposed to do, using small made-up examples with known answers.
5. **Run things and change things.** Run a command, change one `CHANGE ME` value, run it again and see what changed. Then undo the change with `git checkout -- <file>`.
6. **Explain it back.** After each file, say in 3 sentences what it does and why. If you can't, re-read the comments or ask.

**Words used often:**

| Word | Meaning |
|---|---|
| **API** | A web address that returns data instead of a web page |
| **Endpoint** | One API address, for example `/v1/laps` |
| **DataFrame** | A table in code (pandas or Polars) |
| **Parquet** | A compressed file format for tables |
| **Cache** | A saved copy of downloaded data, so the next run is fast and offline |
| **Rate limit** | The maximum number of requests a server allows per second or minute |
| **CLI** | Command-line interface: commands typed in a terminal |

---

## 2. Files and what they do

### Phase 0 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `pyproject.toml` | Project settings: name, Python version, libraries, the `hammer` command | — | uv |
| `uv.lock` | Exact library versions (auto-generated, do not edit) | — | uv |
| `src/hammer/__init__.py` | Marks the folder as a Python package and holds the version | — | everything |
| `src/hammer/config.py` | Every folder path and setting in one place | — | all code |
| `src/hammer/sources/openf1.py` | Downloads from OpenF1, caches answers, respects the rate limit | config | locked, explore |
| `src/hammer/locked.py` | Picks and writes the 6 locked final-test races | openf1, config | cli |
| `src/hammer/explore/session_probe.py` | Measures one session: sample rate, resolution, RAM, disk | openf1, config | cli, compare_chart |
| `src/hammer/explore/compare_chart.py` | Chart of two drivers' fastest laps | openf1, session_probe | cli |
| `src/hammer/cli.py` | The `hammer` commands | all of the above | you |
| `tests/test_locked.py` | Tests for the locked-race logic | locked | pytest |
| `tests/test_measurements.py` | Tests for the measuring math | explore | pytest |
| `config/locked_races.toml` | The locked races. **Never edit by hand** | — | ML (Phase 5+) |
| `docs/results/phase0/` | Measured numbers, charts and data notes | — | you, README |

### Phase 1 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/explore/noise_test.py` | The K4 test: finds full-throttle straights, measures lost power and speed, measures noise, applies the pass/fail rule, draws charts | openf1, session_probe, compare_chart | cli |
| `src/hammer/explore/confirm_test.py` | The final K4 test: sets a 'normal slowdown' bar from 2024 on Melbourne, Silverstone and Baku, and checks 2026 (should go above it) and 2023 (should not) | noise_test | cli |
| `tests/test_confirm_test.py` | Tests for glitch removal, bars, the per-track verdict and the 2-of-3 rule | confirm_test | pytest |
| `tests/test_noise_test.py` | Tests for the line fit, robust spread, straight finder, signal and verdict, on made-up data | noise_test | pytest |
| `docs/results/phase1/PREREGISTRATION.md` | Test 1 rule (Suzuka), written **before** opening the data | — | you, results |
| `docs/results/phase1/PREREGISTRATION_2.md` | Test 2 rule (unseen tracks), written after Test 1 failed and before opening the new data | — | you, results |
| `docs/results/phase1/` | Verdict, per-lap numbers (`suzuka_laps.csv`) and charts | — | you, README |

**Study order for Phase 1:** read PREREGISTRATION.md first (the rules in plain words), then `noise_test.py` from top to bottom: `rolling_fit` → `robust_std` → `find_straights` → `straight_signal` → `measure_session` → `decide` → `run_noise_test`. Then `confirm_test.py`, which reuses `measure_session` but changes the bar (`bars` → `above_bars` → `judge_track` → `decide`). Each function matches one section of its pre-registration. **Lesson of Phase 1:** compare against what normal looks like (old cars on the same track), not only against measurement noise.

**New words:**

| Word | Meaning |
|---|---|
| **Pre-registration** | Writing the test rule down before looking at the data, so you cannot bend it later |
| **Least-squares line fit** | The straight line that best fits a few points; its slope is the rate of change (here: acceleration) |
| **Robust standard deviation** | A spread measure based on the median, so a few extreme values do not distort it |
| **Signal-to-noise** | How many times bigger the effect is than the random wobble in the data |

### Phase 2 files (no code)

| File | Purpose |
|---|---|
| `docs/results/question.md` | The locked Driver DNA question: target, clean-lap rule, features, baselines, success bar, walk-forward plan and what we never claim. **Read this before any Phase 3-6 code.** Every modelling file must follow it |

**New words:** **MAE** (mean absolute error: average seconds off), **ablation** (remove one feature group and see how much worse it gets), **bootstrap** (resample the races many times to see how much the result could vary), **expanding window** (each test uses all earlier races for training).

### Phase 3 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/ingest/bronze.py` | Downloads every R/Q/S session of a season and saves each raw table as Parquet in `data/lake/bronze/`. Skips locked weekends, unfinished sessions and sessions already done; deletes the JSON cache after each session | openf1, config, locked_races.toml | cli, definitions |
| `src/hammer/orchestration/definitions.py` | The Dagster asset `bronze_openf1`, one partition per season. Shows runs and row counts in the Dagster UI | bronze | Dagster |
| `tests/test_bronze.py` | Tests with a fake OpenF1: folders, locked skip, re-run adds nothing, cache freed | bronze | pytest |
| `data/lake/bronze/<table>/season=YYYY/round=RR/session=R\|Q\|S/data.parquet` | One raw table of one session (git-ignored) | — | Phase 4 |
| `data/lake/bronze/_manifest/YYYY_RR_S.json` | "Done" marker with row counts per table. Delete one to force that session to download again | — | bronze |

**Study order for Phase 3:** `bronze.py` from the bottom up: `ingest` (the loop over sessions) → `ingest_session` (one session) → `write_table` → `season_sessions` (how rounds are numbered) → `locked_rounds`. Then `definitions.py`, which is only a thin wrapper. Then `test_bronze.py`, which shows the four promises the code makes. **Lesson of Phase 3:** write the "done" marker last, so a crash never looks like success.

**Tables saved per session:** drivers, laps, stints, pit, weather, race_control, position (race order), intervals, session_result and car_data (telemetry, one download per driver). `location` (x, y, z) is left out on purpose: it doubles download time and Driver DNA does not need it.

**New words:** **bronze** (raw data, stored as received), **idempotent** (running twice changes nothing), **partition** (one folder per season/round/session, so a query reads only what it needs), **Dagster asset** (a named piece of data Dagster knows how to build), **manifest** (a small file listing what was written).

### How they connect

```
you ──► cli.py ──► locked.py ─────────────┐
            │                             ▼
            ├──► explore/session_probe.py ──► sources/openf1.py ──► OpenF1 API (internet)
            │                             ▲            │
            ├──► explore/compare_chart.py ┘            ▼
            ├──► explore/noise_test.py (uses both above) ◄── explore/confirm_test.py
            └──► ingest/bronze.py ──► openf1.py ... then data/lake/bronze/*.parquet, cache deleted
                       ▲
     Dagster UI ──► orchestration/definitions.py
                                               data/cache/ (saved answers)
         config.py  ◄── read by all files (paths and settings)
```

---

## 3. How to run things

```powershell
uv sync                          # install everything listed in pyproject.toml
uv run pytest                    # run all tests
uv run hammer --help             # list the commands
uv run hammer probe 2024 Monza   # measure one session (slow the first time, then cached)
uv run hammer compare 2024 Monza # chart the top two finishers' fastest laps
uv run hammer noise-test         # Phase 1 test 1: Suzuka 2026 vs 2024 clipping test, prints PASS/FAIL
uv run hammer confirm-test       # Phase 1 test 2 (final): Melbourne, Silverstone, Baku
uv run hammer ingest 2024        # Phase 3: download a whole season to bronze (skips sessions already done)
uv run hammer ingest 2024 16     # just round 16 (Monza 2024)
uv run dagster dev -m hammer.orchestration.definitions   # Dagster UI at http://localhost:3000 (Ctrl+C to stop, it uses RAM)
```

---

## 4. How to code review

When you review a change (`git diff` or a pull request), check it in this order:

1. **Purpose.** Can you say in one sentence what the change does? Does the file summary still describe it?
2. **Comments.** Every new or changed line has a true comment. If code changed but its comment did not, the comment is now wrong.
3. **Correctness.** Look for edge cases: an empty list, a missing driver, a lap with no time, a race not run yet. What happens then?
4. **Data rules.** No future data leaks into training. The locked races are untouched. Rerunning does not duplicate rows.
5. **Tests.** Is there a test for the new behaviour? Run `uv run pytest`. Do all tests pass?
6. **Limits.** No call can break the OpenF1 rate limit (look for `get()` inside loops), and no step loads a whole season into memory.
7. **Secrets.** No keys, passwords or personal data in code, comments or commits.
8. **Size.** Is this the smallest change that does the job? Remove anything unused.

Useful commands: `git log --oneline` (history), `git diff` (unsaved changes), `git show <commit>` (one commit's changes).

---

## 5. How to change things

| I want to… | Do this |
|---|---|
| Change a setting (seasons, rate, paths) | Edit the `CHANGE ME` line in `config.py`, then run `uv run pytest` |
| Add a terminal command | Add a function with `@app.command()` in `cli.py`; put the real logic in its own file |
| Add a data source | Add a file in `src/hammer/sources/` that returns plain lists of dictionaries, like `openf1.py` |
| Measure something new | Add a key to the `report` dictionary in `session_probe.py` |
| Change the chart | Edit `compare_chart.py`: colours, panels, size |
| Re-run the Phase 1 test differently | **Don't** change the LOCKED numbers in `noise_test.py` quietly. Write the change and the reason in the Phase 1 results first, because the rule was pre-registered |
| Ingest another OpenF1 table | Add its name to `SESSION_TABLES` in `bronze.py`, delete the `_manifest` files of the sessions you want redone, run `hammer ingest` again |
| Re-download one session | Delete its file in `data/lake/bronze/_manifest/`, then run `hammer ingest <season> <round>` |
| Add a library | `uv add <name>`, then add a comment in `pyproject.toml` saying what it is for |
| Undo my experiments | `git checkout -- <file>` (one file) or `git stash` (all changes, saved for later) |

**Never:** edit `config/locked_races.toml` or `uv.lock` by hand, or remove the rate-limit wait in `openf1.py`, or ingest the locked rounds before Phase 6 (`include_locked=True` is for Phase 6 only).
