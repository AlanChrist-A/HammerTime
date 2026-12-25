# Hammer Time: Architecture and System Design

**Status:** locked 2026-11-29 after the planning Q&A. Nothing has been built yet. All [Default] items were accepted by the user.
**Labels used here:** **[Decided]** means you chose it. **[Default]** means a technical detail I picked, which you can change. **[Estimate]** means a number we must measure before trusting it.

---

## 1. What Hammer Time is

A **Formula 1 data and ML project** built on public data. At its centre is **one honest ML result**, and around it sit a tested data pipeline and a dark, broadcast-style website with a 2D race replay and 12 analysis features.

### The core question [Decided 2026-11-30: K4 FAILED → Driver DNA, see ADR 0007]

We first run the **K4 Energy noise test** (Phase 1). It asks whether public telemetry is clean enough to see energy "clipping", the moment a car stops speeding up at full throttle because its electric power runs low.

| Noise test result | Core question |
|---|---|
| **Pass** (signal ≥ 3x noise on ≥ 3 laps) | **Energy Story:** can public telemetry detect *relative* energy-use changes, and do they shift with the 2026 rules? |
| **Fail** | **Driver DNA:** does a measured driving-style feature improve next-lap pace prediction on races the model never saw, compared with the same model without it? |

We never claim real battery level, exact energy use or team strategy. Public data does not contain them.

### In and out of version 1

| In | Out (maybe later) |
|---|---|
| Seasons 2023-2026, Race + Qualifying + Sprint [Decided; 2022 dropped, see ADR 0006] | Practice sessions |
| Local pipeline: Dagster + dbt + DuckDB + Parquet | Airflow, which stays on standby and is added only if a real need appears and you agree [Decided] |
| Data lake on Cloudflare R2, backup on Google Drive [Decided] | Paid storage |
| Replay clock + WebSocket for race replay [Decided] | Kafka, which can plug in later behind the same interface [Decided] |
| FastAPI locally + static JSON export for the public site [Decided] | Always-on public backend |
| React + Vite + TypeScript site on Cloudflare Workers [Decided] | Mobile app, 3D |
| 12 extra features, built after the core [Decided] | Safety-car predictor, digital twin |
| One short AWS run at the end: S3 + Athena + Terraform [Decided] | Anything left running on AWS |

---

## 2. Rules the system must never break (invariants)

1. **No future leakage.** A model may only learn from races that finished *before* the race it predicts.
2. **The locked test is opened once.** The last 6 races of 2026 are locked in Phase 0 and opened only in Phase 6. [Decided]
3. **Rerunning a step changes nothing** (idempotent). Ingesting the same race twice never creates duplicate rows.
4. **One row per key.** For example, exactly one row per (session, driver, lap) in `fct_lap`. Tests enforce this.
5. **Every published number is measured.** Anything inferred is labelled an estimate.
6. **AI text uses only our computed facts.** Every number in an AI recap must match a fact we computed, or the recap is rejected.
7. **No secrets in code or comments.** Keys live in a git-ignored `.env`.

---

## 3. High-level architecture

```
                 OpenF1 (main source, free)   MultiViewer circuit info (map turn, corners) [ADR 0006]
                          │
                          ▼
   ┌──────────── PIPELINE (Python 3.12, uv, run by Dagster) ───────────────┐
   │ ingest  →  OpenF1 JSON cache (disposable, can always re-download)      │
   │    ▼                                                                   │
   │ BRONZE  raw tables saved as Parquet, exactly as received               │
   │    ▼   pandas → Polars clean + Pandera checks                          │
   │ SILVER  cleaned, typed, aligned by distance                            │
   │    ▼   dbt models + dbt tests on DuckDB                                │
   │ GOLD    ready-to-use tables for ML, API and website                    │
   └────────────────────────────────────────────────────────────────────────┘
        │ sync (rclone / S3 API)            │                    │
        ▼                                   ▼                    ▼
  Cloudflare R2 lake               ML (scikit-learn,       FastAPI (local)
  + Google Drive backup            LightGBM, PyTorch        REST + WebSocket
  (bronze/silver/gold)             only if needed)         replay clock
                                   tracked in MLflow             │
                                          │                      │
                                          └──── export ──────────┤
                                                static JSON      │ local
                                                   ▼             ▼
                                       React + Vite + TypeScript website
                                       (Canvas track map, ECharts charts)
                                       public on Cloudflare Workers

   Around it all: `hammer` CLI · pytest · dbt tests · Pandera · Vitest ·
                  GitHub Actions · Docker (packaging only)
   End phase:     same gold Parquet → AWS S3 → Athena SQL, built by Terraform, then destroyed
```

