# ADR 0004: Walk-forward evaluation, last 6 races of 2026 locked

**Date:** 2026-11-29 · **Status:** Accepted

**Context:** Race data is time-ordered. Random splits let a model learn from the future.

**Decision:** Train on all races before race N, test on race N, and move forward. The last 6 rounds of 2026 are listed in `config/locked_races.toml` in Phase 0 and opened once, in Phase 6.

**Why:** this is the most honest test of how the model behaves on future races, including the newest 2026 rules.

**Trade-off:** fewer races to train on for 2026, and some locked races may not have run yet.
