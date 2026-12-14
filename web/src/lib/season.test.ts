// WHAT: tests for the Season dashboard maths with a tiny made-up season.
import { describe, expect, it } from 'vitest' // Test tools.
import { driverForm, median, ruleChange, spread, teamTrend, type PaceRow } from './season' // Code under test.

const row = (round: number, driver: string, team: string, pace_pct: number, finish: number | null = null): PaceRow => // One driver, one race.
  ({ round, session_key: round, circuit: '', driver, team, colour: null, pace_pct, laps: 30, finish }) // A made-up pace row for one driver in one round.

describe('season', () => { // Group of tests for the season maths.
  it('takes the middle value', () => { // Test: median.
    expect(median([3, 1, 2])).toBe(2) // Odd count.
    expect(median([4, 1, 3, 2])).toBe(2.5) // Even count.
  })

  it('finds driver form: season pace, recent pace and the change', () => { // Test: driver form.
    const rows = [1, 2, 3, 4, 5, 6].map((r) => row(r, 'AAA', 'Red', 1.2 - 0.2 * r, r)) // Gets 0.2 % quicker every race.
    const [f] = driverForm(rows, 2) // Recent = last 2 races (0.2 and 0.0 -> median 0.1).
    expect(f).toMatchObject({ driver: 'AAA', races: 6, pace: 0.5, recent: 0.1, change: -0.4, finish: 3.5 }) // Season pace, last-3 pace and the change.
  })

  it('uses the quicker driver as the car pace and sorts teams', () => { // Test: team pace.
    const rows = [row(1, 'A1', 'Red', 0), row(1, 'A2', 'Red', 0.4), row(1, 'B1', 'Blue', 0.9), row(2, 'A1', 'Red', 0.3), row(2, 'B1', 'Blue', 0.1)] // Two teams over two rounds.
    const teams = teamTrend(rows) // One line per team.
    expect(teams.map((t) => t.team)).toEqual(['Red', 'Blue']) // Red median 0.15 < Blue median 0.5.
    expect(teams[0].points).toEqual([{ round: 1, pace: 0 }, { round: 2, pace: 0.3 }]) // The quicker driver of each team per round.
    expect(spread(teams)).toBe(0.35) // Gap between quickest and slowest team.
  })

  it('compares two seasons, keeping teams that appear in only one', () => { // Test: comparing two seasons.
    const before = [row(1, 'A', 'Red', 0), row(1, 'B', 'Old', 2)] // Spread 2 %.
    const after = [row(1, 'A', 'Red', 0.5), row(1, 'C', 'New', 0)] // Spread 0.5 %.
    expect(ruleChange(before, after)).toEqual({ // Spread before and after...
      before: 2, after: 0.5, // ...the numbers...
      teams: [{ team: 'New', before: null, after: 0 }, { team: 'Red', before: 0, after: 0.5 }, { team: 'Old', before: 2, after: null }], // ...and each team, new and old included.
    })
  })
})
