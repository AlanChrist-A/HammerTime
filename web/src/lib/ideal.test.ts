// WHAT: tests for ideal.ts (best sectors added up).
import { describe, expect, it } from 'vitest' // Test tools.
import { dreamLap, lapTime, ranked } from './ideal' // What we test.
import type { IdealRow } from './types' // Data shape.

const row = (driver: string, s1: number | null, s2: number, s3: number): IdealRow => ({ // A small fake row.
  driver, best_lap: 100, best_s1: s1, best_s2: s2, best_s3: s3, // A made-up row: best lap and best sectors...
  ideal_lap: s1 == null ? null : s1 + s2 + s3, time_lost: null, // ...and the ideal lap (sum of the sectors).
})

describe('dreamLap', () => { // Group of tests for the dream lap.
  it('takes the best sector from anyone and adds them up', () => { // Test: best sectors from anyone.
    const d = dreamLap([row('AAA', 30.1, 40.2, 29.0), row('BBB', 30.0, 40.5, 29.1)]) // Two drivers.
    expect(d?.sectors.map((x) => x.driver)).toEqual(['BBB', 'AAA', 'AAA']) // S1 from BBB, S2 and S3 from AAA.
    expect(d?.total).toBe(99.2) // 30.0 + 40.2 + 29.0, no float noise.
  })
  it('gives up when a sector has no times', () => { // Test: a missing sector.
    expect(dreamLap([row('AAA', null, 40, 29)])).toBeNull() // No dream lap.
  })
})

describe('ranked', () => { // Group of tests for the ranking.
  it('drops drivers without an ideal lap and sorts fastest first', () => { // Test: sort and drop.
    expect(ranked([row('AAA', 31, 40, 29), row('BBB', null, 40, 29), row('CCC', 30, 40, 29)]).map((r) => r.driver)).toEqual(['CCC', 'AAA']) // BBB has no ideal lap; CCC is fastest.
  })
})

describe('lapTime', () => { // Group of tests for the lap-time text.
  it('formats minutes and seconds', () => { // Test: minutes and seconds.
    expect(lapTime(92.456)).toBe('1:32.456') // Over a minute.
    expect(lapTime(65.1)).toBe('1:05.100') // Seconds get a leading zero.
  })
})
