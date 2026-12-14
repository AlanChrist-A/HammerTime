// WHAT: tests for compare.ts (the time gap between two drivers along a lap).
import { describe, expect, it } from 'vitest' // Test tools.
import { elapsed, timeDelta } from './compare' // What we test.
import type { TracePoint } from './types' // Data shape.

const lap = (kmh: number[]): TracePoint[] => kmh.map((s, i) => ({ distance_m: i * 10, speed: s, throttle: 100, brake: 0 })) // Points every 10 m.

describe('compare', () => { // Group of tests for the compare maths.
  it('turns speed into time', () => { // Test: speed becomes time.
    expect(elapsed(lap([36, 36, 36])).get(20)).toBeCloseTo(2) // 36 km/h = 10 m/s, so 20 m takes 2 s.
  })
  it('shows where the slower driver loses time', () => { // Test: where time is lost.
    const d = timeDelta(lap([36, 36, 36]), lap([36, 18, 18])) // B drops to 5 m/s after the first point.
    expect(d.map((p) => p.delta)).toEqual([0, 0.333, 1.333]) // Gap grows: 10 m at 7.5 m/s = 1.333 s vs 1 s, then +1 s.
  })
  it('only compares distances both drivers have', () => { // Test: only shared distances.
    expect(timeDelta(lap([36, 36, 36]), lap([36, 36])).length).toBe(2) // B's trace is shorter.
  })
})
