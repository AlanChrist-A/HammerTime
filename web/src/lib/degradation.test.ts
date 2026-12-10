// WHAT: tests for degradation.ts (fuel-corrected lap times and wear lines).
import { describe, expect, it } from 'vitest' // Test tools.
import { degFits, degPoints, FUEL_S_PER_LAP, fitLine, median } from './degradation' // What we test.
import type { LapRow } from './types' // Data shape.

const lap = (driver: string, n: number, t: number | null, compound = 'SOFT', age = n, clean = true): LapRow => ({ // A small fake lap.
  driver_number: 1, driver, lap_number: n, lap_duration: t, s1: null, s2: null, s3: null,
  compound, tyre_age_laps: age, is_pit_out_lap: false, is_pit_in_lap: false, is_clean: clean,
})

describe('median', () => {
  it('finds the middle value', () => {
    expect(median([3, 1, 2])).toBe(2)
    expect(median([4, 1, 2, 3])).toBe(2.5)
  })
})

describe('fitLine', () => {
  it('finds an exact line', () => {
    const f = fitLine([0, 1, 2, 3], [1, 3, 5, 7]) // y = 2x + 1.
    expect(f.slope).toBeCloseTo(2)
    expect(f.intercept).toBeCloseTo(1)
  })
})

describe('degPoints', () => {
  it('adds the fuel back so a steady lap time shows as wear', () => {
    const ps = degPoints([lap('AAA', 2, 90), lap('AAA', 3, 90), lap('AAA', 4, 90)]) // Same raw time each lap.
    expect(ps[2].delta - ps[0].delta).toBeCloseTo(2 * FUEL_S_PER_LAP) // Two laps lighter but not faster = tyres lost that.
  })
  it('skips laps that are not clean, untimed or far off pace', () => {
    const ps = degPoints([lap('AAA', 2, 90), lap('AAA', 3, 90), lap('AAA', 4, null), lap('AAA', 5, 90, 'SOFT', 5, false), lap('AAA', 6, 99)])
    expect(ps.length).toBe(2) // Only laps 2 and 3 stay (lap 6 is 9 s slow).
  })
})

describe('degFits', () => {
  it('fits one line per compound with enough laps, soft first', () => {
    const hard = Array.from({ length: 12 }, (_, i) => lap('AAA', i + 2, 90, 'HARD', i)) // 12 hard laps.
    const soft = Array.from({ length: 12 }, (_, i) => lap('BBB', i + 2, 89, 'SOFT', i)) // 12 soft laps.
    const few = [lap('CCC', 2, 90, 'MEDIUM', 1)] // Only 1 medium lap: no line.
    const fits = degFits(degPoints([...hard, ...soft, ...few]))
    expect(fits.map((f) => f.compound)).toEqual(['SOFT', 'HARD'])
    expect(fits[0].slope).toBeCloseTo(FUEL_S_PER_LAP) // Steady raw times = the fuel rate of wear.
  })
})
