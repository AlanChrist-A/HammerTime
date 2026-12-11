// WHAT: one race replay: track map on black, timing tower, play/pause/speed/seek controls, and links to every analysis.
import { useEffect, useMemo, useState } from 'react' // State, side effects, cached values.
import { Link, useParams, useSearchParams } from 'react-router-dom' // Race key and ?t= start time from the URL; links.
import TrackMap from '../components/TrackMap' // The canvas map.
import { Status } from '../components/ui' // Loading / error line.
import { hasApi, stints as loadStints, timeline, track } from '../lib/data' // Data loaders.
import { ReplaySource, SPEEDS } from '../lib/replay' // Browser replay.
import { towerRows } from '../lib/tower' // Phase 14: gaps, tyre age, pit stops.
import { outline } from '../lib/track' // Outline or oval.
import { useData } from '../lib/useData' // Shared loader hook.
import { usePlayer, type Mode } from '../lib/usePlayer' // The player hook.

const TYRE: Record<string, string> = { SOFT: 'bg-red-500', MEDIUM: 'bg-yellow-400', HARD: 'bg-neutral-100', INTERMEDIATE: 'bg-green-500', WET: 'bg-blue-500' } // Pirelli colours (data).
const FLAG: Record<string, string> = { SC: 'bg-yellow-400 text-black', VSC: 'bg-yellow-300 text-black', RED: 'bg-red-600' } // Flag colours.
const TOOLS = [['compare', 'Compare drivers'], ['corners', 'Corners'], ['ideal', 'Ideal lap'], ['tyres', 'Tyre wear'], ['battles', 'Battles'],
  ['weather', 'Weather'], ['anomalies', 'Unusual laps'], ['pit', 'Pit what-if'], ['recap', 'Race recap']] // Analysis pages (Phases 10-20).

const clockText = (t: number) => `${Math.floor(t / 3600)}:${String(Math.floor((t % 3600) / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}` // 3725 -> "1:02:05".

