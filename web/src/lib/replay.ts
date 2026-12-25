// WHAT: the race replay in the browser. A TypeScript copy of api/replay.py: ReplaySource says where every car is at
//       race time t; ReplayClock is a stopwatch with play, pause, speed and seek.
// WHY: the public site has no server, so it must replay the exported timeline itself. Keep it in step with replay.py
//      (tests in replay.test.ts check the same cases as tests/test_api.py).
import type { Car, CarFlag, Flag, Frame, Timeline, TimelineLap } from './types' // Data shapes.

export const SPEEDS = [1, 2, 4, 8] // CHANGE ME (and in replay.py): allowed playback speeds.
const VSC_ENDING_S = 13 // Race control says "VSC ending" 10 to 15 s before the track goes green (13 s is the middle one of 164 in our data).
const RESTART_S = 60 // The restart message stays this long after race control calls the start.
const CAR_FLAG_S = 15 // CHANGE ME (and in replay.py): how long a blue or black and white flag shows beside a driver, in race seconds.
const SC_GAP = 0.02 // How far ahead of the leader the safety car is drawn, as a fraction of the lap (an estimate).
const PIT_EXIT = 0.02 // Where the safety car joins the track, just after the finish line (an estimate).

const GRID_GAP = 0.0015 // Distance between two places on the starting grid, as a fraction of the lap (8 m of about 5.3 km).

function moments(lap: TimelineLap, splits: number[] | null): [number, number][] { // What we know of a lap: [seconds into it, fraction of the lap done].
  const span = lap.t_end - lap.t_start, s1 = lap.s1 ?? 0, s2 = lap.s2 ?? 0 // Lap time and the first two sector times.
  const inside: [number, number][] = splits && s1 > 0 && s2 > 0 && s1 + s2 < span ? [[s1, splits[0]], [s1 + s2, splits[1]]] : [] // The two timing lines inside the lap (since 2018).
  return [[0, 0], ...inside, [span, 1]] // Plus its start and its end.
}

export function fractionAt(lap: TimelineLap, seconds: number, splits: number[] | null): number { // How far round the lap a car is, 0 to 1. An ESTIMATE.
  const p = moments(lap, splits), i = p.findIndex(([t]) => seconds < t) // The first known moment still to come.
  if (i < 0) return 1 // The lap is over.
  if (i === 0) return 0 // Not begun.
  return p[i - 1][1] + ((p[i][1] - p[i - 1][1]) * (seconds - p[i - 1][0])) / (p[i][0] - p[i - 1][0]) // Even speed between two known moments.
}

export function secondsAt(lap: TimelineLap, fraction: number, splits: number[] | null): number { // The other way round: how long after the lap began the car was there.
  const p = moments(lap, splits), i = Math.max(1, p.findIndex(([, f]) => fraction <= f)) // The part of the lap that holds this place.
  return p[i - 1][0] + ((p[i][0] - p[i - 1][0]) * (fraction - p[i - 1][1])) / (p[i][1] - p[i - 1][1]) // Same rule.
}

function lastAtOrBefore(sorted: number[], t: number): number { // Index of the last value <= t, or -1. (Python's bisect_right - 1.)
  let lo = 0 // Search window start.
  let hi = sorted.length // Search window end.
  while (lo < hi) { // Binary search: halve the window each step.
    const mid = (lo + hi) >> 1 // Middle index (>> 1 = divide by 2, rounded down).
    if (sorted[mid] <= t) lo = mid + 1 // Middle is at or before t: look right.
    else hi = mid // Middle is after t: look left.
  }
  return lo - 1 // The last index whose value is <= t.
}

export class ReplaySource { // Answers "where is every car at time t?".
  laps = new Map<number, TimelineLap[]>() // Driver number -> laps in order.
  starts = new Map<number, number[]>() // Driver number -> lap start times, for the binary search.
  pos = new Map<number, { times: number[]; values: number[] }>() // Driver number -> position changes.
  colours = new Map<string, string>() // Driver code -> team colour, for drawing.
  feed: boolean // true = places come from a live feed (2023 on). false = we only know them at the end of each lap.
  splits: number[] | null // Where the timing lines inside the lap are.
  result: Map<number, number> // Car number -> official place (0 = winner), after penalties.
  allHome: number // When the last car took the flag.
  status: Timeline['status'] // Flag periods.
  yellow: NonNullable<Timeline['yellow']> // Yellow flags.
  events: NonNullable<Timeline['events']> // Flags for one car, and restarts.
  finish: number // When the winner crossed the line.
  duration: number // Race length in seconds.

