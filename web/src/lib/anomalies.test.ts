// WHAT: tests for the lap anomaly helpers.
import { describe, expect, it } from 'vitest' // Test tools.
import { reasonText, replayLink, type AnomalyRow } from './anomalies' // Code under test.

const row = (over: Partial<AnomalyRow>): AnomalyRow => ({ // A flagged lap with sensible defaults.
  driver_number: 1, driver: 'AAA', lap_number: 10, lap_time: 95, lap_delta: 4, t: 900, score: 0.7, // A made-up flagged lap: who, which lap, how odd...
  reason: 'sector 2', reason_delta: 4.432, reason_unit: 's', compound: 'SOFT', tyre_age: 5, yellow: false, ...over, // ...and why; "over" replaces any field.
})

describe('anomalies', () => { // Group of tests for the anomaly helpers.
  it('writes the reason with sign and unit', () => { // Test: the reason text.
    expect(reasonText(row({}))).toBe('sector 2 +4.43 s') // Plus sign, 2 decimals, unit.
    expect(reasonText(row({ reason: 'top-speed trap', reason_delta: -19, reason_unit: 'km/h' }))).toBe('top-speed trap −19 km/h') // Minus sign and no decimals for km/h.
  })

  it('links to the replay a few seconds before the lap, never before the start', () => { // Test: the replay link.
    expect(replayLink(42, row({}))).toBe('/replay/42?t=895') // 5 s before the lap started at 900 s.
    expect(replayLink(42, row({ t: 2 }))).toBe('/replay/42?t=0') // Never a negative time.
  })
})
