// WHAT: tests for track.ts (progress -> map point) and data.ts's file reader.
import { describe, expect, it } from 'vitest' // Test tools.
import { outline, ovalPoints, pointAt } from './track' // What we test.
import { readJson } from './data' // The gzip-aware reader.

const square: [number, number][] = [[0, 0], [1, 0], [1, 1], [0, 1]] // 4 evenly spaced points.

describe('pointAt', () => {
  it('finds points and goes between them', () => {
    expect(pointAt(square, 0)).toEqual([0, 0]) // The line.
    expect(pointAt(square, 0.25)).toEqual([1, 0]) // A quarter round.
    expect(pointAt(square, 0.125)).toEqual([0.5, 0]) // Half way between point 0 and 1.
    expect(pointAt(square, 0.875)).toEqual([0, 0.5]) // The last point joins back to the first.
    expect(pointAt(square, 1)).toEqual([0, 0]) // A full lap = the line again.
  })
})

describe('outline', () => {
  it('uses the real outline when there is one, else an oval', () => {
    expect(outline({ points: square }).real).toBe(true)
    expect(outline({}).real).toBe(false)
    expect(ovalPoints(4)[0]).toEqual([1, 0.25])
  })
})

describe('readJson', () => {
  it('reads plain and gzip JSON', async () => {
    const text = new TextEncoder().encode('{"a":1}') // Plain bytes.
    expect(await readJson(text.buffer)).toEqual({ a: 1 })
    const gz = await new Response(new Blob([text]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer() // Zip it.
    expect(await readJson(gz)).toEqual({ a: 1 })
  })
})