  constructor(tl: Timeline) { // Build the lookups once.
    for (const lap of tl.laps) { // Laps arrive sorted by driver, then lap.
      if (!this.laps.has(lap.driver_number)) this.laps.set(lap.driver_number, []) // First lap of this driver.
      this.laps.get(lap.driver_number)!.push(lap) // Add it.
      if (lap.team_colour) this.colours.set(lap.driver, `#${lap.team_colour}`) // Remember the colour.
    }
    for (const [d, ls] of this.laps) this.starts.set(d, ls.map((l) => l.t_start)) // Start times per driver.
    for (const p of tl.positions) { // Position changes arrive sorted by time.
      if (!this.pos.has(p.driver_number)) this.pos.set(p.driver_number, { times: [], values: [] }) // New driver.
      const e = this.pos.get(p.driver_number)! // This driver's lists.
      e.times.push(p.t) // When...
      e.values.push(p.position) // ...and the new position.
    }
    this.feed = tl.feed ?? true // Missing = a made-up race in a test.
    this.splits = tl.splits ?? null // None before 2018.
    this.result = new Map((tl.result ?? []).map((d, i) => [d, i])) // Place by car.
    this.status = tl.status // Keep the flags.
    this.yellow = tl.yellow ?? [] // Old files have none.
    this.events = tl.events ?? [] // Old files have none.
    const total = Math.max(0, ...tl.laps.map((l) => l.lap_number)) // Laps in the race.
    this.finish = Math.min(...tl.laps.filter((l) => l.lap_number === total).map((l) => l.t_end)) // The first car to finish the last one.
    this.duration = Math.max(0, ...[...this.laps.values()].map((ls) => ls[ls.length - 1].t_end)) // Last lap end.
    this.allHome = Math.max(...[...this.laps.values()].map((ls) => ls[ls.length - 1].t_end).filter((e) => e >= this.finish)) // Retired cars do not count.
  }

  carAt(driver: number, t: number): Car | null { // One car at time t; null before its first lap.
    const ls = this.laps.get(driver)! // This driver's laps.
    const i = lastAtOrBefore(this.starts.get(driver)!, t) // The lap that started at or before t.
    if (i < 0) return null // Not on track yet.
    const lap = ls[i] // That lap.
    const running = t <= lap.t_end || i + 1 < ls.length // After the last lap ends, the car has stopped.
    const progress = fractionAt(lap, t - lap.t_start, this.splits) // Fraction of the lap done.
    const p = this.pos.get(driver) // Position changes.
    const j = p ? lastAtOrBefore(p.times, t) : -1 // Latest change at or before t.
    return { // Same keys as Python.
      driver: lap.driver, number: driver, lap: lap.lap_number, // Who and which lap.
      progress: Math.round(progress * 1e4) / 1e4, position: j >= 0 ? p!.values[j] : null, // Where, and place.
      tyre: lap.compound, status: running ? 'running' : 'stopped', // Tyre and state.
    }
  }

  periodAt(status: string, t: number) { // The SC, VSC or RED period that contains t, if any.
    return this.status.find((s) => s.status === status && s.t_start <= t && (s.t_end === null || t < s.t_end)) // Few periods per race, so a simple search is fine.
  }

  flagAt(t: number): Flag { // The track-wide flag at t.
    if (t >= this.finish) return 'CHEQUERED' // The race is over.
    if (this.periodAt('RED', t)) return 'RED' // A red flag beats everything, even a safety car that was out before it.
    const sc = this.periodAt('SC', t) // Is the safety car out?
    if (sc) return sc.t_in == null || t < sc.t_in ? 'SC' : 'SC_IN' // SC_IN = "safety car in this lap".
    if (this.periodAt('VSC', t)) return 'VSC' // Virtual safety car.
    const restart = this.events.find((e) => e.kind === 'RESTART' && e.t <= t && t < (e.t_end ?? e.t) + RESTART_S) // Restarting after a red flag?
    if (restart) return restart.detail === 'standing' ? 'STANDING' : restart.detail === 'rolling' ? 'ROLLING' : 'RESTART' // And how.
    const ending = this.status.some((s) => s.status === 'VSC' && s.t_in != null && t >= s.t_in && t - s.t_in < VSC_ENDING_S) // Announced a few seconds ago?
    return ending ? 'VSC_END' : 'GREEN' // No flag = normal racing.
  }

  retired(c: Car): boolean { // Out of the race? A car that took the chequered flag has stopped too, but did not retire.
    return c.status === 'stopped' && this.laps.get(c.number)!.at(-1)!.t_end < this.finish // Its last lap ended before the winner's.
  }

  rank(c: Car, t: number): [number, number, number] { // Sort key of one car at time t: the smallest is the leader.
    const end = this.laps.get(c.number)!.at(-1)!.t_end, done = c.lap - 1 + c.progress // When its race ended, and laps covered so far.
    if (this.retired(c)) return [2, -done, end] // Below every car still in the race; who got furthest comes first.
    if (t >= this.allHome) return [1, this.result.size ? this.result.get(c.number) ?? 999 : c.position ?? 999, end] // Everybody has finished: the official order, after penalties. A disqualified car has no place.
    if (this.feed) return [1, c.position ?? 999, -done] // The live feed knows every change of place. Unknown places last.
    const p = this.pos.get(c.number), grid = p && p.times[0] <= 0 ? p.values[0] : this.laps.size // Its place on the grid; a pit lane start comes last.
    const back = c.lap === 1 ? GRID_GAP * grid * (1 - c.progress) : 0 // The grid is spread out behind the line; that head start wears off during lap 1.
    return [1, back - done, end] // No feed: whoever has covered more ground is ahead, so a pass shows during the lap. Level = first across the line.
  }

