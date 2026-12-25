// WHAT: tests for moments.ts (which key moment is on screen).
import { expect, it } from 'vitest' // Test tools.
import { momentAt } from './moments' // What we test.

const list = [{ t: 100, lap: 2, text: 'story', source: 'https://example.org' }, { t: 110, lap: 2, text: 'lead' }] // Two made-up moments.

it('shows a moment for the same real time at every speed, and a famous one longest', () => { // Test: what is on screen when.
  expect(momentAt(list, 99, 1)).toBeNull() // Nothing yet.
  expect(momentAt([list[0], { ...list[1], t: 103 }], 105, 1)?.text).toBe('story') // Newer news waits until the story has been up for 6 s...
  expect(momentAt([list[0], { ...list[1], t: 103 }], 107, 1)?.text).toBe('lead') // ...and then takes over.
  expect(momentAt(list.slice(0, 1), 123, 1)?.text).toBe('story') // With no other news, a story stays for 24 s.
  expect(momentAt(list.slice(1), 121, 1)?.text).toBe('lead') // 11 s later: still there.
  expect(momentAt(list.slice(1), 123, 1)).toBeNull() // 13 s later: gone.
  expect(momentAt(list.slice(1), 180, 8)?.text).toBe('lead') // At 8x, 70 race seconds are under 9 real ones.
})
