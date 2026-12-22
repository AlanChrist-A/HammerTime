// WHAT: tests for track.ts (progress -> map point) and data.ts's file reader.
import { describe, expect, it } from 'vitest' // Test tools.
import { fit, freeCorner, outline, ovalPoints, pointAt } from './track' // What we test.
import { readJson } from './data' // The gzip-aware reader.

const square: [number, number][] = [[0, 0], [1, 0], [1, 1], [0, 1]] // 4 evenly spaced points.

describe('pointAt', () => { // Group of tests for pointAt.
  it('finds points and goes between them', () => { // Test: points and in-between.
    expect(pointAt(square, 0)).toEqual([0, 0]) // The line.
    expect(pointAt(square, 0.25)).toEqual([1, 0]) // A quarter round.
    expect(pointAt(square, 0.125)).toEqual([0.5, 0]) // Half way between point 0 and 1.
    expect(pointAt(square, 0.875)).toEqual([0, 0.5]) // The last point joins back to the first.
    expect(pointAt(square, 1)).toEqual([0, 0]) // A full lap = the line again.
  })
})

describe('outline', () => { // Group of tests for the outline.
  it('uses the real outline when there is one, else an oval', () => { // Test: real outline or oval.
    expect(outline({ points: square }).real).toBe(true) // Points given: real.
    expect(outline({}).real).toBe(false) // None: not real.
    expect(ovalPoints(4)[0]).toEqual([1, 0.25]) // The oval starts on the right side.
  })
})

describe('freeCorner', () => { // Group of tests for the button's place on the map.
  it('picks an empty corner, or none', () => { // Test: a track in one corner, and one all round the edge.
    const topLeft: [number, number][] = [[30, 30], [200, 30], [30, 200]] // Only the top-left is used.
    expect(freeCorner(topLeft, 800, 500, 180, 48)).toEqual([600, 432]) // Bottom right, 20 px from both edges.
    const bottom: [number, number][] = [[100, 450], [700, 450]] // Both bottom corners used.
    expect(freeCorner(bottom, 800, 500, 180, 48)).toEqual([600, 20]) // Top right instead.
    expect(freeCorner([...topLeft, ...bottom, [700, 40]], 800, 500, 180, 48)).toBeNull() // Every corner used.
    expect(freeCorner([], 150, 500, 180, 48)).toBeNull() // Map narrower than the button.
  })
  it('fits the outline inside the map', () => { // Test: outline to pixels.
    const { h, X, Y } = fit(square, 800, 500) // A square in a wide map: the height decides.
    expect([h, X(0), X(1), Y(1), Y(0)]).toEqual([500, 180, 620, 30, 470]) // Centred, 30 px from the top and bottom.
  })
})

describe('readJson', () => { // Group of tests for reading files.
  it('reads plain and gzip JSON', async () => { // Test: plain and gzip.
    const text = new TextEncoder().encode('{"a":1}') // Plain bytes.
    expect(await readJson(text.buffer)).toEqual({ a: 1 }) // Plain JSON.
    const gz = await new Response(new Blob([text]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer() // Zip it.
    expect(await readJson(gz)).toEqual({ a: 1 }) // Gzip JSON.
  })
})
