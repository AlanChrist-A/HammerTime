# Phase 4 data-quality summary

Written by `uv run hammer build`. Raw numbers: [data_quality.json](data_quality.json).

**Sessions cleaned:** 643 · **dbt tests:** 26 pass, 1 warn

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
| lab_telemetry_out_of_range | 0 |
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
| dim_event | 526 |
| dim_session | 643 |
| dim_driver | 643 |
| fct_lap | 618,157 |
| fct_stint | 29,425 |
| fct_telemetry_dist | 112,819,635 |
| fct_position | 276,741 |
| fct_corner | 1,528,994 |
| fct_weather | 39,424 |
| fct_track_status | 3,005 |
| fct_race_event | 9,010 |
| fct_lap_style | 224,245 |

## Clean laps (question.md rule)

| Session | Clean | All | Share |
|---|---|---|---|
| Q | 17,052 | 29,828 | 57% |
| R | 517,004 | 579,093 | 89% |
| S | 6,956 | 9,236 | 75% |

## dbt warnings and failures

- test `accepted_values_fct_lap_compound__SOFT__MEDIUM__HARD__INTERMEDIATE__WET__SUPERSOFT__ULTRASOFT__HYPERSOFT`: warn
