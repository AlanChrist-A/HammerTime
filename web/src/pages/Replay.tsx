// WHAT: one race replay: track map, timing tower, and play/pause/speed/seek controls.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams, useSearchParams } from 'react-router-dom' // Race key and ?t= start time from the URL; links.
import TrackMap from '../components/TrackMap' // The canvas map.
import { hasApi, stints as loadStints, timeline, track } from '../lib/data' // Data loaders.
import { ReplaySource, SPEEDS } from '../lib/replay' // Browser replay.
import { towerRows } from '../lib/tower' // Phase 14: gaps, tyre age, pit stops.
import { outline } from '../lib/track' // Outline or oval.
import { usePlayer, type Mode } from '../lib/usePlayer' // The player hook.
import type { StintRow, Track } from '../lib/types' // Data shapes.

const TYRE: Record<string, string> = { SOFT: 'bg-red-500', MEDIUM: 'bg-yellow-400', HARD: 'bg-zinc-100', INTERMEDIATE: 'bg-green-500', WET: 'bg-blue-500' } // Tyre dot colours.
const FLAG: Record<string, string> = { SC: 'bg-yellow-400 text-black', VSC: 'bg-yellow-300 text-black', RED: 'bg-red-600' } // Flag banner colours.

const clockText = (t: number) => `${Math.floor(t / 3600)}:${String(Math.floor((t % 3600) / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}` // 3725 -> "1:02:05".

