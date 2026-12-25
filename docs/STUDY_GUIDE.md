# Hammer Time: Study Guide

**What this is:** your map of the codebase. It explains how to study it, what every file does, how the files connect, how to review code and how to change things.
**Updated:** every phase. Last update: locked test + weekly update (2026-12-14).

---

## 0. First-time setup (on a new computer)

You need four free tools. Install each once, then open a **new** terminal so it can find them.

| Tool | What it is | Install (PowerShell) |
|---|---|---|
| Git | Downloads the code and tracks changes | `winget install Git.Git` |
| uv | Installs Python and the Python libraries | `winget install astral-sh.uv` |
| Node.js 22 | Runs the website tools | `winget install OpenJS.NodeJS.LTS` |
| Ollama (optional) | Runs the small AI model for recaps and Ask | `winget install Ollama.Ollama`, then `ollama pull qwen3.5:2b-q4_K_M` |

```powershell
git clone https://github.com/AlanChrist-A/HammerTime   # download the code
cd HammerTime
copy .env.example .env          # your private settings file (never committed); every value is optional
uv sync                         # install Python and every library (first time: a few minutes)
uv run pytest                   # all Python tests should pass
uv run hammer ingest 2025 1     # download one race weekend (try the whole pipeline on a small piece first)
uv run hammer build             # clean it and build the gold tables
uv run hammer export            # write the website's data files
cd web; npm install; npm run dev   # open http://localhost:5173 in your browser
```

The data is not in Git (it is large). `hammer ingest <season>` downloads a whole season; `uv run hammer update` downloads everything new.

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
| `src/hammer/ingest/history.py` | `hammer history`: downloads the races from 2000 to 2022 from two open sources, writes their season calendars and "done" markers. Our ids (season × 1000 + round × 10 + 1) never clash with OpenF1's | config | cli, clean/history.py, api/track.py |
| `src/hammer/clean/history.py` | Turns those downloads into the same silver tables as a modern race. Before 2018 it adds up lap times to get clock times, and leaves unknown things (tyres, weather) empty instead of guessing | ingest/history.py, rules.py | silver.py |
| `config/old_tracks.json` | Where the lap starts on each old track drawing, and which way the cars drive | none | api/track.py |
| `tests/test_history.py` | Tests for all of this on a made-up race | both history files | pytest |
| `src/hammer/orchestration/definitions.py` | The Dagster asset `bronze_openf1`, one partition per season. Shows runs and row counts in the Dagster UI | bronze | Dagster |
| `tests/test_bronze.py` | Tests with a fake OpenF1: folders, locked skip, re-run adds nothing, cache freed | bronze | pytest |
| `data/lake/bronze/<table>/season=YYYY/round=RR/session=R\|Q\|S/data.parquet` | One raw table of one session (git-ignored) | — | Phase 4 |
| `data/lake/bronze/_manifest/YYYY_RR_S.json` | "Done" marker with row counts per table. Delete one to force that session to download again | — | bronze |

**Study order for Phase 3:** `bronze.py` from the bottom up: `ingest` (the loop over sessions) → `ingest_session` (one session) → `write_table` → `season_sessions` (how rounds are numbered) → `locked_rounds`. Then `definitions.py`, which is only a thin wrapper. Then `test_bronze.py`, which shows the four promises the code makes. **Lesson of Phase 3:** write the "done" marker last, so a crash never looks like success.

**Tables saved per session:** drivers, laps, stints, pit, weather, race_control, position (race order), intervals, session_result and car_data (telemetry, one download per driver). `location` (x, y, z) is left out on purpose: it doubles download time and Driver DNA does not need it.

**New words:** **bronze** (raw data, stored as received), **idempotent** (running twice changes nothing), **partition** (one folder per season/round/session, so a query reads only what it needs), **Dagster asset** (a named piece of data Dagster knows how to build), **manifest** (a small file listing what was written).

### Phase 4 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/clean/rules.py` | The cleaning rules as small pure functions: parse times, drop bad telemetry, match readings to laps, distance from speed x time, 10 m alignment, max power, track-status periods, `race_events` (blue flags, black and white flags, restarts, other news), `told` (turns a race control message in capitals into a normal sentence), corner finding and corner measures | numpy, polars, noise_test.rolling_fit | silver |
| `src/hammer/clean/checks.py` | Pandera rules each silver table must pass (ranges, unique keys, end after start). A failure **stops** the build | pandera | silver |
| `src/hammer/clean/silver.py` | For each bronze session: read, clean, check, write silver Parquet + manifest. Also the calendar and session index | rules, checks, config | build, definitions |
| `src/hammer/build.py` | `hammer build`: silver, then `dbt build`, then the quality summary | silver, dbt, duckdb | cli, definitions |
| `dbt/dbt_project.yml`, `dbt/profiles.yml` | dbt settings and the DuckDB connection (`data/warehouse.duckdb`) | — | dbt |
| `dbt/macros/silver.sql` | `{{ silver('laps') }}` = read every silver laps file | — | staging models |
| `dbt/models/staging/stg_*.sql` | One thin model per silver table (not stored, pasted into gold queries) | silver Parquet | gold models |
| `dbt/models/gold/*.sql` | The gold tables: dim_event, dim_session, dim_driver, fct_lap (with `is_clean`), fct_stint, fct_telemetry_dist, fct_position, fct_corner, fct_weather, fct_track_status, fct_race_event (blue flags, black and white flags, restarts, race control news) | staging | Phase 5, site |
| `dbt/models/gold/schema.yml` | dbt tests on every gold table | tests/generic | dbt |
| `dbt/tests/generic/*.sql` | Our own reusable tests: `unique_combination`, `accepted_range` | — | schema.yml |
| `dbt/tests/no_missing_sessions.sql` | Freshness check: warns when a finished session in the season calendar is not in our data | stg_sessions, dim_session | `hammer build` |
| `tests/test_build.py` | Runs real dbt on a tiny made-up lake: new sessions added, changed ones replaced, same rows as a full rebuild; the public docs hold nothing private | build, dbt | pytest |
| `web/public/tables/` (not in git) | The dbt docs page: every table, column and a graph of what is built from what. Live at `/tables/` | `hammer build` | the website |
| `tests/test_rules.py` | Tests of each cleaning rule and one Pandera check on hand-made data | rules, checks | pytest |
| `docs/results/phase4/data_quality.md` | Rows dropped per rule, gold row counts, clean-lap share, dbt warnings | — | you, reviewers |

