# Phase 4 data-quality summary

Written by `uv run hammer build`. Raw numbers: [data_quality.json](data_quality.json).

**Sessions cleaned:** 210 · **dbt tests:** 25 pass, 1 warn

## Rows dropped or set aside in silver

| Rule | Rows |
|---|---|
| car_data_brake_placeholder | 161,338 |
| car_data_duplicate | 0 |
| car_data_gear_out_of_range | 7,335 |
| car_data_outside_timed_laps | 39,009,843 |
| car_data_speed_out_of_range | 0 |
| car_data_throttle_over_100 | 21,989,071 |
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
| dim_event | 93 |
| dim_session | 210 |
| dim_driver | 93 |
| fct_lap | 143,344 |
| fct_stint | 14,927 |
| fct_telemetry_dist | 70,472,385 |
| fct_position | 173,197 |
| fct_corner | 944,761 |
| fct_weather | 24,949 |
| fct_track_status | 2,191 |
| fct_lap_style | 140,009 |

## Clean laps (question.md rule)

| Session | Clean | All | Share |
|---|---|---|---|
| Q | 17,052 | 29,828 | 57% |
| R | 81,546 | 104,280 | 78% |
| S | 6,956 | 9,236 | 75% |

## dbt warnings and failures

- test `accepted_values_fct_lap_compound__SOFT__MEDIUM__HARD__INTERMEDIATE__WET`: warn
