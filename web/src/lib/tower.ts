// WHAT: the extra timing-tower columns of the replay (Phase 14): gap to the leader, interval to the car ahead,
//       tyre age and pit stops at the current moment.
// WHY: kept outside replay.ts so the Car shape (shared with the Python live replay) does not change. Works in both
//      replay modes, because it only needs the timeline and the stints, which the page loads anyway.
import type { ReplaySource } from './replay' // Lap lookups.
import type { Car, StintRow } from './types' // Data shapes.

export const distance = (c: Car) => c.lap - 1 + c.progress // Laps covered so far, e.g. 12.5 = halfway round lap 13.

export function timeAtDistance(src: ReplaySource, driver: number, d: number): number | null { // When this car was at distance d.
  const lapNo = Math.floor(d) + 1 // The lap that contains d.
  const lap = src.laps.get(driver)?.find((l) => l.lap_number === lapNo) // That lap of this car.
  if (!lap) return null // Not timed: we cannot tell.
  return lap.t_start + (d - (lapNo - 1)) * (lap.t_end - lap.t_start) // Same "fraction of the lap" estimate as the map.
}

export function gapText(src: ReplaySource, ahead: Car, car: Car, t: number): string { // How far `car` is behind `ahead`.
  const laps = distance(ahead) - distance(car) // Distance between them in laps.
  if (laps >= 1) return `+${Math.floor(laps)} L` // Lapped: show laps, like F1 TV.
  const passed = timeAtDistance(src, ahead.number, distance(car)) // When the car ahead was where this car is now.
  if (passed == null) return '' // Unknown.
  return `+${Math.max(0, t - passed).toFixed(1)}` // Time since then = the gap in seconds (never below 0).
}

export function stintAt(stints: StintRow[], driver: number, lap: number): StintRow | undefined { // The stint a car is on.
  return stints.find((s) => s.driver_number === driver && s.lap_start <= lap && (s.lap_end == null || lap <= s.lap_end)) // The stint whose laps include this lap.
}

export interface TowerRow { gap: string; interval: string; tyreAge: number | null; stops: number | null } // Extra columns.

export function towerRows(src: ReplaySource, stints: StintRow[], cars: Car[], t: number): TowerRow[] { // One row per car, same order.
  const running = cars.filter((c) => c.status === 'running') // Gaps only between cars still racing.
  return cars.map((c) => { // One row per car...
    const s = stintAt(stints, c.number, c.lap) // Current stint.
    const tyre = { tyreAge: s ? s.tyre_age_at_start + c.lap - s.lap_start : null, stops: s ? s.stint_number - 1 : null } // Age, stops.
    const i = running.indexOf(c) // Place among running cars.
    if (i < 0) return { gap: 'OUT', interval: '', ...tyre } // Finished or retired.
    if (i === 0) return { gap: 'Leader', interval: '', ...tyre } // First car.
    return { gap: gapText(src, running[0], c, t), interval: gapText(src, running[i - 1], c, t), ...tyre } // ...gap to the leader, interval to the car ahead, tyre.
  })
}
