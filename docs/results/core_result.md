# Core result: Driver DNA

The question, target, models and success rule were locked before modelling: [question.md](question.md). Raw numbers: [phase6/report.json](phase6/report.json). Built by `uv run hammer report`.

## Answer in one paragraph

Across 65 unseen race weekends (2024 round 1 to 2026 round 17, 58,494 predictions), LightGBM beats the simple baselines (MAE 0.568 s for M0 against 0.608 s for 'no change'). Adding the driving-style features changes the error by **+1.1 ms (-1.6 to +3.7)** per lap over all weekends, which does not meet the success rule, and by **+2.3 ms (+0.6 to +3.9)** on 2025-2026, the weekends never used to choose settings, which meets it. Either way the effect is a few thousandths of a second, far smaller than the typical miss of about half a second.

## Locked test (2026 rounds 18-23), opened once on 2026-12-14

4,313 predictions on 6 weekends. Frozen settings, trained on everything before round 18.

| Model | MAE (s) |
|---|---|
| B0 no change | 0.4721 |
| B1 tyre average | 0.5997 |
| M0 base | 0.4335 |
| M1 base + style | 0.4334 |

**Style gain:** +0.0001 s (95 % range -0.0017 to +0.0024). **Meets the success rule:** no.

## Error per model (95 % range, whole weekends resampled 2,000 times)

| Model | MAE (s) | 95 % range |
|---|---|---|
| B0 no change | 0.6080 | 0.5033 to 0.7241 |
| B1 tyre average | 0.6586 | 0.5527 to 0.7767 |
| M0 base | 0.5683 | 0.4648 to 0.6853 |
| M1 base + style | 0.5672 | 0.4632 to 0.6851 |

![MAE by season](phase6/mae_by_season.png)

## Where the style features help (gain = MAE(M0) - MAE(M1))

![Gain by split](phase6/gain_by_split.png)

| Slice | Rows | Gain, 95 % range | Above 0? |
|---|---|---|---|
| season 2024 | 23,691 | -0.6 ms (-6.7 to +4.8) | no |
| season 2025 | 22,046 | +2.7 ms (+0.9 to +4.5) | yes |
| season 2026 | 12,757 | +1.6 ms (-1.3 to +4.9) | no |
| compound HARD | 25,885 | +1.2 ms (-0.7 to +3.4) | no |
| compound INTERMEDIATE | 2,362 | -18.5 ms (-80.9 to +7.4) | no |
| compound MEDIUM | 23,685 | +2.0 ms (-0.6 to +4.7) | no |
| compound SOFT | 6,551 | +4.7 ms (+0.7 to +9.5) | yes |
| compound WET | 11 | -11.2 ms (-11.2 to -11.2) | no |
| session R | 53,578 | +1.2 ms (-1.7 to +4.0) | no |
| session S | 4,916 | -0.2 ms (-4.6 to +4.1) | no |
| without big jumps (abs change <= 5 s) | 58,075 | +0.8 ms (-1.8 to +3.1) | no |

**By track** (1-3 weekends each, so no range; treat as a hint only). Most helped: Kuala Lumpur +23.1 ms, Monte Carlo +16.2 ms, Lusail +12.0 ms, Interlagos +8.2 ms, Baku +8.1 ms. Most hurt: Silverstone -23.7 ms, Montreal -6.9 ms, Melbourne -6.7 ms, Imola -3.5 ms, Miami -2.4 ms.

## Ablation: remove one style group at a time

Each row is M1 retrained walk-forward without that group (same frozen settings). Positive = M1 is better with the group, so it helped.

![Ablation](phase6/ablation.png)

| Removed | MAE (s) | Error added, 95 % range |
|---|---|---|
| full_throttle_share | 0.5689 | +1.7 ms (+0.7 to +2.9) |
| throttle_pickup_m | 0.5679 | +0.7 ms (+0.1 to +1.6) |
| fingerprint | 0.5679 | +0.7 ms (-0.2 to +1.8) |
| recent | 0.5678 | +0.6 ms (-2.1 to +2.9) |
| coasting_share | 0.5676 | +0.4 ms (-0.2 to +1.1) |
| throttle_wobble | 0.5675 | +0.3 ms (-0.1 to +0.9) |
| brake_point_m | 0.5675 | +0.3 ms (-0.3 to +0.9) |
| min_corner_speed_kmh | 0.5674 | +0.3 ms (-1.8 to +2.1) |

