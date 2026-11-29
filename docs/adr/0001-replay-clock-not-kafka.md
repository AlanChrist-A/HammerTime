# ADR 0001: Replay clock instead of Kafka

**Date:** 2026-11-29 · **Status:** Accepted

**Context:** We only replay races that have already finished. That data is already a complete file.

**Decision:** A `ReplayClock` reads events in time order from a `ReplaySource` and sends them over a FastAPI WebSocket locally. In the browser, the same logic plays the exported JSON. No Kafka.

**Why:** Kafka is built for data that arrives live from many senders. Here it would only pretend the data is live. It would also add Docker and RAM load, and Paisa-X already shows Kafka.

**Trade-off:** less streaming on this project's resume line.

**Revisit if:** we connect to a genuinely live feed. A `KafkaReplaySource` can then plug in behind the same interface.