  leadAt(t: number): number | null { // Laps done by the car furthest ahead, e.g. 12.4; null if nobody is running.
    const done = [...this.laps.keys()].map((d) => this.carAt(d, t)).filter((c) => c?.status === 'running').map((c) => c!.lap - 1 + c!.progress) // Every car still going.
    return done.length ? Math.max(...done) : null // The furthest one.
  }

  safetyCarAt(t: number): number | null { // Where the safety car is on the lap (0 to 1), or null if it is not on track. An ESTIMATE.
    const s = this.periodAt('SC', t) // Its period.
    if (!s || this.periodAt('RED', t)) return null // Not out, or the race is stopped.
    const out = this.leadAt(Math.max(0, s.t_start)), now = this.leadAt(t) // The leader when it came out, and now.
    if (out === null || now === null) return null // Nobody is running: nothing to lead.
    const joined = Math.ceil(out + SC_GAP - PIT_EXIT) + PIT_EXIT // It waits at the pit exit until the leader next comes round...
    const place = Math.max(joined, now + SC_GAP) // ...then stays just ahead of the leader.
    if (s.t_in != null && t >= s.t_in && place >= Math.ceil(Math.max(joined, this.leadAt(s.t_in)! + SC_GAP))) return null // Called in, and at the end of that lap: in the pits.
    return Math.round((place % 1) * 1e4) / 1e4 // Fraction of the lap.
  }

  yellowAt(t: number): Frame['yellow'] { // Marshal sectors under a yellow flag at t.
    if (t >= this.finish) return [] // After the finish they no longer matter.
    return this.yellow.filter((y) => y.t_start <= t && (y.t_end === null || t < y.t_end)).map((y) => ({ sector: y.sector, double: y.double })) // Usually none, one or two.
  }

  carFlagsAt(t: number): Frame['car_flags'] { // Car number -> the flag shown to that driver in the last few seconds.
    return Object.fromEntries(this.events.filter((e) => e.driver_number !== null && e.t <= t && t < e.t + CAR_FLAG_S) // Just shown.
      .map((e) => [e.driver_number!, { kind: e.kind as CarFlag, detail: e.detail }])) // The latest one wins.
  }

  frame(t: number): Frame { // Everything drawn at time t.
    const cars = [...this.laps.keys()].map((d) => this.carAt(d, t)).filter((c): c is Car => c !== null) // Cars on track.
    const order = new Map(cars.map((c) => [c, this.rank(c, t)])) // Work out each key once.
    cars.sort((a, b) => { const x = order.get(a)!, y = order.get(b)!; return x[0] - y[0] || x[1] - y[1] || x[2] - y[2] }) // Leader first.
    cars.forEach((c, i) => { c.position = i + 1 }) // Number them 1, 2, 3... so no two cars share a place.
    return { t: Math.round(t * 1000) / 1000, flag: this.flagAt(t), safety_car: this.safetyCarAt(t), yellow: this.yellowAt(t), car_flags: this.carFlagsAt(t), cars } // One frame.
  }
}

export class ReplayClock { // Race-time stopwatch. Never waits itself, so tests can drive it instantly.
  t = 0 // Current race time.
  speed = 1 // Playback speed.
  playing = false // Starts paused.
  duration: number // Stops here.

  constructor(duration: number) { this.duration = duration } // Remember the race length.

  setSpeed(s: number) { // Change speed.
    if (!SPEEDS.includes(s)) throw new Error(`speed must be one of ${SPEEDS}`) // Only allowed speeds.
    this.speed = s // Accept.
  }

  seek(t: number) { this.t = Math.min(Math.max(0, t), this.duration) } // Jump, kept inside the race.

  tick(realSeconds: number): number { // Move time on by real time x speed; returns the new race time.
    if (this.playing) { // Paused clocks do not move.
      this.seek(this.t + realSeconds * this.speed) // e.g. 8x: 0.25 real s = 2 race s.
      if (this.t >= this.duration) this.playing = false // Chequered flag: stop.
    }
    return this.t // The time to draw.
  }
}

export function randomMoment(source: ReplaySource, random = Math.random): number { // A time in the middle of the race, when the cars are spread round the lap.
  const pick = () => source.duration * (0.25 + 0.5 * random()) // Between a quarter and three quarters of the way through.
  for (let i = 0; i < 20; i++) { // A safety car bunches the field and a red flag stops it, so try a few times...
    const t = pick() // One idea.
    if (source.flagAt(t) === 'GREEN') return t // ...for normal racing.
  }
  return pick() // Nearly all of it was neutralised: take any moment.
}