**Study order for Phase 4:** `rules.py` top to bottom (each function has a test in `test_rules.py`; read them side by side) → `checks.py` → `silver.py` `build_session` (it calls the rules in order) → `dbt/models/gold/fct_lap.sql` (the clean-lap rule in SQL) → `schema.yml` → `build.py`. **Lesson of Phase 4:** the checks found four real oddities in F1 data (1,000 s garage "laps", braking after the field's corner point, stints ending before they start, a red flag after the last lap). Each was fixed as a rule with a count, not hidden.

**dbt upgrades (2026-12-22, [ADR 0008](adr/0008-dbt-incremental-contracts.md)):**
- **Incremental model:** `fct_lap_style` keeps its old rows and only adds new sessions. In our test the table took 1 s instead of 64 s. `build.py` compares each session's silver marker with the time of the last good build (`data/warehouse.state.json`) to find sessions that must be redone.
- **Data contract:** a promise about a table's columns and types, written in `schema.yml`. If the SQL breaks the promise, the build stops.
- **Freshness:** "is the newest race here?" We compare with the calendar, because an age limit would warn all winter.
- **Lineage:** the graph in the dbt docs showing which table feeds which.
- **Interview question to practise:** "What can go wrong with incremental models?" Late or corrected data is missed, rows get added twice, or old rows keep old logic. We handle these with the changed-session list, delete-then-insert, and a full rebuild when the SQL changes.

**Layers in one line:** bronze = as received · silver = cleaned and typed, per session · gold = joined tables for questions, in DuckDB.

**New words:** **silver/gold** (cleaned layer / question-ready layer), **Pandera** (checks rules on a table), **dbt model** (one SQL file = one table or view), **dbt test** (a query that returns the rows breaking a rule; zero rows = pass), **view** (a saved query, no stored copy), **ephemeral** (not stored at all; pasted into the queries that use it), **macro** (a reusable SQL snippet), **resample / align by distance** (values at fixed points along the track so laps can be compared point for point).

### Phase 5 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `dbt/models/gold/fct_lap_style.sql` | The six raw style measurements per lap: braking point, throttle pickup, min corner speed (from corners), coasting share, full-throttle share, throttle wobble (from 10 m telemetry) | fct_corner, fct_telemetry_dist | features.py |
| `src/hammer/model/features.py` | Builds `ml_features`: (last clean lap, next clean lap) pairs in a stint, base features, style fingerprint (earlier races) and recent style (last 5 clean laps), each "as of" the start of the next lap. `check_no_future()` counts rule breaks (must be 0) | gold tables, silver intervals | walk_forward, cli, definitions |
| `src/hammer/model/walk_forward.py` | The ladder B0, B1, M0, M1; the 12-setting tuning on 2024 (once, then frozen); the walk-forward loop; the bootstrap gain; MLflow logging; the summary | ml_features.parquet, lightgbm, mlflow | cli, definitions |
| `config/lgbm_params.json` | The frozen LightGBM settings chosen by tuning. Do not edit by hand | — | walk_forward (and Phase 6) |
| `tests/test_features.py` | Lap pairs, and the **no-future test**: change everything after a cut-off time, rebuild, and check earlier rows did not change | features | pytest |
| `tests/test_walk_forward.py` | B1 fallbacks, the bootstrap gain, and "training is always older than the test weekend" | walk_forward | pytest |
| `docs/results/phase5/walk_forward.md` | MAE per model and season, and the style gain with its 95 % range | — | you, reviewers |
| `docs/results/phase5/tuning.json` | The score of every grid setting, best first | — | you, reviewers |

**Study order for Phase 5:** `docs/results/question.md` (what we promised) → `fct_lap_style.sql` → `features.py` top to bottom: `pairs`, `fingerprint`, `recent`, `build_features`, `check_no_future` → `test_features.py` (read `after_cutoff` slowly: it is the proof) → `walk_forward.py`: `walk`, `b1_predict`, `fit_predict`, `bootstrap_gain`, `tune`, `run_phase5` → `test_walk_forward.py` → the results file.

**New words:** **feature** (an input column the model reads), **target** (the column it predicts), **baseline** (a simple rule the model must beat), **walk-forward** (train on the past, test on the next weekend, move on), **data leakage** (a feature that secretly contains the future), **as-of join** (for each row, take the latest value from another table at or before a time), **LightGBM** (many small decision trees, each fixing the last one's errors), **hyperparameters / settings** (choices like tree size, made before training), **MAE** (average size of the miss), **bootstrap** (resample whole weekends many times to see how much the result could wobble), **MLflow** (a logbook of every training run).

### Phase 6 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/model/report.py` | The evaluation: MAE with 95 % ranges, the style gain split by season / compound / session / track, the ablation (8 retrained variants of M1), failure causes, the worst 20 laps, 3 charts, and `docs/results/core_result.md` | walk_forward, Phase 5 predictions, ml_features, fct_weather, matplotlib | cli, locked_test |
| `src/hammer/model/locked_test.py` | `hammer locked-test`: the ONE-TIME final test. `check_ready` refuses if already opened or a locked session has not finished; then download, clean, build, train once before round 18, score, save | bronze, silver, build, features, walk_forward, report | cli |
| `tests/test_report.py` | Ablation groups, cause rules, and both refusals of the locked-test guard (no network, no real data) | report, locked_test | pytest |
| `docs/results/core_result.md` | **The answer to the project's question**, with how we know and where it fails | — | you, reviewers, recruiters |
| `docs/results/phase6/*.png`, `report.json` | Charts and raw numbers behind core_result.md | — | core_result.md |

**Study order for Phase 6:** `core_result.md` (the answer) → `report.py`: `ablation_sets`, `mae_ci`, `causes`, `summarise`, `write_report` → `locked_test.py`: `check_ready` first (the safety lock), then `run_locked_test` step by step → `test_report.py`.

**New words:** **ablation** (remove one part, retrain, and see how much worse it gets: that is how much the part helped), **confidence range / interval** (the values the result could plausibly take if we had seen other races), **failure analysis** (looking at the biggest misses to learn what the model cannot see), **held-out / locked test** (data no decision was ever based on, opened once at the end).

### Phase 7 files

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/queries.py` | Every data read (seasons, events, laps, compare, corners, ideal lap, tyres, battles, weather, core result, replay timeline). Returns plain lists/dicts | DuckDB gold tables (read-only) | app, export, replay |
| `src/hammer/api/clock.py` | `repair()` fixes holes in the lap times (a lap dated wrongly, a missing first or last lap); `splits()` finds which part of the lap each sector line is at | none | queries.replay_timeline |
| `src/hammer/api/moments.py` | The written commentary: `leads()` finds every change of leader, `build()` adds retirements, safety cars, race control's news and the stories in `config/moments.json` | replay | queries.replay_timeline |
| `src/hammer/api/replay.py` | `FileReplaySource` builds a frame (every car's lap, lap fraction 0-1, position, tyre, flag) at any time t; `ReplayClock` = play, pause, speed (1/2/4/8x), seek. `rank` decides the running order: since 2023 the live places, before that the distance covered, because old data only has places at the end of each lap. Car places are **estimated from lap timing** (no x/y data). `flag_at` picks the message (safety car, in this lap, virtual safety car, ending, red); `safety_car_at` estimates where the safety car is: it waits at the pit exit, stays just ahead of the leader, and goes in at the end of its last lap. `yellow_at` = marshal sectors under a yellow flag; `car_flags_at` = drivers shown a blue or black and white flag in the last 15 s | queries.replay_timeline | app |
| `src/hammer/api/ask.py` | "Ask the data": question → LLM (OpenRouter, or local Ollama since Phase 21) → SQL → **guard** (one SELECT, gold tables only, no file/write words, forced 500-row limit) → rows | OpenRouter (your key in `.env`), DuckDB | app |
| `src/hammer/api/app.py` | The FastAPI app: 12 REST endpoints + the replay WebSocket (4 frames per real second) | queries, replay, ask | `hammer serve`, tests |
| `src/hammer/api/export.py` | Writes gzip JSON per race to `web/public/data/` using the SAME query functions as the API | queries | `hammer export` |
| `tests/test_api.py` | Tiny made-up database: every endpoint, the clock, an 8x WebSocket replay, the SQL guard, and export == API | all api files | pytest |

**Study order for Phase 7:** `queries.py` (`rows`, then one simple function like `tyres`) → `app.py` (find the same function behind its URL) → `replay.py` (`car_at`, then `ReplayClock.tick`) → the WebSocket function at the bottom of `app.py` → `ask.py` (`guard` is the important part) → `export.py` → `test_api.py`.

**New words:** **REST endpoint** (a URL that returns data), **WebSocket** (a connection that stays open so the server can push updates), **gzip** (compression; browsers unzip it automatically), **SQL guard** (code that checks a query before it runs), **interpolation** (guessing in-between values, here a car's place inside a lap).

### Phase 8 files (the website, in `web/`)

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/track.py` | Builds one circuit outline per track from **OpenF1** car positions (the race's fastest clean lap), adds the official map turn and corner numbers from MultiViewer, makes 400 evenly spaced points in a 0-1 box, finds where each corner is as a lap fraction. `sector_starts()` finds where each marshal sector starts, so a yellow flag in "sector 7" can be drawn and named by its turns; `add_sectors()` also saves the seasons that numbering is right for. Saved to `data/lake/tracks/` | OpenF1 `location`, MultiViewer circuit info, dim_session, fct_lap | `hammer tracks`, queries.track |
| `web/vite.config.ts` | Dev server + builder settings. `/api/...` is forwarded to `hammer serve` (also the WebSocket) | Vite, Tailwind, Vitest | `npm run dev/build/test` |
| `web/src/index.css` | Tailwind + our colours (`hammer` red, `pit` dark panel) | Tailwind | every page |
| `web/src/lib/types.ts` | Shapes of the data (same field names as Python) | – | all of `web/src` |
| `web/src/lib/data.ts` | Loads data: the local API if it answers, else the exported `/data/*.json.gz` files (unzips gzip in the browser) | fetch, DecompressionStream | pages |
| `web/src/lib/replay.ts` | **TypeScript copy of `api/replay.py`**: `ReplaySource.frame(t)` (cars, flags and safety car) and `ReplayClock` | types | usePlayer, tests |
| `web/src/lib/moments.ts` | `momentAt()`: the key moment to show now. It stays 12 real seconds at any speed; famous stories 24 | types | Replay, tests |
| `web/src/lib/flags.ts` | Marshal sectors to turns: `sectorSpan()` (where a sector is), `placeOf()` ("Turns 6-7") and `messageFor()` (the one message to show now) | types | TrackMap, RaceMessage, tests |
| `web/src/lib/track.ts` | Lap progress (0-1) → x/y on the outline; a plain oval if no outline yet | types | TrackMap |
| `web/src/lib/usePlayer.ts` | Runs the replay: **browser** mode (every screen refresh, smooth, public site) or **live** mode (API WebSocket, 4 frames/s) | replay, WebSocket | Replay page |
| `web/src/lib/labels.ts` | Keeps each driver's name steady beside its dot: it remembers its side, moves only to make way for another name, and glides instead of jumping | – | TrackMap |
| `web/src/components/TrackMap.tsx` | Draws track, cars and the safety car (a yellow dot named SC; its ring goes out when it is called in), yellow stretches and blue rings on a `<canvas>`; redraws when the size changes (phones) | track | Replay page |
| `web/src/components/Chart.tsx` | The frame around every SVG chart: finds the point nearest to the mouse, finger or arrow keys (`nearest()`) and shows its exact values | none | Every chart page |
| `web/src/pages/Home.tsx` | Season buttons + race cards | data | App |
| `web/src/pages/Replay.tsx` | Map, timing tower, flag, play/pause, 1-8x (every race starts at 1x), time slider, Grand Prix name, key moments, mode switch | everything above | App |
| `web/src/pages/CoreResult.tsx` | The Phase 6 report: errors with 95% ranges, gain bars by split, ablation | data | App |
| `web/src/App.tsx`, `main.tsx` | Top bar + page switching (`/#/`, `/#/replay/<key>`, `/#/results`); entry point | react-router | browser |
| `web/src/lib/*.test.ts` | Vitest: the replay gives the SAME answers as the Python tests; progress → point; gzip reading | replay, track, data | `npm test` |

**Study order for Phase 8:** `types.ts` → `data.ts` (`load`) → `replay.ts` next to `api/replay.py` (same logic, two languages) → `track.ts` (`pointAt`) → `TrackMap.tsx` (the drawing steps) → `usePlayer.ts` (browser branch first) → `Replay.tsx` → `Home.tsx` → `CoreResult.tsx` → `track.py`.

**Phase 10: Driver compare**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `api/queries.py` → `fastest_laps()` | Each driver's fastest clean lap (SQL `qualify row_number() ... = 1` keeps one row per driver) plus its speed/throttle/brake every 10 m | fct_lap, fct_telemetry_dist | API `/sessions/{id}/fastest-laps`, export |
| `web/src/lib/compare.ts` | Turns speed into "seconds since the line" (10 m ÷ speed, added up), then gap = driver B's time − driver A's at each point | types | Compare page |
| `web/src/pages/Compare.tsx` | Two driver menus, a speed chart and a gap chart, both drawn as SVG lines (`/#/compare/<key>`, button on the replay page) | data, compare | App |

**Why the gap is an estimate:** it is rebuilt from speed every 10 m, not from timing beams, so it can drift a little (the official lap times are shown next to it). **Study order:** `compare.test.ts` → `compare.ts` → `fastest_laps()` → `Compare.tsx` (`path()` first).

**Phase 11: Corner analysis**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `api/queries.py` → `corners()` | Per driver and corner: median braking point, minimum speed, and now **exit speed** (speed `EXIT_M` = 100 m after the corner, found by joining the same lap's telemetry) plus the lap length | fct_corner, fct_telemetry_dist, dim_session | API `/sessions/{id}/corners`, export |
| `web/src/lib/corners.ts` | `cornerView()`: for one driver, each corner's speed vs the best driver there and where it sits on the lap; `heat()`: km/h lost → green/yellow/red | types | Corners page |
| `web/src/pages/Corners.tsx` | Track map with a coloured dot per corner (the "heatmap") and a table (`/#/corners/<key>`, button on the replay page) | data, corners, track | App |

**Where corners come from:** Phase 4 (`clean/rules.py` → `find_corners`) finds them as the slowest points of the field's typical lap, so they are numbered in track order, not by official turn numbers. **Study order:** `corners.test.ts` → `corners.ts` → `corners()` SQL → `Corners.tsx`.

**Phase 12: Ideal lap builder**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `api/queries.py` → `ideal_lap()` (already there since Phase 7) | Per driver, clean laps only: best S1, best S2, best S3 (SQL `min`), their sum = **ideal lap**, and real best lap − ideal = **time left on the table** | fct_lap | API `/sessions/{id}/ideal-lap`, export |
| `web/src/lib/ideal.ts` | `dreamLap()`: the best time **anyone** set in each sector, added up; `ranked()`: drivers by ideal lap; `lapTime()`: 92.456 → "1:32.456" | types | Ideal page |
| `web/src/pages/Ideal.tsx` | Dream-lap box, table of sectors (purple = fastest of anyone, like F1 TV) and red bars for time left (`/#/ideal/<key>`, button on the replay page) | data, ideal | App |

**Why the ideal lap is faster than the real one:** a driver rarely puts their three best sectors on the same lap (traffic, tyres, a small mistake), so the sum of bests is a "perfect lap" they never drove. **Study order:** `ideal.test.ts` → `ideal.ts` → `ideal_lap()` SQL → `Ideal.tsx`.

**Phase 13: Tyre degradation**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `web/src/lib/degradation.ts` | `degPoints()`: clean laps → fuel-corrected time vs the driver's own median lap; `fitLine()`: least-squares straight line; `degFits()`: one wear line per compound (needs ≥ 10 laps) | types | Degradation page |
| `web/src/pages/Degradation.tsx` | Scatter chart (tyre age vs seconds off normal pace, dots in tyre colours), wear lines, a driver picker and a table of seconds lost per lap (`/#/tyres/<key>`, "Tyre wear" button on the replay page) | data (`laps` file, already exported), degradation | App |

**Fuel correction:** a car burns about 1.8 kg of fuel a lap and each kg costs about 0.03 s, so it gets ~0.06 s faster every lap on its own. We add that back (`FUEL_S_PER_LAP`), so what is left is mostly the tyres. **Why the driver's own median:** a Red Bull and a Sauber lap at different speeds; comparing each lap with that driver's normal lap puts every car on the same scale. **Honest limits:** 0.06 s is an assumption, the line is straight (real tyres can fall off a "cliff"), and the track getting grippier over a race hides some wear. **Study order:** `degradation.test.ts` → `degradation.ts` → `Degradation.tsx`.

**Phase 14: Replay leaderboard (full timing tower)**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `web/src/lib/tower.ts` | `distance()`: laps covered (lap − 1 + progress); `timeAtDistance()`: when a car was at a given spot; `stintAt()`: the tyre stint holding a lap; `towerRows()`: gap to the leader (or "+1 L" if lapped), interval, tyre age and pit stops for every car. A car behind never shows a smaller gap than the car ahead, finished cars keep their last gap, and only retired cars say OUT | replay (lap lookups), types | Replay page |
| `web/src/pages/Replay.tsx` | Tower now has Gap (to leader), Int (to the car ahead), Lap, Tyre (colour + age in laps), Pit (stops so far); a coloured strip under the slider marks SC / VSC / red-flag periods | data (`tyres` file, already exported), tower | App |

**How a gap is measured:** if I am at 12.4 laps now, find the moment the car ahead was at 12.4 laps; the time since then is the gap. That is how real timing loops do it, but our "where on the lap" is an estimate from lap timing, so gaps inside a lap are estimates too. **Pit stops** = stint number − 1. **Why a separate file:** the `Car` shape is shared with the Python live replay; adding columns there would mean changing both, so the extra columns are worked out beside it and work in both modes. **Honest limit:** the position order comes from the official position feed, which can lag a few seconds after a pit stop, so a car can briefly sit above one it is behind (its interval then shows +0.0). **Study order:** `tower.test.ts` → `tower.ts` → the tower part of `Replay.tsx`.

**Phase 15: Battle detector**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `web/src/lib/battles.ts` | `groupBattles()`: joins the per-lap "close pair" rows of the same two cars into one battle (at least `MIN_LAPS` = 3 close laps, `MAX_BREAK` = 1 lap allowed in between); `crossingOrder()`: who crossed the line first on each lap; `findPasses()`: laps where the two swapped order, skipping pit-stop laps; `detectBattles()`: all of it, longest first | types | Battles page |
| `web/src/pages/Battles.tsx` | Timeline (one row per battle, a red bar for how long, a white diamond per pass, hover for details) and a table (laps, close laps, closest gap, passes). `/#/battles/<key>`, "Battles" button on the replay page | data (`battles`, `replay-timeline`, `laps` files, all already exported), battles | App |

**Where the close laps come from:** the backend already exported them (`queries.battles`): on each lap it sorts cars by when they crossed the line, and keeps a car if it crossed less than 1 s after the car ahead. **Why a pair key sorted by number:** "BBB behind AAA" and, after a pass, "AAA behind BBB" are the same battle. **Honest limits:** gaps are measured only at the finish line; "within 1 s" is DRS / overtake-mode *range*, the data does not say whether it was used; a pass is only found inside a battle, and a swap on a pit-stop lap is not counted, so the pass count is a low estimate. **Study order:** `battles.test.ts` → `battles.ts` → `Battles.tsx`.

**Phase 16: Weather & track evolution**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/queries.py` (`weather`) | Each weather minute now also has `t` = seconds since the race start (the first lap's start), the same clock as the replay timeline, so a reading can be matched to a lap. Needed one `hammer export` re-run | DuckDB `fct_weather`, `fct_lap` | API, export |
| `web/src/lib/weather.ts` | `lapMidTimes()`: when the field ran each lap (median car); `weatherAt()`: the nearest weather minute; `lapWeather()`: per lap, track/air temperature, rain, and the field's pace with fuel and tyre wear removed; `correlation()`: Pearson r; `summary()`: headline numbers | degradation (`degPoints`, `degFits`, `fitLine`, `median`) | Weather page |
| `web/src/lib/degradation.ts` | `DegPoint` now also carries the lap number | — | weather.ts |
| `web/src/pages/Weather.tsx` | Four headline cards, a temperature chart (track solid orange, air dashed blue, rain laps shaded) and a pace chart with a red trend line. `/#/weather/<key>`, "Weather" button on the replay page | data (`weather`, `replay-timeline`, `laps`), weather | App |

**Track evolution, step by step:** take every clean lap; add back 0.06 s per lap of fuel (Phase 13); compare it with that driver's normal lap; take away the compound's wear rate × tyre age; the median of what is left on each lap is the dot. A straight line through the dots = how much quicker (negative) or slower the track got per lap. **Pearson r:** a number from −1 to +1 saying how closely two things move together (+1 = always rise together, 0 = no link). **Honest limits:** fuel, tyre wear, track rubber and temperature all change slowly over the same race, so they cannot be fully separated; in a race where the track cools as it rubbers in, temperature and pace will look linked even if one does not cause the other (correlation is not cause). Weather is one reading a minute from one station. **Study order:** `weather.test.ts` → `weather.ts` → `Weather.tsx`.

**Phase 17: Season dashboard**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/queries.py` (`season_pace`) | One row per driver per race of a season: median clean race lap as % slower than the quickest driver's median (`pace_pct`), lap count, team that race, finish place (last known position). Needs at least `MIN_PACE_LAPS` = 10 clean laps. API `/seasons/{y}/pace`, file `seasons/{y}/pace.json.gz` | DuckDB `fct_lap`, `fct_position`, `dim_session`, `dim_driver` | API, export |
| `web/src/lib/season.ts` | `driverForm()`: each driver's season pace, last `RECENT` = 5 races, the change, average finish; `teamTrend()`: each team's pace race by race (its quicker driver); `spread()`: quickest to slowest team; `ruleChange()`: two seasons team by team | — | Season page |
| `web/src/pages/Season.tsx` | Season buttons, four cards, a team-pace line chart (click a team in the legend to pick it out), the driver form table and the 2025 vs 2026 table. `/#/season/<year>`, "Season" in the top bar and a link on the home page | data (`seasonPace`), season | App |

**Why % and not seconds:** a lap at Monaco and a lap at Spa differ by 30+ s, so seconds cannot be added across races; "% off the quickest" can. **Why medians:** one race with damage or rain would drag an average a long way; a median barely moves. **Why the quicker driver = the car:** it is the closest we get to what the car could do, without one driver's bad day. **Honest limits:** a median race lap mixes fuel loads and tyre strategies; wet and dry races count the same; a renamed team (Sauber → Audi) shows as one team gone and one new. Only the four `pace` files were written (a quick script calling `season_pace` and `write`); a normal `hammer export` writes them too. **Study order:** `season.test.ts` → `season.ts` → `Season.tsx`.

**Phase 18: Lap anomaly finder**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/anomaly.py` | `flag_laps()`: turns each lap into 7 numbers (lap time, 3 sectors, 3 speed traps), each minus the same driver's median, scales them so seconds and km/h compare, fits an Isolation Forest and returns the most unusual `SHARE` = 2 % of laps with the main reason (the reading furthest from normal). Races with fewer than `MIN_LAPS` = 100 racing laps are skipped | pandas, numpy, scikit-learn | queries |
| `src/hammer/api/queries.py` (`anomalies`) | Picks the racing laps (no lap 1, pit or safety-car laps), adds `t` (seconds since the race start) and a yellow-flag marker, then calls `flag_laps()`. API `/sessions/{id}/anomalies`, file `sessions/{id}/anomalies.json.gz` | DuckDB `fct_lap`, `dim_driver` | API, export |
| `web/src/lib/anomalies.ts` | The row shape, `reasonText()` ("sector 2 +4.43 s") and `replayLink()` (the replay URL 5 s before the lap) | — | Anomalies page |
| `web/src/pages/Anomalies.tsx` | Dot chart (lap across, driver down, bigger and redder = more unusual) and a table with a "Watch" link per lap. `/#/anomalies/<key>`, "Unusual laps" button on the replay page | data (`anomalies`), anomalies | App |
| `web/src/pages/Replay.tsx` | Now reads `?t=` from the URL and jumps there once the race is loaded | — | Watch links |

**Isolation Forest, simply:** it builds many random trees, each splitting the laps with random cuts. A normal lap sits in a crowd and needs many cuts before it is alone; an odd lap is cut off after a few. Fewer cuts = higher score = more unusual. It needs no labels ("this lap was a mistake"), which we do not have. **Why "minus the driver's median":** otherwise every lap of the slowest car would look unusual. **Why scale:** a 1 s sector loss and a 1 km/h speed drop are not the same size of surprise; dividing by each feature's typical spread (MAD × 1.4826) puts them on one scale. **Honest limits:** unusual is not the same as a mistake: traffic, a yellow flag, rain, a lock-up or a quick lap on new tyres can all be flagged; about 2 % of laps are always flagged, even in a calm race; the main reason is the single biggest reading, which may be a side effect (a slow exit shows up later as a slow speed trap). The model is fixed-seed, so the same race always gives the same list. Only the 87 `anomalies` files were written (a quick script, 1.5 minutes); a normal `hammer export` writes them too. **Study order:** `test_anomaly_finder` in `tests/test_api.py` → `anomaly.py` → `anomalies.test.ts` → `Anomalies.tsx`.

**Phase 19: Pit what-if lite**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `web/src/lib/pitwhatif.ts` | `driverStints()` (one driver's tyre sets), `pitLoss()` (typical cost of a stop: in-lap + out-lap minus two normal laps, median over the race), `raceCost()` (tyre time of a plan, closed-form sum of the wear line), `movePit()` (the plan with one stop on another lap), `whatIf()` (the Monte Carlo: `SIMS` = 400 runs, with another tyre if you choose one) and `finishPlace()` (adds the change to the real finish time and counts the cars in between; only cars on the same lap can swap) | degradation (wear lines) | Pit what-if page |
| `web/src/pages/PitWhatIf.tsx` | You choose the pit lap (slider, or a click on the chart) and the tyre fitted there. The page shows the estimated change in race time with its 80% range, the estimated finishing place, a sentence that explains why, and the best lap for that tyre. `/#/pit/<key>`, "Pit what-if" button on the replay page | data (`laps`, `stints`, `timeline`), pitwhatif, Chart | App |

**How it works, simply:** each tyre gets slower as it ages, by its wear line from the Tyre wear page (Phase 13). Move a stop from lap 24 to lap 17 and the first set is younger at the end and the second set older; adding up every lap's wear gives the change in race time. Only the two tyre sets next to the stop change, so only those are added up. **Monte Carlo (bootstrap):** the wear lines are only estimates, so we re-draw the race's clean laps at random 400 times (same count, with repeats allowed), re-fit the lines each time and redo the sum. The middle line is the median run; the band holds the middle 80 % of runs; "% of runs faster" says how sure the result is. The random numbers are seeded, so the page always shows the same result. **Why in the browser:** the laps and tyre stints are already exported for every race, so no new Python or export was needed. **Honest limits:** an estimate, not what would have happened. The stop itself costs the same in both plans, so it cancels (the measured stop cost is shown so you can judge an extra stop). Left out: traffic, safety cars, undercut and track position, tyre warm-up. In a wet race a switch between rain and dry tyres follows the weather, which the model does not know. The wear lines are straight lines fitted on all drivers, not this one car. **Study order:** `pitwhatif.test.ts` → `pitwhatif.ts` (`raceCost`, then `whatIf`) → `PitWhatIf.tsx`.

**Phase 20: AI race recap**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/recap.py` | `race_facts()` computes a race's facts with SQL (official podium with grid places, disqualified podium finishers, biggest climb, fastest lap, pit stops, safety cars, weather) as short sentences. `write_recap()` asks the LLM (Gemini with the key in `web/.dev.vars`, otherwise local Ollama) for a 4-6 sentence recap from those facts only; `bad_numbers()` lists every number in the draft (digits, plus words like "three" or "tenth") that is not in the facts; `bad_names()` does the same for names ("Kimi Alesi", "Haajar"). A failing draft is sent back with its mistakes, up to `TRIES` = 3; if all fail, the facts themselves are published | ask.py (`ollama_complete`), queries | cli (`hammer recaps`), app |
| `src/hammer/cli.py` (`recaps`) | `hammer recaps` writes `sessions/{key}/recap.json.gz` for every race that has none yet (`--force` = all again). 5 seconds or more per race | recap, export | you |
| `src/hammer/api/app.py` | `GET /sessions/{id}/recap` reads that file (an LLM is too slow to run on every page view) | export | website |
| `web/src/lib/recap.ts`, `web/src/pages/Recap.tsx` | The recap with every number highlighted, a badge saying whether an AI draft passed or the facts were used, and the facts list beside it. `/#/recap/<key>`, "Race recap" button on the replay page | data (`recap`) | App |

**Why this design:** LLMs write good sentences but invent numbers and names. So both come only from our data, and a plain program (not another LLM) checks every number and name the model wrote. **Why Gemini:** the small local model (`qwen3.5:2b`) kept misspelling drivers; Ollama is still the fallback without a key. Only public race facts are sent, and the recaps are written once and shipped as files. **Why official results:** the first car over the line is not always the winner (Russell was disqualified at Spa 2024), so `official_places()` in `queries.py` reads the official result; the race list, season page and recap all use it. **Honest limits:** the checker only asks "is this number somewhere in the facts?"; a real number used for the wrong thing ("1 pit stop in total" when 1 was the winner's count) or a wrong claim with no number ("led from the start") can slip through. That is why the page shows the facts next to the recap. **Study order:** `test_race_recap` in `tests/test_api.py` → `recap.py` (`bad_numbers`, then `write_recap`) → `Recap.tsx`.

**Ask the data on the public website (2026-12-23)**

The website's Ask page no longer needs Ollama. This is the trip of one question:

1. The browser sends the question to `POST /ask`, handled by `web/worker/index.ts`. This is the only server code of the site. It checks the request (our own site only, 300 letters at most, a limit per minute) and calls Google Gemini with the secret key.
2. Gemini gets `web/worker/prompt.ts` (our tables and rules) and answers with one SQL query and a short note. It never sees our data and never gives numbers.
3. The browser runs that SQL on `ask.db.gz` (`web/src/lib/askdb.worker.ts`, `sql.ts`): SQLite compiled for browsers, about 10 MB of data. If the SQL fails, the error goes back to Gemini once.

**Why this design:** the numbers come from our tables, so they cannot be invented. There is no database server to pay for or attack: the SQL runs on the visitor's own copy.

**Why official results:** our `fct_position` is the order on the road. Penalties and disqualifications come later (Spa 2024: Russell first on the road, Hamilton the winner). `src/hammer/api/askdb.py` therefore takes results, points and championship tables from Jolpica.

**Set it up:** get a key at aistudio.google.com, put `GEMINI_API_KEY=...` in `web/.dev.vars` (git-ignored) for your own computer, and run `npx wrangler secret put GEMINI_API_KEY` in `web/` for the live site. Change the models with `GEMINI_MODELS` (the second one steps in when the first is too busy) in `web/wrangler.jsonc`. Then `npm run dev` and `npm run check-ask`: 20 questions: known answers and tricks it must refuse.

**How it is protected:**

| Danger | Protection |
|---|---|
| Someone steals the key | It exists only as a Cloudflare secret and in the git-ignored `web/.dev.vars`. The browser only ever talks to our own `/ask`; Google's error texts stay in our private log |
| Someone uses up our quota | Only our own page may ask, 6 questions a minute per visitor, about 12 for everyone per Cloudflare location, 300 letters at most |
| Prompt injection (a "question" that gives the AI new orders) | Gemini has no key, no tools and no private data in its prompt. `check()` in `web/worker/index.ts` refuses any answer that is not one SELECT on our tables, and refusals use our own fixed text |
| Harmful SQL | It runs on the visitor's own copy, read-only, 500 rows and 20 seconds at most |
| Scripts in an answer | React shows every value as plain text, and the site's CSP header blocks foreign and inline scripts |

An answer is only ever shown to the person who asked, so a trick can never reach another visitor. No AI filter is perfect: a stubborn person may still get an odd table, but only on their own screen.

**What-if questions (2026-12-24)**

"What if Verstappen had not pitted in Abu Dhabi 2021?" has no answer in a table. The trip has three steps:

1. **Gemini names the moment:** season, race, two drivers, lap, and up to 3 extra searches for unusual questions (another points system, a whole season). It writes no answer yet.
2. **Our code works out the numbers** (`web/src/lib/whatif.ts`, in the browser): the gap and laps left, recent pace and where it leads, stops and what they cost, the safety car's laps, lapped cars between the two, the order if the race had ended there, and the championship with another finishing order. Each number becomes one plain sentence.
3. **Gemini writes the verdict** from those sentences only. `checkVerdict()` in `web/worker/index.ts` throws out every sentence with a number we did not give it.

**Overtaking odds:** the table `overtake_odds` (made in `askdb.py`) looks at every moment since 2018 when a car was less than 1 second behind another, and counts how often it was ahead one racing lap later, split by how much fresher its tyres were. Much fresher and new: 58%. About the same age: 9%.

**Limits:** it is an estimate. Other drivers would have reacted, and before 2018 there is no safety car or tyre data. The odds mix all circuits, and count passes for any reason.

**Europe:** Google allows only paid keys for apps offered in the EU/EEA, UK and Switzerland. So Ask is switched off there until you turn on billing for the key and set `PAID_KEY` to `true` in `web/wrangler.jsonc`.

**Honest limits:** no qualifying, sprint results, telemetry or gaps. Gemini can still misread a question, so the note and the SQL are shown.

**Phase 21: Ask the data (the local API's own version)**

| File | What it does | Uses | Used by |
|---|---|---|---|
| `src/hammer/api/ask.py` | Now picks the LLM by itself (`default_complete`): OpenRouter if `OPENROUTER_API_KEY` is set, otherwise local Ollama. The prompt has join hints and two worked examples (small models copy examples well). If the SQL is unsafe or fails in DuckDB, the error goes back to the model for one more try (`TRIES` = 2); if that fails too, the API answers 400 with the reason and the SQL | Ollama or OpenRouter, DuckDB | app |
| `web/src/lib/ask.ts`, `web/src/pages/Ask.tsx` | Now use Gemini, see the section above. The local API's `/ask` can still be called directly (docs at `http://127.0.0.1:8000/docs`) | `POST /ask` | App |

**Honest limits:** the local version needs `hammer serve` and Ollama. The default 2B model gets simple questions right but often writes SQL that answers a different question, so the SQL is always returned; set `OLLAMA_MODEL` or an OpenRouter key in `.env` for better SQL.

**New words:** **React component** (a function that returns a piece of page), **hook** (a React function starting with `use` that keeps state between redraws), **state** (a value that redraws the page when it changes), **canvas** (a drawing surface for pixels), **Tailwind class** (a short CSS name in the markup, e.g. `bg-pit` = dark background, `lg:` = only on large screens), **requestAnimationFrame** (the browser calls us before each screen refresh), **proxy** (the dev server forwards `/api` calls to Python).

**Honest limits:** car places on the map are estimates from lap timing (a car is drawn at "x% of its lap"), not real GPS. Until `hammer tracks` has run, the map is a schematic oval and says so.

### Phase 9 files (release: CI, Docker, lake copy, deploy)

| File | Purpose | Uses | Used by |
|---|---|---|---|
| `src/hammer/sync.py` | `hammer sync`: runs `rclone copy data/lake gdrive:hammer-time-lake`, which uploads only new or changed files to Google Drive. `copy` never deletes anything in Drive | rclone (remote "gdrive"), optional `HAMMER_DRIVE_TARGET` in `.env` | cli.py |
| `tests/test_sync.py` | Tests the rclone command is `copy` (never `sync`, which deletes) and that `--dry-run` is passed on | sync.py | pytest |
| `.github/workflows/ci.yml` | GitHub Actions: pytest (incl. Pandera rules) + `dbt parse`, Vitest + site build, Docker image build. Runs on every push | uv, npm, docker | GitHub |
| `Dockerfile`, `.dockerignore` | Recipe for an image that runs `hammer serve` (code only, no data) | uv image | compose.yaml, CI |
| `compose.yaml` | `docker compose up` = build + run the API on 127.0.0.1:8000 with `data/` attached read-only | Dockerfile | you |
| `web/package.json` → `deploy`, `web/wrangler.jsonc` | `npm run deploy` builds the site and uploads it to Cloudflare (static files on Workers, the newer form of Pages). Live at https://hammertime.alanchrist.workers.dev | wrangler, @cloudflare/vite-plugin | you |
| `.env.example` | Now also lists `HAMMER_DRIVE_TARGET` (optional) | – | sync.py |

**Study order for Phase 9:** `ci.yml` (three jobs) → `Dockerfile` (read the comments top to bottom) → `compose.yaml` → `sync.py` (`plan_uploads` first, then `run_sync`) → `test_sync.py`.

**New words:** **CI** (continuous integration: a robot runs the tests on every push), **GitHub Actions** (GitHub's CI), **Docker image** (a frozen box with Linux + Python + our code), **container** (a running image), **volume** (a folder on your computer attached inside a container), **rclone** (a free tool that copies files to cloud storage like Google Drive), **remote** (rclone's saved login for one cloud account, ours is called `gdrive`), **OAuth** ("Sign in with Google": you approve in the browser and the tool gets a token, never your password), **wrangler** (Cloudflare's command-line tool).

**Honest limits:** CI has no F1 data (git-ignored), so it checks dbt SQL compiles (`dbt parse`) while dbt's data tests run in `hammer build` on your laptop. The site is uploaded from your laptop (`npm run deploy`), not built by Cloudflare from GitHub, because the exported race data is not in git. R2 was dropped (it needs a card on file); the lake copy goes to Google Drive instead, with rclone. The Google Drive backup is postponed. On the public site the live (WebSocket) mode is off; it works only with `npm run dev` + `hammer serve`.

### Audit and redesign (shared pieces, security, look)

- **`web/src/lib/useData.ts`**: one hook every page uses to load its data. `useData(() => loadLaps(key), [key])` gives back `{ data, error }`. It ignores a reply that arrives after you have already moved to another race, so a slow old answer never overwrites the new one.
- **`web/src/components/ui.tsx`**: the shared page parts. `Page` (programme page number such as "P. 04", big title, controls, the Grand Prix name as a link back to the replay, heavy rule), `Panel` (a ruled block, no box), `Stat` (headline number), `Note` (footnote), `Status` (one "Loading…" or error line), `RaceMessage` (the race control message, e.g. "Safety car deployed"). `usePageNo()` turns the URL into the page number.
- **`web/src/index.css`**: the whole look, a race-day programme: black card, warm white ink `#f4f1ea`, one spot red `#e10600`; Big Shoulders for headlines, Geist for text with even-width digits; ruled lines instead of boxes; dashed underline (`est`) = an estimate; the `fold`/`unfold` classes draw the map's two creases and open it from the centre. Rules are in [`DESIGN.md`](../DESIGN.md).
- **`web/src/pages/Home.tsx`** (redesigned): the cover. Circuit name set down the left edge, the fold-out map replaying the newest race, the running order on the right, then one tab per round (click to put that race on the cover), the race index (winner, Grand Prix, laps), the sealed-race result and "How it is made". It joins the race at real speed (1x) at a random moment in the middle half of the race (`randomMoment()` in `replay.ts` skips safety cars), so the cars are spread out. "Watch this race" sits in an empty corner of the map: `freeCorner()` in `track.ts` checks where the track is and falls back to below the map.
- **`web/src/pages/NotFound.tsx`** (new): the 404 page. The build copies `index.html` to `404.html`, and Cloudflare serves it with a real 404 status for unknown addresses. `main.tsx` moves the path behind the `#`, so `/season` still opens the season page and `/abc` shows the 404 page.
- **`web/public/_headers`**: security headers for the public site (content security policy, no framing, no sniffing).
- **`src/hammer/api/ask.py`**: the AI's SQL now runs on a connection that cannot read files or change settings (`lock`), and file-reading functions are blocked by name too.
- **`src/hammer/api/app.py`**: only answers requests addressed to `localhost` (stops "DNS rebinding", where a web page tricks your browser into calling your local API). It also refuses the replay WebSocket and `/ask` when the browser says the caller is a page from another site (`from_local_page` reads the `Origin` header), so a site you visit cannot use your local API through your browser ("cross-site WebSocket hijacking"). The ten per-race routes are made in one loop.
- **[`docs/CODE_MAP.md`](CODE_MAP.md)**: every file, grouped in the order the data flows, each linked.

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
     Dagster UI ──► orchestration/definitions.py  (bronze_openf1 → silver_tables → gold_tables)
            └──► build.py ──► clean/silver.py (rules.py + checks.py) ──► data/lake/silver/*.parquet
                     └──► dbt (dbt/models/*.sql) ──► data/warehouse.duckdb (gold) ──► docs/results/phase4/data_quality.md
                                                        │
            ├──► model/features.py ◄────────────────────┘  ──► data/lake/gold/ml_features.parquet (+ table ml_features)
            ├──► model/walk_forward.py ──► lightgbm ──► data/mlflow.db (MLflow) + docs/results/phase5/walk_forward.md
            ├──► model/report.py (ablation via walk_forward) ──► docs/results/core_result.md + phase6/*.png
            └──► model/locked_test.py ──► bronze → silver → dbt → features → score once ──► phase6/locked_test.json → report.py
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
uv run hammer build             # Phase 4: silver + gold + quality summary (only new sessions are cleaned)
uv run hammer build --force     # re-clean every session and rebuild all of gold (after you change a rule)
uv run hammer features          # Phase 5: build ml_features and check the no-future rule
uv run hammer train             # Phase 5: tune once (if config/lgbm_params.json is missing), then walk forward B0/B1/M0/M1
uv run hammer report            # Phase 6: ablation (first time, ~20-30 min) + core_result.md with charts
uv run hammer report --no-ablation   # re-write the report from saved predictions only (seconds)
uv run hammer locked-test       # Phase 6 FINAL, ONCE: only after 2026-12-06 (Abu Dhabi). Refuses if a race has not run or if already opened
uv run hammer serve             # Phase 7: local API at http://127.0.0.1:8000/docs (Ctrl+C to stop)
uv run hammer export            # Phase 7: gzip JSON for every race into web/public/data/
uv run hammer recaps            # Phase 20: AI race recap per race with Gemini or local Ollama (skips ones already written)
uv run hammer tracks            # Phase 8: real circuit outlines from OpenF1 positions (no login; about 2 minutes the first time)
uv run hammer history           # races from 2000 to 2022 (about 280 MB, once); then build, tracks and export
cd web; npm install             # Phase 8: install the website's tools (once)
npm run dev                     # website at http://localhost:5173 (run `hammer export` first; `hammer serve` too for live mode)
npm test                        # website tests (Vitest)
npm run build                   # production build into web/dist/
npm run deploy                  # Phase 9: build + upload to Cloudflare (first time: `npx wrangler login`)
rclone config                   # Phase 9, once: n (new) -> name gdrive -> storage drive -> Enter for defaults -> sign in with Google in the browser
cd ..; uv run hammer sync --dry-run   # list lake files not yet in Google Drive
uv run hammer sync              # upload them to My Drive/hammer-time-lake
docker compose up --build       # Phase 9: API in Docker at http://127.0.0.1:8000/docs (Docker Desktop must be running)
uv run mlflow ui --backend-store-uri sqlite:///data/mlflow.db   # MLflow UI at http://localhost:5000 (Ctrl+C to stop)
uv run python -c "import duckdb; print(duckdb.connect('data/warehouse.duckdb', read_only=True).sql('select * from fct_lap limit 5'))"   # look at a gold table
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
| Change a cleaning rule | Edit the function in `clean/rules.py`, add or change its test in `test_rules.py`, run `uv run pytest`, then `uv run hammer build --force` |
| Add a column to a gold table | Change its `.sql` file AND add the column with its type to `schema.yml` (the contract), then run `uv run hammer build` |
| Add a gold table | Add `dbt/models/gold/<name>.sql`, add its columns (contract) and tests to `schema.yml`, add its name to `GOLD_TABLES` in `build.py`, run `uv run hammer build` |
| Add a dbt test | Add it under the table in `dbt/models/gold/schema.yml`; `severity: warn` reports without failing |
| Add a model feature | Add the column in `features.py` (as of the start of lap N!), add its name to `BASE_FEATURES` or `STYLE_FEATURES`, add a proof column to `check_no_future` if it uses a new time, run `uv run pytest tests/test_features.py`. Write it in question.md "Changes" first |
| Try other LightGBM settings | **Don't** after Phase 5: the settings are frozen. Before tuning: edit `GRID` in `walk_forward.py` and run `hammer train --retune` |
| Look at the runs | `uv run mlflow ui --backend-store-uri sqlite:///data/mlflow.db`, open the experiment `driver-dna-walk-forward`, tick runs and press Compare |
| Add a failure cause | Add a `.when(...)` line in `causes()` in `report.py` (order matters: the first match wins), add a case to `test_causes_first_rule_wins`, run `hammer report --no-ablation` |
| Re-run the locked test | **You can't, on purpose.** It is a one-time test. If it crashed before scoring (e.g. OpenF1 had no data yet), it saved nothing and can be run again |
| Add a library | `uv add <name>`, then add a comment in `pyproject.toml` saying what it is for |
| Undo my experiments | `git checkout -- <file>` (one file) or `git stash` (all changes, saved for later) |

**Never:** edit `config/locked_races.toml` or `uv.lock` by hand, or remove the rate-limit wait in `openf1.py`, or ingest the locked rounds before Phase 6 (`include_locked=True` is for Phase 6 only), or edit `config/lgbm_params.json` by hand.

---

## 6. How to debug (find and fix a problem)

1. **Read the whole error message, bottom line first.** Python prints a "traceback": the last line says what went wrong, the lines above say where (file and line number), newest call at the bottom. The website prints errors in the browser console: press F12, open **Console**.
2. **Make it happen again with the smallest input.** One race (`hammer ingest 2025 1`), one page, one test. A problem you can repeat is half solved.
3. **Find the test that covers it.** Run just that file: `uv run pytest tests/test_api.py -q` or `npx vitest run src/lib/battles.test.ts` (inside `web/`). Add `-x` to stop at the first failure.
4. **Look at the data at each step.** Data flows bronze -> silver -> gold -> API/export -> website. Check where it first looks wrong:
   - bronze/silver: `uv run python -c "import polars as pl; print(pl.read_parquet('data/lake/silver/laps/**/*.parquet').head())"`
   - gold: the `duckdb` one-liner in section 3.
   - API: run `uv run hammer serve` and open http://127.0.0.1:8000/docs, then press **Try it out** on any endpoint.
   - website: F12 -> **Network** shows every data file the page loaded and its status (404 = the file was never exported).
5. **Print or pause.** Python: add `print(x)` or `breakpoint()` (stops there; type a variable name to see it, `c` to continue). Website: add `console.log(x)` or `debugger` (stops in the browser's F12 tools).
6. **Write a test for the bug, then fix it.** The test fails first and passes after the fix, so the bug cannot come back unnoticed.
7. **Undo freely.** `git diff` shows what you changed; `git checkout -- <file>` puts a file back.

**Common problems:**

| You see | Why | Fix |
|---|---|---|
| `429 Too Many Requests` | OpenF1's rate limit | Wait a minute; `openf1.py` already waits between calls, never remove that |
| The website says "Could not load …" | The data files are missing | Run `uv run hammer export`, then reload |
| `IO Error: Could not set lock on file "warehouse.duckdb"` | Another program has the database open (a running `hammer serve`, Dagster or a long job) | Stop it (Ctrl+C), then try again |
| Ask or recaps fail with a connection error | Ollama is not running | Start the Ollama app, or `ollama serve` |
| `npm run deploy` asks you to log in | Cloudflare login expired | `npx wrangler login` (in `web/`) |
| A test fails after you changed a rule | The test describes the old rule | Decide which is right; change the code or the test, never both blindly |

---

## 7. Adding new races (the weekly update)

`uv run hammer update` does the whole chain: it downloads any finished sessions of this season and last season that are not on disk yet, rebuilds the gold tables, exports the website files, writes AI recaps (skipped if neither Gemini nor Ollama answers), uploads the site to Cloudflare and backs the lake up to Google Drive (skipped if rclone is not set up). With nothing new it stops at once. A new season is picked up by itself, because `SEASONS` in `config.py` runs up to the current year.

**It runs by itself** every Monday at 09:00 through Windows Task Scheduler (task name `HammerTime weekly update`), which runs [`scripts/weekly_update.ps1`](../scripts/weekly_update.ps1). Each run writes a log to `data/logs/update-<date>.log`. Your PC must be on and you must be logged in; if it was off, the task runs at the next chance.

```powershell
uv run hammer update               # run it now
uv run hammer update --no-deploy   # update the data but do not upload the site
Get-ScheduledTask -TaskName "HammerTime weekly update"          # check the task exists
Start-ScheduledTask -TaskName "HammerTime weekly update"        # run the task now
Unregister-ScheduledTask -TaskName "HammerTime weekly update" -Confirm:$false   # remove it
```

**What it does not do:** it does not retrain the model or change the core result. Those are frozen after the locked test, so that the published score stays honest.

