// WHAT: the maths for the Corner analysis page (Phase 11): how one driver compares with the best driver at each corner.
import type { CornerRow } from './types' // Data shape.

export interface CornerView { // One corner, as the page shows it.
  corner: number // Corner number.
  progress: number // Where it is, as a fraction of the lap (0 to 1), for the map.
  min: number // This driver's minimum speed (km/h).
  best: number // The highest minimum speed of any driver here.
  bestDriver: string // Who that was.
  lost: number // best - min: km/h this driver is slower than the best at the apex (0 = this driver is the best).
  exit: number | null // This driver's exit speed.
  brake: number | null // This driver's braking point.
}

export function cornerView(rows: CornerRow[], driver: string): CornerView[] { // All corners for one driver.
  const byCorner = new Map<number, CornerRow[]>() // corner -> every driver's row there.
  rows.forEach((r) => byCorner.set(r.corner, [...(byCorner.get(r.corner) ?? []), r])) // Group the rows.
  const out: CornerView[] = [] // The answer.
  byCorner.forEach((all, corner) => { // For each corner...
    const mine = all.find((r) => r.driver === driver) // This driver's row.
    if (!mine) return // This driver has no laps here: skip.
    const top = all.reduce((a, b) => (b.min_speed_kmh > a.min_speed_kmh ? b : a)) // The fastest driver through this corner.
    const len = mine.track_length_m || Math.max(...rows.map((r) => r.corner_distance_m)) * 1.05 // Lap length (rough guess if missing).
    out.push({ // ...save one row:
      corner, progress: (mine.corner_distance_m / len) % 1, min: mine.min_speed_kmh, best: top.min_speed_kmh, bestDriver: top.driver, // where it is on the lap, my speed, the best speed and who...
      lost: Math.round((top.min_speed_kmh - mine.min_speed_kmh) * 10) / 10, exit: mine.exit_speed_kmh, brake: mine.brake_start_m, // ...km/h lost, exit speed, braking point...
    })
  })
  return out.sort((a, b) => a.corner - b.corner) // Track order.
}

export function heat(lost: number): string { // km/h lost -> colour: green (0) through yellow to red (8 or more).
  const t = Math.min(lost / 8, 1) // 0 to 1.
  return `hsl(${Math.round(120 * (1 - t))} 80% 50%)` // Hue 120 = green, 60 = yellow, 0 = red.
}
