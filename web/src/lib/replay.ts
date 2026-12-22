// WHAT: the race replay in the browser. A TypeScript copy of api/replay.py: ReplaySource says where every car is at
//       race time t; ReplayClock is a stopwatch with play, pause, speed and seek.
// WHY: the public site has no server, so it must replay the exported timeline itself. Keep it in step with replay.py
//      (tests in replay.test.ts check the same cases as tests/test_api.py).
import type { Car, Frame, Timeline, TimelineLap } from './types' // Data shapes.

export const SPEEDS = [1, 2, 4, 8, 16] // CHANGE ME (and in replay.py): allowed playback speeds.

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
  status: Timeline['status'] // Flag periods.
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
    this.status = tl.status // Keep the flags.
    this.duration = Math.max(0, ...[...this.laps.values()].map((ls) => ls[ls.length - 1].t_end)) // Last lap end.
  }

  carAt(driver: number, t: number): Car | null { // One car at time t; null before its first lap.
    const ls = this.laps.get(driver)! // This driver's laps.
    const i = lastAtOrBefore(this.starts.get(driver)!, t) // The lap that started at or before t.
    if (i < 0) return null // Not on track yet.
    const lap = ls[i] // That lap.
    const span = lap.t_end - lap.t_start // How long it took.
    const running = t <= lap.t_end || i + 1 < ls.length // After the last lap ends, the car has stopped.
    const progress = span > 0 ? Math.min(1, (t - lap.t_start) / span) : 0 // Fraction of the lap done.
    const p = this.pos.get(driver) // Position changes.
    const j = p ? lastAtOrBefore(p.times, t) : -1 // Latest change at or before t.
    return { // Same keys as Python.
      driver: lap.driver, number: driver, lap: lap.lap_number, // Who and which lap.
      progress: Math.round(progress * 1e4) / 1e4, position: j >= 0 ? p!.values[j] : null, // Where, and place.
      tyre: lap.compound, status: running ? 'running' : 'stopped', // Tyre and state.
    }
  }

  flagAt(t: number): string { // The track-wide flag at t.
    const s = this.status.find((s) => s.t_start <= t && (s.t_end === null || t < s.t_end)) // Period containing t.
    return s ? s.status : 'GREEN' // No period = green.
  }

  frame(t: number): Frame { // Everything drawn at time t.
    const cars = [...this.laps.keys()].map((d) => this.carAt(d, t)).filter((c): c is Car => c !== null) // Cars on track.
    cars.sort((a, b) => (a.position ?? 999) - (b.position ?? 999)) // Leader first; unknown positions last.
    return { t: Math.round(t * 1000) / 1000, flag: this.flagAt(t), cars } // One frame.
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
