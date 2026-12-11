// Tests for the pit what-if maths.
import { describe, expect, it } from 'vitest' // Test tools.
import type { DegFit, DegPoint } from './degradation' // Shapes.
import { movePit, pitLoss, raceCost, rng, whatIf, type Stint } from './pitwhatif' // Code under test.
import type { LapRow } from './types' // Shape.

const plan: Stint[] = [ // Soft laps 1-20, then hard laps 21-50.
  { compound: 'SOFT', start: 1, end: 20, age0: 0 },
  { compound: 'HARD', start: 21, end: 50, age0: 0 },
]
const fit = (compound: string, slope: number): DegFit => ({ compound, laps: 99, slope, intercept: 0, maxAge: 40 }) // A wear line.

describe('pit what-if', () => {
  it('adds up tyre time with the closed form', () => {
    const fits = new Map([['SOFT', fit('SOFT', 0.1)], ['HARD', fit('HARD', 0)]]) // Soft wears 0.1 s a lap, hard none.
    expect(raceCost(plan, fits)).toBeCloseTo(0.1 * (19 * 20) / 2) // Ages 0..19 on soft = 19 s.
    expect(raceCost(movePit(plan, 1, 10), fits)).toBeCloseTo(0.1 * (9 * 10) / 2) // Stop on lap 10: soft ages 0..9 = 4.5 s.
  })

  it('finds that pitting earlier helps when the soft wears fast and the hard does not', () => {
    const rand = rng(3) // Repeatable noise.
    const points: DegPoint[] = [] // Fake clean laps.
    for (let age = 0; age < 30; age++) for (let k = 0; k < 3; k++) {
      points.push({ driver: 'A', compound: 'SOFT', age, delta: 0.2 * age + (rand() - 0.5) * 0.2, lap: 1 })
      points.push({ driver: 'A', compound: 'HARD', age, delta: (rand() - 0.5) * 0.2, lap: 1 })
    }
    const res = whatIf(plan, 1, points, 100)! // Move the only stop.
    expect(res[0].lap).toBe(2) // Earliest candidate.
    expect(res.at(-1)!.lap).toBe(49) // Latest candidate.
    const early = res.find((r) => r.lap === 10)! // Pit on lap 10 instead of 20.
    expect(early.median).toBeLessThan(-5) // Clearly faster...
    expect(early.faster).toBe(1) // ...in every run.
    expect(res.find((r) => r.lap === 20)!.median).toBeCloseTo(0) // The real lap: no change.
  })

  it('measures pit loss from in-lap plus out-lap against normal laps', () => {
    const lap = (n: number, t: number, over: Partial<LapRow> = {}): LapRow => ({
      driver_number: 1, driver: 'A', lap_number: n, lap_duration: t, s1: null, s2: null, s3: null, compound: 'SOFT',
      tyre_age_laps: n, is_pit_out_lap: false, is_pit_in_lap: false, is_clean: true, ...over,
    })
    const laps = [lap(1, 90), lap(2, 90), lap(3, 100, { is_pit_in_lap: true, is_clean: false }),
      lap(4, 102, { is_pit_out_lap: true, is_clean: false }), lap(5, 90)]
    expect(pitLoss(laps)).toBe(22) // 100 + 102 - 2 x 90.
  })
})
