// WHAT: the extra timing-tower columns of the replay (Phase 14): gap to the leader, interval to the car ahead,
//       tyre age and pit stops at the current moment.
// WHY: kept outside replay.ts so the Car shape (shared with the Python live replay) does not change. Works in both
//      replay modes, because it only needs the timeline and the stints, which the page loads anyway.
import type { ReplaySource } from './replay' // Lap lookups.
import type { Car, StintRow } from './types' // Data shapes.

export const distance = (c: Car) => c.lap - 1 + c.progress // Laps covered so far, e.g. 12.5 = halfway round lap 13.

export function timeAtDistance(src: ReplaySource, driver: number, d: number): number | null { // When this car was at distance d.
  const lapNo = Math.max(1, Math.ceil(d)) // The lap that contains d. A whole number is the end of that lap.
  const lap = src.laps.get(driver)?.find((l) => l.lap_number === lapNo) // That lap of this car.
  if (!lap) return null // Not timed: we cannot tell.
  return lap.t_start + (d - (lapNo - 1)) * (lap.t_end - lap.t_start) // Same "fraction of the lap" estimate as the map.
}

export function stintAt(stints: StintRow[], driver: number, lap: number): StintRow | undefined { // The stint a car is on.
  return stints.find((s) => s.driver_number === driver && s.lap_start <= lap && (s.lap_end == null || lap <= s.lap_end)) // The stint whose laps include this lap.
}

export interface TowerRow { gap: string; interval: string; tyreAge: number | null; stops: number | null } // Extra columns.

export function towerRows(src: ReplaySource, stints: StintRow[], cars: Car[], t: number): TowerRow[] { // One row per car, same order.
  const ends = [...src.laps.values()].map((ls) => ls[ls.length - 1]) // Every car's last lap.
  const total = Math.max(...ends.map((l) => l.lap_number)) // Race length.
  const flag = Math.min(...ends.filter((l) => l.lap_number === total).map((l) => l.t_end)) // When the winner crossed the line.
  const endOf = (c: Car) => src.laps.get(c.number)!.at(-1)!.t_end // When this car's race ended.
  const inRace = (c: Car) => c.status === 'running' || endOf(c) >= flag // Still racing, or took the chequered flag. The others retired.
  const first = cars.find(inRace) // The leader.
  let before = 0, ahead = first // Gap of the car ahead, and that car.
  return cars.map((c) => { // One row per car...
    const s = stintAt(stints, c.number, c.lap) // Current stint.
    const tyre = { tyreAge: s ? s.tyre_age_at_start + c.lap - s.lap_start : null, stops: s ? s.stint_number - 1 : null } // Age, stops.
    if (!first || !inRace(c)) return { gap: 'OUT', interval: '', ...tyre } // Retired.
    if (c === first) return { gap: 'Leader', interval: '', ...tyre } // First car.
    const now = c.status === 'running' ? t : endOf(c) // A car that has finished keeps its final gap.
    const passed = timeAtDistance(src, first.number, distance(c)) // When the leader was where this car is now.
    const laps = Math.floor(distance(first) - distance(c)), lapsToAhead = Math.floor(distance(ahead!) - distance(c)) // Whole laps behind the leader and the car ahead.
    ahead = c // For the next car.
    if (passed == null) return { gap: laps >= 1 ? `+${laps} L` : '', interval: '', ...tyre } // No time known.
    const gap = Math.max(before, now - passed), interval = gap - before // Car places between two timing points are estimates, so a car listed behind never gets a smaller gap. The intervals always add up to the gap.
    before = gap // For the next car.
    return { gap: laps >= 1 ? `+${laps} L` : `+${gap.toFixed(1)}`, interval: lapsToAhead >= 1 ? `+${lapsToAhead} L` : `+${interval.toFixed(1)}`, ...tyre } // Lapped: show laps, like F1 TV.
  })
}
