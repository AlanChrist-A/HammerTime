// WHAT: tests for tower.ts (gaps, tyre age and pit stops in the timing tower).
import { describe, expect, it } from 'vitest' // Test tools.
import { ReplaySource } from './replay' // Lap lookups.
import { stintAt, towerRows } from './tower' // What we test.
import type { StintRow, Timeline } from './types' // Data shapes.

const lap = (d: number, n: number, len: number) => ({ // One lap; car d starts each lap later by its slower pace.
  driver_number: d, driver: ['', 'AAA', 'BBB', 'CCC'][d], lap_number: n, compound: 'SOFT', team_colour: 'ffffff', // A made-up lap for car d...
  t_start: (n - 1) * len, t_end: n * len, // ...each lap "len" seconds long.
})
const tl: Timeline = { // AAA laps in 100 s, BBB in 102 s, CCC in 200 s (very slow, gets lapped).
  session_key: 1, // A made-up race...
  laps: [1, 2, 3].flatMap((d) => [1, 2, 3].map((n) => lap(d, n, [0, 100, 102, 200][d]))), // ...3 cars, 3 laps; car 3 is very slow...
  positions: [1, 2, 3].map((d) => ({ driver_number: d, t: 0, position: d })), // ...cars start in number order...
  status: [], // ...no flags.
}
const stints: StintRow[] = [ // AAA pits after lap 1 onto used tyres.
  { driver_number: 1, driver: 'AAA', stint_number: 1, compound: 'SOFT', lap_start: 1, lap_end: 1, stint_laps: 1, tyre_age_at_start: 0 }, // AAA stint 1: soft, lap 1.
  { driver_number: 1, driver: 'AAA', stint_number: 2, compound: 'HARD', lap_start: 2, lap_end: 3, stint_laps: 2, tyre_age_at_start: 3 }, // AAA stint 2: hard, laps 2-3, tyres already 3 laps old.
]

describe('towerRows', () => { // Group of tests for the timing tower.
  const src = new ReplaySource(tl) // The replay source.
  const rows = (t: number) => towerRows(src, stints, src.frame(t).cars, t) // Tower rows at time t.
  it('gives the leader no gap and the next car its time behind', () => { // Test: gaps.
    const r = rows(250) // AAA is halfway round lap 3.
    expect(r[0].gap).toBe('Leader') // The leader shows "Leader".
    expect(r[1].gap).toBe('+4.9') // BBB has done 2 + 46/102 = 2.451 laps; AAA was there at 245.1 s.
    expect(r[1].interval).toBe('+4.9') // The car ahead of BBB is the leader, so interval = gap.
  })
  it('shows lapped cars in laps', () => { // Test: lapped cars.
    expect(rows(250)[2].gap).toBe('+1 L') // CCC has done 1.25 laps, AAA 2.5.
  })
  it('never gives a car behind a smaller gap than the car ahead', () => { // Test: the order can change a moment before the estimated places do.
    const swapped = [...src.frame(250).cars].reverse().map((c) => (c.number === 3 ? { ...c, lap: 3, progress: 0.4 } : c)) // Pretend order: CCC, BBB, AAA. AAA is really in front.
    expect(towerRows(src, stints, swapped, 250).map((r) => [r.gap, r.interval])).toEqual([['Leader', ''], ['+0.0', '+0.0'], ['+0.0', '+0.0']]) // Nothing negative, nothing out of step.
  })
  it('keeps the final gaps after the flag and marks only retired cars OUT', () => { // Test: the end of the race.
    const early = new ReplaySource({ ...tl, laps: tl.laps.filter((l) => l.driver_number !== 3 || l.lap_number === 1) }) // CCC stops after one lap, at 200 s; the winner finishes at 300 s.
    expect(towerRows(early, stints, early.frame(700).cars, 700).map((r) => r.gap)).toEqual(['Leader', '+6.0', 'OUT']) // BBB took 306 s.
  })
  it('shows no gap for a car that the stewards moved down', () => { // Test: the official order after a penalty.
    const moved = new ReplaySource({ ...tl, laps: tl.laps.filter((l) => l.driver_number < 3), result: [2, 1] }) // AAA wins by 6 s, but the win goes to BBB.
    expect(towerRows(moved, stints, moved.frame(306).cars, 306).map((r) => r.gap)).toEqual(['Leader', '']) // "+0.0" would be wrong.
  })
  it('counts pit stops and tyre age from the stints', () => { // Test: pit stops and tyre age.
    const r = rows(250) // Rows at 250 s.
    expect(r[0].stops).toBe(1) // AAA is on its second stint.
    expect(r[0].tyreAge).toBe(4) // 3 laps old at the start of lap 2, now on lap 3.
    expect(r[1].stops).toBeNull() // No stint data for BBB.
  })
})

describe('stintAt', () => { // Group of tests for stintAt.
  it('finds the stint that holds the lap', () => { // Test: finding the stint.
    expect(stintAt(stints, 1, 1)?.compound).toBe('SOFT') // Lap 1: soft.
    expect(stintAt(stints, 1, 3)?.compound).toBe('HARD') // Lap 3: hard.
  })
})
