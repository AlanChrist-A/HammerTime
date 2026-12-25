// WHAT: tests for the browser replay. Same made-up race as tests/test_api.py, so Python and TypeScript must agree.
// RUN: `npm test` in web/.
import { describe, expect, it } from 'vitest' // Test tools.
import { randomMoment, ReplayClock, ReplaySource } from './replay' // What we test.
import type { Timeline } from './types' // Data shape.

const lap = (d: number, n: number) => ({ // One 100 s lap; car 2 is 0.5 s behind car 1.
  driver_number: d, driver: d === 1 ? 'AAA' : 'BBB', lap_number: n, compound: 'SOFT', team_colour: 'ffffff', // A made-up lap: car 2 is always 0.5 s behind car 1...
  t_start: (n - 1) * 100 + (d - 1) * 0.5, t_end: n * 100 + (d - 1) * 0.5, // ...each lap is 100 s.
})
const tl: Timeline = { // Two drivers, two laps, a swap at 150 s, a safety car 50-60 s.
  session_key: 100, // A made-up race...
  laps: [lap(1, 1), lap(1, 2), lap(2, 1), lap(2, 2)], // ...2 laps for 2 cars...
  positions: [{ driver_number: 1, t: 0, position: 1 }, { driver_number: 2, t: 0, position: 2 }, // ...car 1 leads...
    { driver_number: 1, t: 150, position: 2 }, { driver_number: 2, t: 150, position: 1 }], // ...until car 2 passes at 150 s...
  status: [{ status: 'SC', t_start: 50, t_end: 60 }], // ...and a safety car from 50 to 60 s.
}

describe('ReplaySource', () => { // Matches test_replay_source_frames in Python.
  const src = new ReplaySource(tl) // The replay source under test.
  it('knows the race length', () => expect(src.duration).toBe(200.5)) // BBB's last lap ends at 200.5 s.
  it('places cars by lap fraction under the safety car', () => { // Test: car places under the safety car.
    const f = src.frame(55) // The race at 55 s.
    expect(f.flag).toBe('SC') // Safety car is out.
    expect(f.cars.map((c) => c.progress)).toEqual([0.55, 0.545]) // 55 % and 54.5 % round the lap.
  })
  it('applies position changes', () => { // Test: places change.
    const f = src.frame(160) // The race at 160 s.
    expect(f.cars.map((c) => c.driver)).toEqual(['BBB', 'AAA']) // BBB now leads.
    expect(f.cars[0].lap).toBe(2) // On lap 2.
  })
  it('stops finished cars', () => expect(src.frame(200.2).cars[1].status).toBe('stopped')) // Test: a car stops when its race is over.
  it('keeps team colours', () => expect(src.colours.get('AAA')).toBe('#ffffff')) // Test: "ffffff" in the data becomes "#ffffff".
})

describe('safety car', () => { // Same cases as test_safety_car in tests/test_api.py.
  const at = (status: Timeline['status']) => new ReplaySource({ ...tl, status }) // The made-up race with other flags.
  it('waits at the pit exit, leads the field, and goes in at the end of the lap', () => { // Test: the whole outing.
    const src = at([{ status: 'SC', t_start: 50, t_end: 199, t_in: 150 }]) // Out at 50 s, called in at 150 s.
    expect(src.frame(49).safety_car).toBeNull() // Not out yet.
    expect(src.frame(55)).toMatchObject({ flag: 'SC', safety_car: 0.02 }) // Waiting at the pit exit.
    expect(src.frame(120).safety_car).toBeCloseTo(0.22) // Just ahead of the leader, who is at 0.20.
    expect(src.frame(160)).toMatchObject({ flag: 'SC_IN', safety_car: 0.62 }) // "In this lap": still leading.
    expect(src.frame(198.5)).toMatchObject({ flag: 'SC_IN', safety_car: null }) // Reached the pits before the leader's lap ended.
  })
  it('says the virtual safety car is ending, with no car on track', () => { // Test: VSC messages.
    const src = at([{ status: 'VSC', t_start: 50, t_end: 80, t_in: 80 }]) // Ending announced at 80 s.
    expect([55, 85, 94].map((t) => src.frame(t).flag)).toEqual(['VSC', 'VSC_END', 'GREEN']) // On, ending, over.
    expect(src.frame(55).safety_car).toBeNull() // Virtual: no real car.
  })
  it('shows yellow flags, flags for one car, restarts and the finish', () => { // Test: everything else race control sends.
    const src = new ReplaySource({ ...tl, status: [], yellow: [{ sector: 7, double: true, t_start: 10, t_end: 20 }], // A double yellow.
      events: [{ kind: 'BLUE', driver_number: 2, t: 30, t_end: null, detail: null }, { kind: 'RESTART', driver_number: null, t: 50, t_end: 60, detail: 'rolling' }] }) // A blue flag; a restart.
    expect([15, 25].map((t) => src.frame(t).yellow)).toEqual([[{ sector: 7, double: true }], []]) // On, then clear.
    expect([31, 46].map((t) => src.frame(t).car_flags)).toEqual([{ 2: { kind: 'BLUE', detail: null } }, {}]) // Shown for 15 s.
    expect([49, 55, 119, 121, 200].map((t) => src.frame(t).flag)).toEqual(['GREEN', 'ROLLING', 'ROLLING', 'GREEN', 'CHEQUERED']) // From leaving the pits to a minute after the start; then the winner's finish.
  })
  it('lets a red flag win over the safety car', () => { // Test: both at once.
    const src = at([{ status: 'SC', t_start: 50, t_end: 199 }, { status: 'RED', t_start: 70, t_end: 199 }]) // Stopped at 70 s.
    expect(src.frame(80)).toMatchObject({ flag: 'RED', safety_car: null }) // Red, and no safety car dot.
  })
})

