# Phase 5 walk-forward results

Written by `uv run hammer train`. Raw numbers: [walk_forward.json](walk_forward.json). Settings: [lgbm_params.json](../../../config/lgbm_params.json).

**Test rows:** 58,494 predictions on 65 race weekends (2024 round 1 to 2026 round 17). Code `0df3f6e+changes`, data `323b06666ac4`.

## Error (MAE, seconds, lower is better)

| Model | All | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| B0 no change | 0.6080 | 0.5107 | 0.5185 | 0.9432 |
| B1 tyre average | 0.6586 | 0.5802 | 0.5512 | 0.9898 |
| M0 LightGBM base | 0.5683 | 0.4770 | 0.4837 | 0.8840 |
| M1 LightGBM base + style | 0.5672 | 0.4776 | 0.4810 | 0.8825 |

## Gain of the style features: MAE(M0) - MAE(M1)

Positive = the style features helped. The range is a 95 % bootstrap by race weekend (2,000 resamples).

| Test weekends | Gain (s) | 95 % range | Meets question.md success rule? |
|---|---|---|---|
| 2024-2026 (all), 65 weekends | +0.0011 | -0.0016 to +0.0037 | no |
| 2025-2026 (never used for tuning), 41 weekends | +0.0023 | +0.0006 to +0.0039 | yes |

This is the Phase 5 walk-forward. Phase 6 adds failure cases, the ablation and the one-time locked test (2026 rounds 18-23).
