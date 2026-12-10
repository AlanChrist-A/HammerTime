// WHAT: Driver compare (Phase 10). Pick two drivers; see both fastest laps' speed, and the time gap along the lap.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; link back to the replay.
import { fastestLaps } from '../lib/data' // Data loader.
import { timeDelta } from '../lib/compare' // Gap maths.
import type { BestLap } from '../lib/types' // Data shape.

const W = 800, H = 200 // Chart size in SVG units (it stretches to the screen width).
const COL_A = '#e10600', COL_B = '#38bdf8' // Driver A red, driver B blue.

function path(xs: number[], ys: number[], xMax: number, yMin: number, yMax: number) { // Numbers -> an SVG line.
  const sy = (y: number) => H - ((y - yMin) / (yMax - yMin || 1)) * H // Value -> height (top of chart = yMax).
  return xs.map((x, i) => `${i ? 'L' : 'M'}${((x / xMax) * W).toFixed(1)},${sy(ys[i]).toFixed(1)}`).join('') // M = start, L = line to.
}

const fmt = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(3).padStart(6, '0')}` // 83.456 -> "1:23.456".

export default function Compare() { // The page.
  const key = Number(useParams().key) // Race session key from /compare/:key.
  const [laps, setLaps] = useState<BestLap[]>([]) // Every driver's best lap.
  const [a, setA] = useState(''), [b, setB] = useState('') // The two picked drivers.
  const [error, setError] = useState('') // Load error.

  useEffect(() => { // Load once per race.
    fastestLaps(key).then((l) => { setLaps(l); setA(l[0]?.driver ?? ''); setB(l[1]?.driver ?? '') }) // Start with the two fastest.
      .catch((e) => setError(String(e)))
  }, [key])

  const la = laps.find((l) => l.driver === a), lb = laps.find((l) => l.driver === b) // The two picked laps.
  const delta = useMemo(() => (la && lb ? timeDelta(la.points, lb.points) : []), [la, lb]) // Gap along the lap.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!laps.length) return <p className="text-zinc-400">Loading laps…</p>
  if (!la || !lb) return null // Not picked yet.

  const xMax = Math.max(...la.points.map((p) => p.distance_m), 1) // Lap length in metres.
  const speeds = [...la.points, ...lb.points].map((p) => p.speed) // Every speed, for the scale.
  const dMax = Math.max(0.1, ...delta.map((p) => Math.abs(p.delta))) // Biggest gap, for a scale centred on 0.
  const pick = (v: string, set: (s: string) => void, col: string) => ( // One driver menu.
    <select value={v} onChange={(e) => set(e.target.value)} className="rounded bg-zinc-800 px-2 py-1" style={{ color: col }}>
      {laps.map((l) => <option key={l.driver} value={l.driver}>{l.driver} · {fmt(l.lap_time)}</option>)}
    </select>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm"> {/* Driver pickers. */}
        <span className="font-semibold">Fastest laps:</span> {pick(a, setA, COL_A)} <span className="text-zinc-500">vs</span> {pick(b, setB, COL_B)}
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      <p className="text-sm text-zinc-400"> {/* Plain summary. */}
        {b} lap {lb.lap_number} is {Math.abs(lb.lap_time - la.lap_time).toFixed(3)} s {lb.lap_time >= la.lap_time ? 'slower' : 'faster'} than {a} lap {la.lap_number}.
      </p>
      <section className="rounded-xl bg-pit p-3"> {/* Speed chart. */}
        <h2 className="mb-1 text-sm text-zinc-400">Speed (km/h) along the lap</h2>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-48 w-full" preserveAspectRatio="none">
          {[la, lb].map((l, i) => ( // One line per driver.
            <path key={i} d={path(l.points.map((p) => p.distance_m), l.points.map((p) => p.speed), xMax, Math.min(...speeds), Math.max(...speeds))}
              fill="none" stroke={i ? COL_B : COL_A} strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
          ))}
        </svg>
      </section>
      <section className="rounded-xl bg-pit p-3"> {/* Gap chart. */}
        <h2 className="mb-1 text-sm text-zinc-400">Time gap: line going up = {b} losing time to {a} (estimated from speed, ±{dMax.toFixed(2)} s scale)</h2>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-40 w-full" preserveAspectRatio="none">
          <line x1={0} x2={W} y1={H / 2} y2={H / 2} stroke="#52525b" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" /> {/* Zero line. */}
          <path d={path(delta.map((p) => p.distance_m), delta.map((p) => p.delta), xMax, -dMax, dMax)}
            fill="none" stroke="#fafafa" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
        </svg>
        <div className="flex justify-between text-xs text-zinc-500"><span>Start line</span><span>{(xMax / 1000).toFixed(2)} km</span></div>
      </section>
    </div>
  )
}