export default function Replay() { // The page.
  const key = Number(useParams().key) // Race session key from /replay/:key.
  const data = useData(() => Promise.all([timeline(key), track(key).catch(() => null), loadStints(key).catch(() => []), hasApi()]), [key]) // Outline, stints optional.
  const source = useMemo(() => (data.data ? new ReplaySource(data.data[0]) : null), [data.data]) // The replay engine.
  const { points, real } = useMemo(() => outline(data.data?.[1] ?? null), [data.data]) // Points to draw.
  const [mode, setMode] = useState<Mode>('browser') // Which replay mode.
  const [pick, setPick] = useState<string>() // Driver tapped in the tower, drawn bigger.
  const p = usePlayer(source, key, mode) // The running replay.
  const f = p.frame // Current frame.
  const startAt = Number(useSearchParams()[0].get('t') ?? 0) // ?t=1234 = open at 1234 s (Phase 18 "Watch" links).
  useEffect(() => { if (source && startAt > 0) p.seek(startAt) }, [source, startAt]) // eslint-disable-line react-hooks/exhaustive-deps -- once per race / link.

  if (!source) return <Status error={data.error} what="race" />
  if (!source.duration) return <p className="text-neutral-400">No timed laps for this race.</p> // Empty race.
  const [, , stintRows, live] = data.data! // Loaded extras.
  const leaderLap = f?.cars.find((c) => c.status === 'running')?.lap ?? 0 // Lap of the leader, for the header.
  const extra = f ? towerRows(source, stintRows, f.cars, f.t) : [] // Gap, interval, tyre age, stops; same order as f.cars.

  return (
    <div className="space-y-5">
      <nav className="flex gap-1 overflow-x-auto pb-1 text-sm"> {/* Every analysis of this race; scrolls sideways on phones. */}
        {TOOLS.map(([path, name]) => <Link key={path} to={`/${path}/${key}`} className="btn shrink-0">{name}</Link>)}
      </nav>
      <div className="grid gap-6 lg:grid-cols-[1fr_380px]"> {/* Phones: stacked. Large screens: map left, tower right. */}
        <section className="min-w-0 space-y-4"> {/* min-w-0: lets the map column shrink below the canvas size. */}
          <div className="flex flex-wrap items-baseline gap-4"> {/* Race clock, lap, flag. */}
            <span className="display text-4xl">{clockText(f?.t ?? 0)}</span>
            <span className="text-neutral-400">Lap {leaderLap}</span>
            {f && f.flag !== 'GREEN' && <span className={`rounded px-2 text-sm font-bold ${FLAG[f.flag] ?? 'bg-neutral-700'}`}>{f.flag}</span>}
          </div>
          <TrackMap points={points} frame={f} colours={source.colours} highlight={pick} /> {/* No box: the track sits on black. */}
          <div className="flex flex-wrap items-center gap-2"> {/* Controls. */}
            <button onClick={p.toggle} className="btn btn-red w-20 justify-center">{p.playing ? 'Pause' : 'Play'}</button>
            {SPEEDS.map((s) => <button key={s} onClick={() => p.setSpeed(s)} className={`btn ${s === p.speed ? 'btn-on' : ''}`}>{s}x</button>)}
            {live && ( // Mode switch, only when the local API is up.
              <select value={mode} onChange={(e) => setMode(e.target.value as Mode)} className="btn ml-auto">
                <option value="browser">Browser replay</option>
                <option value="live">Live API (WebSocket)</option>
              </select>
            )}
          </div>
          <input type="range" min={0} max={p.duration} step={1} value={f?.t ?? 0} // Time slider.
            onChange={(e) => p.seek(Number(e.target.value))} className="w-full accent-hammer" aria-label="Race time" />
          <div className="relative h-1 rounded bg-neutral-900" title="Track status over the race"> {/* SC / VSC / red periods under the slider. */}
            {source.status.map((s, i) => (
              <div key={i} className={`absolute h-full rounded ${FLAG[s.status]?.split(' ')[0] ?? 'bg-neutral-600'}`} title={s.status}
                style={{ left: `${(s.t_start / p.duration) * 100}%`, width: `${Math.max(0.3, (((s.t_end ?? p.duration) - s.t_start) / p.duration) * 100)}%` }} />
            ))}
          </div>
          <p className="text-xs text-neutral-600">{real ? 'Car places are estimated from lap timing.' : 'Schematic oval until `hammer tracks` fetches the real circuit. Car places are estimated from lap timing.'}</p>
        </section>
        <section className="rounded-xl border border-line bg-pit p-2"> {/* Timing tower. */}
          <div className="label flex gap-2 px-2 pb-2"> {/* Column titles. */}
            <span className="w-5 text-right">P</span><span className="ml-3">Driver</span>
            <span className="ml-auto w-14 text-right">Gap</span><span className="w-12 text-right">Int</span>
            <span className="w-8 text-right">Lap</span><span className="w-12 text-right">Tyre</span><span className="w-6 text-right">Pit</span>
          </div>
          <ol className="text-sm">
            {f?.cars.map((c, i) => (
              <li key={c.number}>
                <button onClick={() => setPick(pick === c.driver ? undefined : c.driver)} // Tap to highlight on the map.
                  className={`flex w-full items-center gap-2 rounded px-2 py-1 text-left ${c.driver === pick ? 'bg-neutral-800' : 'hover:bg-neutral-900'} ${c.status === 'stopped' ? 'opacity-40' : ''}`}>
                  <span className="w-5 text-right text-neutral-500">{c.position ?? i + 1}</span> {/* Position. */}
                  <span className="h-4 w-1 rounded" style={{ background: source.colours.get(c.driver) ?? '#a3a3a3' }} /> {/* Team stripe. */}
                  <span className="font-semibold">{c.driver}</span>
                  <span className="ml-auto w-14 text-right text-xs">{extra[i]?.gap}</span> {/* Gap to leader. */}
                  <span className="w-12 text-right text-xs text-neutral-400">{extra[i]?.interval}</span> {/* To the car ahead. */}
                  <span className="w-8 text-right text-xs text-neutral-400">L{c.lap}</span> {/* Lap. */}
                  <span className="flex w-12 items-center justify-end gap-1 text-xs text-neutral-400"> {/* Tyre and its age in laps. */}
                    {extra[i]?.tyreAge ?? ''}
                    <span className={`h-3 w-3 rounded-full ${TYRE[c.tyre ?? ''] ?? 'bg-neutral-600'}`} title={c.tyre ?? 'unknown'} />
                  </span>
                  <span className="w-6 text-right text-xs text-neutral-400">{extra[i]?.stops ?? ''}</span> {/* Pit stops so far. */}
                </button>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  )
}
