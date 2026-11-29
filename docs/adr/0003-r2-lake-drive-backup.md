# ADR 0003: Cloudflare R2 lake, Google Drive backup

**Date:** 2026-11-29 · **Status:** Accepted

**Context:** 2022-2026 data may reach 10-30 GB raw [Estimate]. Laptop disk and money are limited.

**Decision:** The FastF1 cache is disposable and deleted after bronze is written. Bronze, silver and gold Parquet go to a private Cloudflare R2 bucket, and Google Drive (rclone) keeps a backup copy. Locally we keep only the working set.

**Why:** R2 has 10 GB free and no download fees, and it uses the S3 API, so DuckDB can query it and the Phase 22 move to AWS S3 is a config change. Drive is free and good enough for a backup.

**Trade-off:** two remotes to keep in sync, handled by `hammer sync` and `hammer backup`. Free-tier limits can change.