### Why it is built this way

- **Batch, not streaming.** Finished races are complete files. A replay clock reads them in time order. Kafka would only pretend the data is live, and Paisa-X already shows Kafka. See ADR 0001.
- **Dagster over Airflow.** Dagster runs as one light process with a UI and works directly with dbt. Airflow needs several containers, and your RAM is tight. See ADR 0002.
- **R2 as the lake.** It gives 10 GB free, no download fees, and the same S3 API as AWS, so moving to S3 later is a config change. See ADR 0003.
- **Static public site.** It costs nothing forever and never breaks because a server is asleep.

---

## 4. Components and full stack

| Layer | Tool | What it does here | Status |
|---|---|---|---|
| Language | Python 3.12 + uv | Pipeline, ML, API. uv installs packages and locks versions | [Decided] |
| Data source | OpenF1 (free, 2023+) | Laps, car data, positions, stints, pits, weather, race control | [Decided, ADR 0006] |
| Data source | FastF1 | Removed 2026-12-22: needs a paid F1TV login; circuit outlines now come from OpenF1 positions | [Decided, ADR 0006] |
| DataFrames | pandas → Polars | pandas for small tables and quick checks, Polars for heavy cleaning | [Decided] |
| File format | Parquet | Compressed column-based tables | [Decided] |
| SQL engine | DuckDB | SQL directly on Parquet files, locally or on R2/S3 | [Decided] |
| Transforms | dbt (dbt-duckdb) | Tested, versioned SQL models for silver → gold | [Decided] |
| Data checks | Pandera + dbt tests | Rules like "speed between 0 and 380 km/h", "one row per lap" | [Decided] |
| Orchestration | Dagster (local) | Runs steps in order, shows lineage, retries failures | [Decided] |
| Lake | Cloudflare R2 | Remote copy of bronze/silver/gold Parquet | [Decided] |
| Backup | Google Drive via rclone | Second copy of the lake | [Decided] |
| ML | scikit-learn, LightGBM, PyTorch only if needed | Baselines and models | [Decided] |
| Experiments | MLflow (local) | Logs every run's settings, data version and scores | [Decided] |
| API | FastAPI + WebSocket | Local REST endpoints and live replay stream | [Decided] |
| Export | Python exporter | Writes compressed static JSON for the public site | [Decided] |
| Frontend | React + Vite + TypeScript | Website | [Decided] |
| Charts | Apache ECharts | Telemetry traces, heatmaps, dashboards | [Decided] |
| Track map | HTML Canvas | 20 moving cars at 60 frames per second | [Decided] |
| Hosting | Cloudflare Workers static assets | Free static hosting, uploaded with `npm run deploy` (was Pages; the exported data is git-ignored, so Cloudflare cannot build it from GitHub) | [Decided] |
| LLM | Provider-agnostic adapter: Ollama, Gemini, OpenRouter… | AI recap and "Ask the data". Provider chosen when we build those phases | [Decided: choose later] |
| CLI | `hammer` (Typer) | Short commands that call Dagster, dbt and the API | [Decided CLI; Typer is Default] |
| Tests | pytest, dbt tests, Pandera, Vitest | Python, SQL, data and frontend tests | [Decided] |
| CI | GitHub Actions | Runs all tests on every push | [Decided] |
| Packaging | Docker + compose | Proves it runs anywhere. Not used day to day | [Decided] |
| Cloud (end) | AWS S3 + Athena + Terraform | Short run, then `terraform destroy` | [Decided] |
| Licence | MIT | F1 data itself is not ours to license | [Decided] |

### RAM budget [Estimate, measured in Phase 0 and Phase 4]

Your laptop has 16 GB with about 12 GB usually used, so we plan for **at most about 3 GB** for Hammer Time at once.

| Process | Expected RAM |
|---|---|
| One race session in pandas (measured Phase 0) | 0.65-0.95 GB |
| Same in Polars | expected lower; measured in Phase 4 |
| Dagster UI + run | 0.3-0.6 GB |
| MLflow UI | 0.2 GB |
| FastAPI | 0.1-0.2 GB |
| Vite dev server + browser tab | 0.5-1 GB |

Rule: process **one session at a time**, never a whole season in memory.

---

## 5. Data design

### 5.1 Storage locations

