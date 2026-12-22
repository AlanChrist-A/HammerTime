// WHAT: tests for the pit what-if maths.
import { describe, expect, it } from 'vitest' // Test tools.
import type { DegFit, DegPoint } from './degradation' // Shapes.
import { finishPlace, movePit, pitLoss, raceCost, rng, whatIf, type Stint } from './pitwhatif' // Code under test.
import type { LapRow } from './types' // Shape.

const plan: Stint[] = [ // Soft laps 1-20, then hard laps 21-50.
  { compound: 'SOFT', start: 1, end: 20, age0: 0 }, // Stint 1: soft tyres, laps 1-20.
  { compound: 'HARD', start: 21, end: 50, age0: 0 }, // Stint 2: hard tyres, laps 21-50.
]
const fit = (compound: string, slope: number): DegFit => ({ compound, laps: 99, slope, intercept: 0, maxAge: 40 }) // A wear line.

describe('pit what-if', () => { // Group of tests for the pit what-if.
  it('adds up tyre time with the closed form', () => { // Test: the stint cost sum.
    const fits = new Map([['SOFT', fit('SOFT', 0.1)], ['HARD', fit('HARD', 0)]]) // Soft wears 0.1 s a lap, hard none.
    expect(raceCost(plan, fits)).toBeCloseTo(0.1 * (19 * 20) / 2) // Ages 0..19 on soft = 19 s.
    expect(raceCost(movePit(plan, 1, 10), fits)).toBeCloseTo(0.1 * (9 * 10) / 2) // Stop on lap 10: soft ages 0..9 = 4.5 s.
  })

  it('finds that pitting earlier helps when the soft wears fast and the hard does not', () => { // Test: the best stop lap.
    const rand = rng(3) // Repeatable noise.
    const points: DegPoint[] = [] // Fake clean laps.
    for (let age = 0; age < 30; age++) for (let k = 0; k < 3; k++) { // 3 fake laps for every tyre age...
      points.push({ driver: 'A', compound: 'SOFT', age, delta: 0.2 * age + (rand() - 0.5) * 0.2, lap: 1 }) // ...soft: 0.2 s slower per lap of age, plus noise...
      points.push({ driver: 'A', compound: 'HARD', age, delta: (rand() - 0.5) * 0.2, lap: 1 }) // ...hard: no wear, just noise.
    }
    const res = whatIf(plan, 1, points, undefined, 100)! // Move the only stop.
    expect(res[0].lap).toBe(2) // Earliest candidate.
    expect(res.at(-1)!.lap).toBe(49) // Latest candidate.
    const early = res.find((r) => r.lap === 10)! // Pit on lap 10 instead of 20.
    expect(early.median).toBeLessThan(-5) // Clearly faster...
    expect(early.faster).toBe(1) // ...in every run.
    expect(res.find((r) => r.lap === 20)!.median).toBeCloseTo(0) // The real lap: no change.
    const soft = whatIf(plan, 1, points, 'SOFT', 100)! // Now fit soft tyres at the stop instead of hard.
    expect(soft.find((r) => r.lap === 20)!.median).toBeGreaterThan(50) // 30 laps on the fast-wearing tyre: far slower.
    expect(whatIf(plan, 1, points, 'WET', 100)).toBeNull() // No laps on that tyre in this race: no answer.
  })

  it('turns seconds into a finishing place', () => { // Test: the estimated result.
    const end = (driver: string, lap_number: number, t_end: number) => ({ driver_number: 1, driver, lap_number, t_start: 0, t_end, compound: null, team_colour: null }) // A last lap.
    const laps = [end('A', 50, 1000), end('B', 50, 1003), end('C', 50, 1010), end('D', 49, 1005), end('E', 5, 100)] // A wins, D is a lap down, E retired.
    expect(finishPlace(laps, 'C', -8)).toEqual({ from: 3, to: 2, cars: ['B'] }) // 8 s faster: ahead of B, not A.
    expect(finishPlace(laps, 'A', 5)).toEqual({ from: 1, to: 2, cars: ['B'] }) // 5 s slower: B gets past.
    expect(finishPlace(laps, 'C', 500)).toEqual({ from: 3, to: 3, cars: [] }) // The lapped car never gains the place.
    expect(finishPlace(laps, 'E', -8)).toBeNull() // Retired.
  })

  it('measures pit loss from in-lap plus out-lap against normal laps', () => { // Test: the measured pit stop.
    const lap = (n: number, t: number, over: Partial<LapRow> = {}): LapRow => ({ // A made-up lap...
      driver_number: 1, driver: 'A', lap_number: n, lap_duration: t, s1: null, s2: null, s3: null, compound: 'SOFT', // ...with fixed values...
      tyre_age_laps: n, is_pit_out_lap: false, is_pit_in_lap: false, is_clean: true, ...over, // ...that "over" can change.
    })
    const laps = [lap(1, 90), lap(2, 90), lap(3, 100, { is_pit_in_lap: true, is_clean: false }), // Normal laps, an in-lap 10 s slow...
      lap(4, 102, { is_pit_out_lap: true, is_clean: false }), lap(5, 90)] // ...an out-lap 12 s slow, then a normal lap.
    expect(pitLoss(laps)).toBe(22) // 100 + 102 - 2 x 90.
  })
})