describe('randomMoment', () => { // Where the home page joins the race.
  it('stays in the middle and avoids the safety car', () => { // Test: three made-up random numbers.
    const src = new ReplaySource(tl) // 200.5 s long, safety car from 50 to 60 s.
    const rolls = [0.05, 0.5] // The first lands on 55 s (safety car), the second on 100 s.
    expect(randomMoment(src, () => rolls.shift()!)).toBeCloseTo(100.25) // The safety car moment is skipped.
    expect(randomMoment(src, () => 0.05)).toBeCloseTo(55.1, 0) // Nothing but safety car: still gives a moment.
  })
})

describe('ReplayClock', () => { // Matches test_clock in Python.
  it('plays, speeds up, seeks and stops at the end', () => { // Test: the clock.
    const c = new ReplayClock(100) // A 100 s race.
    expect(c.tick(1)).toBe(0) // Paused.
    c.playing = true // Play.
    c.setSpeed(8) // 8x.
    expect(c.tick(0.25)).toBe(2) // 8x.
    c.seek(99) // Jump to 99 s.
    c.tick(1) // One second later...
    expect(c.t).toBe(100) // ...it stops at the end...
    expect(c.playing).toBe(false) // ...and pauses.
    expect(() => c.setSpeed(3)).toThrow() // 3x is not an allowed speed.
  })
})

describe('running order', () => { // Same cases as test_order_without_a_feed in tests/test_api.py.
  const at = (d: number, n: number, t_start: number, t_end: number) => ({ ...lap(d, n), t_start, t_end }) // One lap with our own times.
  const old: Timeline = { // Abu Dhabi 2021 in small: car 1 leads until the last lap, and only places at the end of each lap are known.
    ...tl, feed: false, laps: [at(1, 1, 0, 100), at(1, 2, 100, 192), at(2, 1, 0, 100.4), at(2, 2, 100.4, 190), at(3, 1, 0, 105)], // Car 2 is faster on lap 2; car 3 retires after lap 1.
    positions: [{ driver_number: 1, t: 0, position: 1 }, { driver_number: 2, t: 0, position: 2 }, { driver_number: 3, t: 0, position: 3 }, // The grid...
      { driver_number: 2, t: 190, position: 1 }, { driver_number: 1, t: 192, position: 2 }], // ...and the result.
  }
  const order = (tl: Timeline, t: number) => new ReplaySource(tl).frame(t).cars.map((c) => c.number) // Car numbers, leader first.
  it('shows a pass during the lap, not after it', () => { // The bug: car 1 stayed ahead until the finish line.
    expect([0, 50, 105, 150, 189].map((t) => order(old, t)[0])).toEqual([1, 1, 1, 2, 2]) // Car 2 leads well before the end of lap 2.
  })
  it('puts retired cars last and never gives two cars the same place', () => { // A retired car used to keep its old place.
    const f = new ReplaySource({ ...tl, laps: [...tl.laps, at(3, 1, 0, 90)], positions: [...tl.positions, { driver_number: 3, t: 0, position: 1 }] }).frame(120) // Car 3 led and stopped.
    expect(f.cars.map((c) => [c.number, c.position])).toEqual([[1, 1], [2, 2], [3, 3]]) // Below the cars still racing.
  })
  it('ends with the official order', () => expect([199, 201].map((t) => order({ ...tl, result: [1, 2] }, t)[0])).toEqual([2, 1])) // Car 2 wins on the road and gets a penalty.
  it('uses sector times to place a car', () => { // Two thirds of the lap time went by in sector 1.
    const src = new ReplaySource({ ...tl, splits: [0.3, 0.7], laps: [{ ...lap(1, 1), s1: 60, s2: 20 }] }) // Slow in sector 1.
    expect([30, 60, 70, 90].map((t) => src.carAt(1, t)!.progress)).toEqual([0.15, 0.3, 0.5, 0.85]) // The timing lines are at 30 % and 70 %.
  })
})
