// WHAT: the maths for the Pit what-if page (Phase 19): "what if this driver had pitted on a different lap?"
// HOW: tyre wear lines (from Phase 13) say how much slower each lap gets as a tyre ages. Moving a stop changes how old
//      the tyres are on every lap, so we add up the change. A Monte Carlo run repeats this 400 times with wear lines
//      re-fitted on random resamples of the laps, which shows how sure (or unsure) the answer is. The tyre fitted at
//      the stop can be changed too, and finishPlace() turns the seconds into a finishing place.
// LIMITS: an estimate. It ignores traffic, safety cars, track position and tyre warm-up, and every other car's race stays as it was.
import { degFits, median, type DegPoint, type DegFit } from './degradation' // Wear lines.
import type { LapRow, StintRow, TimelineLap } from './types' // Data shapes.

export const SIMS = 400 // CHANGE ME: how many Monte Carlo runs.
export const MAX_PIT_LOSS_S = 60 // Stops costing more than this were under a red flag or a repair: left out.

export interface Stint { compound: string; start: number; end: number; age0: number } // One tyre set: laps start..end.
export interface WhatIf { lap: number; median: number; p10: number; p90: number; faster: number } // One candidate pit lap.

export function rng(seed: number): () => number { // Small seeded random number maker (mulberry32), so tests repeat.
  let a = seed >>> 0 // Internal state.
  return () => { // Each call gives a number from 0 to 1.
    a = (a + 0x6d2b79f5) >>> 0 // Step the seed (mulberry32, a tiny random-number recipe).
    let t = Math.imul(a ^ (a >>> 15), 1 | a) // Mix its bits...
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t // ...and mix again...
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296 // ...then turn it into a number from 0 to 1.
  }
}

export function driverStints(rows: StintRow[], driver: string, lastLap: number): Stint[] { // One driver's tyre sets in order.
  return rows // This driver's stints...
    .filter((r) => r.driver === driver && r.compound) // Their stints with a known tyre.
    .sort((a, b) => a.stint_number - b.stint_number) // Race order.
    .map((r) => ({ compound: r.compound!, start: r.lap_start, end: r.lap_end ?? lastLap, age0: r.tyre_age_at_start })) // ...as tyre, first lap, last lap and starting age.
}

export function pitLoss(laps: LapRow[]): number | null { // Typical time a stop costs: in-lap + out-lap vs two normal laps.
  const losses: number[] = [] // One value per stop.
  for (const d of new Set(laps.map((l) => l.driver))) { // Each driver.
    const mine = laps.filter((l) => l.driver === d) // Their laps.
    const clean = mine.filter((l) => l.is_clean && l.lap_duration != null).map((l) => l.lap_duration!) // Normal laps.
    if (!clean.length) continue // No normal pace to compare with.
    const normal = median(clean) // Their normal lap.
    for (const inLap of mine.filter((l) => l.is_pit_in_lap && l.lap_duration != null)) { // Each stop.
      const out = mine.find((l) => l.lap_number === inLap.lap_number + 1 && l.is_pit_out_lap) // The lap after it.
      if (out?.lap_duration == null) continue // No out-lap time.
      const loss = inLap.lap_duration! + out.lap_duration - 2 * normal // Seconds lost to the stop.
      if (loss > 0 && loss < MAX_PIT_LOSS_S) losses.push(loss) // Keep normal stops only.
    }
  }
  return losses.length ? median(losses) : null // The typical stop.
}

function stintCost(f: DegFit, age0: number, n: number): number { // Seconds a stint of n laps adds, from age0: sum of (intercept + slope x age).
  return n * f.intercept + f.slope * (n * age0 + (n * (n - 1)) / 2) // Closed form of the sum, no loop needed.
}

export function raceCost(stints: Stint[], fits: Map<string, DegFit>): number { // Total tyre time of a plan.
  return stints.reduce((sum, s) => sum + stintCost(fits.get(s.compound)!, s.age0, s.end - s.start + 1), 0) // Add up the tyre cost of every stint.
}

