// WHAT: Battle detector (Phase 15). Turns the per-lap "close pair" rows (car crossed the line < 1 s behind the car ahead)
//       into battles: the same two cars close for several laps in a row. Then finds the passes inside each battle.
// WHY: kept apart from the page so it can be tested with a tiny fake race.
import type { LapRow, TimelineLap } from './types' // Data shapes.

export interface CloseRow { // One row of the battles file: one lap where `driver` crossed close behind `ahead_driver`.
  lap_number: number // Which lap.
  driver_number: number // Car behind.
  driver: string // Its code.
  ahead_number: number // Car ahead.
  ahead_driver: string // Its code.
  gap_s: number // Seconds between them at the line.
}

export interface Pass { lap: number; by: string; on: string } // `by` got ahead of `on` at the end of `lap`.

export interface Battle { // Two cars close together for a stretch of laps.
  a: string; b: string // The two codes (alphabetical, so the pair is the same whoever leads).
  start: number; end: number // First and last close lap.
  closeLaps: number // How many laps they were within 1 s.
  minGap: number // Closest gap seen, seconds.
  passes: Pass[] // Overtakes between these two during the battle.
}

export const MIN_LAPS = 3 // CHANGE ME: a battle needs at least this many close laps.
export const MAX_BREAK = 1 // CHANGE ME: laps a battle may skip (gap > 1 s) and still count as the same battle.

export function crossingOrder(laps: TimelineLap[]): Map<number, Map<number, number>> { // lap -> car number -> place at the line.
  const byLap = new Map<number, TimelineLap[]>() // Laps grouped by lap number.
  for (const l of laps) byLap.set(l.lap_number, [...(byLap.get(l.lap_number) ?? []), l]) // Add each lap to its group.
  const out = new Map<number, Map<number, number>>() // The answer.
  for (const [lap, ls] of byLap) { // Every lap number.
    const sorted = [...ls].sort((x, y) => x.t_end - y.t_end) // First to cross the line = ahead.
    out.set(lap, new Map(sorted.map((l, i) => [l.driver_number, i + 1]))) // Car -> 1, 2, 3 ...
  }
  return out // Every close lap, grouped by pair.
}

export function groupBattles(rows: CloseRow[]): (Battle & { nums: [number, number] })[] { // Close laps -> battles (no passes yet).
  const pairs = new Map<string, CloseRow[]>() // "lowNumber-highNumber" -> its close laps.
  for (const r of rows) { // Every close lap.
    const k = [r.driver_number, r.ahead_number].sort((x, y) => x - y).join('-') // Same key whoever is in front.
    pairs.set(k, [...(pairs.get(k) ?? []), r]) // Add to that pair.
  }
  const out: (Battle & { nums: [number, number] })[] = [] // The answer.
  for (const list of pairs.values()) { // Every pair of cars.
    list.sort((x, y) => x.lap_number - y.lap_number) // In lap order.
    let run: CloseRow[] = [] // The current stretch of close laps.
    const finish = () => { // Save the stretch if it is long enough, then start a new one.
      if (run.length >= MIN_LAPS) { // Long enough to be a battle.
        const [x, y] = [run[0].driver, run[0].ahead_driver].sort() // Codes in alphabetical order.
        const nx = run[0].driver === x ? run[0].driver_number : run[0].ahead_number // Number of car x.
        const ny = run[0].driver === x ? run[0].ahead_number : run[0].driver_number // Number of car y.
        out.push({ a: x, b: y, nums: [nx, ny], start: run[0].lap_number, end: run[run.length - 1].lap_number, // Save the battle: the pair, their numbers, first and last lap...
                   closeLaps: run.length, minGap: Math.min(...run.map((r) => r.gap_s)), passes: [] }) // ...how many close laps, the smallest gap, passes found later.
      }
      run = [] // Empty the stretch.
    }
    for (const r of list) { // Walk the laps.
      if (run.length && r.lap_number - run[run.length - 1].lap_number > MAX_BREAK + 1) finish() // Too big a break: new battle.
      run.push(r) // This lap joins the stretch.
    }
    finish() // Save the last stretch.
  }
  return out // Every battle.
}

export function findPasses(b: Battle & { nums: [number, number] }, order: Map<number, Map<number, number>>, // Finds the laps where the two cars swapped places.
                           pitLaps: Set<string>): Pass[] { // Swaps of order at the line between the two cars.
  const [na, nb] = b.nums // Car numbers.
  const out: Pass[] = [] // The answer.
  for (let lap = b.start; lap <= b.end + 1; lap++) { // Every lap of the battle, plus one (a pass can end it).
    const before = order.get(lap - 1), now = order.get(lap) // Order at the line one lap earlier and now.
    const pa = before?.get(na), pb = before?.get(nb), qa = now?.get(na), qb = now?.get(nb) // Places of both cars.
    if (pa == null || pb == null || qa == null || qb == null) continue // One of them has no timed lap here.
    if ((pa < pb) === (qa < qb)) continue // Same order as before: no pass.
    if ([na, nb].some((n) => pitLaps.has(`${n}-${lap}`))) continue // A pit stop swapped them, not an overtake.
    const aWent = qa < qb // True if car a is now ahead.
    out.push({ lap, by: aWent ? b.a : b.b, on: aWent ? b.b : b.a }) // Who passed whom.
  }
  return out // Every pass.
}

export function detectBattles(rows: CloseRow[], timelineLaps: TimelineLap[], laps: LapRow[]): Battle[] { // All of it.
  const order = crossingOrder(timelineLaps) // Who was ahead at the line on each lap.
  const pitLaps = new Set(laps.filter((l) => l.is_pit_in_lap || l.is_pit_out_lap) // Laps that include a pit stop.
    .map((l) => `${l.driver_number}-${l.lap_number}`)) // As "car-lap" keys.
  return groupBattles(rows) // Battles...
    .map(({ nums, ...b }) => ({ ...b, passes: findPasses({ ...b, nums }, order, pitLaps) })) // ...with their passes.
    .sort((x, y) => y.closeLaps - x.closeLaps || x.start - y.start) // Longest first.
}
