# Hammer Time: Implementation Plan

**Status:** locked 2026-11-29. Core Phases 0-9 done (locked test opened 2026-12-14); extras 10-21 done.
**Rules:** follow [BUILD_RULES.md](BUILD_RULES.md). Every code file gets simple comments on nearly every line.
**Order [Decided]:** core first, then the extras one per phase, then AWS, then demo. You can stop after any phase and still have a finished project.
**Pace:** you manage the timeline. Each phase ends with a "✅ Done when" check.

## Build order at a glance

| # | Phase | Part |
|---|---|---|
| 0 | Setup, data check, locked races | Core |
| 1 | K4 Energy noise test (kill-shot) | Core |
| 2 | Lock the one question | Core |
| 3 | Ingest to bronze (Dagster) | Core |
| 4 | Silver and gold (Polars, Pandera, dbt) | Core |
| 5 | Baseline, model, MLflow, walk-forward | Core |
| 6 | Evaluation report + open locked test once | Core |
| 7 | FastAPI + replay clock + static export | Core |
| 8 | Website base: shell, track map, replay, core result | Core |
| 9 | Hardening: CI, Docker, R2 + Drive sync, Cloudflare deploy | Core |
| 10 | Driver compare | Extra |
| 11 | Corner analysis | Extra |
| 12 | Ideal lap builder | Extra |
| 13 | Tyre degradation view | Extra |
| 14 | Race replay leaderboard (full) | Extra |
| 15 | Battle detector | Extra |
| 16 | Weather & track evolution | Extra |
| 17 | Season dashboard | Extra |
| 18 | Lap anomaly finder | Extra |
| 19 | Pit what-if lite | Extra |
| 20 | AI race recap | Extra |
| 21 | Ask the data | Extra |
| 22 | Short AWS run (S3 + Athena + Terraform) | Cloud |
| 23 | Demo video + interview pack | Finish |

---

## Phase 0: Setup, data check, locked races
**Terms:** **uv** (installs Python packages and locks exact versions), **telemetry** (speed, throttle, brake, gear and position readings), **data dictionary** (a list explaining every column).

**Tasks:** set up the repo skeleton, uv with Python 3.12 and an empty `hammer` CLI. Load one 2024 race and one 2026 race (FastF1 first; switched to OpenF1, see ADR 0006). Measure the real sample rate, speed resolution, disk size per session and RAM per session. Read the OpenF1 and F1 data terms, and write down what we may publish. Write `config/locked_races.toml` with the last 6 rounds of 2026.

**✅ Done when:** one chart compares two drivers on one lap, the data dictionary, size and RAM numbers and data terms are written down, and the locked races file is committed.

## Phase 1: K4 Energy noise test (kill-shot) ✅ (2026-11-30: FAIL, ADR 0007)
**Terms:** **noise** (random error in readings), **clipping** (speed stops rising at full throttle because electric power falls).

**Tasks:** pick one published clipping observation and rebuild the speed-vs-distance trace. Measure power noise on steady straights. Pass/fail is fixed before looking: the signature must be **≥ 3x the noise on ≥ 3 laps**, and absent where it should be absent. The rough noise estimate is about ±70 kW per raw sample, so any smoothing must be justified.

**✅ Done when:** a one-page note in `docs/results/` says pass or fail, with charts, and an ADR records it.

## Phase 2: Lock the one question ✅ (2026-11-30: Driver DNA, see docs/results/question.md)
**Tasks:** Pass → Energy Story. Fail → Driver DNA. Write the question, success metric, baseline, walk-forward plan and what we will never claim.

**✅ Done when:** `docs/results/question.md` is committed **before** any modelling.

## Phase 3: Ingest to bronze ✅ (2026-12-01: 198 sessions ingested, 454 MB of Parquet; 2026 rounds 18-23 skipped as locked. OpenF1 has no `laps` for 2025 round 17 Qualifying, even after a re-download; Qualifying is not used by the core question)
**Terms:** **idempotent** (running twice changes nothing), **Dagster asset** (a named piece of data Dagster knows how to build), **partition** (one folder per season/round/session).

**Tasks:** Dagster assets download (from OpenF1) Race, Qualifying and Sprint sessions for 2023-2026 one at a time and save raw tables to bronze Parquet. Delete the OpenF1 JSON cache after each session. Add `hammer ingest <season> [round]`. Decided by question cards: Dagster now (one partition per season), `location` left out, locked weekends skipped until Phase 6.

**✅ Done when:** one command ingests a season, a second run adds no rows, the Dagster UI shows the assets, and tests pass.

