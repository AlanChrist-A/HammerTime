# ADR 0005: LLM behind a provider-agnostic adapter

**Date:** 2026-11-29 · **Status:** Accepted

**Context:** The AI race recap and "Ask the data" need an LLM. The user wants options such as a free local model (Ollama), Gemini's free tier or OpenRouter, chosen at build time.

**Decision:** One small `complete(prompt) -> text` interface with one adapter per provider. Recaps are generated once and saved. "Ask the data" runs locally only.

**Guards:** recaps may use only computed facts, and a checker rejects unknown numbers. SQL runs read-only on gold tables, with a row limit, and is always shown.
