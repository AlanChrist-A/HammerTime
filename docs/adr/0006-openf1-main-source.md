# ADR 0006: OpenF1 is the main data source, FastF1 optional

**Date:** 2026-11-29 · **Status:** Accepted (supersedes the FastF1 choice in ARCHITECTURE v1)

**Context:** In Phase 0, FastF1 3.10.0 could not load Monza 2024 telemetry. The official timing archive returned HTTP 401 (unauthorized) and the FastF1 mirror returned 404. FastF1's docs now say it needs a paid F1TV Access/Pro/Premium subscription. OpenF1 historical data (2023 onwards) is free with no account, and our tests downloaded Monza 2024 and 2026 car data, positions and laps from it.

**Decision:** Build on OpenF1 for seasons **2023-2026**. 2022 is dropped, because OpenF1 has no data before 2023. FastF1 may be added later as a second source behind the same `sources/` interface if the user ever gets F1TV.

**Consequences:**
- Rate limit: 3 requests per second, 30 per minute (free tier). Every call is cached, and a full ingest of all seasons will take hours, run in the background.
- Licence: OpenF1 data is **CC BY-NC-SA 4.0**. Use must be non-commercial, and derived data we publish must keep the same licence. Credit is appreciated, though not required.
- Car data arrives at about 3.7 Hz, the same underlying feed FastF1 used.
- One fewer season of training data.