| Where | Holds | Notes |
|---|---|---|
| `data/cache/` (local, git-ignored) | OpenF1 JSON cache | **Disposable.** Deleted after bronze is written |
| `data/lake/bronze|silver|gold/` (local, git-ignored) | Parquet working copy | Only what you are working on needs to be local |
| `data/warehouse.duckdb` (local) | dbt-built gold views/tables | Rebuildable from Parquet |
| R2 bucket `hammertime-lake` [Default name] | bronze, silver, gold Parquet | Main remote copy, private |
| Google Drive `HammerTime-backup/` [Default name] | Same as R2 | Backup, synced by `hammer backup` |
| `web/public/data/` (export) | Static JSON per race | Only small derived data, never raw dumps |

**Disk:** we measure the real size in Phase 0 and warn you if the local working set passes 10 GB. [Estimate: full raw cache 10-30 GB, cleaned Parquet a few GB]

### 5.2 Partitioning

Parquet files are split into folders by `season=YYYY/round=RR/session=R|Q|S/`. This is called **partitioning**. A query about one race reads only that race's folder.

### 5.3 Gold tables (first draft) [Default, refined in Phase 4]

| Table | One row per | Used by |
|---|---|---|
| `dim_event` | race weekend | everything |
| `dim_session` | session | everything |
| `dim_driver` | driver per season (with team and team colour) | site, ML |
| `fct_lap` | session × driver × lap | ML, tyre view, ideal lap, battles |
| `fct_stint` | session × driver × stint | tyre view, pit what-if |
| `fct_telemetry_dist` | session × driver × lap × 10 m step [Default step] | driver compare, corners, energy |
| `fct_position` | session × driver × time step (4 per second) [Default rate] | replay, battles |
| `fct_corner` | session × driver × lap × corner | corner analysis |
| `fct_weather` | session × minute | weather view |
| `fct_track_status` | status change (yellow, safety car, red) | replay, pit what-if |
| `ml_features` | session × driver × lap | ML only, built so no feature uses future laps |

**Aligned by distance** means every lap is resampled to the same points along the track, every 10 m. Two drivers can then be compared at exactly the same spot.

