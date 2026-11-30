# Phase 1 results: K4 Energy noise test

> ## Final verdict: **K4 FAIL → core question is Driver DNA** (see [ADR 0007](../../adr/0007-k4-fail-driver-dna.md))
> Two pre-registered tests were run. Test 1 (Suzuka) failed because its rule was too weak. Test 2 (Melbourne, Silverstone, Baku, [rules](PREREGISTRATION_2.md)) passed on only 1 of 3 tracks; it needed 2. Test 2 was declared final, so there is no third attempt.

## Test 2: confirmation on unseen tracks (final)

**Re-run:** `uv run hammer confirm-test` · **Raw result:** [confirm_test_result.json](confirm_test_result.json) · **Every lap:** [confirm_laps.csv](confirm_laps.csv) · **Chart:** [confirm_tracks_speed_lost.png](confirm_tracks_speed_lost.png)

| Track | 2024 bar (km/h / kW) | 2026 laps above (need ≥ 20 %) | 2023 laps above (need ≤ 5 %) | Track |
|---|---|---|---|---|
| Melbourne | 14.1 / 231 | **34.4 %** of 1,096 | 0.2 % of 1,179 | **PASS** |
| Silverstone | 23.6 / 266 | 15.7 % of 1,179 | 0.4 % of 1,123 | FAIL |
| Baku | 12.0 / 162 | 14.1 % of 1,173 | 0.0 % of 1,115 | FAIL |

**K4 = FAIL** (1 of 3 tracks passed; at least 2 were needed). 11 glitch laps (over 1,000 kW) were dropped, as the rule says.

**What this means, in plain words:**
- **The absence side worked well.** Almost no old-car laps (2023) went above the bar on any track, so the 2024-based bar is a good bar.
- **Clipping is real, but not frequent enough.** In 2026 the typical lap lost more speed at full throttle than in older years: 14.2 against 4.4-6.3 km/h at Melbourne, and 10.8 against 1.5-2.7 km/h at Baku. But at Silverstone and Baku, only about 1 lap in 7 went clearly above the normal range, so public 4 Hz data does not show the effect strongly enough, on enough laps, to build the core project on it.
- **Something to note, not a claim:** Melbourne was before the mid-season rule changes and Silverstone and Baku were after them. Fewer clearly clipped laps after the changes would fit with those rules reducing clipping, but this test was not designed to show that, so we do not claim it.

---

## Test 1: Suzuka (exploratory after it failed)

**Date:** 2026-11-30 · **Rule:** [PREREGISTRATION.md](PREREGISTRATION.md) (committed before the data was opened) · **Raw result:** [noise_test_result.json](noise_test_result.json) · **Every lap:** [suzuka_laps.csv](suzuka_laps.csv)
**Re-run:** `uv run hammer noise-test`

## 1. Verdict under the first pre-registered rule: FAIL

| Test | Rule | Result | |
|---|---|---|---|
| Signal | ≥ 3 laps of Suzuka 2026 show the signature | 831 of 1,125 laps | **PASS** |
| Absence | ≤ 10 % of Suzuka 2024 laps show it | 75 % (721 of 960) | **FAIL** |
| **K4** | both must pass | | **FAIL** |

You chose to run a second, pre-registered test on unseen tracks (Test 2 above).

## 2. Noise (1 s window, robust spread)

| Session | Power noise | Speed noise |
|---|---|---|
| 2026 Qualifying | 33 kW | 2.1 km/h |
| 2026 Race | 32 kW | 1.7 km/h |
| 2024 Qualifying | 23 kW | 1.1 km/h |
| 2024 Race | 25 kW | 1.3 km/h |

The 1 s smoothing cut the noise from about ±75 kW per raw reading to about 25-33 kW.

## 3. Why the absence test failed (found after opening the data)

The rule compared each lap against **measurement noise** (so the bar was only about 4-6 km/h). But 2024 cars also lose speed at full throttle for normal reasons: flat-out corners such as the Esses, 130R and Spoon scrub speed, and so do uphill sections and leaving another car's slipstream. These losses are real, not noise, so they clear a bar that low.

The rule was too weak. It was **not** the data that was too noisy:

| Speed lost at full throttle, per lap | Median | 90th percentile | 99th percentile |
|---|---|---|---|
| 2024 Qualifying | 6.0 km/h | 8.6 | 10.9 |
| 2024 Race | 8.0 km/h | 12.4 | 16.0 |
| 2026 Qualifying | 22.8 km/h | 55.6 | 60.8 |
| 2026 Race | **41.0 km/h** | 52.3 | 71.4 |

- In the 2026 race, the typical lap loses about 41 km/h at full throttle. No 2024 lap in the top 1% loses more than about 16 km/h. The [histogram](suzuka_signal_vs_noise.png) shows two clearly separate groups.
- The biggest 2026 losses were 79-88 km/h (Hamilton and Leclerc, race). That matches the 50-100 km/h reported by the media from practice.
- **This is an exploratory observation, not a pass.** We saw the data before thinking of this rule, so it cannot count as the pre-registered test.

## 4. Options considered (Test 2 was chosen)

1. **Accept the FAIL and move to Driver DNA.** This is the strictest reading.
2. **Run a second pre-registered test on new tracks we have not looked at.** The rule would be written down first and judged against the 2024 cars on the same track, not against noise. Suzuka is then counted as "used up" (exploratory only). This is a legitimate way to recover from a badly designed test, as long as the new data has not been seen.

## 5. Data quality notes found

- **Mid-lap 104 placeholder in 2026.** On Antonelli's fastest qualifying lap, the readings freeze from about 4,000 m: speed stays at 189 and throttle at 104. This is a data dropout, not real driving. The test excluded 104 readings, so the verdict is unaffected. The [lap chart](suzuka_fastest_laps_2026_vs_2024.png) shows the frozen flat line. Phase 4 cleaning must drop frozen runs.
- **6 laps had lost power over 1,000 kW.** That is physically impossible at full throttle, so these come from data glitches (jumps in speed). They have almost no effect on the verdict, which is counted per lap.
- **Qualifying shows less clipping than the race** (median 23 km/h against 41 km/h). That fits drivers saving energy differently over a single lap. It is not tested.

## 6. Charts

- [Fastest qualifying lap, 2026 vs 2024: speed and power](suzuka_fastest_laps_2026_vs_2024.png)
- [Lost power and speed per lap, both years](suzuka_signal_vs_noise.png)

## ✅ Phase 1 checklist

- [x] Pass/fail rule written and committed before the data was opened
- [x] One published case rebuilt (Suzuka 2026, up to 88 km/h lost against the reported 50-100 km/h)
- [x] Noise measured, and smoothing justified (1 s window, noise roughly halved)
- [x] One-page result with charts
- [x] Second pre-registered test on unseen tracks
- [x] ADR recording the outcome ([ADR 0007](../../adr/0007-k4-fail-driver-dna.md))
