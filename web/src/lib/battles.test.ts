// WHAT: tests for the battle detector with a tiny fake race: BBB follows AAA closely, then passes on lap 5.
import { describe, expect, it } from 'vitest' // Test tools.
import { detectBattles, groupBattles, type CloseRow } from './battles' // Code under test.
import type { LapRow, TimelineLap } from './types' // Data shapes.

const close = (lap: number, d: number, code: string, a: number, aCode: string, gap: number): CloseRow => // One close lap.
  ({ lap_number: lap, driver_number: d, driver: code, ahead_number: a, ahead_driver: aCode, gap_s: gap }) // One "close" row: lap, driver, the car ahead and the gap.

const rows: CloseRow[] = [ // BBB 0.5 s behind AAA on laps 2-4, then AAA behind BBB on laps 5-6. CCC close to BBB on 2 laps only.
  close(2, 2, 'BBB', 1, 'AAA', 0.5), close(3, 2, 'BBB', 1, 'AAA', 0.4), close(4, 2, 'BBB', 1, 'AAA', 0.3), // BBB within 1 s behind AAA on laps 2-4...
  close(5, 1, 'AAA', 2, 'BBB', 0.6), close(6, 1, 'AAA', 2, 'BBB', 0.9), // ...then AAA behind BBB after the pass on lap 5...
  close(1, 3, 'CCC', 2, 'BBB', 0.8), close(2, 3, 'CCC', 2, 'BBB', 0.8), // ...and a short 2-lap run for CCC, too short to count.
]

const tl: TimelineLap[] = [1, 2, 3, 4, 5, 6].flatMap((n) => [ // Line crossings: AAA first until lap 4, BBB first from lap 5.
  { driver_number: 1, driver: 'AAA', lap_number: n, t_start: 0, t_end: 100 * n + (n >= 5 ? 0.5 : 0), compound: null, team_colour: null }, // AAA's laps: slower from lap 5.
  { driver_number: 2, driver: 'BBB', lap_number: n, t_start: 0, t_end: 100 * n + (n >= 5 ? 0 : 0.5), compound: null, team_colour: null }, // BBB's laps: faster from lap 5, so BBB leads.
])

const lap = (d: number, n: number, pitIn: boolean): LapRow => ({ // A lap row; only the pit flag matters here.
  driver_number: d, driver: '', lap_number: n, lap_duration: null, s1: null, s2: null, s3: null, compound: null, // A made-up lap with only the pit flag set...
  tyre_age_laps: null, is_pit_out_lap: false, is_pit_in_lap: pitIn, is_clean: false, // ...the rest empty.
})

describe('battles', () => { // Group of tests for the battle detector.
  it('joins close laps of the same pair into one battle and drops short ones', () => { // Test: joining laps into battles.
    const bs = groupBattles(rows) // Without passes.
    expect(bs).toHaveLength(1) // CCC-BBB (2 laps) is too short.
    expect(bs[0]).toMatchObject({ a: 'AAA', b: 'BBB', start: 2, end: 6, closeLaps: 5, minGap: 0.3 }) // One battle from lap 2 to 6, closest gap 0.3 s.
  })

  it('splits a pair into two battles after a long break', () => { // Test: a long break splits a battle.
    const far = [2, 3, 4, 9, 10, 11].map((n) => close(n, 2, 'BBB', 1, 'AAA', 0.5)) // Laps 5-8 missing.
    expect(groupBattles(far).map((b) => [b.start, b.end])).toEqual([[2, 4], [9, 11]]) // Two battles, not one.
  })

  it('finds the pass on lap 5', () => { // Test: the pass is found.
    expect(detectBattles(rows, tl, [])[0].passes).toEqual([{ lap: 5, by: 'BBB', on: 'AAA' }]) // BBB passed AAA on lap 5.
  })

  it('ignores a swap caused by a pit stop', () => { // Test: a pit stop is not a pass.
    expect(detectBattles(rows, tl, [lap(1, 5, true)])[0].passes).toEqual([]) // AAA pitted on lap 5.
  })
})
