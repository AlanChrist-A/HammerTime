// WHAT: tests for weather & track evolution with a tiny fake race.
import { describe, expect, it } from 'vitest' // Test tools.
import { correlation, lapMidTimes, lapWeather, summary, weatherAt, type WeatherRow } from './weather' // Code under test.
import type { LapRow, TimelineLap } from './types' // Data shapes.

const w = (t: number, track: number, rain = 0): WeatherRow => // One weather minute.
  ({ minute: '', t, air_temperature: 20, track_temperature: track, humidity: 50, rainfall: rain, wind_speed: 1 }) // A made-up weather minute.

const tl = (n: number, d = 1): TimelineLap => // Lap n of car d: lap 1 runs 0-100 s, lap 2 100-200 s ...
  ({ driver_number: d, driver: '', lap_number: n, t_start: (n - 1) * 100, t_end: n * 100, compound: null, team_colour: null }) // A made-up timeline lap, 100 s each.

const lap = (d: number, n: number, secs: number, age: number): LapRow => ({ // A clean lap on mediums.
  driver_number: d, driver: `D${d}`, lap_number: n, lap_duration: secs, s1: null, s2: null, s3: null, compound: 'MEDIUM', // A made-up lap: driver, lap, time...
  tyre_age_laps: age, is_pit_out_lap: false, is_pit_in_lap: false, is_clean: true, // ...tyre age, clean.
})

describe('weather', () => { // Group of tests for the weather maths.
  it('finds the middle of each lap and the nearest weather minute', () => { // Test: matching laps to weather.
    expect(lapMidTimes([tl(1), tl(2)])).toEqual(new Map([[1, 50], [2, 150]])) // Lap middles: 50 s and 150 s.
    expect(weatherAt([w(40, 30), w(140, 32), w(260, 35)], 150)?.track_temperature).toBe(32) // 150 s is nearest the 140 s minute.
  })

  it('measures a track that gets 0.05 s faster every lap, with fuel and tyres taken out', () => { // Test: track evolution.
    const laps: LapRow[] = [] // 6 cars x 20 laps.
    for (let d = 1; d <= 6; d++) for (let n = 1; n <= 20; n++) { // 6 drivers x 20 laps...
      const age = ((n + 3 * d) % 8) + 1 // Tyre age not tied to the lap number (different pit laps).
      laps.push(lap(d, n, 90 - 0.06 * (n - 1) - 0.05 * (n - 1) + 0.1 * age, age)) // Fuel + track + 0.1 s/lap wear.
    }
    const timeline = Array.from({ length: 20 }, (_, i) => tl(i + 1)) // The field's lap times.
    const rows = lapWeather([w(0, 30, 1), w(1000, 40)], timeline, laps) // Rain at the start, warmer later.
    const s = summary(rows) // Headline numbers.
    expect(s.evoPerLap!).toBeCloseTo(-0.05, 2) // Track evolution found.
    expect(rows[0].rain && !rows[19].rain).toBe(true) // Rain on lap 1 only.
    expect(s.trackMin).toBe(30); expect(s.trackMax).toBe(40) // Track temperature range.
  })

  it('ignores a sensor dropout of exactly 0 °C', () => { // Test: one broken reading in the middle.
    const rows = lapWeather([w(0, 30), w(150, 0), w(260, 31)], [tl(1), tl(2)], []) // The 150 s minute is broken.
    expect(rows.map((r) => r.track)).toEqual([30, 31]) // The next good reading is used instead.
  })

  it('correlation is +1 for a perfect rise and 0 with no spread', () => { // Test: correlation.
    expect(correlation([1, 2, 3], [2, 4, 6])).toBeCloseTo(1) // Perfect rise: +1.
    expect(correlation([1, 1, 1], [2, 4, 6])).toBe(0) // No spread: 0.
  })
})