Groups that clearly helped (range above 0): full_throttle_share, throttle_pickup_m.

## Where the model fails

The worst 1 % of laps cause 34% of all M1 error. Each lap is given the first cause that matches (rain within 5 min, a change over 5 s, non-clean laps in between, under 1 s behind a car, otherwise normal):

| Cause | Share of laps | Share of error | MAE M0 | MAE M1 |
|---|---|---|---|---|
| normal lap | 65.2% | 40.1% | 0.350 | 0.349 |
| big jump (> 5 s) | 0.6% | 26.8% | 27.047 | 26.996 |
| traffic (< 1 s behind a car) | 25.6% | 18.6% | 0.414 | 0.412 |
| rain nearby | 4.9% | 10.2% | 1.168 | 1.182 |
| non-clean laps in between | 3.7% | 4.3% | 0.667 | 0.662 |

**The 20 worst-predicted laps (M1):**

| Race | Session | Car | Lap | Tyre (age) | Actual change | M1 predicted | Miss | Likely cause |
|---|---|---|---|---|---|---|---|---|
| 2026 R13 Monza | R | 63 | 7 | HARD (3) | -113.82 s | -0.20 s | 113.62 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 3 | 7 | MEDIUM (3) | -112.07 s | -0.18 s | 111.90 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 43 | 37 | HARD (33) | -112.70 s | -0.95 s | 111.75 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 12 | 7 | MEDIUM (3) | -112.52 s | -1.05 s | 111.47 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 1 | 7 | HARD (3) | -110.86 s | -0.16 s | 110.69 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 22 | 7 | MEDIUM (3) | -110.22 s | -0.86 s | 109.36 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 5 | 7 | MEDIUM (3) | -109.98 s | -0.64 s | 109.34 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 41 | 7 | HARD (3) | -109.26 s | -0.16 s | 109.10 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 81 | 13 | HARD (9) | -110.07 s | -0.98 s | 109.09 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 30 | 7 | HARD (3) | -109.82 s | -0.79 s | 109.03 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 55 | 7 | HARD (3) | -109.78 s | -0.93 s | 108.85 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 23 | 10 | HARD (6) | -109.42 s | -0.81 s | 108.61 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 27 | 7 | HARD (3) | -109.22 s | -0.80 s | 108.42 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 44 | 7 | MEDIUM (3) | -108.08 s | -0.59 s | 107.50 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 11 | 7 | SOFT (3) | -107.90 s | -0.81 s | 107.08 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 77 | 7 | MEDIUM (3) | -107.38 s | -0.93 s | 106.45 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 87 | 7 | HARD (3) | -106.62 s | -0.20 s | 106.41 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 31 | 7 | HARD (3) | -105.80 s | -0.58 s | 105.22 s | big jump (> 5 s) |
| 2026 R13 Monza | R | 18 | 7 | HARD (3) | -105.71 s | -0.57 s | 105.14 s | big jump (> 5 s) |
| 2026 R12 Zandvoort | R | 10 | 6 | MEDIUM (6) | -91.98 s | -0.60 s | 91.38 s | rain nearby |

## How we know

- **Walk-forward:** every prediction comes from a model trained only on weekends that started earlier (tested in `tests/test_walk_forward.py`).
- **No future data in features:** a test changes everything after a cut-off and checks that earlier rows do not change (`tests/test_features.py`).
- **Fair comparison:** M0 and M1 use the same frozen settings, laps and seeds; settings were tuned on M0 and on 2024 only.
- **Ranges:** whole race weekends are resampled 2,000 times, so one odd race cannot decide the result.
- **Locked test:** 6 weekends were set aside on 2026-11-29 and are opened once.

## What this does not show

See [question.md section 9](question.md): no causes, no claims about driver quality, only Race + Sprint in 2023-2026, and only what 4 Hz throttle, on/off brake and speed can show.

Code `136131f+changes`, data `323b06666ac4`.
