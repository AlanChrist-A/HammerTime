# Code map

Every source file, grouped in the order the data flows: **download → clean → model → API/files → website**. Click a name to open it on GitHub. The one-line description is the `WHAT:` comment at the top of the file.

**How to follow one feature end to end** (example: Pit what-if):

1. The page [`PitWhatIf.tsx`](../web/src/pages/PitWhatIf.tsx) draws the chart.
2. It calls the maths in [`pitwhatif.ts`](../web/src/lib/pitwhatif.ts), tested by [`pitwhatif.test.ts`](../web/src/lib/pitwhatif.test.ts).
3. It loads data with [`data.ts`](../web/src/lib/data.ts) (`laps`, `stints`): from the local API, or from the exported files.
4. The API ([`app.py`](../src/hammer/api/app.py)) and the exporter ([`export.py`](../src/hammer/api/export.py)) both call the same SQL in [`queries.py`](../src/hammer/api/queries.py).
5. That SQL reads the gold tables built by [`dbt/models/gold`](../dbt/models/gold/) from the cleaned data.

Every page works this way: **page → lib (maths) → data.ts → queries.py → gold tables**.

## 1. Get the data

| File | What it does |
|---|---|
| [`src/hammer/cli.py`](../src/hammer/cli.py) | the `hammer` command-line tool. Each command is one short word you type in a terminal. |
| [`src/hammer/config.py`](../src/hammer/config.py) | one place for every folder path and project-wide setting. |
| [`src/hammer/ingest/bronze.py`](../src/hammer/ingest/bronze.py) | downloads every Race, Qualifying and Sprint session from OpenF1 and saves each raw table as a Parquet file (the "bronze" layer). |
| [`src/hammer/ingest/history.py`](../src/hammer/ingest/history.py) | downloads the races from before OpenF1 (2000 to 2022) and gives each one the same bronze "done" marker as a modern race. |
| [`src/hammer/locked.py`](../src/hammer/locked.py) | picks the last 6 races of 2026 and writes them to config/locked_races.toml. |
| [`src/hammer/orchestration/definitions.py`](../src/hammer/orchestration/definitions.py) | tells Dagster which data "assets" this project builds. An asset is a named piece of data Dagster knows how to make. |
| [`src/hammer/sources/openf1.py`](../src/hammer/sources/openf1.py) | a small, polite client for the OpenF1 web API (https://openf1.org), our main data source. |

## 2. Clean it (bronze → silver → gold)

| File | What it does |
|---|---|
| [`dbt/models/gold/dim_driver.sql`](../dbt/models/gold/dim_driver.sql) | one row per driver per season, with the team they drove for in their LAST session of that season. |
| [`dbt/models/gold/dim_event.sql`](../dbt/models/gold/dim_event.sql) | one row per race weekend we ingested (an "event", called a "meeting" by OpenF1), with its name and circuit. |
| [`dbt/models/gold/dim_session.sql`](../dbt/models/gold/dim_session.sql) | one row per ingested session (Race, Qualifying or Sprint), with its round, circuit, times and measured track length. |
| [`dbt/models/gold/fct_corner.sql`](../dbt/models/gold/fct_corner.sql) | one row per session x driver x lap x corner: minimum speed, braking point and full-throttle point. |
| [`dbt/models/gold/fct_lap.sql`](../dbt/models/gold/fct_lap.sql) | one row per session x driver x lap, with tyre, track-status and quality flags, and the is_clean flag from docs/results/question.md. |
| [`dbt/models/gold/fct_lap_style.sql`](../dbt/models/gold/fct_lap_style.sql) | one row per session x driver x timed lap with the six driving-style ("DNA") measurements from docs/results/question.md section 4. |
| [`dbt/models/gold/fct_position.sql`](../dbt/models/gold/fct_position.sql) | one row per change of race position (OpenF1 sends a row only when a car's position changes). |
| [`dbt/models/gold/fct_stint.sql`](../dbt/models/gold/fct_stint.sql) | one row per session x driver x tyre stint. |
| [`dbt/models/gold/fct_telemetry_dist.sql`](../dbt/models/gold/fct_telemetry_dist.sql) | telemetry every 10 m of every timed lap (aligned by distance, see clean/rules.py). Tens of millions of rows. |
| [`dbt/models/gold/fct_race_event.sql`](../dbt/models/gold/fct_race_event.sql) | one row per blue flag, black and white flag, restart after a red flag, or other news, from race control's messages. |
| [`dbt/models/gold/fct_track_status.sql`](../dbt/models/gold/fct_track_status.sql) | one row per yellow, double yellow, safety car (SC), virtual safety car (VSC) or red-flag period. |
| [`dbt/models/gold/fct_weather.sql`](../dbt/models/gold/fct_weather.sql) | one row per session x minute, averaged from the weather readings in that minute. |
| [`dbt/tests/no_missing_sessions.sql`](../dbt/tests/no_missing_sessions.sql) | the freshness check: finished sessions in the season calendar that are not in our data. |
| [`dbt/models/staging/stg_corners.sql`](../dbt/models/staging/stg_corners.sql) | the silver "corners" table, as dbt sees it. Gold models use ref('stg_corners') instead of reading files directly |
| [`dbt/models/staging/stg_drivers.sql`](../dbt/models/staging/stg_drivers.sql) | the silver "drivers" table, as dbt sees it. Gold models use ref('stg_drivers') instead of reading files directly |
| [`dbt/models/staging/stg_intervals.sql`](../dbt/models/staging/stg_intervals.sql) | the silver "intervals" table, as dbt sees it. Gold models use ref('stg_intervals') instead of reading files directly |
| [`dbt/models/staging/stg_laps.sql`](../dbt/models/staging/stg_laps.sql) | the silver "laps" table, as dbt sees it. Gold models use ref('stg_laps') instead of reading files directly |
| [`dbt/models/staging/stg_meetings.sql`](../dbt/models/staging/stg_meetings.sql) | the silver season calendar "meetings" (one file per season). The hive "season" column duplicates "year", so it is dropped. |
| [`dbt/models/staging/stg_pit.sql`](../dbt/models/staging/stg_pit.sql) | the silver "pit" table, as dbt sees it. Gold models use ref('stg_pit') instead of reading files directly |
| [`dbt/models/staging/stg_position.sql`](../dbt/models/staging/stg_position.sql) | the silver "position" table, as dbt sees it. Gold models use ref('stg_position') instead of reading files directly |
| [`dbt/models/staging/stg_session_index.sql`](../dbt/models/staging/stg_session_index.sql) | the silver "session_index" table, as dbt sees it. Gold models use ref('stg_session_index') instead of reading files directly |
| [`dbt/models/staging/stg_session_result.sql`](../dbt/models/staging/stg_session_result.sql) | the silver "session_result" table, as dbt sees it. Gold models use ref('stg_session_result') instead of reading files directly |
| [`dbt/models/staging/stg_sessions.sql`](../dbt/models/staging/stg_sessions.sql) | the silver season calendar "sessions" (one file per season). The hive "season" column duplicates "year", so it is dropped. |
| [`dbt/models/staging/stg_stints.sql`](../dbt/models/staging/stg_stints.sql) | the silver "stints" table, as dbt sees it. Gold models use ref('stg_stints') instead of reading files directly |
| [`dbt/models/staging/stg_telemetry_dist.sql`](../dbt/models/staging/stg_telemetry_dist.sql) | the silver "telemetry_dist" table, as dbt sees it. Gold models use ref('stg_telemetry_dist') instead of reading files directly |
| [`dbt/models/staging/stg_race_event.sql`](../dbt/models/staging/stg_race_event.sql) | silver race events (blue flags, black and white flags, restarts), as dbt sees them. |
| [`dbt/models/staging/stg_track_status.sql`](../dbt/models/staging/stg_track_status.sql) | silver track-status periods. "start" and "end" are renamed because END is a reserved SQL word. |
| [`dbt/models/staging/stg_weather.sql`](../dbt/models/staging/stg_weather.sql) | the silver "weather" table, as dbt sees it. Gold models use ref('stg_weather') instead of reading files directly |
| [`src/hammer/build.py`](../src/hammer/build.py) | `hammer build` in one function: bronze -> silver (Polars + Pandera), then silver -> gold (dbt + DuckDB) |
| [`src/hammer/clean/checks.py`](../src/hammer/clean/checks.py) | the data-quality rules every silver table must pass, written with Pandera (a library that checks tables). |
| [`src/hammer/clean/rules.py`](../src/hammer/clean/rules.py) | the cleaning rules that turn raw bronze tables into tidy silver tables. Every function here is "pure": |
| [`src/hammer/clean/silver.py`](../src/hammer/clean/silver.py) | builds the silver layer: for each session already in bronze, reads its raw tables, cleans them (rules.py) |
| [`src/hammer/clean/history.py`](../src/hammer/clean/history.py) | turns the 2000-2022 downloads into the same silver tables a modern race has. |

## 3. Explore and test the idea (Phase 1)

| File | What it does |
|---|---|
| [`src/hammer/explore/compare_chart.py`](../src/hammer/explore/compare_chart.py) | draws one chart comparing the fastest laps of two drivers in one session: |
| [`src/hammer/explore/confirm_test.py`](../src/hammer/explore/confirm_test.py) | the Phase 1 confirmation test (pre-registration 2). On three unseen tracks it sets a "normal |
| [`src/hammer/explore/noise_test.py`](../src/hammer/explore/noise_test.py) | the Phase 1 K4 Energy noise test. It looks for "clipping" (the car slowing down while the |
| [`src/hammer/explore/session_probe.py`](../src/hammer/explore/session_probe.py) | downloads one F1 session from OpenF1 and measures what the data really looks like: |

## 4. The machine-learning core (Phases 5-6)

| File | What it does |
|---|---|
| [`src/hammer/model/features.py`](../src/hammer/model/features.py) | builds `ml_features`: one row per prediction in docs/results/question.md. A prediction pairs a driver's LAST clean lap (L) |
| [`src/hammer/model/locked_test.py`](../src/hammer/model/locked_test.py) | `hammer locked-test`: opens the 6 locked weekends (config/locked_races.toml) ONCE and scores the frozen models on them. |
| [`src/hammer/model/report.py`](../src/hammer/model/report.py) | the Phase 6 evaluation report (docs/results/question.md section 10): error with 95 % ranges, the style gain split by |
| [`src/hammer/model/walk_forward.py`](../src/hammer/model/walk_forward.py) | the Phase 5 model ladder from docs/results/question.md section 5, tested walk-forward race by race: |

## 5. The API and the exported files

| File | What it does |
|---|---|
| [`src/hammer/api/anomaly.py`](../src/hammer/api/anomaly.py) | the lap anomaly finder (Phase 18). An Isolation Forest looks at every racing lap of one race and flags the few |
| [`src/hammer/api/app.py`](../src/hammer/api/app.py) | the local web API. Each function below is one URL; FastAPI turns its return value into JSON. |
| [`src/hammer/api/ask.py`](../src/hammer/api/ask.py) | "Ask the data" of the local API (Ollama or OpenRouter). The website uses `web/worker/` instead. |
| [`src/hammer/api/askdb.py`](../src/hammer/api/askdb.py) | makes `ask.db.gz`, the small database behind the Ask page, with the official results (`hammer askdb`). |
| [`src/hammer/api/export.py`](../src/hammer/api/export.py) | writes the static JSON files for the public website, gzip-compressed (.json.gz), for every RACE session. |
| [`src/hammer/api/queries.py`](../src/hammer/api/queries.py) | every read the API and the exporter make on the gold tables. Each function takes a DuckDB connection and returns |
| [`src/hammer/api/recap.py`](../src/hammer/api/recap.py) | "AI race recap" (Phase 20). We compute the facts of a race with SQL, an LLM (Gemini, or local Ollama without a key) writes a short recap from those |
| [`src/hammer/api/clock.py`](../src/hammer/api/clock.py) | repairs small holes in the lap times before the replay uses them, and finds where the sector lines are on the lap. |
| [`src/hammer/api/moments.py`](../src/hammer/api/moments.py) | the key moments of a race in words: lead changes, retirements, safety cars, race control's decisions and famous stories. |
| [`src/hammer/api/replay.py`](../src/hammer/api/replay.py) | the race replay. FileReplaySource turns a race's timeline (laps, position changes, flags) into "frames": where every |
| [`src/hammer/api/track.py`](../src/hammer/api/track.py) | circuit outlines for the website's track map. OpenF1 gives the x/y position of one car on the race's fastest clean lap; |
| [`src/hammer/sync.py`](../src/hammer/sync.py) | `hammer sync` copies the data lake (data/lake: bronze, silver, gold, tracks) to your Google Drive with rclone. |

## 6. The website: pages (what you see)

| File | What it does |
|---|---|
| [`web/src/App.tsx`](../web/src/App.tsx) | the site frame: top bar and every page. HashRouter puts the page in the URL after "#", e.g. /#/replay/9590 |
| [`web/src/components/TrackMap.tsx`](../web/src/components/TrackMap.tsx) | draws the circuit and every car on a <canvas>. Cars sit at their lap progress along the outline (an estimate). |
| [`web/src/components/Chart.tsx`](../web/src/components/Chart.tsx) | the frame around every SVG chart: shows the exact values of the nearest point on hover, touch or arrow keys |
| [`web/src/components/ui.tsx`](../web/src/components/ui.tsx) | the small building blocks every page shares: page header, panel, headline number, footnote, loading/error line. |
| [`web/src/main.tsx`](../web/src/main.tsx) | the entry point. Puts the App on the page inside the <div id="root"> of index.html. |
| [`web/src/pages/Anomalies.tsx`](../web/src/pages/Anomalies.tsx) | Lap anomaly finder page (Phase 18). A dot chart (lap across, driver down; red = more unusual) and a table of the |
| [`web/src/pages/Ask.tsx`](../web/src/pages/Ask.tsx) | Ask the data page. Type a question; Gemini writes one SQL query, this browser runs it on our own race data. |
| [`web/src/pages/Battles.tsx`](../web/src/pages/Battles.tsx) | Battle detector page (Phase 15). A timeline with one row per battle (two cars within 1 s at the line for several |
| [`web/src/pages/Compare.tsx`](../web/src/pages/Compare.tsx) | Driver compare (Phase 10). Pick two drivers; see both fastest laps' speed, and the time gap along the lap. |
| [`web/src/pages/CoreResult.tsx`](../web/src/pages/CoreResult.tsx) | the core ML result (Phase 6 report): how well each model predicts next-lap time, and whether adding |
| [`web/src/pages/Corners.tsx`](../web/src/pages/Corners.tsx) | Corner analysis (Phase 11). Pick a driver; the map colours each corner by how much apex speed they lost |
| [`web/src/pages/Degradation.tsx`](../web/src/pages/Degradation.tsx) | Tyre degradation page (Phase 13). Every clean lap as a dot: tyre age (x) vs fuel-corrected time against the |
| [`web/src/pages/Home.tsx`](../web/src/pages/Home.tsx) | the home page. The latest race plays at real speed from a random moment, with its circuit name, running order and round tabs on one screen |
| [`web/src/pages/Ideal.tsx`](../web/src/pages/Ideal.tsx) | Ideal lap builder (Phase 12). Each driver's best sector 1 + best sector 2 + best sector 3 is the lap they |
| [`web/src/pages/PitWhatIf.tsx`](../web/src/pages/PitWhatIf.tsx) | Pit what-if page (Phase 19). Choose the pit lap and the tyre; it estimates the race time and finishing place |
| [`web/src/pages/NotFound.tsx`](../web/src/pages/NotFound.tsx) | the 404 page for any address that is not a page |
| [`web/src/pages/Recap.tsx`](../web/src/pages/Recap.tsx) | AI race recap page (Phase 20). Shows the recap an AI model wrote from computed facts, with every number |
| [`web/src/pages/Replay.tsx`](../web/src/pages/Replay.tsx) | one race replay: track map on black, timing tower, play/pause/speed/seek controls, and links to every analysis. |
| [`web/src/pages/Season.tsx`](../web/src/pages/Season.tsx) | Season dashboard (Phase 17). Team pace trend (one line per team, race by race), driver form table |
| [`web/src/pages/Weather.tsx`](../web/src/pages/Weather.tsx) | Weather & track evolution page (Phase 16). Top chart: track and air temperature lap by lap, rain laps shaded blue. |

## 7. The website: logic (the maths, no drawing)

| File | What it does |
|---|---|
| [`web/src/lib/anomalies.ts`](../web/src/lib/anomalies.ts) | the row shape of the lap anomaly finder (Phase 18) and two small helpers for the page. |
| [`web/src/lib/ask.ts`](../web/src/lib/ask.ts) | the Ask page's logic: question -> SQL (through the Worker) -> rows, with one retry if the SQL fails. A "what if" goes: race, drivers and lap -> our numbers -> verdict. |
| [`web/src/lib/askdb.worker.ts`](../web/src/lib/askdb.worker.ts) | downloads the Ask database and runs the SQL in a second browser thread, so the page never freezes. |
| [`web/src/lib/sql.ts`](../web/src/lib/sql.ts) | runs one read-only query, at most 500 rows (tests: `sql.test.ts`). |
| [`web/src/lib/whatif.ts`](../web/src/lib/whatif.ts) | works out the numbers behind any "what if": gaps, pace, tyres, stops, safety cars, traffic, overtaking odds, championship points (tests: `whatif.test.ts`). |
| [`web/worker/index.ts`](../web/worker/index.ts) | the only server code of the site: POST /ask, which calls Gemini with the secret key (tests: `index.test.ts`). |
| [`web/worker/prompt.ts`](../web/worker/prompt.ts) | the instructions Gemini gets: the tables, the rules and two examples. |
| [`web/scripts/check-ask.ts`](../web/scripts/check-ask.ts) | asks the real Gemini 30 questions: known answers, what-ifs and tricks it must refuse and checks each one (`npm run check-ask`). |
| [`web/src/lib/battles.ts`](../web/src/lib/battles.ts) | Battle detector (Phase 15). Turns the per-lap "close pair" rows (car crossed the line < 1 s behind the car ahead) |
| [`web/src/lib/compare.ts`](../web/src/lib/compare.ts) | the maths for the Driver compare page (Phase 10): where along the lap one driver gains or loses time. |
| [`web/src/lib/corners.ts`](../web/src/lib/corners.ts) | the maths for the Corner analysis page (Phase 11): how one driver compares with the best driver at each corner. |
| [`web/src/lib/data.ts`](../web/src/lib/data.ts) | loads data for the pages. If the local API (`hammer serve`) is running it asks the API; |
| [`web/src/lib/degradation.ts`](../web/src/lib/degradation.ts) | the maths for the Tyre degradation page (Phase 13): fuel-corrected lap times vs tyre age |
| [`web/src/lib/flags.ts`](../web/src/lib/flags.ts) | turns marshal sectors into turns: which part of the lap a yellow flag covers, and the words for each flag. |
| [`web/src/lib/ideal.ts`](../web/src/lib/ideal.ts) | the maths for the Ideal lap page (Phase 12): best sectors added up, per driver and for the whole field. |
| [`web/src/lib/pitwhatif.ts`](../web/src/lib/pitwhatif.ts) | the maths for the Pit what-if page (Phase 19): "what if this driver had pitted on a different lap?" |
| [`web/src/lib/recap.ts`](../web/src/lib/recap.ts) | the row shape and a small helper for the AI race recap page (Phase 20). |
| [`web/src/lib/moments.ts`](../web/src/lib/moments.ts) | picks the key moment to show on the replay right now. |
| [`web/src/lib/replay.ts`](../web/src/lib/replay.ts) | the race replay in the browser. A TypeScript copy of api/replay.py: ReplaySource says where every car is at |
| [`web/src/lib/season.ts`](../web/src/lib/season.ts) | the maths of the Season dashboard (Phase 17). Input = one row per driver per race (from /seasons/{y}/pace). |
| [`web/src/lib/tower.ts`](../web/src/lib/tower.ts) | the extra timing-tower columns of the replay (Phase 14): gap to the leader, interval to the car ahead |
| [`web/src/lib/labels.ts`](../web/src/lib/labels.ts) | decides where each driver's name sits beside their dot on the map. |
| [`web/src/lib/track.ts`](../web/src/lib/track.ts) | turns a car's lap progress (0-1) into an x/y point on the circuit outline. |
| [`web/src/lib/types.ts`](../web/src/lib/types.ts) | the shapes of the data the API and the exported files send. Names match the Python side (api/queries.py). |
| [`web/src/lib/useData.ts`](../web/src/lib/useData.ts) | one hook every page uses to load its data: const { data, error } = useData(() => laps(key), [key]). |
| [`web/src/lib/usePlayer.ts`](../web/src/lib/usePlayer.ts) | a React "hook" that runs a replay and gives the page the current frame plus play/pause/speed/seek buttons. |
| [`web/src/lib/weather.ts`](../web/src/lib/weather.ts) | Weather & track evolution (Phase 16). Puts the weather (one reading a minute) on each lap of the race, and |

## 8. Tests

| File | What it does |
|---|---|
| [`tests/test_api.py`](../tests/test_api.py) | tests for Phase 7: every API endpoint, the replay clock (including an 8x WebSocket replay), the /ask SQL guard |
| [`tests/test_bronze.py`](../tests/test_bronze.py) | tests for ingest/bronze.py with a fake OpenF1 (no internet) and a temporary lake folder. |
| [`tests/test_history.py`](../tests/test_history.py) | tests for the races before 2023, on a tiny made-up race. |
| [`tests/test_build.py`](../tests/test_build.py) | tests for the incremental gold build (build.py + dbt/models/gold/fct_lap_style.sql) and the published dbt docs. |
| [`tests/test_confirm_test.py`](../tests/test_confirm_test.py) | tests for explore/confirm_test.py on made-up lap tables, so no internet is needed. |
| [`tests/test_features.py`](../tests/test_features.py) | tests for model/features.py: lap pairs, and the NO-FUTURE rule from docs/results/question.md section 4. |
| [`tests/test_locked.py`](../tests/test_locked.py) | tests for locked.py, the code that picks and writes the final-test races. |
| [`tests/test_measurements.py`](../tests/test_measurements.py) | tests for the small measuring functions in explore/session_probe.py and explore/compare_chart.py. |
| [`tests/test_noise_test.py`](../tests/test_noise_test.py) | tests for explore/noise_test.py, using small made-up telemetry so no internet is needed. |
| [`tests/test_report.py`](../tests/test_report.py) | tests for Phase 6: the ablation groups, the failure-cause rules, and the locked-test guard |
| [`tests/test_rules.py`](../tests/test_rules.py) | tests for clean/rules.py and clean/checks.py on tiny made-up tables with answers we can work out by hand. |
| [`tests/test_askdb.py`](../tests/test_askdb.py) | tests for the small database behind the Ask page (api/askdb.py). |
| [`tests/test_update.py`](../tests/test_update.py) | tests for the weekly `hammer update` command: the order of its steps, and what happens when one fails. |
| [`tests/test_sync.py`](../tests/test_sync.py) | tests for `hammer sync` (Phase 9): the rclone command is safe (copy, never sync/delete) and --dry-run is passed on. |
| [`tests/test_walk_forward.py`](../tests/test_walk_forward.py) | tests for model/walk_forward.py on tiny made-up tables: the B1 baseline, the bootstrap gain, and that training |
| [`web/src/lib/anomalies.test.ts`](../web/src/lib/anomalies.test.ts) | Tests for the lap anomaly helpers. |
| [`web/src/lib/battles.test.ts`](../web/src/lib/battles.test.ts) | Tests for the battle detector with a tiny fake race: BBB follows AAA closely, then passes on lap 5. |
| [`web/src/lib/compare.test.ts`](../web/src/lib/compare.test.ts) | tests for compare.ts (the time gap between two drivers along a lap). |
| [`web/src/lib/corners.test.ts`](../web/src/lib/corners.test.ts) | tests for corners.ts (one driver vs the best driver at each corner). |
| [`web/src/lib/degradation.test.ts`](../web/src/lib/degradation.test.ts) | tests for degradation.ts (fuel-corrected lap times and wear lines). |
| [`web/src/lib/flags.test.ts`](../web/src/lib/flags.test.ts) | tests for flags.ts (marshal sectors to turns, and the message on screen). |
| [`web/src/lib/ideal.test.ts`](../web/src/lib/ideal.test.ts) | tests for ideal.ts (best sectors added up). |
| [`web/src/lib/pitwhatif.test.ts`](../web/src/lib/pitwhatif.test.ts) | Tests for the pit what-if maths. |
| [`web/src/components/Chart.test.ts`](../web/src/components/Chart.test.ts) | Tests for finding the chart point nearest to the mouse. |
| [`web/src/lib/recap.test.ts`](../web/src/lib/recap.test.ts) | Tests for the recap and ask helpers. |
| [`web/src/lib/replay.test.ts`](../web/src/lib/replay.test.ts) | tests for the browser replay. Same made-up race as tests/test_api.py, so Python and TypeScript must agree. |
| [`web/src/lib/season.test.ts`](../web/src/lib/season.test.ts) | Tests for the Season dashboard maths with a tiny made-up season. |
| [`web/src/lib/tower.test.ts`](../web/src/lib/tower.test.ts) | tests for tower.ts (gaps, tyre age and pit stops in the timing tower). |
| [`web/src/lib/labels.test.ts`](../web/src/lib/labels.test.ts) | tests for the names beside the dots: they must not flicker, jump or cover each other. |
| [`web/src/lib/track.test.ts`](../web/src/lib/track.test.ts) | tests for track.ts (progress -> map point) and data.ts's file reader. |
| [`web/src/lib/weather.test.ts`](../web/src/lib/weather.test.ts) | Tests for weather & track evolution with a tiny fake race. |