## Phase 4: Silver and gold ✅ (2026-12-02: 198 sessions cleaned, 10 gold tables in data/warehouse.duckdb, 31 dbt checks pass + 1 warning; see docs/results/phase4/data_quality.md)
**Terms:** **Pandera** (rules checked on DataFrames), **dbt model** (one SQL file that builds one table), **dbt test** (a check like "this column is unique").

**Tasks:** Polars cleaning to silver (types, units, distance alignment every 10 m), with Pandera checks. dbt builds the gold tables from ARCHITECTURE §5.3, with tests for unique keys, no nulls in keys and value ranges. Add `hammer build`. Decided by question cards: all draft gold tables except ml_features (Phase 5), 10 m grid for every timed lap, gold in DuckDB via dbt, bad rows dropped and counted.

**✅ Done when:** `hammer build` rebuilds everything, all tests pass, and a data-quality summary is saved.

## Phase 5: Baseline, model, MLflow ✅
**Terms:** **baseline** (simple method the model must beat), **walk-forward** (train on the past, test on the next race, move forward), **data leakage** (the model accidentally sees the future).

**Tasks:** build `ml_features` with a test that no feature uses future laps. Build the baseline first, then LightGBM, and a small PyTorch model only if the question needs it. Log every run to MLflow. The locked races are never touched.

**✅ Done when:** walk-forward results compare model and baseline across 2023 to mid-2026. An honest "no gain" result is acceptable.

**As built (2026-12-03):** decided by question cards: pairs inside one tyre stint, fingerprint from all earlier races, a 12-setting grid tuned on 2024 with M0, MLflow in `data/mlflow.db`. `hammer features` + `hammer train`. Result: [walk_forward.md](results/phase5/walk_forward.md).

## Phase 6: Evaluation report + locked test ✅ (2026-12-14: locked test opened once; style gain +0.0001 s, 95 % range -0.0017 to +0.0024, does not meet the success rule)
**Tasks:** report error with confidence intervals, failure cases and the ablation (with vs without the key feature). Then **open the locked 6 races once** and record the final score.

**✅ Done when:** `docs/results/core_result.md` shows what worked, what failed, how we know and the locked-test score.

**As built (2026-12-03), locked test pending:** decided by question cards: ablation drops each of the 6 measurements and each view (fingerprint, recent); Markdown + PNG charts; failures as the 20 worst laps plus grouped causes. `hammer report` writes [core_result.md](results/core_result.md). `hammer locked-test` refuses to run until round 23 (2026-12-06) has finished, then opens the 6 weekends once.

## Phase 7: API, replay clock, export ✅ (2026-12-04)
**Terms:** **REST endpoint** (a URL that returns data), **WebSocket** (a connection that stays open so the server can push updates).

**Tasks:** FastAPI endpoints from ARCHITECTURE §8. `ReplaySource` + `ReplayClock` with play, pause, speed and seek, streamed over WebSocket. The exporter writes compressed static JSON for the site. Add `hammer serve` and `hammer export`.

**✅ Done when:** API tests pass, a WebSocket replay of one race plays at 8x, and exported JSON matches API output in a test.

**As built (2026-12-04):** decided by question cards: all 12 endpoints (feature endpoints are simple reads, refined in their own phases); `/ask` uses OpenRouter (key and model in `.env`) behind a SQL guard; export = race sessions only, gzip `.json.gz`; replay sends 4 frames per second; car places are estimated from lap timing (lap fraction 0-1), since OpenF1 `location` (x/y) was never downloaded. `/compare` and `/ask` are not exported (local only).

## Phase 8: Website base ✅ (2026-12-04)
**Tasks:** React + Vite + TypeScript shell with a dark broadcast theme, a Canvas track map with moving cars, replay controls (local WebSocket or browser playback of the exported JSON), and the core result page. Add Vitest tests.

**✅ Done when:** a full race replays smoothly in the browser, the core result page works, and it is readable on a phone.

**As built:** React 19 + Vite + TypeScript + Tailwind in `web/`; pages Home, Replay, Core result (hash routes). Replay runs in the browser from the exported files, or over the local WebSocket when `hammer serve` runs. Circuit outlines come from OpenF1 car positions (`hammer tracks`, no login; changed from FastF1 on 2026-12-22), with the official map turn and corner numbers from MultiViewer's public circuit info; a circuit with no outline falls back to a labelled schematic oval. Car places are estimated from lap timing. 9 Vitest tests mirror the Python replay tests. Checked in the browser at desktop and phone width.

