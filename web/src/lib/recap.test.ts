// WHAT: tests for the recap helper.
import { describe, expect, it } from 'vitest' // Test tools.
import { splitNumbers } from './recap' // Number splitter.

describe('recap helper', () => { // Group of tests for the recap helper.
  it('splits numbers, including lap times, from the words', () => { // Test: numbers are found.
    expect(splitNumbers('Lap 50 in 1:30.965.')).toEqual([ // A lap number and a lap time...
      { text: 'Lap ', num: false }, { text: '50', num: true }, { text: ' in ', num: false }, // ...come out as number pieces...
      { text: '1:30.965', num: true }, { text: '.', num: false }, // ...between the word pieces.
    ])
  })
})
