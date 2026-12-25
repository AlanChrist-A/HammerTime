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
  winner?: string | null // Code of the race winner, e.g. "VER" (empty if the race is not in the data).
  winner_colour?: string | null // Winner's team colour as hex without "#".
  race_laps?: number | null // How many laps the race ran.
}

export interface TimelineLap { // One lap in the replay timeline.
  driver_number: number // Car number.
  driver: string // Three-letter code, e.g. "VER".
  lap_number: number // Lap 1, 2, ...
  t_start: number // Seconds after the race start when the lap began.
  t_end: number // ...and when it ended.
  s1?: number | null // Sector 1 time in seconds, if known.
  s2?: number | null // Sector 2 time.
  compound: string | null // Tyre, e.g. "SOFT".
  team_colour: string | null // Team colour as hex without "#", e.g. "3671C6".
}

export interface Moment { t: number; lap: number; text: string; source?: string } // One key moment: when, the leader's lap, what happened, and a link for the famous ones.

export interface Timeline { // GET /sessions/{id}/replay-timeline.
  session_key: number // Which race.
  full?: boolean // false = lap times only (most races before 2018): no tyres, weather or car data.
  feed?: boolean // true = "positions" is a live feed (2023 on); false = places are only known at the end of each lap.
  splits?: number[] | null // Where the two timing lines inside the lap are, as fractions of the lap.
  name?: string | null // e.g. "Abu Dhabi Grand Prix".
  season?: number // e.g. 2021.
  moments?: Moment[] // What happened, in time order.
  result?: number[] | null // Car numbers in the official order, after penalties (2023 on).
  laps: TimelineLap[] // Every timed lap.
  positions: { driver_number: number; t: number; position: number }[] // Position changes over time.
  status: { status: string; t_start: number; t_end: number | null; t_in?: number | null }[] // SC, VSC and red-flag periods. t_in = when race control announced the end.
  yellow?: { sector: number; double: boolean; t_start: number; t_end: number | null }[] // Yellow flags, each in one marshal sector.
  events?: { kind: 'BLUE' | 'BLACK AND WHITE' | 'RESTART'; driver_number: number | null; t: number; t_end: number | null; detail: string | null }[] // Flags for one car, and restarts.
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

export type Flag = 'GREEN' | 'SC' | 'SC_IN' | 'VSC' | 'VSC_END' | 'RED' | 'STANDING' | 'ROLLING' | 'RESTART' | 'CHEQUERED' // SC_IN = "safety car in this lap", VSC_END = "VSC ending"; STANDING and ROLLING = the kind of restart (RESTART = not known).
export type CarFlag = 'BLUE' | 'BLACK AND WHITE' // Flags shown to one driver.

export interface Frame { // Everything drawn at race time t.
  t: number // Race time in seconds.
  flag: Flag // The track-wide flag.
  safety_car: number | null // Where the safety car is on the lap, 0 to 1 (an estimate), or null if it is not on track.
  yellow: { sector: number; double: boolean }[] // Marshal sectors under a yellow flag now.
  car_flags: Record<number, { kind: CarFlag; detail: string | null }> // Car number -> the flag shown to that driver now.
  cars: Car[] // Every car, leader first.
}

export interface Track { // GET /sessions/{id}/track (empty object until `hammer tracks` has run).
  aspect?: number // Height / width of the outline.
  points?: [number, number][] // Evenly spaced x/y points, 0-1, starting at the finish line.
  corners?: { number: number; progress: number }[] // Numbered corners, as a fraction of the lap.
  sectors?: number[] // Where each marshal sector starts, as a fraction of the lap (sector 1 first). Empty = not known.
}

export interface TracePoint { distance_m: number; speed: number; throttle: number; brake: number } // One point every 10 m.

export interface BestLap { // One entry of GET /sessions/{id}/fastest-laps (Phase 10).
  driver: string // Code, e.g. "VER".
  lap_number: number // Which lap was the fastest clean one.
  lap_time: number // Its official time in seconds.
  points: TracePoint[] // Speed, throttle and brake every 10 m.
}

export interface CornerRow { // One row of GET /sessions/{id}/corners: one driver at one corner, median over clean laps.
  driver: string // Code.
  corner: number // 1, 2, 3 ... in track order (found from the data, so not always the official turn number).
  corner_distance_m: number // Where the corner is, metres from the line.
  min_speed_kmh: number // Slowest speed through it.
  brake_start_m: number | null // Where braking started, metres before (negative) the corner. Empty = no braking.
  full_throttle_m: number | null // Where full throttle came back, metres after the corner.
  exit_speed_kmh: number | null // Speed 100 m after the corner (Phase 11).
  track_length_m: number | null // Lap length, to place the corner on the map (Phase 11).
  laps: number // How many laps the medians use.
}

export interface StintRow { // One row of GET /sessions/{id}/tyres: one tyre stint of one car (Phase 14 uses it).
  driver_number: number // Car number.
  driver: string // Code.
  stint_number: number // 1 = first set; stint 2 means one pit stop so far.
  compound: string | null // Tyre.
  lap_start: number // First lap on this set.
  lap_end: number | null // Last lap on this set.
  stint_laps: number | null // How many laps it lasted.
  tyre_age_at_start: number // Laps already on the set when the stint began (used tyres > 0).
}

export interface LapRow { // One row of GET /sessions/{id}/laps: one driver's lap.
  driver_number: number // Car number.
  driver: string // Code.
  lap_number: number // Lap 1, 2, ...
  lap_duration: number | null // Lap time in seconds (empty if untimed).
  s1: number | null // Sector 1 time.
  s2: number | null // Sector 2 time.
  s3: number | null // Sector 3 time.
  compound: string | null // Tyre, e.g. "SOFT".
  tyre_age_laps: number | null // Laps on this tyre set at this lap.
  is_pit_out_lap: boolean // Left the pits on this lap.
  is_pit_in_lap: boolean // Came into the pits on this lap.
  is_clean: boolean // A normal racing lap (no pit, SC, yellow or glitch).
}

export interface IdealRow { // One row of GET /sessions/{id}/ideal-lap (Phase 12): one driver's best sectors, clean laps only.
  driver: string // Code.
  best_lap: number // Fastest real clean lap, seconds.
  best_s1: number | null // Best sector 1 time on any clean lap (empty if timing missed it).
  best_s2: number | null // Best sector 2.
  best_s3: number | null // Best sector 3.
  ideal_lap: number | null // best_s1 + best_s2 + best_s3: the lap they could have done.
  time_lost: number | null // best_lap - ideal_lap: "time left on the table".
}