## Phase 9: Hardening and first public release
**Tasks:** GitHub Actions runs pytest, dbt tests, Pandera and Vitest. Docker packaging for the API with one compose file. `hammer sync` pushes the lake to R2, and `hammer backup` copies it to Google Drive. Check Cloudflare Pages limits, then deploy the site.

**✅ Done when:** CI is green, `docker compose up` runs the API, the lake is on R2 and Drive, and the public link works.

**Changed on 2026-12-10:** R2 is replaced by Google Drive (R2 needs a card on file): `hammer sync` uploads the lake to Google Drive with rclone. CI also builds the Docker image. The site is uploaded with `npm run deploy` (wrangler direct upload, now Cloudflare Workers static assets; live at https://hammertime.alanchrist.workers.dev), because the exported data is git-ignored and Cloudflare cannot build it from GitHub. CI runs `dbt parse` (no data in CI); dbt data tests run in `hammer build`.

---

## Phases 10-21: Extras (one per phase)

Each extra ships with its own pipeline step, tests, API endpoint, export, site page and a short note. **✅ Done when** for every extra: the page works on the public site, its tests pass, and any estimates are labelled.

| # | Feature | Key idea |
|---|---|---|
| 10 ✅ | Driver compare | Two laps aligned by distance; a time-delta line shows where time was won or lost (built 2026-12-10: each driver's fastest clean race lap, page `/#/compare/<key>`) |
| 11 ✅ | Corner analysis | Detect corners from the speed trace; braking point, min and exit speed; track heatmap (built 2026-12-10: page `/#/corners/<key>`, exit speed = 100 m after the apex) |
| 12 ✅ | Ideal lap builder | Best mini-sector per driver combined; "time left on the table" (built 2026-12-10: official three sectors, plus a whole-field "dream lap", page `/#/ideal/<key>`) |
| 13 ✅ | Tyre degradation | Fuel-corrected lap time vs tyre age; fitted wear curve per compound (built 2026-12-10: 0.06 s/lap fuel assumption, time vs driver's own median lap, straight-line fit per compound, page `/#/tyres/<key>`) |
| 14 ✅ | Replay leaderboard | Full timing tower: positions, gaps, tyres, pit stops, track status (built 2026-12-10: gap + interval from lap timing, tyre age and stops from stints, SC/VSC/red strip under the slider) |
| 15 ✅ | Battle detector | Cars within 1 s for several laps; DRS use and overtakes on a timeline (built 2026-12-10: ≥3 close laps at the line, one-lap break allowed; passes = order swaps at the line minus pit stops; "within DRS range" only, actual DRS use is not in the data; page `/#/battles/<key>`) |
| 16 ✅ | Weather & track evolution | Track temperature, rain and rubbering-in vs lap time (built 2026-12-10: weather gets a race-clock `t`, matched to each lap; field pace per lap with fuel + tyre wear removed, trend line = track evolution, r vs track temp; page `/#/weather/<key>`) |
| 17 ✅ | Season dashboard | Driver form, team pace trend, 2025 vs 2026 rule-change comparison (built 2026-12-11: `season_pace` query + `seasons/{y}/pace` file, pace = % off the quickest driver's median clean lap; team trend chart, driver form table with last-5 change, 2025 vs 2026 team table and field spread; page `/#/season/<year>`) |
| 18 ✅ | Lap anomaly finder | Isolation Forest on lap features; flags "unusual" laps with a jump to the replay (built 2026-12-11: `anomaly.py` + `anomalies` file per race; 7 features as driver-relative deltas, top 2 % flagged with main reason; page `/#/anomalies/<key>`; replay accepts `?t=`; scikit-learn added) |
| 19 ✅ | Pit what-if lite | Monte Carlo on pit-lap timing using measured pit loss and tyre curves; labelled an estimate (built 2026-12-11: in the browser from the exported laps + stints, no new export; 400 bootstrap re-fits of the Phase 13 wear lines; median + 10–90 % band per candidate lap; stop cost measured and shown, cancels when a stop only moves; page `/#/pit/<key>`; made interactive 2026-12-22: choose the lap and the tyre, see the time and finishing place) |
| 20 ✅ | AI race recap | LLM writes from computed facts only; a checker rejects any number not in the facts (built 2026-12-11: `recap.py` + `hammer recaps`; local Ollama `qwen3.5:2b`; checker reads digits and number words up to twenty, 3 drafts then facts-only fallback; file `sessions/{key}/recap.json.gz`; page `/#/recap/<key>` with facts beside the text) |
| 21 ✅ | Ask the data | Text → SQL on read-only DuckDB, gold tables only, row limit, SQL shown; runs locally (built 2026-12-11: Phase 7 `/ask` + Ollama by default, join hints + 2 worked examples, one retry with the DuckDB error; page `/#/ask`, local only; the 2B model is weak on multi-table questions, so the SQL is always shown) |

(Since 2026-12-24 the recaps are written by Gemini, with Ollama as fallback.) The LLM provider for 20-21: local Ollama (`qwen3.5:2b`) by default, chosen at Phase 20 because it is free, needs no key and keeps data on the laptop; OpenRouter still works for /ask if a key is set.

---

## Audit and redesign (after Phase 21)

- Security: SQL from the AI runs on a locked connection (no file reads, settings frozen); local API accepts only `localhost` hosts; question length capped; CSP and other headers on the public site.
- Less code: one `useData` hook and shared `ui.tsx` parts replace each page's own loading and header code; the API's per-race routes are made in one loop.
- Look: pitch-black, white track with cars as dots, Hammer red as the only accent (60-30-10), Archivo font. See `DESIGN.md`.
- Navigation: `docs/CODE_MAP.md` links every file in data-flow order.

## Second audit (2026-12-22)
- Real circuit outlines for all 26 circuits without any login: OpenF1 positions of the fastest clean lap, MultiViewer map turn and corners. FastF1 removed from the project.
- Lint in CI: ruff (Python) and oxlint (website); CI runs with read-only permissions; Dependabot checks Python, npm and Actions libraries.
- Docker runs as a normal user, not root.
- Checked and clean: no secrets in git history, npm audit 0, all SQL text built only from fixed constants. Two Python advisories (lightgbm 4.7.0, pillow 13.0.0) have no fixed version yet; Dependabot will raise them when one ships.

## Redesign: Race Programme (2026-12-22)
- The website now looks like a printed race-day programme instead of a data dashboard: ruled lines, no rounded boxes, condensed headline caps, page numbers, one red for the main action. Chosen with the impeccable design workflow (`PRODUCT.md`, `.impeccable/`); the rules are in `DESIGN.md`.
- Home is a cover: a live replay on a fold-out map, the running order beside it, one tab per round to change the race, and a race index with each winner (`events()` now returns `winner`, `winner_colour`, `race_laps`).
- Maps show the official corner numbers; the sealed 2026 test score is now on the site (`/results/core` includes `locked`).

## Lean and security review (2026-12-22)

- Ran the ponytail / ponytail-review rules and the security-bounty-hunter / security-review checklists over the whole repo, by hand.
- Security fix: the replay WebSocket and `/ask` now refuse calls from pages on other sites (`Origin` check, `app.from_local_page`), with a test (`test_other_sites_are_refused`).
- Lean: one shared `queries.telemetry()` for the lap trace (was copied in `compare` and `fastest_laps`); removed the unused `Note` and one-use `Panel` UI helpers; Compare page reuses `lapTime`.
- Checked and fine: parameterised SQL everywhere, locked read-only `/ask` connection, TrustedHost guard, CSP headers, no secrets in git history, CI on least privilege, Docker runs as a non-root user.

## dbt upgrades ✅ (2026-12-22)

- `fct_lap_style` is incremental, all 11 gold tables have contracts, a calendar-based freshness check warns about missing races, and the dbt docs are published at `/tables/`. Reasons and timings: [ADR 0008](adr/0008-dbt-incremental-contracts.md).
- Bug fixed: the current season's calendar was downloaded once and then read from the saved copy forever, so a changed calendar (or 2027's, if the job ran before it was published) would never have been seen. It is now downloaded again on every ingest.

## Weekly update (after the core)
- `hammer update`: downloads finished sessions of this and last season, rebuilds gold, exports, writes recaps (with Gemini or Ollama), deploys the site and backs up the lake. Does nothing when nothing is new.
- `SEASONS` in `config.py` now runs up to the current year, so 2027 is picked up without a code change.
- Windows Task Scheduler runs `scripts/weekly_update.ps1` every Monday 09:00 (task "HammerTime weekly update"); logs in `data/logs/`.
- The model is not retrained by the update: the core result stays frozen after the locked test.

## Added after Phase 21: races from 2000 to 2022
**Why:** OpenF1 starts in 2023 and F1's own archive has been locked since October 2026, so older races need other open sources.

**As built:** `hammer history` downloads Jolpica's database file (2000-2017 lap times and positions) and f1-lab-data (2018-2022 with telemetry). `clean/history.py` turns them into the same silver tables, so gold, the API and the website needed almost no special code. Each old race has the track layout of its year. Races only: no Qualifying or Sprints. The ML data stays 2023 on (`model/features.py`), so the frozen result does not change.

**Known limits:** before 2018 safety-car laps cannot be marked, so "clean" laps and season pace include them. Start lines on seven layouts F1 left before 2018 are good to about 5 % of a lap.

## Phase 22: Short AWS run
**Terms:** **S3** (AWS file storage), **Athena** (runs SQL on files in S3 and charges per data scanned), **Terraform** (describes cloud resources in code so they can be created and destroyed).

**Tasks:** Terraform creates an S3 bucket, an Athena workgroup and a Glue table definition. Upload gold Parquet, then run the same key queries as DuckDB and compare results. Add a budget alert, then `terraform destroy`.

**✅ Done when:** Athena answers match DuckDB, the cost is recorded and everything is destroyed.

## Phase 23: Demo video + interview pack
**Tasks:** 60-90 second demo video, README with the architecture diagram, measured resume bullets, 3-5 ADRs reviewed, and known limits.

**✅ Done when:** you can explain each phase in 60 seconds: what public telemetry does and does not contain, how noise was measured, how leakage was prevented, and what the result cannot prove.

---

## Main risks

1. **Energy signal too noisy.** Phase 1 decides, and Driver DNA is the fallback.
2. **Scope is large: 12 extras.** Core first, so the project is complete after Phase 9.
3. **Some locked 2026 races may not have run yet.** Phase 0 records the dates, and Phase 6 waits if needed.
4. **Data terms.** Checked in Phase 0. We publish only small derived data and credit the sources.
5. **RAM.** One session at a time, Docker only for packaging.
6. **Free tiers change** (R2, Cloudflare Pages, LLM APIs). Re-check before each phase that uses them.
7. **Direct F1 entry from India is hard.** Treat this as a passion and data project, and do not make your job search depend on it.

**Ask with Gemini (2026-12-23):** the public Ask page works without Ollama. A small Worker function holds the Gemini key and returns SQL; the browser runs it with SQLite on `ask.db.gz` (`hammer askdb`, also part of `hammer update`), which uses Jolpica's official results.

**What-if questions (2026-12-24):** Ask also answers "what could have happened" for any race since 2000. Gemini names the race, drivers and lap; `web/src/lib/whatif.ts` works out the numbers in the browser; Gemini writes a verdict from them, and sentences with unknown numbers are removed. `ask.db.gz` gained race times, places, safety car laps and overtaking odds.

**Corrections (2026-12-24):** winners, average finishes, race lengths and recaps now use the official results, so later penalties and disqualifications count. The recap checker also rejects names that are not in the facts. The replay's gaps always add up, and cars that finished no longer show OUT.

**Safety car (2026-12-24):** the replay shows the safety car as its own dot and prints race control's message (deployed, in this lap, virtual safety car deployed or ending, red flag). While adding it we found that race control writes "VSC DEPLOYED" from 2026, which the cleaning rule did not know: 28 virtual safety cars in 16 races were missing. They are now in the data. See the Changes section of `docs/results/question.md` for what this means for the ML result.

**Flags (2026-12-24):** the replay also shows yellow and double yellow flags (naming the turns and colouring that stretch of track), blue and black and white flags beside the driver, red flags, restarts (standing or rolling) and the chequered flag. Race control gives yellow flags by marshal sector, not by turn; MultiViewer's circuit info says where each sector is. A sector list is used only when its corners match our map and it covers every sector number race control used that season. That holds for 1,144 of the 1,554 yellow flags since 2018 (74 %); the others show the sector number. There is no flag data before 2018.

**Running order and key moments (2026-12-25):** in races before 2023 the running order only changed at the end of a lap, so Verstappen's pass on the last lap of Abu Dhabi 2021 never showed. The order now follows the distance each car has covered, placed with sector times where we have them (since 2018). A check of all races also found and fixed: two cars sharing a place, retired cars keeping their place, Bahrain 2018 with no replay at all, laps dated wrongly (Suzuka 2024, Monza and Mugello 2020), sector times one lap early for five cars (Bahrain 2018), 23 lost laps (Miami 2025, filled in the replay from the official lap times), and final orders without later penalties. The replay now shows the Grand Prix name, starts at 1x (16x is gone) and tells the key moments in words. TV commentary has no open licence, so the lines come from race control messages (since 2018), official results and our own timing, plus a short hand-written list of famous moments with sources in `config/moments.json`.
