# Phase 4 data-quality summary

Written by `uv run hammer build`. Raw numbers: [data_quality.json](data_quality.json).

**Sessions cleaned:** 198 · **dbt tests:** 21 pass, 1 warn

## Rows dropped or set aside in silver

| Rule | Rows |
|---|---|
| car_data_brake_placeholder | 156,501 |
| car_data_duplicate | 0 |
| car_data_gear_out_of_range | 7,081 |
| car_data_outside_timed_laps | 36,717,157 |
| car_data_speed_out_of_range | 0 |
| car_data_throttle_over_100 | 20,243,520 |
| drivers_duplicate | 0 |
| intervals_duplicate | 0 |
| laps_duplicate | 0 |
| laps_without_telemetry | 59 |
| pit_duplicate | 0 |
| position_duplicate | 0 |
| session_result_duplicate | 0 |
| sessions_without_laps_or_telemetry | 1 |
| stints_duplicate | 0 |
| stints_end_before_start | 45 |
| stints_overlapping_next | 1 |
| weather_duplicate | 0 |

`car_data_outside_timed_laps` is not an error: it is telemetry from before the start, in the garage or on untimed laps, which no gold table uses.

## Gold tables

| Table | Rows |
|---|---|
| dim_event | 87 |
| dim_session | 198 |
| dim_driver | 91 |
| fct_lap | 134,078 |
| fct_stint | 13,993 |
| fct_telemetry_dist | 65,921,693 |
| fct_position | 162,376 |
| fct_corner | 885,733 |
| fct_weather | 23,426 |
| fct_track_status | 2,032 |

## Clean laps (question.md rule)

| Session | Clean | All | Share |
|---|---|---|---|
| Q | 16,054 | 27,815 | 58% |
| R | 76,914 | 97,027 | 79% |
| S | 6,956 | 9,236 | 75% |

## dbt warnings and failures

- test `accepted_values_fct_lap_compound__SOFT__MEDIUM__HARD__INTERMEDIATE__WET`: warn
