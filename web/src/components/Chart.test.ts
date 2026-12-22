// WHAT: tests for the hover logic of every chart: which point is nearest to the mouse.
import { expect, it } from 'vitest' // Test tools.
import { nearest, type Mark } from './Chart' // What we test.

const marks: Mark[] = [{ x: 0, title: 'a', rows: [{ text: '', y: 100 }] }, { x: 50, title: 'b', rows: [{ text: '', y: 0 }] }] // Two points.

it('finds the nearest point sideways, or by real distance', () => { // Test: line charts and dot charts.
  expect(nearest(marks, 30, 100, 'x')).toBe(1) // 30 is closer to 50 than to 0.
  expect(nearest(marks, 30, 100, 'point')).toBe(0) // But the first dot is nearer when height counts.
  expect(nearest([], 30, 100, 'x')).toBe(-1) // Nothing to find.
})
