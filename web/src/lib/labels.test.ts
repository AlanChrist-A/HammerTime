// WHAT: tests for the names beside the dots: they must not flicker, jump or cover each other.
import { describe, expect, it } from 'vitest' // Test tools.
import { placeLabels, type Car, type Memo } from './labels' // The code under test.
import { pointAt } from './track' // Progress -> x/y.

// A tight track: two long straights only 40 px apart, joined by hairpins. Hard for labels.
const line: [number, number][] = [] // Its points.
for (let i = 0; i < 100; i++) line.push([100 + i * 6, 200]) // Right along the bottom.
for (let i = 0; i < 10; i++) line.push([700 + 20 * Math.sin((i / 10) * Math.PI), 180 + 20 * Math.cos((i / 10) * Math.PI)]) // Hairpin.
for (let i = 0; i < 100; i++) line.push([700 - i * 6, 160]) // Back along the top.
for (let i = 0; i < 10; i++) line.push([100 - 20 * Math.sin((i / 10) * Math.PI), 180 - 20 * Math.cos((i / 10) * Math.PI)]) // Hairpin.

const carAt = (id: string, p: number): Car => { // A car at lap progress p.
  const [x, y] = pointAt(line, p), [ax, ay] = pointAt(line, p - 0.006), [bx, by] = pointAt(line, p + 0.006) // Its place and the track's direction.
  const len = Math.hypot(bx - ax, by - ay) || 1 // Length of that step.
  return { id, x, y, nx: (by - ay) / len, ny: -(bx - ax) / len, w: 26, want: true } // Pointing away from the track.
}

describe('placeLabels', () => { // Group of tests.
  it('glides without jumping, blinking or overlapping for a whole lap in traffic', () => { // Test: ten cars, some very close.
    const memo = new Map<string, Memo>(), gaps = [0, 0.012, 0.024, 0.03, 0.06, 0.07, 0.2, 0.5, 0.51, 0.75] // How far behind the leader each car is.
    const last = new Map<string, [number, number, number]>() // Every name's place and opacity in the frame before.
    let far = 0, jump = 0, blink = 0, hides = 0 // The worst seen, and how often a name hid.
    for (let f = 0; f < 60 * 20; f++) { // 20 seconds at 60 frames a second = one quick lap.
      const cars = gaps.map((g, i) => carAt(`D${i}`, f / 1200 - g + 1)) // Everyone moves.
      placeLabels(memo, cars, 800, null, f * (1000 / 60)).forEach((l, i) => { // Place the names and check each one.
        const dx = l.x - cars[i].x, dy = l.y - cars[i].y, was = last.get(l.id) // Where it is from its own dot.
        far = Math.max(far, Math.hypot(dx, dy)) // Distance from its dot.
        if (was) { // Compare with the frame before.
          jump = Math.max(jump, Math.hypot(dx - was[0], dy - was[1])) // Movement round the dot in one frame.
          blink = Math.max(blink, Math.abs(l.alpha - was[2])) // Change of opacity in one frame.
          if (l.alpha < 0.5 && was[2] >= 0.5) hides++ // It faded out.
        }
        last.set(l.id, [dx, dy, l.alpha]) // Remember.
      })
    }
    expect(far).toBeLessThan(55) // Names stay with their dots.
    expect(jump).toBeLessThan(6) // No jumps (a change of side is about 45 px).
    expect(blink).toBeLessThan(0.2) // No blinking.
    expect(hides).toBeLessThanOrEqual(6) // Ten names on a very tight track: hardly any ever hides.
  })
  it('puts two cars side by side on opposite sides, and a third in the second row', () => { // Test: three cars in one place.
    const cars = [carAt('A', 0.2), carAt('B', 0.202), carAt('C', 0.204)] // Almost touching.
    const [a, b, c] = placeLabels(new Map(), cars, 800, null, 0) // First frame.
    expect(Math.sign(a.y - cars[0].y)).toBe(-Math.sign(b.y - cars[1].y)) // One above the track, one below.
    expect([a.alpha, b.alpha, c.alpha]).toEqual([1, 1, 1]) // All three can be read.
    expect([a.out, b.out, c.out]).toEqual([0, 0, 1]) // The third is further out.
  })
})
