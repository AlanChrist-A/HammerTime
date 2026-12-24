# Hammer Time

An F1 data engineering and machine-learning project built on free public data. A tested pipeline (OpenF1 → bronze → silver → gold, dbt on DuckDB) feeds one honest ML result and a pitch-black website with a 2D replay of every race since 2000 on real circuit outlines and twelve analysis tools.

**Live site:** https://hammertime.alanchrist.workers.dev · **Status:** core (Phases 0-9) and extras (10-21) done; new races are added every Monday by `hammer update`.

## The result in one table

Question: does a driver's own driving style (how they brake, turn and use the throttle) predict their next lap time better than a model without it? It was scored once on the last 6 races of 2026, which were sealed before any modelling.

| Model | Average miss per lap |
|---|---|
| B0: last lap again | 0.472 s |
| B1: tyre-age average | 0.600 s |
| M0: LightGBM without style | 0.4335 s |
| M1: LightGBM with style | 0.4334 s |

The model beats both baselines, but style adds nothing measurable (+0.0001 s, 95% range −0.0017 to +0.0024 s). Full report: [core_result.md](docs/results/core_result.md).

## What the website does

Race replay with timing tower, safety car and flags (yellow by turn, blue, red, restarts) · driver compare · corner analysis · ideal lap · tyre wear · battles · weather and track evolution · season dashboard · lap anomaly finder · pit-stop what-if · AI race recap (every number checked) · ask the data (Gemini writes the SQL, your browser runs it on our data) · "what if" questions for any race since 2000 (our code works out the numbers, Gemini writes the verdict). Circuit outlines come from real car positions (OpenF1), with official map turn and corner numbers from MultiViewer's public circuit info.

| Seasons | Source | What a race has |
|---|---|---|
| 2023 on | [OpenF1](https://openf1.org) | Everything: timing, sectors, tyres, weather, flags and car telemetry. Also Qualifying and Sprints |
| 2018 to 2022 | [f1-lab-data](https://huggingface.co/datasets/Igor-Moreira/f1-lab-data) | The same for races, except three without telemetry (2018 rounds 1 and 2, 2021 round 12) |
| 2000 to 2017 | [Jolpica](https://github.com/jolpica/jolpica-f1) | Lap times and positions; pit stops from 2011. Nothing else was published, so pages that need more are hidden |

The machine-learning result uses 2023 to 2026 only, as fixed before modelling.

## Architecture

```
OpenF1 (2023 on) + Jolpica and f1-lab-data (2000-2022) ─► pipeline: bronze ─► silver (Polars + Pandera) ─► gold (dbt + DuckDB)
                                   │                                   │
                       Google Drive lake copy                ML (LightGBM, MLflow, walk-forward)
                                                                       │
                       FastAPI + replay clock (local) ─► static JSON ─► React + TS site (Cloudflare Workers)
```

Details and trade-offs: [ARCHITECTURE.md](docs/ARCHITECTURE.md) and the [decision records](docs/adr/).

## Run it

```powershell
uv sync                      # Python 3.12 and every library
uv run hammer ingest 2026 1  # download one race from OpenF1
uv run hammer history        # optional: every race from 2000 to 2022 (about 280 MB)
uv run hammer build          # bronze -> silver -> gold, with data tests
uv run hammer tracks         # real circuit outlines
uv run hammer export         # JSON files for the website
cd web; npm ci; npm run dev  # the website at http://localhost:5173
```

`uv run hammer --help` lists every command. First-time setup, debugging and the weekly update are in the [study guide](docs/STUDY_GUIDE.md).

## Quality

- Tests: pytest (pipeline, rules, model leakage, API) and Vitest (every website calculation). CI runs them with ruff, oxlint, `dbt parse` and a Docker build on every push.
- Security: AI-written SQL runs on a locked read-only connection with a table allow-list; the local API accepts only localhost; the public site sends a strict Content-Security-Policy; Docker runs as a normal user; Dependabot checks libraries weekly.
- Data: dbt contracts on every gold table, an incremental model for the 70-million-row telemetry step, and a freshness check against the season calendar. Browse the [tables and lineage graph](https://hammertime.alanchrist.workers.dev/tables/).
- No data leakage: walk-forward training only ever sees earlier weekends, and the test races were sealed before modelling.

## Docs

- [Architecture and system design](docs/ARCHITECTURE.md)
- [Implementation plan (Phases 0-23)](docs/IMPLEMENTATION_PLAN.md)
- [Code map: every file, in the order the data flows](docs/CODE_MAP.md)
- [Study guide: how to set up, read, debug and change this code](docs/STUDY_GUIDE.md)
- [Build rules](docs/BUILD_RULES.md) · [Decision records](docs/adr/)

## Data and credits

Data comes from [OpenF1](https://openf1.org) (CC BY-NC-SA 4.0, non-commercial); published derived data keeps that licence. Races before 2023 come from [Jolpica](https://github.com/jolpica/jolpica-f1) (CC BY-NC-SA 4.0) and [f1-lab-data](https://huggingface.co/datasets/Igor-Moreira/f1-lab-data) (non-commercial, built from [TracingInsights](https://github.com/TracingInsights) and f1db). Old track layouts are drawn by [julesr0y](https://github.com/julesr0y/f1-circuits-svg) (CC BY 4.0). Circuit map turn and corner numbers come from [MultiViewer](https://multiviewer.app)'s public circuit info. This is an unofficial fan project and is not associated with Formula 1 or any team. F1 data belongs to its owners; the MIT licence covers only this project's code.
