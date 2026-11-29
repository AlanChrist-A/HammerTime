# ADR 0002: Dagster for orchestration, Airflow on standby

**Date:** 2026-11-29 · **Status:** Accepted

**Context:** Pipeline steps must run in order, with retries and visible lineage, on a 16 GB laptop where about 12 GB is usually in use.

**Decision:** Dagster runs locally as one process with its UI, and dbt runs through Dagster. A `hammer` CLI wraps the common commands.

**Why:** Dagster is light, works directly with dbt and treats data as named "assets". Airflow needs several Docker containers.

**Revisit if:** a real need for Airflow appears. The user will free up RAM and approve it first.
