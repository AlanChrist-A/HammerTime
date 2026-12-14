// WHAT: tests for corners.ts (one driver vs the best driver at each corner).
import { describe, expect, it } from 'vitest' // Test tools.
import { cornerView, heat } from './corners' // What we test.
import type { CornerRow } from './types' // Data shape.

const row = (driver: string, corner: number, min: number): CornerRow => ({ // A small fake row.
  driver, corner, corner_distance_m: corner * 1000, min_speed_kmh: min, brake_start_m: -100, full_throttle_m: 80, // A made-up corner row: driver, corner, distance, speeds...
  exit_speed_kmh: min + 50, track_length_m: 4000, laps: 10, // ...exit speed, track length, lap count.
})

describe('cornerView', () => { // Group of tests for the corner view.
  const rows = [row('AAA', 2, 150), row('BBB', 2, 155), row('AAA', 1, 90), row('BBB', 1, 88)] // Two corners, out of order.
  it('compares the driver with the best at each corner, in track order', () => { // Test: comparing with the best.
    const v = cornerView(rows, 'AAA') // AAA's view.
    expect(v.map((c) => [c.corner, c.progress, c.lost, c.bestDriver])).toEqual([[1, 0.25, 0, 'AAA'], [2, 0.5, 5, 'BBB']]) // Corner 1: AAA is best; corner 2: BBB is 5 km/h quicker.
  })
  it('skips corners the driver has no data for', () => { // Test: missing corners.
    expect(cornerView([row('BBB', 1, 90)], 'AAA')).toEqual([]) // No AAA rows: nothing to show.
  })
})

describe('heat', () => { // Group of tests for the colour scale.
  it('goes from green to red', () => { // Test: green to red.
    expect(heat(0)).toBe('hsl(120 80% 50%)') // Best = green.
    expect(heat(20)).toBe('hsl(0 80% 50%)') // 8+ km/h lost = red.
  })
})
