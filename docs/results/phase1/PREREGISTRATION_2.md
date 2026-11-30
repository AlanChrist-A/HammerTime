# Phase 1 pre-registration 2: confirmation test on unseen tracks

**Written:** 2026-11-30, after the Suzuka test failed, and **before** any telemetry from the tracks below was downloaded or looked at. Only the race calendar (track names) was checked, to make sure each track ran in 2023, 2024 and 2026.
**Why:** the first rule ([PREREGISTRATION.md](PREREGISTRATION.md)) failed because its bar was measurement noise, and 2024 cars also lose 5-16 km/h at full throttle for normal reasons (flat-out corners, hills, losing a tow). This test sets the bar from the **old cars on the same track** instead. Suzuka is now "used up": it counts as exploratory only and is not part of this test.
**Decision:** AlanChrist-A chose this option on 2026-11-30.

## 1. Tracks (fixed now)

| Track | Why |
|---|---|
| **Melbourne** | 2026 season opener, before the mid-season rule changes; clipping was widely reported there |
| **Silverstone** | Fast track with long full-throttle sections, after the rule changes |
| **Baku** | Longest straight on the calendar |

All three ran in 2023, 2024 and 2026, none is a locked final-test race, and none has been opened in this project. Sessions: Qualifying + Race.

## 2. What stays the same as the first test

The same code measures every lap: an 800 kg mass, full throttle = 98-100 % with the brake off, straights of at least 6 s, a 1 s line fit, and "lost power (kW)" plus "speed lost (km/h)" per lap. Only the bar and the years change.

**One new cleaning rule, fixed now:** a lap with lost power over **1,000 kW** is a data glitch (physically impossible at full throttle). Those laps are dropped and counted.

## 3. The new rule

For each track:

1. **Bar (from 2024):** the 99th percentile of 2024 laps at that track (Qualifying + Race together), computed separately for speed lost and power lost. Only 1 in 100 normal 2024 laps go above it.
2. A lap **shows the signature** if it is above **both** bars (km/h and kW).
3. **Signal test:** at least **20 %** of 2026 laps (Qualifying + Race) show the signature, **and** at least 3 laps.
4. **Absence test:** at most **5 %** of **2023** laps (Qualifying + Race) show the signature. 2023 is never used to set the bar, so this is a fair, independent check on old-rules cars.
5. The **track passes** if both tests pass.

**K4 PASSES if at least 2 of the 3 tracks pass.** Pass → Energy Story. Fail → Driver DNA. There will be no third attempt: this result is final.

## 4. What we will report either way

The bars per track, the share of laps above them for 2023, 2024 and 2026, glitch laps dropped, and one chart per track. Any change after opening the data will be listed as a change, with the reason.
