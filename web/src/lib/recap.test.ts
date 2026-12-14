// WHAT: tests for the recap and ask helpers.
import { describe, expect, it } from 'vitest' // Test tools.
import { columns } from './ask' // Column list.
import { splitNumbers } from './recap' // Number splitter.

describe('recap and ask helpers', () => { // Group of tests for the recap and ask helpers.
  it('splits numbers, including lap times, from the words', () => { // Test: numbers are found.
    expect(splitNumbers('Lap 50 in 1:30.965.')).toEqual([ // A lap number and a lap time...
      { text: 'Lap ', num: false }, { text: '50', num: true }, { text: ' in ', num: false }, // ...come out as number pieces...
      { text: '1:30.965', num: true }, { text: '.', num: false }, // ...between the word pieces.
    ])
  })

  it('lists every column once, in order', () => { // Test: column list.
    expect(columns([{ a: 1, b: 2 }, { b: 3, c: 4 }])).toEqual(['a', 'b', 'c']) // a, b, c: each once, in order.
  })
})
