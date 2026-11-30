# Phase 1 pre-registration: the K4 Energy noise test

**Written:** 2026-11-30, **before** any Suzuka data was downloaded or looked at.
**Why this file exists:** if we choose the pass/fail rule after seeing the data, we can always make the test "pass". Writing the rule first and committing it to git (which records the time) keeps the test honest.
**Choices made by:** AlanChrist-A, via question cards on 2026-11-30.

## 1. The question

Is public OpenF1 telemetry (about 4 readings per second, speed in whole km/h) clean enough to see energy **clipping**? Clipping means the car slows down while the driver is still at full throttle, because the electric power is cut or used for harvesting.

## 2. The published case we rebuild

**Suzuka (Japanese GP) 2026.** Media reports, based on practice (FP2) telemetry, said cars lost about 50 km/h on average, and up to about 100 km/h, at full throttle. Sources:
- [GPFans: drivers lose up to 100 km/h at the Japanese GP](https://www.gpfans.com/en/f1-news/1080117/f1-2026-japanese-grand-prix-speed-comparison-fans-rage/)
- [GPKingdom: Colapinto loses 100 km/h on the straight](https://gpkingdom.it/en/125857/colapintos-incredible-super-clipping-loses-100-km-h-on-the-straight)
- [Autosport: what is super clipping](https://www.autosport.com/f1/news/what-is-super-clipping-and-can-it-be-f1s-plan-b-for-2026/10800447/)

Our data holds only Qualifying and Race, not practice. So we test **Suzuka 2026 Qualifying + Race**, and do not expect the exact same numbers.

**Control ("absent where it should be absent"):** **Suzuka 2024 Qualifying + Race.** The 2024 cars had far less electric power, so the signature should be mostly missing.

## 3. Fixed settings

| Setting | Value | Why |
|---|---|---|
| Car mass | 800 kg for both years | An estimate (cars are about 770-800 kg plus fuel). Only used to turn acceleration into kW, so both years are treated the same |
| Full throttle | throttle 98-100 % and brake = 0 | 104 is a placeholder and is excluded |
| Laps used | every timed lap, not pit-out laps, every driver | |
| A "straight" | a run of full-throttle readings lasting **at least 6 s**, with no gap over 1 s | Short bursts are too short to judge |
| Smoothing | **1-second window**: a straight-line fit of speed against time over the readings within ±0.5 s | Cuts the ±75 kW raw noise; slowdowns lasting 2+ s survive. Same window for signal and noise |
| Slow trend (for noise only) | the same fit over a **3-second** window | |

## 4. How we measure

For every reading on a straight, the 1 s fit gives a smoothed speed `v` and an acceleration `a`.

- **Power (kW)** = mass × a × v / 1000. Positive = speeding up, negative = slowing down.

**Signal, two ways (both are required):**
1. **Lost power (kW):** the most negative power on the straight, turned positive. 0 if the car never slows.
2. **Speed lost (km/h):** the highest smoothed speed on the straight minus the lowest smoothed speed after that peak, still at full throttle.

A lap's signal is the largest value over its straights (each measure separately).

**Noise, per session (both measures):**
- How much the 1 s line wobbles around the 3 s line, over every straight reading. The spread is measured with the **robust standard deviation** (1.4826 × median absolute deviation), so a few real slowdowns do not inflate it.
- Speed noise is never taken below **1 km/h**, because that is the data's resolution.

## 5. Pass / fail (fixed now)

- A lap **shows the signature** if lost power ≥ **3 × the power noise** AND speed lost ≥ **3 × the speed noise**.
- **Signal test:** at least **3 laps** in Suzuka 2026 (Qualifying + Race together) show the signature.
- **Absence test:** at most **10 %** of Suzuka 2024 laps (Qualifying + Race together) show the signature.
- **K4 PASSES only if both tests pass.** Pass → the core question is **Energy Story**. Fail → **Driver DNA** (see ARCHITECTURE.md).

## 6. What we will report either way

Noise per session, the share of laps with the signature in both years, the biggest speed loss found next to the 50-100 km/h media figure, and charts of a 2026 and a 2024 lap. Any change to this file after the data is opened must be listed in the results as a change, with the reason.
