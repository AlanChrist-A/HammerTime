# Phase 0 results: data check

**Date:** 2026-11-29 · **Sessions measured:** 2024 Monza Race, 2026 Monza Race (OpenF1) · **Machine:** your laptop
**Raw numbers:** [probe_2024_Monza_R.json](probe_2024_Monza_R.json), [probe_2026_Monza_R.json](probe_2026_Monza_R.json)

## 1. The big surprise: data source changed

FastF1 could not load any telemetry. The official F1 archive now needs a paid F1TV login (HTTP 401). We switched to **OpenF1**, which is free and covers 2023 onwards. Seasons are now **2023-2026**. See [ADR 0006](../../adr/0006-openf1-main-source.md) and [DATA_TERMS.md](DATA_TERMS.md).

## 2. Measured numbers

| Measure | 2024 Monza | 2026 Monza |
|---|---|---|
| Drivers | 20 | 22 |
| Car telemetry rows (all drivers) | 584,360 | 848,694 |
| Gap between readings (median, every driver) | 240 ms (≈ 4.2 per second) | 240 ms |
| Gap, 95th percentile | 439 ms | 440 ms |
| Speed resolution | 1 km/h | 1 km/h |
| Top speed | 363 km/h | 351 km/h |
| Rows with placeholder 104 (throttle/brake) | 31,952 | 79,536 |
| DRS values | 0-14 codes | all empty (DRS removed in 2026) |
| Download time (rate-limited) | 181 s | 272 s |
| Raw JSON on disk | 199 MB | 287 MB |
| Same car + position data as Parquet (zstd) | 6.4 MB | 6.5 MB |
| Extra RAM to hold the session in pandas | 655 MB | 948 MB |
| Lap length from speed × time (real: 5,793 m) | ≈ 5,720 m | ≈ 5,750 m |

## 3. What these numbers decide

1. **Disk:** raw JSON is about 30x bigger than Parquet. We **must** convert each session to Parquet and delete its JSON straight away. [Estimate] For about 210 sessions (2023-2026, Race + Quali + Sprint), that is about 1-1.5 GB of Parquet, against about 45 GB if the JSON were kept.
2. **Download time:** [Estimate] about 10-13 hours for everything, because of the 30-requests-per-minute limit. Phase 3 runs it in the background, and the cache makes it resumable.
3. **RAM:** up to about 1 GB per race in pandas. Rule confirmed: **one session at a time**, and Polars for the heavy steps (Phase 4).
4. **Distance alignment step (10 m):** at 330 km/h a reading arrives about every 22 m; at 100 km/h, about every 7 m. So 10 m points on straights are interpolated (filled in between readings). Fine for comparisons, but it is labelled interpolated.
5. **Distance is an estimate.** Our lap length is within about 1% of the real 5,793 m.
6. **Cleaning rules found:** drop the 104 placeholders (pre-race, parked cars), keep only rows inside timed laps, and treat DRS as absent in 2026.

## 4. Early signal for Phase 1 (not a result yet)

- **Noise estimate:** power from speed is mass × acceleration × speed. With 1 km/h steps every 0.24 s, one reading's acceleration can be off by about ±1.2 m/s². At 300 km/h with an about 800 kg car, that is about **±75 kW per reading**, which matches the ±70 kW planning estimate. This is why Phase 1 must justify any smoothing.
- **Something to test, not to claim:** on the 2026 chart, both Mercedes drivers' speed flattens and dips on straights while throttle stays at 100% (around 1,300-1,900 m and 3,200-3,700 m). The 2024 chart shows less of this. It looks like the clipping signature, but Phase 1's pre-set pass/fail test decides.

## 5. Charts

- [2024 Monza: LEC vs PIA](compare_2024_Monza_R_LEC_PIA.png)
- [2026 Monza: ANT vs RUS](compare_2026_Monza_R_ANT_RUS.png)

## 6. Locked final-test weekends

Written to [`config/locked_races.toml`](../../../config/locked_races.toml): 2026 rounds 18-23 (Austin, Mexico City, Interlagos, Las Vegas, Lusail, Yas Marina). Whole weekends are locked. Yas Marina had not been run on 2026-11-29. Lusail was run that day, and its data may not be complete yet.

## ✅ Phase 0 checklist

- [x] Repo skeleton, uv, Python 3.12, `hammer` CLI
- [x] One 2024 and one 2026 race loaded and measured
- [x] Chart comparing two drivers on one lap
- [x] Data dictionary ([DATA_DICTIONARY.md](DATA_DICTIONARY.md))
- [x] Data terms ([DATA_TERMS.md](DATA_TERMS.md))
- [x] Locked races file
- [x] Tests pass
