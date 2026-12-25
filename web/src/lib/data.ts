// WHAT: loads data for the pages. If the local API (`hammer serve`) is running it asks the API;
//       otherwise it reads the exported files in /data (the public site always does this).
// WHY: one function per page need, so pages never care where the data came from.

import type { BestLap, CornerRow, IdealRow, LapRow, RaceEvent, StintRow, Timeline, Track } from './types' // The data shapes.
import type { CloseRow } from './battles' // Phase 15 row shape.
import type { WeatherRow } from './weather' // Phase 16 row shape.
import type { PaceRow } from './season' // Phase 17 row shape.
import type { AnomalyRow } from './anomalies' // Phase 18 row shape.
import type { Recap } from './recap' // Phase 20 shape.

let apiUp: Promise<boolean> | null = null // Remembers the answer of the first check, so we only ask once.

export function hasApi(): Promise<boolean> { // True if the local API answers within one second.
  if (!import.meta.env.DEV) return Promise.resolve(false) // The built public site never has the API (and Cloudflare answers /api with the home page).
  apiUp ??= fetch('/api/health', { signal: AbortSignal.timeout(1000) }) // Ask once; give up after 1 s.
    .then((r) => r.ok) // HTTP 200 = up.
    .catch(() => false) // No server (e.g. the public site) = down.
  return apiUp // The same promise for every caller.
}

export async function unzip(bytes: ArrayBuffer): Promise<ArrayBuffer> { // Unzips a .gz file; anything else comes back as it was.
  const head = new Uint8Array(bytes, 0, 2) // The first two bytes.
  if (head[0] !== 0x1f || head[1] !== 0x8b) return bytes // No gzip "magic number" (1f 8b): the server already unzipped it for us.
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() // Unzip in the browser.
}

export async function readJson(bytes: ArrayBuffer): Promise<unknown> { // Bytes of a .json or .json.gz file -> data.
  return JSON.parse(new TextDecoder().decode(await unzip(bytes))) // Bytes -> text -> data.
}

export async function load<T>(apiPath: string, filePath: string): Promise<T> { // Generic loader used below.
  const url = (await hasApi()) ? `/api${apiPath}` : `${import.meta.env.BASE_URL}data/${filePath}.json.gz` // Pick the source.
  const r = await fetch(url).catch(() => new Promise((ok) => setTimeout(ok, 800)).then(() => fetch(url))) // Download; if the connection drops, try once more after a moment.
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`) // Missing file or unknown race: show an error.
  return (await readJson(await r.arrayBuffer())) as T // Parse it.
}

let names: Promise<Record<string, string>> | null = null // The race names, downloaded once.
export const raceNames = () => (names ??= load<Record<string, string>>('/races', 'races').catch(() => { names = null; return {} as Record<string, string> })) // Race id -> "2021 Abu Dhabi Grand Prix". Without it a page still works.
export const seasons = () => load<number[]>('/seasons', 'seasons') // Every season.
export const events = (y: number) => load<RaceEvent[]>(`/seasons/${y}/events`, `seasons/${y}/events`) // A calendar.
export const timeline = (k: number) => load<Timeline>(`/sessions/${k}/replay-timeline`, `sessions/${k}/replay-timeline`) // Replay input.
export const track = (k: number) => load<Track>(`/sessions/${k}/track`, `sessions/${k}/track`) // Outline.
export const coreResult = () => load<Record<string, unknown>>('/results/core', 'results_core') // The Phase 6 report.
export const fastestLaps = (k: number) => load<BestLap[]>(`/sessions/${k}/fastest-laps`, `sessions/${k}/fastest-laps`) // Phase 10.
export const corners = (k: number) => load<CornerRow[]>(`/sessions/${k}/corners`, `sessions/${k}/corners`) // Phase 11.
export const idealLap = (k: number) => load<IdealRow[]>(`/sessions/${k}/ideal-lap`, `sessions/${k}/ideal-lap`) // Phase 12.
export const laps = (k: number) => load<LapRow[]>(`/sessions/${k}/laps`, `sessions/${k}/laps`) // Phase 13: every lap.
export const stints = (k: number) => load<StintRow[]>(`/sessions/${k}/tyres`, `sessions/${k}/tyres`) // Phase 14: tyre stints.
export const closePairs = (k: number) => load<CloseRow[]>(`/sessions/${k}/battles`, `sessions/${k}/battles`) // Phase 15.
export const weather = (k: number) => load<WeatherRow[]>(`/sessions/${k}/weather`, `sessions/${k}/weather`) // Phase 16.
export const seasonPace = (y: number) => load<PaceRow[]>(`/seasons/${y}/pace`, `seasons/${y}/pace`) // Phase 17: season dashboard.
export const anomalies = (k: number) => load<AnomalyRow[]>(`/sessions/${k}/anomalies`, `sessions/${k}/anomalies`) // Phase 18: unusual laps.
export const recap = (k: number) => load<Recap>(`/sessions/${k}/recap`, `sessions/${k}/recap`) // Phase 20: AI race recap.
