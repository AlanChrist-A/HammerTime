# Data dictionary: OpenF1 tables we use

**Source:** OpenF1 API v1, checked on 2024 Monza Race (session_key 9590) and 2026 Monza Race (11361).
**Keys shared by every table:** `meeting_key` (one race weekend), `session_key` (one session), `driver_number` (car number).
Times (`date`, `date_start`) are UTC timestamps in ISO 8601 text, for example `2024-09-01T13:03:12.345+00:00`.

## car_data: car telemetry (~4 readings per second per driver)

| Column | Meaning | Unit / values | Notes we measured |
|---|---|---|---|
| `date` | When the reading was taken | UTC time | Median gap 240 ms (about 4.2 Hz) |
| `speed` | Car speed | km/h, **whole numbers** | Resolution 1 km/h; max 363 at Monza 2024 |
| `rpm` | Engine revolutions per minute | rpm | |
| `n_gear` | Gear engaged | 0-8 (0 = neutral) | |
| `throttle` | Accelerator pedal | 0-100 % | **104 = placeholder** before the race (cars parked). Must be filtered |
| `brake` | Brake pedal | 0 or 100 (on/off only) | **104 = placeholder**, same as throttle. No brake pressure is given |
| `drs` | Rear-wing flap state | codes 0-14 | 10/12/14 = open (per OpenF1 docs, to verify in Phase 4). DRS was removed in the 2026 rules |

## location: car position on track (~4 per second per driver)

| Column | Meaning | Unit |
|---|---|---|
| `date` | Time of reading | UTC |
| `x`, `y`, `z` | Position on the circuit map | track units (not metres; scale differs per track) |

## laps: one row per driver per lap

| Column | Meaning |
|---|---|
| `lap_number` | Lap counter, starting at 1 |
| `date_start` | When the lap started (UTC) |
| `lap_duration` | Lap time in seconds (blank for some laps, e.g. lap 1 or a stopped lap) |
| `duration_sector_1/2/3` | Sector times, seconds |
| `i1_speed`, `i2_speed`, `st_speed` | Speed trap readings (km/h) at two intermediate points and the main speed trap |
| `is_pit_out_lap` | True if the lap started from the pit lane |
| `segments_sector_1/2/3` | Mini-sector colour codes (purple/green/yellow), as shown on TV timing |

## stints: one row per tyre set used

| Column | Meaning |
|---|---|
| `stint_number` | 1 = first stint |
| `lap_start`, `lap_end` | First and last lap of the stint |
| `compound` | SOFT, MEDIUM, HARD, INTERMEDIATE, WET |
| `tyre_age_at_start` | Laps already on the tyre when the stint began |

## pit: one row per pit stop

`lap_number`, `pit_duration` (seconds in the pit lane, older field), `lane_duration`, `stop_duration` (stationary time). Which fields are filled changes by season, so this is checked in Phase 4.

## weather: about one row per minute

`air_temperature`, `track_temperature` (°C), `humidity` (%), `pressure` (mbar), `rainfall` (0/1), `wind_speed` (m/s), `wind_direction` (degrees).

## race_control: official messages

`category` (Flag, SafetyCar, Drs, Other…), `flag` (GREEN, YELLOW, RED, CHEQUERED…), `scope` (Track, Sector, Driver), `sector`, `lap_number`, `message` (text).

## position: race position changes

`position` (1 = leading), recorded only when it changes.

## intervals: race gaps (races only)

`gap_to_leader`, `interval` (gap to the car ahead), in seconds. Can be text like "+1 LAP".

## drivers: one row per driver per session

`name_acronym` (e.g. LEC), `full_name`, `team_name`, `team_colour` (hex without #), `country_code`, `headshot_url`.

---

## Data quality notes found in Phase 0

1. **Placeholder 104s:** about 5% of 2024 Monza car rows have throttle or brake = 104. All of them are before the race start, and 99% are from parked cars. Rule for cleaning: keep only rows inside a timed lap.
2. **Brake is on/off only.** We cannot measure braking force.
3. **Speed is whole km/h at ~4 Hz.** Fine detail between readings is lost. This matters for the Phase 1 noise test.
4. **Distance is not given.** We estimate it by adding up speed × time, so it is an estimate.
5. **x/y/z are not in metres**, and the scale must be worked out per track.
