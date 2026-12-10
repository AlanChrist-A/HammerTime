// WHAT: the shapes of the data the API and the exported files send. Names match the Python side (api/queries.py).
// WHY: TypeScript then warns us if we use a field that does not exist.

export interface SessionRef { session_key: number; session: string; session_name: string } // One session of a weekend.

export interface RaceEvent { // One race weekend (GET /seasons/{y}/events).
  meeting_key: number // Weekend id.
  round: number // Round number in the season.
  meeting_name: string // e.g. "Italian Grand Prix".
  circuit_short_name: string // e.g. "Monza".
  country_name: string // e.g. "Italy".
  date: string // First day, "2026-09-04".
  sessions: SessionRef[] // Its sessions (races only are exported).
}

export interface TimelineLap { // One lap in the replay timeline.
  driver_number: number // Car number.
  driver: string // Three-letter code, e.g. "VER".
  lap_number: number // Lap 1, 2, ...
  t_start: number // Seconds after the race start when the lap began.
  t_end: number // ...and when it ended.
  compound: string | null // Tyre, e.g. "SOFT".
  team_colour: string | null // Team colour as hex without "#", e.g. "3671C6".
}

export interface Timeline { // GET /sessions/{id}/replay-timeline.
  session_key: number // Which race.
  laps: TimelineLap[] // Every timed lap.
  positions: { driver_number: number; t: number; position: number }[] // Position changes over time.
  status: { status: string; t_start: number; t_end: number | null }[] // SC, VSC and red-flag periods.
}

export interface Car { // One car in a frame. Same keys as the Python FileReplaySource.
  driver: string // Code.
  number: number // Car number.
  lap: number // Current lap.
  progress: number // Fraction of this lap done, 0 to 1 (an estimate from lap timing).
  position: number | null // Race position, if known.
  tyre: string | null // Tyre compound.
  status: 'running' | 'stopped' // Stopped = finished or retired.
}

export interface Frame { t: number; flag: string; cars: Car[] } // Everything drawn at race time t.

export interface Track { // GET /sessions/{id}/track (empty object until `hammer tracks` has run).
  aspect?: number // Height / width of the outline.
  points?: [number, number][] // Evenly spaced x/y points, 0-1, starting at the finish line.
  corners?: { number: number; progress: number }[] // Numbered corners, as a fraction of the lap.
}

export interface TracePoint { distance_m: number; speed: number; throttle: number; brake: number } // One point every 10 m.

export interface BestLap { // One entry of GET /sessions/{id}/fastest-laps (Phase 10).
  driver: string // Code, e.g. "VER".
  lap_number: number // Which lap was the fastest clean one.
  lap_time: number // Its official time in seconds.
  points: TracePoint[] // Speed, throttle and brake every 10 m.
}
