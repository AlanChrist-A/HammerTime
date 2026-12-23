// WHAT: Weather & track evolution (Phase 16). Puts the weather (one reading a minute) on each lap of the race, and
//       measures how the field's pace changed lap by lap once fuel and tyre wear are taken out ("track evolution").
// WHY: a track gets faster as rubber is laid down and slower when it heats up or rains; this shows how big that was.
import { degFits, degPoints, fitLine, median } from './degradation' // Fuel/tyre maths from Phase 13.
import type { LapRow, TimelineLap } from './types' // Data shapes.

export interface WeatherRow { // One row of the weather file (one minute).
  minute: string // Clock time.
  t: number | null // Seconds since the race start (same clock as the replay). Empty if the race had no timed laps.
  air_temperature: number | null // Air, °C.
  track_temperature: number | null // Track surface, °C.
  humidity: number | null // %.
  rainfall: number | null // 1 = rain was falling this minute.
  wind_speed: number | null // m/s.
}

export interface LapWeather { // One lap of the race with its weather and pace.
  lap: number // Lap number.
  track: number | null // Track temperature during the lap, °C.
  air: number | null // Air temperature, °C.
  rain: boolean // Rain was falling.
  pace: number | null // Field's median seconds vs normal pace, fuel and tyre wear removed (lower = faster). Empty if few laps.
}

export const MIN_CARS = 5 // CHANGE ME: a lap needs at least this many clean laps before its pace is shown.

export function lapMidTimes(laps: TimelineLap[]): Map<number, number> { // Lap number -> the middle of that lap for the field.
  const byLap = new Map<number, number[]>() // Lap -> mid-lap times of every car.
  for (const l of laps) byLap.set(l.lap_number, [...(byLap.get(l.lap_number) ?? []), (l.t_start + l.t_end) / 2]) // Each car.
  return new Map([...byLap].map(([lap, ts]) => [lap, median(ts)])) // Median car = "when the field ran this lap".
}

export function weatherAt(rows: WeatherRow[], t: number): WeatherRow | null { // The reading closest in time to t.
  let best: WeatherRow | null = null // Closest so far.
  for (const r of rows) if (r.t != null && (!best || Math.abs(r.t - t) < Math.abs(best.t! - t))) best = r // Keep the nearest.
  return best // The nearest minute.
}

export function lapWeather(weather: WeatherRow[], timeline: TimelineLap[], laps: LapRow[]): LapWeather[] { // Everything per lap.
  const good = weather.filter((r) => r.track_temperature !== 0) // Exactly 0 °C is a sensor dropout (nine races of 2026 have one), not a cold track.
  const points = degPoints(laps) // Clean laps, fuel-corrected, vs each driver's normal pace.
  const wear = new Map(degFits(points).map((f) => [f.compound, f.slope])) // Seconds lost per lap of tyre age, per compound.
  const paceByLap = new Map<number, number[]>() // Lap -> each car's time with tyre wear taken out too.
  for (const p of points) paceByLap.set(p.lap, [...(paceByLap.get(p.lap) ?? []), p.delta - (wear.get(p.compound) ?? 0) * p.age]) // Each lap's pace numbers, with tyre wear taken out.
  return [...lapMidTimes(timeline)].sort((a, b) => a[0] - b[0]).map(([lap, t]) => { // Every lap in order.
    const w = weatherAt(good, t) // Weather then.
    const ps = paceByLap.get(lap) ?? [] // Clean laps on this lap.
    return { lap, track: w?.track_temperature ?? null, air: w?.air_temperature ?? null, rain: !!w?.rainfall, // One row per lap: temperatures, rain...
             pace: ps.length >= MIN_CARS ? median(ps) : null } // ...and the middle pace (only with enough cars).
  })
}

export function correlation(xs: number[], ys: number[]): number { // Pearson r: +1 = rise together, -1 = opposite, 0 = no link.
  const n = xs.length, mx = xs.reduce((a, b) => a + b, 0) / n, my = ys.reduce((a, b) => a + b, 0) / n // Averages.
  let sxy = 0, sxx = 0, syy = 0 // Sums for the formula.
  for (let i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) ** 2; syy += (ys[i] - my) ** 2 } // Add up the spreads.
  return sxx && syy ? sxy / Math.sqrt(sxx * syy) : 0 // No spread in one of them: no link can be measured.
}

export function summary(rows: LapWeather[]) { // Headline numbers for the page.
  const paced = rows.filter((r) => r.pace != null) // Laps with a pace value.
  const evo = paced.length >= 2 ? fitLine(paced.map((r) => r.lap), paced.map((r) => r.pace!)).slope : null // Seconds per lap.
  const warm = paced.filter((r) => r.track != null) // Laps with both pace and track temperature.
  const r = warm.length >= 3 ? correlation(warm.map((x) => x.track!), warm.map((x) => x.pace!)) : null // Temp vs pace link.
  const temps = rows.map((x) => x.track).filter((x): x is number => x != null) // All track temperatures.
  return { evoPerLap: evo, tempPaceR: r, rainLaps: rows.filter((x) => x.rain).length, // Track gain per lap, temperature link, rain laps...
           trackMin: temps.length ? Math.min(...temps) : null, trackMax: temps.length ? Math.max(...temps) : null } // ...and the track temperature range.
}
