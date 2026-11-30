# ADR 0007: K4 noise test failed, so the core question is Driver DNA

**Date:** 2026-11-30 · **Status:** Accepted

**Context:** Phase 1 had to decide whether public OpenF1 telemetry (about 4 Hz, whole km/h) shows energy clipping clearly enough to build the project on (Energy Story) or not (Driver DNA). Two tests were written down and committed before their data was opened:
1. **Suzuka 2026 vs 2024** ([rules](../results/phase1/PREREGISTRATION.md)). It **failed** because the bar was measurement noise (about 4-6 km/h). 75 % of 2024 laps also cleared it, from normal full-throttle slowdowns.
2. **Melbourne, Silverstone and Baku** ([rules](../results/phase1/PREREGISTRATION_2.md)). The bar was set from 2024 laps on the same track, and 2023 was the independent check. It was declared final. It **failed**: only Melbourne passed (34 % of 2026 laps above the bar). Silverstone (16 %) and Baku (14 %) fell under the 20 % needed, though 2023 stayed clean (≤ 0.4 %) on every track.

**Decision:** K4 = **FAIL**. The core question is **Driver DNA**: does a measured driving-style feature improve next-lap pace prediction on races the model never saw, compared with the same model without it? Phase 2 writes it down in full.

**Consequences:**
- Energy Story is not the core result. Clipping data stays useful for extras (Corner analysis, Lap anomaly finder), labelled exploratory.
- We publish both failed tests as they are. A failed pre-registered test is still a result, and it shows the method was honest.
- Findings carried into Phase 4 cleaning: frozen mid-lap readings (throttle 104 with a fixed speed), and laps with impossible power (over 1,000 kW).
- There is no third K4 attempt.
