# The core question: Driver DNA (locked)

**Locked on:** 2026-11-30, **before** any model, feature table or training data was built.
**Why it was chosen:** the K4 Energy test failed ([ADR 0007](../adr/0007-k4-fail-driver-dna.md)).
**Choices made by:** AlanChrist-A, via question cards on 2026-11-30.
**Rule:** this file is not changed after modelling starts. Any change is written in a "Changes" section at the bottom, with the date and the reason.

## 1. The question

> **Does a measured driving-style ("DNA") feature set make next-lap pace predictions more accurate on races the model has never seen, compared with the same model without those features?**

## 2. What we predict (the target)

- **Target:** the **change in lap time**, in seconds, from the driver's **last clean lap** to their **next clean lap**. Example: last clean lap 92.400 s and next clean lap 92.650 s gives a target of +0.250 s (slower).
- **Why a change and not a raw time:** the track length cancels out, so one model works on every track and small style effects are not hidden.

## 3. Which laps count

- **Sessions:** **Race + Sprint**. Qualifying is left out, because its laps are isolated single laps.
- **Seasons:** 2023-2026, except the locked final-test weekends (2026 rounds 18-23, see [locked_races.toml](../../config/locked_races.toml)).
- **A clean lap** is a timed lap that is not lap 1, not a pit-in or pit-out lap, and has no safety car, virtual safety car, red flag or yellow flag in its sector (from race control). It also has none of the Phase 1 data glitches: frozen readings with throttle 104 mid-lap, or impossible power over 1,000 kW.
- A prediction is made only when **both** the last lap and the next lap are clean.

## 4. Features

**Base features (both models get these):** tyre compound, tyre age (laps), lap number in the stint, race lap number (a stand-in for fuel load), session type (Race or Sprint), track, track temperature, gap to the car ahead (traffic), and the last two lap-time changes.

**Style ("DNA") features (only the with-style model gets these),** measured from telemetry on full-throttle stretches and braking zones:

| Feature | Plain meaning |
|---|---|
| Braking point | How early the driver brakes before each corner, relative to the field |
| Throttle pickup | How quickly they go from 0 to full throttle after a corner |
| Coasting share | Share of the lap with neither throttle nor brake |
| Full-throttle share | Share of the lap at full throttle |
| Throttle smoothness | How much the throttle wobbles between 10 % and 98 % |
| Minimum corner speed | Slowest speed in each corner, relative to the field |

Each style feature is built **two ways**, as you chose:
1. **Long-term fingerprint:** the driver's average from **earlier races** only.
2. **This race, recent:** the average over the driver's **last 5 clean laps** of the current race.

**No-future rule:** every feature for a lap uses only laps that finished **before** that lap started. A test checks this (Phase 5).

## 5. Models and baselines (the ladder)

| Step | Model | Role |
|---|---|---|
| B0 | Next change = 0 (the next lap equals the last clean lap) | Simplest possible baseline |
| B1 | Next change = the average change for this compound and tyre age (from training data) | Simple tyre-wear baseline |
| M0 | LightGBM with **base features only** | The comparison model |
| M1 | LightGBM with **base + style features** | The model being tested |

The headline result is **M1 against M0**: same algorithm, same settings, same laps, and the only difference is the style features. B0 and B1 show whether ML helps at all.

## 6. How we measure

- **Error:** mean absolute error (**MAE**), the average number of seconds the prediction is off, on clean test laps.
- **Gain:** MAE(M0) − MAE(M1). Positive means the style features helped.
- **Confidence:** a 95 % **bootstrap by race**. Whole races are resampled 2,000 times and the gain recomputed each time, so one odd race cannot decide the result.

## 7. Success (fixed now)

> **Driver DNA succeeds if M1's MAE is lower than M0's AND the 95 % confidence range of the gain stays entirely above 0.** The size of the gain is reported honestly, however small.

An honest "no gain" is an acceptable result and will be published as it is.

## 8. Walk-forward plan

- **Training start:** all 2023 races are training only.
- **Walk-forward:** for each race from **2024 round 1** to **2026 round 17**, in date order, train on every race (and sprint) **before** it and test on that race weekend's Race + Sprint. Then move to the next race. This is an expanding window, retrained per race.
- **Settings tuning:** LightGBM settings are tuned only on 2023 + 2024 data, then frozen for 2025-2026.
- **Locked test:** 2026 rounds 18-23 are opened **once**, in Phase 6, with the frozen M0 and M1 trained on everything before round 18. That score is reported as it comes out.

## 9. What we will never claim

- That a style feature **causes** pace. We only show that it improves prediction.
- That we know a driver's real inputs. We see throttle (0-100 %), brake (on/off only) and speed at about 4 Hz, and nothing about brake pressure, steering, setup, engine modes or energy use.
- That a driver is "better" or "worse" because of their style.
- Team strategy, car setup or tyre state beyond compound and age.
- Any result on the locked races before Phase 6.
- That the result holds outside 2023-2026 or outside Race + Sprint.

## 10. Report (Phase 6)

MAE for B0, B1, M0 and M1; the gain with its 95 % range; the gain split by year, track and compound; the ablation (each style feature group removed one at a time); the worst-predicted laps and why; and the single locked-test score.

## Changes

- **2026-12-02 (Phase 4, before any model or feature table):** the clean-lap rule said "yellow flag in its sector". OpenF1 numbers yellow flags by **marshal sector** (about 20 per track), and these cannot be matched to the 3 timing sectors without track position data, which we do not download. The rule is therefore made **stricter**: a lap is not clean if a yellow or double yellow was shown **anywhere on track** while the lap was being driven. This removes a few more laps and cannot make the model look better. Built in `dbt/models/gold/fct_lap.sql`.
- **2026-12-03 (Phase 5, decided by question cards before any model was trained):**
  - **Lap pairs:** last and next clean lap must be in the **same tyre stint**; non-clean laps between them are allowed. A pair never crosses a pit stop.
  - **One extra base feature for both models:** `laps_since_last_clean` (1 = back-to-back). It is needed because pairs may skip non-clean laps; both M0 and M1 get it, so it cannot favour the style model.
  - **Style measurements, made exact** (`dbt/models/gold/fct_lap_style.sql`): braking point = average braking start before each detected corner; throttle pickup = metres from the slowest point to full throttle; coasting = throttle under 1 % and brake off; full throttle = 98 % or more; throttle smoothness = average throttle jump per 10 m while both points are between 10 % and 98 %; minimum corner speed = average slowest speed per corner.
  - **"Relative to the field":** fingerprint = driver's session average minus the field's session average, averaged over **all earlier Race and Sprint sessions**. Recent = average of the driver's last 5 clean laps minus the field's average of clean laps that **ended before** the predicted lap started.
  - **Tuning:** a fixed grid of 12 LightGBM settings, scored on M0 (base features) over the 2024 test weekends, then frozen in `config/lgbm_params.json`. Tuning on M0 can only favour M0, not the style model. Results on 2025-2026 are reported separately because they were never used for tuning.
- **2026-12-24 (after the locked test, data fix, nothing re-scored):** from 2026 race control writes "VSC DEPLOYED" instead of "VIRTUAL SAFETY CAR DEPLOYED", and the cleaning rule only knew the long form, so 28 virtual safety cars in 2026 races were missed. Most of those laps were already left out because a yellow flag was shown. 73 of 18,287 clean Race and Sprint laps in 2026 should not have counted: 71 before round 18 and 2 of 4,632 in the locked races. The data is now fixed, but the published scores are the original ones: the locked races are scored once, and 2 laps cannot change the answer.
