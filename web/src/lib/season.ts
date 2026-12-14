// WHAT: the maths of the Season dashboard (Phase 17). Input = one row per driver per race (from /seasons/{y}/pace).
//       Driver form, team pace trend, and a before/after comparison of two seasons (the 2026 rule change).
// PACE: pace_pct = how many % slower a driver's median clean race lap was than the quickest driver's that race (0 = quickest).

export interface PaceRow { // One driver in one race.
  round: number // Race number in the season.
  session_key: number // The race, for links to its replay.
  circuit: string // Short circuit name, e.g. "Monza".
  driver: string // Three-letter code, e.g. "VER".
  team: string // The team they drove for in THIS race (drivers can switch mid-season).
  colour: string | null // Team colour without "#".
  pace_pct: number // % slower than the quickest driver's median lap.
  laps: number // How many clean laps the median used.
  finish: number | null // Last known place in the race.
}

export interface DriverForm { driver: string; team: string; colour: string | null; races: number; pace: number; recent: number; change: number; finish: number | null } // One driver's season form.
export interface TeamTrend { team: string; colour: string | null; pace: number; points: { round: number; pace: number }[] } // One team's pace line.
export interface RuleChange { before: number | null; after: number | null; teams: { team: string; before: number | null; after: number | null }[] } // Two seasons compared.

export const RECENT = 5 // CHANGE ME: "recent form" = the driver's last this-many races.

export function median(xs: number[]): number { // Middle value; one bad race (damage, rain) cannot drag it far.
  const s = [...xs].sort((a, b) => a - b) // Sorted copy.
  const m = Math.floor(s.length / 2) // Middle index.
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2 // Odd count: the middle one; even: the average of the two middle ones.
}

const round3 = (v: number) => Math.round(v * 1000) / 1000 // Keep 3 decimals (0.001 %).

export function driverForm(rows: PaceRow[], recent = RECENT): DriverForm[] { // One line per driver, quickest first.
  const by = new Map<string, PaceRow[]>() // driver -> their races.
  for (const r of rows) by.set(r.driver, [...(by.get(r.driver) ?? []), r]) // Group.
  return [...by.values()].map((rs) => { // For each driver...
    rs.sort((a, b) => a.round - b.round) // Oldest race first.
    const last = rs[rs.length - 1] // Their latest race (for the team name and colour).
    const pace = median(rs.map((r) => r.pace_pct)) // Season pace.
    const recentPace = median(rs.slice(-recent).map((r) => r.pace_pct)) // Pace in their last few races.
    const fins = rs.map((r) => r.finish).filter((f): f is number => f != null) // Finish places we know.
    return { // ...build their form row:
      driver: last.driver, team: last.team, colour: last.colour, races: rs.length, // name, team, colour, races...
      pace: round3(pace), recent: round3(recentPace), change: round3(recentPace - pace), // Negative change = getting quicker.
      finish: fins.length ? Math.round((fins.reduce((a, b) => a + b, 0) / fins.length) * 10) / 10 : null, // Average finish, 1 decimal.
    }
  }).sort((a, b) => a.pace - b.pace) // Quickest first.
}

export function teamTrend(rows: PaceRow[]): TeamTrend[] { // Per team: its car's pace race by race, quickest team first.
  const by = new Map<string, Map<number, number>>() // team -> round -> best driver's pace.
  const colours = new Map<string, string | null>() // team -> colour.
  for (const r of rows) { // For each row...
    const t = by.get(r.team) ?? new Map<number, number>() // This team's rounds so far.
    t.set(r.round, Math.min(t.get(r.round) ?? Infinity, r.pace_pct)) // The team's quicker driver = the car's pace that race.
    by.set(r.team, t) // ...save the team's updated rounds.
    colours.set(r.team, r.colour) // Same colour for every row of a team.
  }
  return [...by.entries()].map(([team, t]) => { // For each team...
    const points = [...t.entries()].sort((a, b) => a[0] - b[0]).map(([round, pace]) => ({ round, pace })) // Race order.
    return { team, colour: colours.get(team) ?? null, pace: round3(median(points.map((p) => p.pace))), points } // ...its colour, middle pace and line.
  }).sort((a, b) => a.pace - b.pace) // Quickest team first.
}

export function spread(teams: TeamTrend[]): number | null { // Gap from the quickest to the slowest team, in %.
  return teams.length >= 2 ? round3(teams[teams.length - 1].pace - teams[0].pace) : null // Needs two teams.
}

export function ruleChange(before: PaceRow[], after: PaceRow[]): RuleChange { // Compare two seasons team by team.
  const a = teamTrend(before), b = teamTrend(after) // Each season's teams, quickest first.
  const names = [...new Set([...b.map((t) => t.team), ...a.map((t) => t.team)])] // New season's order first, then teams that left.
  const pace = (list: TeamTrend[], team: string) => list.find((t) => t.team === team)?.pace ?? null // null = not in that season.
  return { before: spread(a), after: spread(b), teams: names.map((team) => ({ team, before: pace(a, team), after: pace(b, team) })) } // Spread before and after, and each team's pace in both.
}
