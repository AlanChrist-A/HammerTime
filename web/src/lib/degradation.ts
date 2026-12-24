// WHAT: the maths for the Tyre degradation page (Phase 13): fuel-corrected lap times vs tyre age,
//       and a straight-line "wear curve" fitted per tyre compound.
// WHY: a car gets faster as it burns fuel and slower as its tyres wear. Taking the fuel part out leaves the tyre part.
import type { LapRow } from './types.ts' // Data shape.

export const FUEL_S_PER_LAP = 0.06 // Assumption: ~1.8 kg of fuel burned per lap x ~0.03 s per kg = ~0.06 s faster each lap.
export const MAX_DELTA_S = 3 // Laps more than 3 s off the driver's normal pace are traffic or mistakes: left out.
export const MIN_LAPS = 10 // A compound needs at least this many laps before we fit a line to it.

export interface DegPoint { driver: string; compound: string; age: number; delta: number; lap: number } // One lap on the chart (lap number used by Phase 16).
export interface DegFit { // The fitted line of one compound.
  compound: string // e.g. "SOFT".
  laps: number // How many laps it is fitted on.
  slope: number // Seconds lost per lap of tyre age (the degradation rate).
  intercept: number // Delta at tyre age 0.
  maxAge: number // Oldest tyre age seen, so the line is drawn only where there is data.
}

export function median(xs: number[]): number { // Middle value (average of the two middle ones for an even count).
  const s = [...xs].sort((a, b) => a - b) // Sorted copy.
  const m = Math.floor(s.length / 2) // Middle index.
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2 // Odd count: the middle; even: the mean of the middle two.
}

export function degPoints(laps: LapRow[]): DegPoint[] { // Clean laps -> chart points.
  const ok = laps.filter((l) => l.is_clean && l.lap_duration != null && l.compound && l.tyre_age_laps != null) // Usable laps.
  const fixed = ok.map((l) => ({ l, t: l.lap_duration! + FUEL_S_PER_LAP * (l.lap_number - 1) })) // Fuel-corrected: as if on a full tank.
  const typical = new Map<string, number>() // Each driver's normal (median) corrected lap.
  for (const d of new Set(fixed.map((x) => x.l.driver))) typical.set(d, median(fixed.filter((x) => x.l.driver === d).map((x) => x.t))) // Each driver's typical lap time.
  return fixed // The fuel-corrected laps.
    .map(({ l, t }) => ({ driver: l.driver, compound: l.compound!, age: l.tyre_age_laps!, delta: t - typical.get(l.driver)!, lap: l.lap_number })) // Seconds vs own normal pace.
    .filter((p) => Math.abs(p.delta) <= MAX_DELTA_S) // Drop traffic and mistakes.
}

export function fitLine(xs: number[], ys: number[]): { slope: number; intercept: number } { // Least squares straight line.
  const n = xs.length // Number of points.
  const mx = xs.reduce((a, b) => a + b, 0) / n // Average x.
  const my = ys.reduce((a, b) => a + b, 0) / n // Average y.
  let sxy = 0, sxx = 0 // Sums for the slope formula.
  for (let i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) ** 2 } // Add up the spread of x with y, and of x alone.
  const slope = sxx ? sxy / sxx : 0 // All x the same: no slope can be found.
  return { slope, intercept: my - slope * mx } // The line goes through the average point.
}

export function degFits(points: DegPoint[]): DegFit[] { // One fitted line per compound with enough laps.
  const fits: DegFit[] = [] // Result.
  for (const c of new Set(points.map((p) => p.compound))) { // Each compound used.
    const ps = points.filter((p) => p.compound === c) // Its laps.
    if (ps.length < MIN_LAPS) continue // Too few to trust.
    const { slope, intercept } = fitLine(ps.map((p) => p.age), ps.map((p) => p.delta)) // The line.
    fits.push({ compound: c, laps: ps.length, slope, intercept, maxAge: Math.max(...ps.map((p) => p.age)) }) // Save this tyre's line.
  }
  return fits.sort((a, b) => COMPOUNDS.indexOf(a.compound) - COMPOUNDS.indexOf(b.compound)) // Soft, medium, hard order.
}

export const COMPOUNDS = ['HYPERSOFT', 'ULTRASOFT', 'SUPERSOFT', 'SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET'] // Softest to wettest. The first three existed only in 2018.
export const COMPOUND_COLOUR: Record<string, string> = { // Pirelli's sidewall colours.
  SOFT: '#ef4444', MEDIUM: '#eab308', HARD: '#e2ded4', INTERMEDIATE: '#22c55e', WET: '#3b82f6', // Red, yellow, white, green and blue, like the real tyres.
  SUPERSOFT: '#f97316', ULTRASOFT: '#a855f7', HYPERSOFT: '#f472b6', // 2018 only.
}
