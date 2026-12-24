// WHAT: tests for flags.ts (marshal sectors -> turns, and the message on screen).
import { describe, expect, it } from 'vitest' // Test tools.
import { messageFor, placeOf, ranges, sectorSpan } from './flags' // What we test.
import type { Frame, Track } from './types' // Data shapes.

const track: Track = { sectors: [0.95, 0.2, 0.5, 0.7], corners: [{ number: 1, progress: 0.1 }, { number: 2, progress: 0.3 }, { number: 3, progress: 0.4 }, { number: 4, progress: 0.8 }] } // Four sectors; the first starts before the finish line.
const at = (...sectors: number[]) => sectors.map((sector) => ({ sector, double: false })) // Yellow flags in these sectors.
const frame = (over: Partial<Frame>): Frame => ({ t: 0, flag: 'GREEN', safety_car: null, yellow: [], car_flags: {}, cars: [], ...over }) // A quiet moment, with changes.

describe('flags', () => { // Where, and what to say.
  it('knows where a sector is', () => { // Test: spans.
    expect(sectorSpan(track.sectors!, 2)).toEqual([0.2, 0.5]) // To the start of the next one.
    expect(sectorSpan(track.sectors!, 1)).toEqual([0.95, 1.2]) // Over the finish line.
    expect(sectorSpan(track.sectors!, 9)).toBeNull() // No such sector.
  })
  it('names the turns', () => { // Test: every kind of place.
    expect(placeOf(at(1), track)).toBe('Turn 1') // Over the finish line.
    expect(placeOf(at(2), track)).toBe('Turns 2-3') // Two turns in one sector.
    expect(placeOf(at(3), track)).toBe('after Turn 3') // A straight.
    expect(placeOf(at(7, 8), null)).toBe('sectors 7-8') // Not on our map.
    expect(ranges([9, 3, 5, 4, 3])).toBe('3-5, 9') // Neighbours are joined.
  })
  it('shows the most important message', () => { // Test: which one wins.
    expect(messageFor(frame({}), track)).toBeNull() // Nothing going on.
    expect(messageFor(frame({ yellow: [{ sector: 2, double: false }, { sector: 4, double: true }] }), track)?.text).toBe('Double yellow: Turn 4') // Double beats single.
    expect(messageFor(frame({ flag: 'RED', yellow: at(2) }), track)).toEqual({ text: 'Red flag: race stopped', colour: 'red' }) // Red beats yellow.
    expect(messageFor(frame({ flag: 'STANDING' }), track)?.text).toBe('Race restart: standing start') // A restart.
  })
})