export default function Replay() { // The page.
  const key = Number(useParams().key) // Race session key from /replay/:key.
  const [source, setSource] = useState<ReplaySource | null>(null) // The loaded replay.
  const [trk, setTrk] = useState<Track | null>(null) // The outline.
  const [live, setLive] = useState(false) // Is the local API there?
  const [mode, setMode] = useState<Mode>('browser') // Which replay mode.
  const [pick, setPick] = useState<string>() // Driver tapped in the tower, drawn bigger.
  const [error, setError] = useState('') // Load error.
  const [stintRows, setStintRows] = useState<StintRow[]>([]) // Tyre stints, for tyre age and pit stops.

  useEffect(() => { // Load everything for this race.
    loadStints(key).then(setStintRows).catch(() => setStintRows([])) // Optional: the tower just leaves those columns empty.
    timeline(key).then((tl) => setSource(new ReplaySource(tl))).catch((e) => setError(String(e))) // Replay data.
    track(key).then(setTrk).catch(() => setTrk(null)) // Outline (optional: falls back to an oval).
    hasApi().then(setLive) // Offer live mode only if the API runs.
  }, [key])

  const { points, real } = useMemo(() => outline(trk), [trk]) // Points to draw; recomputed only when trk changes.
  const p = usePlayer(source, key, mode) // The running replay.
  const f = p.frame // Current frame.
  const [params] = useSearchParams() // ?t=1234 = open the replay at 1234 s (Phase 18 "Watch" links).
  const startAt = Number(params.get('t') ?? 0) // 0 = from the start.
  useEffect(() => { // Once the race is loaded, jump to ?t= (runs after usePlayer has made its clock).
    if (source && startAt > 0) p.seek(startAt)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- jump once per race / link, not on every redraw.
  }, [source, startAt])

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p> // Load failed.
  if (!source) return <p className="text-zinc-400">Loading race…</p> // Still loading.
  if (!source.duration) return <p className="text-zinc-400">No timed laps for this race.</p> // Empty race.

  const leaderLap = f?.cars.find((c) => c.status === 'running')?.lap ?? 0 // Lap of the leader, for the header.
  const extra = f ? towerRows(source, stintRows, f.cars, f.t) : [] // Gap, interval, tyre age, stops; same order as f.cars.
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_380px]"> {/* Phones: stacked. Large screens: map left, tower right. */}
      <section className="space-y-3 rounded-xl bg-pit p-3"> {/* Map panel. */}
        <div className="flex flex-wrap items-center gap-2 text-sm"> {/* Status line. */}
          <span className="font-mono text-lg">{clockText(f?.t ?? 0)}</span> {/* Race clock. */}
          <span className="text-zinc-400">Lap {leaderLap}</span>
          {f && f.flag !== 'GREEN' && <span className={`rounded px-2 font-bold ${FLAG[f.flag] ?? 'bg-zinc-700'}`}>{f.flag}</span>} {/* Flag. */}
          <Link to={`/compare/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Compare drivers</Link> {/* Phase 10. */}
          <Link to={`/corners/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Corners</Link> {/* Phase 11. */}
          <Link to={`/ideal/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Ideal lap</Link> {/* Phase 12. */}
          <Link to={`/tyres/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Tyre wear</Link> {/* Phase 13. */}
          <Link to={`/battles/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Battles</Link> {/* Phase 15. */}
          <Link to={`/weather/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Weather</Link> {/* Phase 16. */}
          <Link to={`/anomalies/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Unusual laps</Link> {/* Phase 18. */}
          <Link to={`/pit/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Pit what-if</Link> {/* Phase 19. */}
          <Link to={`/recap/${key}`} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Race recap</Link> {/* Phase 20. */}
          <span className="ml-auto text-xs text-zinc-500">{real ? 'Car places estimated from lap timing' : 'Schematic oval: run `hammer tracks` for the real circuit'}</span>
        </div>
        <TrackMap points={points} frame={f} colours={source.colours} highlight={pick} />
        <div className="flex flex-wrap items-center gap-2"> {/* Controls. */}
          <button onClick={p.toggle} className="w-20 rounded bg-hammer px-3 py-1 font-semibold">{p.playing ? 'Pause' : 'Play'}</button>
          {SPEEDS.map((s) => ( // One button per speed.
            <button key={s} onClick={() => p.setSpeed(s)}
              className={`rounded px-2 py-1 text-sm ${s === p.speed ? 'bg-zinc-100 text-black' : 'bg-zinc-800'}`}>{s}x</button>
          ))}
          {live && ( // Mode switch, only when the local API is up.
            <select value={mode} onChange={(e) => setMode(e.target.value as Mode)} className="ml-auto rounded bg-zinc-800 px-2 py-1 text-sm">
              <option value="browser">Browser replay</option>
              <option value="live">Live API (WebSocket)</option>
            </select>
          )}
        </div>
        <input type="range" min={0} max={p.duration} step={1} value={f?.t ?? 0} // Time slider.
          onChange={(e) => p.seek(Number(e.target.value))} className="w-full accent-hammer" aria-label="Race time" />
        <div className="relative h-1.5 rounded bg-zinc-800" title="Track status over the race"> {/* Phase 14: flag strip under the slider. */}
          {source.status.map((s, i) => ( // One coloured block per SC / VSC / red period, placed by time.
            <div key={i} className={`absolute h-full rounded ${FLAG[s.status]?.split(' ')[0] ?? 'bg-zinc-600'}`} title={s.status}
              style={{ left: `${(s.t_start / p.duration) * 100}%`, width: `${Math.max(0.3, (((s.t_end ?? p.duration) - s.t_start) / p.duration) * 100)}%` }} />
          ))}
        </div>
      </section>
      <section className="rounded-xl bg-pit p-2"> {/* Timing tower. */}
        <div className="flex gap-2 px-2 pb-1 text-xs text-zinc-500"> {/* Column titles. */}
          <span className="w-5 text-right">P</span><span className="ml-3">Driver</span>
          <span className="ml-auto w-14 text-right">Gap</span><span className="w-12 text-right">Int</span>
          <span className="w-8 text-right">Lap</span><span className="w-12 text-right">Tyre</span><span className="w-6 text-right">Pit</span>
        </div>
        <ol className="space-y-0.5 text-sm">
          {f?.cars.map((c, i) => (
            <li key={c.number} onClick={() => setPick(pick === c.driver ? undefined : c.driver)} // Tap to highlight.
              className={`flex cursor-pointer items-center gap-2 rounded px-2 py-1 ${c.driver === pick ? 'bg-zinc-700' : 'hover:bg-zinc-800'} ${c.status === 'stopped' ? 'opacity-40' : ''}`}>
              <span className="w-5 text-right font-mono text-zinc-400">{c.position ?? i + 1}</span> {/* Position. */}
              <span className="h-4 w-1 rounded" style={{ background: source.colours.get(c.driver) ?? '#a1a1aa' }} /> {/* Team stripe. */}
              <span className="font-semibold">{c.driver}</span>
              <span className="ml-auto w-14 text-right font-mono text-xs">{extra[i]?.gap}</span> {/* Gap to leader. */}
              <span className="w-12 text-right font-mono text-xs text-zinc-400">{extra[i]?.interval}</span> {/* To the car ahead. */}
              <span className="w-8 text-right text-xs text-zinc-400">L{c.lap}</span> {/* Lap. */}
              <span className="flex w-12 items-center justify-end gap-1 text-xs text-zinc-400"> {/* Tyre and its age in laps. */}
                {extra[i]?.tyreAge ?? ''}
                <span className={`h-3 w-3 rounded-full ${TYRE[c.tyre ?? ''] ?? 'bg-zinc-600'}`} title={c.tyre ?? 'unknown'} />
              </span>
              <span className="w-6 text-right text-xs text-zinc-400">{extra[i]?.stops ?? ''}</span> {/* Pit stops so far. */}
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
