// WHAT: the maths for the Ideal lap page (Phase 12): best sectors added up, per driver and for the whole field.
import type { IdealRow } from './types' // Data shape.

export type Sector = 'best_s1' | 'best_s2' | 'best_s3' // The three sector columns.
export const SECTORS: Sector[] = ['best_s1', 'best_s2', 'best_s3'] // In lap order.

export interface Dream { // The "dream lap": the best time anyone set in each sector, added up.
  sectors: { time: number; driver: string }[] // Best time and who set it, for S1, S2, S3.
  total: number // Their sum.
}

export function dreamLap(rows: IdealRow[]): Dream | null { // Whole-field ideal lap.
  const sectors = SECTORS.map((s) => { // For each sector...
    const timed = rows.filter((r) => r[s] != null) // ...drivers with a time there...
    if (!timed.length) return null // ...none: no dream lap.
    const top = timed.reduce((a, b) => (b[s]! < a[s]! ? b : a)) // ...the fastest one.
    return { time: top[s]!, driver: top.driver } // The best time in this sector and who set it.
  })
  if (sectors.some((x) => x == null)) return null // A sector nobody has: give up.
  const ok = sectors as { time: number; driver: string }[] // All three exist now.
  return { sectors: ok, total: round3(ok.reduce((sum, x) => sum + x.time, 0)) } // Add them up.
}

export function ranked(rows: IdealRow[]): IdealRow[] { // Drivers with an ideal lap, fastest ideal first.
  return rows.filter((r) => r.ideal_lap != null).sort((a, b) => a.ideal_lap! - b.ideal_lap!) // Only drivers with an ideal lap, fastest first.
}

export function lapTime(s: number): string { // Seconds -> "1:32.456".
  const m = Math.floor(s / 60) // Whole minutes.
  return `${m}:${(s - m * 60).toFixed(3).padStart(6, '0')}` // Seconds part always like "05.123".
}

const round3 = (x: number) => Math.round(x * 1000) / 1000 // Keep milliseconds only (avoids 0.1 + 0.2 = 0.30000000000000004).