**As built in Phase 4 (2026-12-02):** gold lives in `data/warehouse.duckdb`, built by dbt from silver Parquet. `fct_telemetry_dist` is a **view** over silver (no second copy of ~70 M rows). Distance comes from speed x time, scaled so every lap of a session has the same length (no x/y data). `fct_position` has one row per **position change** (OpenF1 sends changes, not a 4 Hz stream). `fct_corner` corners are **found from the data** (slowest points of the field's typical lap), numbered in track order. `ml_features` is built in Phase 5.

**As built in Phase 5 (2026-12-03):** `fct_lap_style` (dbt) holds six raw style measurements per lap. `ml_features` is built in Python (`src/hammer/model/features.py`), not dbt, because every feature must be taken "as of" the start of the predicted lap (as-of joins and running averages are clearer and testable in Polars). It is saved to `data/lake/gold/ml_features.parquet` and copied into the warehouse as table `ml_features`. Each row keeps proof columns (latest lap, time and session it used) and `check_no_future()` must return 0 before the file is written.

---

## 6. ML design

- **Baseline first.** For example, for next-lap pace: "same as the driver's median of their last 3 clean laps, adjusted for tyre age". The model must beat it.
- **Model.** LightGBM on `ml_features`, and a small PyTorch model only if the question needs sequences.
- **Evaluation [Decided].** **Walk-forward:** train on all races before race *N*, test on race *N*, then move forward. The **last 6 races of 2026** are locked, listed in `config/locked_races.toml` in Phase 0, and opened once in Phase 6.
- **Honest reporting.** Error with a confidence interval (bootstrap), failure cases, and an "ablation": the model with vs without the key feature.
- **Tracking.** Every run logs its code version, data version, settings and scores to MLflow.
- **Lap anomaly finder (extra).** An unsupervised model, for example Isolation Forest, on per-lap features. Results are shown as "unusual", never as "mistake".

---

## 7. Replay design

```
gold fct_position + fct_lap + fct_track_status
        ▼
 ReplaySource  (interface: "give me events from time t, in order")
   ├─ FileReplaySource   ← v1: reads Parquet/JSON
   └─ KafkaReplaySource  ← later, only if wanted
        ▼
 ReplayClock  (speed 1x/2x/4x/8x, pause, seek)
        ▼
 Local:  FastAPI WebSocket  →  website
 Public: the same clock logic in TypeScript, playing exported JSON in the browser
```

- One **event schema** (`{t, driver, x, y, lap, position, gap, tyre, status}`) is used everywhere, so local and public replays look the same.
- **WebSocket** is a two-way connection that stays open, so the server can push each moment without the browser asking.

---

## 8. API (local) [Default endpoint names]

| Endpoint | Returns |
|---|---|
| `GET /health` | Status |
| `GET /seasons`, `/seasons/{y}/events` | Calendar |
| `GET /sessions/{id}/laps` | Lap table |
| `GET /sessions/{id}/compare?d1=&d2=&lap=` | Two telemetry traces aligned by distance |
| `GET /sessions/{id}/corners`, `/ideal-lap`, `/tyres`, `/battles`, `/weather` | Feature data |
| `GET /results/core` | The core ML result |
| `WS /sessions/{id}/replay` | Live replay stream |
| `POST /ask` (local only) | "Ask the data": question → SQL → rows |

The API is **read-only** on the data. The exporter calls the same functions, so the static site and the API never disagree.

---

## 9. Website

**Style [Decided]:** dark broadcast look, team colours, timing-tower fonts, our own design with no F1 logos or trademarks.

| Page | Shows |
|---|---|
| Home | The core question, the result in one chart, and the honest limits |
| Race replay | Canvas track map, leaderboard, tyres, gaps, battle markers, result overlay |
| Driver compare | Speed, throttle, brake and gear traces, plus a time-delta line |
| Corners | Per-corner ranking and track heatmap |
| Ideal lap | Best mini-sectors combined, and time left on the table |
| Tyres | Wear curves per compound and driver |
| Weather | Track temperature and rain vs lap time |
| Season | Driver form, team pace trend, 2025 vs 2026 comparison |
| Anomalies | Unusual laps, with a jump into the replay |
| Pit what-if | Monte Carlo estimate, clearly labelled |
| AI recap | Race story, where every number links to its source fact |
| Ask the data | Public. One Worker function (`web/worker/index.ts`) holds the Gemini key and returns SQL; the SQL runs in the visitor's browser (SQLite) on `data/ask.db.gz` [Decided 2026-12-23] |
| About / Method | Data sources, credits, how leakage was prevented, limitations |

---

## 10. AI features (Phases 20-21)

- **Adapter.** One small interface, `complete(prompt) -> text`. Ollama, Gemini, OpenRouter and others plug in behind it, and the provider is chosen when we build the phase.
- **AI recap.** The LLM receives only a JSON list of computed facts, each with an ID. A checker confirms every number in the output exists in those facts. Recaps are generated once and saved, so public visitors cost nothing.
- **Ask the data.** On the website: question → Worker → Gemini → SQL → SQLite in the visitor's own browser, read-only, 500 rows at most, SQL always available to read. A "what if" takes two calls: Gemini names the race, drivers and lap, the browser works out the numbers (`whatif.ts`), and Gemini writes a verdict that may only use those numbers. The key is a Cloudflare secret; questions are limited per minute. The local API still has its own `/ask`: a read-only DuckDB connection, gold tables only, a forced row limit.

---

## 11. Repository structure [Default]

```
HammerTime/
├─ README.md            architecture diagram, demo link, how to run
├─ LICENSE              MIT
├─ pyproject.toml       Python project (uv)
├─ config/              locked_races.toml, settings
├─ src/hammer/
│  ├─ cli.py            `hammer` commands
│  ├─ sources/          one client per data source (openf1.py)
│  ├─ ingest/           OpenF1 → bronze
│  ├─ clean/            bronze → silver (Polars + Pandera)
│  ├─ orchestration/    Dagster assets and jobs
│  ├─ ml/               features, baselines, models, evaluation
│  ├─ features/         corners, ideal lap, battles, tyres, pit what-if…
│  ├─ replay/           ReplaySource, ReplayClock
│  ├─ api/              FastAPI app
│  ├─ export/           static JSON exporter
│  └─ llm/              provider adapter, recap checker, text-to-SQL guard
├─ dbt/                 dbt project (silver → gold models + tests)
├─ tests/               pytest
├─ web/                 React + Vite + TypeScript (+ Vitest)
├─ infra/aws/           Terraform for the short AWS run
├─ docker/              Dockerfile + compose (packaging)
├─ docs/                ARCHITECTURE, IMPLEMENTATION_PLAN, BUILD_RULES, adr/, results/
└─ .github/workflows/   CI
```

---

## 12. Open items (decided later, at the right phase)

1. Data terms for publishing derived data on a public site: checked in Phase 0.
2. The exact 6 locked races: the last 6 rounds on the official 2026 calendar, written in Phase 0. Some may not have run yet on 2026-11-29.
3. LLM provider: chosen at Phase 20.
4. Cloudflare Pages file-size limits for replay JSON: checked in Phase 9.
5. Whether Airflow is ever needed: only with your OK.