export function movePit(stints: Stint[], stop: number, lap: number): Stint[] { // The plan with stop number `stop` (1 = first) on `lap`.
  return stints.map((s, i) => // Only the two stints next to the stop change.
    i === stop - 1 ? { ...s, end: lap } : i === stop ? { ...s, start: lap + 1 } : s) // Move the end of the stint before the stop, and the start of the one after.
}

export function pitRange(stints: Stint[], stop: number): [number, number] { // Earliest and latest lap this stop could move to.
  return [stints[stop - 1].start + 1, stints[stop].end - 1] // Stint before keeps 2+ laps, stint after keeps 1+.
}

function resampledFits(points: DegPoint[], rand: () => number): Map<string, DegFit> { // Wear lines fitted on a random resample (bootstrap).
  const pick = points.map(() => points[Math.floor(rand() * points.length)]) // Same number of laps, drawn with replacement.
  return new Map(degFits(pick).map((f) => [f.compound, f])) // Compound -> line.
}

export function whatIf(stints: Stint[], stop: number, points: DegPoint[], tyre?: string, sims = SIMS, seed = 1): WhatIf[] | null { // Every candidate lap.
  const pair = stints.slice(stop - 1, stop + 1) // Only the two tyre sets next to this stop change; the rest cancel out.
  const swap = tyre && tyre !== pair[1].compound // A different tyre fitted at the stop?
  const plan = swap ? [pair[0], { ...pair[1], compound: tyre, age0: 0 }] : pair // Yes: a new set of it. No: the real set.
  const needed = new Set([...pair, ...plan].map((s) => s.compound)) // Tyres whose wear lines matter.
  const rand = rng(seed) // Repeatable randomness.
  const [lo, hi] = pitRange(stints, stop) // Candidate laps.
  const deltas: number[][] = Array.from({ length: hi - lo + 1 }, () => []) // Per lap, one result per run.
  for (let k = 0; k < sims; k++) { // Each Monte Carlo run.
    const fits = resampledFits(points, rand) // This run's wear lines.
    if ([...needed].some((c) => !fits.has(c))) continue // A tyre had too few laps in this resample: skip the run.
    const actual = raceCost(pair, fits) // The real plan's tyre time (those two sets).
    for (let lap = lo; lap <= hi; lap++) deltas[lap - lo].push(raceCost(movePit(plan, 1, lap), fits) - actual) // Change.
  }
  if (!deltas[0]?.length) return null // Not enough data for any run.
  return deltas.map((ds, i) => { // Summarise each lap.
    const s = [...ds].sort((a, b) => a - b) // Sorted results.
    const q = (p: number) => s[Math.min(s.length - 1, Math.floor(p * s.length))] // Simple percentile.
    return { lap: lo + i, median: median(s), p10: q(0.1), p90: q(0.9), faster: s.filter((d) => d < 0).length / s.length } // This stop lap: middle gain, 10th and 90th percent, share of runs faster.
  })
}

export interface Place { from: number; to: number; cars: string[] } // Place before and after, and the cars in between.

export function finishPlace(laps: TimelineLap[], driver: string, change: number): Place | null { // Where the driver would finish if their race took `change` seconds more (or less).
  const last = new Map<string, TimelineLap>() // Each driver's last lap.
  for (const l of laps) if (l.lap_number > (last.get(l.driver)?.lap_number ?? 0)) last.set(l.driver, l) // Keep the highest lap.
  const me = last.get(driver), full = Math.max(0, ...[...last.values()].map((l) => l.lap_number)) // This driver, and the race length.
  if (!me || me.lap_number < full * 0.9) return null // Retired early: no finishing place to change.
  const order = [...last.values()].sort((a, b) => b.lap_number - a.lap_number || a.t_end - b.t_end) // Most laps first, then earliest at the flag.
  const from = order.indexOf(me) // Real place (0 = winner).
  const sameLap = order.filter((l) => l !== me && l.lap_number === me.lap_number) // Only cars on the same lap can swap places.
  const cars = sameLap.filter((l) => change < 0 ? l.t_end < me.t_end && l.t_end > me.t_end + change : l.t_end > me.t_end && l.t_end < me.t_end + change) // Cars between the old and the new finish time.
  return { from: from + 1, to: from + 1 + Math.sign(change) * cars.length, cars: cars.map((l) => l.driver) } // Places count from 1.
}
