# Hammer Time

An F1 data engineering and ML project on public data. A tested pipeline (FastF1 → bronze/silver/gold Parquet → dbt on DuckDB) feeds one honest ML result and a dark, broadcast-style website with a 2D race replay and analysis tools.

> **Status:** planning finished (2026-11-29). Building starts at Phase 0.

## Architecture

```
FastF1 ─► Dagster pipeline: bronze ─► silver (Polars + Pandera) ─► gold (dbt + DuckDB)
                                   │                                   │
                       Cloudflare R2 lake (+ Drive backup)    ML (LightGBM, MLflow, walk-forward)
                                                                       │
                       FastAPI + replay clock (local) ─► static JSON ─► React + TS site (Cloudflare Pages)
```

## Docs

- [Architecture and system design](docs/ARCHITECTURE.md)
- [Implementation plan (Phases 0-23)](docs/IMPLEMENTATION_PLAN.md)
- [Build rules](docs/BUILD_RULES.md)
- [Decision records](docs/adr/)

## Data and credits

Data comes from [FastF1](https://github.com/theOehrly/Fast-F1) and [OpenF1](https://openf1.org). This is an unofficial fan project and is not associated with Formula 1 or any team. F1 data belongs to its owners; the MIT licence covers only this project's code.
