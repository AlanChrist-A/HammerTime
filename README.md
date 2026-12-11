# Hammer Time

An F1 data engineering and ML project on public data. A tested pipeline (OpenF1 → bronze/silver/gold Parquet → dbt on DuckDB) feeds one honest ML result and a dark, broadcast-style website with a 2D race replay and analysis tools.

> **Status:** Phase 9 in progress (2026-12-10): the site is live at **https://hammer-time.hammer-time-web.workers.dev**. GitHub Actions CI, Docker (`docker compose up`), and `uv run hammer sync` (lake copy to Google Drive). Phase 8 built on 2026-12-04: the website in `web/` (`npm run dev`) replays any race on a track map and shows the core result; `uv run hammer tracks` fetches real circuit outlines with FastF1. Phase 7 built on 2026-12-04: `uv run hammer serve` runs the local API (12 endpoints + replay WebSocket) and `uv run hammer export` writes gzip JSON for every race. Phase 6 built on 2026-12-03: `uv run hammer report` writes the [core result](docs/results/core_result.md) (error ranges, ablation, failure cases); the one-time locked test (`uv run hammer locked-test`) waits for Abu Dhabi on 2026-12-06. Phase 5 done on 2026-12-03: `uv run hammer features` and `uv run hammer train` run the walk-forward of two baselines and two LightGBM models, logged to MLflow ([results](docs/results/phase5/walk_forward.md)). Phase 4 done on 2026-12-02: `uv run hammer build` cleans bronze to silver and builds 10 tested gold tables ([data-quality summary](docs/results/phase4/data_quality.md)). Phase 3: `uv run hammer ingest <season>`. Phase 2: the core question is locked as **Driver DNA** ([question.md](docs/results/question.md)), after the K4 noise test failed ([ADR 0007](docs/adr/0007-k4-fail-driver-dna.md), [Phase 1 results](docs/results/phase1/README.md)). Phase 0: [results](docs/results/phase0/README.md).

## Architecture

```
OpenF1 ─► Dagster pipeline: bronze ─► silver (Polars + Pandera) ─► gold (dbt + DuckDB)
                                   │                                   │
                       Google Drive lake copy                ML (LightGBM, MLflow, walk-forward)
                                                                       │
                       FastAPI + replay clock (local) ─► static JSON ─► React + TS site (Cloudflare Pages)
```

## Run it

```powershell
uv sync
uv run pytest
uv run hammer probe 2024 Monza
uv run hammer compare 2024 Monza
```

## Docs

- [Architecture and system design](docs/ARCHITECTURE.md)
- [Implementation plan (Phases 0-23)](docs/IMPLEMENTATION_PLAN.md)
- [Code map: every file, in the order the data flows](docs/CODE_MAP.md)
- [Study guide: how to read, review and change this code](docs/STUDY_GUIDE.md)
- [Build rules](docs/BUILD_RULES.md)
- [Decision records](docs/adr/)

## Data and credits

Data comes from [OpenF1](https://openf1.org) (CC BY-NC-SA 4.0, non-commercial). Published derived data keeps that licence. This is an unofficial fan project and is not associated with Formula 1 or any team. F1 data belongs to its owners; the MIT licence covers only this project's code.
