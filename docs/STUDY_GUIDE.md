# Hammer Time: Study Guide

**What this is:** your map of the codebase. It explains how to study it, what every file does, how the files connect, how to review code and how to change things.
**Updated:** every phase. Last update: Phase 0 (2026-11-29).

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

### How they connect

```
you ──► cli.py ──► locked.py ─────────────┐
            │                             ▼
            ├──► explore/session_probe.py ──► sources/openf1.py ──► OpenF1 API (internet)
            │                             ▲            │
            └──► explore/compare_chart.py ┘            ▼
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
| Add a library | `uv add <name>`, then add a comment in `pyproject.toml` saying what it is for |
| Undo my experiments | `git checkout -- <file>` (one file) or `git stash` (all changes, saved for later) |

**Never:** edit `config/locked_races.toml` or `uv.lock` by hand, or remove the rate-limit wait in `openf1.py`.
