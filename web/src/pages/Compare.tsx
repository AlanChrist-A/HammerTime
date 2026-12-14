// WHAT: Driver compare (Phase 10). Pick two drivers; see both fastest laps' speed, and the time gap along the lap.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo, useState } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back to the replay.
import { fastestLaps } from '../lib/data' // Data loader.
import { timeDelta } from '../lib/compare' // Gap maths.

const W = 800, H = 200 // Chart size in SVG units (it stretches to the screen width).
const COL_A = '#e10600', COL_B = '#38bdf8' // Driver A red, driver B blue.

function path(xs: number[], ys: number[], xMax: number, yMin: number, yMax: number) { // Numbers -> an SVG line.
  const sy = (y: number) => H - ((y - yMin) / (yMax - yMin || 1)) * H // Value -> height (top of chart = yMax).
  return xs.map((x, i) => `${i ? 'L' : 'M'}${((x / xMax) * W).toFixed(1)},${sy(ys[i]).toFixed(1)}`).join('') // M = start, L = line to.
}

const fmt = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(3).padStart(6, '0')}` // 83.456 -> "1:23.456".

export default function Compare() { // The page.
  const key = Number(useParams().key) // Race session key from /compare/:key.
  const { data, error } = useData(() => fastestLaps(key), [key]) // Every driver's best lap, fastest first.
  const laps = data ?? [] // Empty while loading.
  const [pickA, setA] = useState(''), [pickB, setB] = useState('') // The two picked drivers ('' = not picked yet).
  const a = pickA || laps[0]?.driver || '', b = pickB || laps[1]?.driver || '' // Start with the two fastest.
  const la = laps.find((l) => l.driver === a), lb = laps.find((l) => l.driver === b) // The two picked laps.
  const delta = useMemo(() => (la && lb ? timeDelta(la.points, lb.points) : []), [la, lb]) // Gap along the lap.
  if (!la || !lb) return <Status error={error} what="laps" /> // Not loaded yet: show loading or the error.

  const xMax = Math.max(...la.points.map((p) => p.distance_m), 1) // Lap length in metres.
  const speeds = [...la.points, ...lb.points].map((p) => p.speed) // Every speed, for the scale.
  const dMax = Math.max(0.1, ...delta.map((p) => Math.abs(p.delta))) // Biggest gap, for a scale centred on 0.
  const pick = (v: string, set: (s: string) => void, col: string) => ( // One driver menu.
    <select value={v} onChange={(e) => set(e.target.value)} className="btn" style={{ color: col }}>{/* A driver menu in that driver's colour. */}
      {laps.map((l) => <option key={l.driver} value={l.driver}>{l.driver} · {fmt(l.lap_time)}</option>)}{/* One option per driver, with lap time. */}
    </select>
  )

  return ( // The page:
    <Page title="Fastest laps" back={key} tools={<>{pick(a, setA, COL_A)} <span className="text-neutral-500">vs</span> {pick(b, setB, COL_B)}</>}>{/* Frame with the two menus. */}
      <p className="text-sm text-neutral-400"> {/* Plain summary. */}
        {b} lap {lb.lap_number} is {Math.abs(lb.lap_time - la.lap_time).toFixed(3)} s {lb.lap_time >= la.lap_time ? 'slower' : 'faster'} than {a} lap {la.lap_number}.
      </p>
      <section className="rounded-xl border border-line bg-pit p-4"> {/* Speed chart. */}
        <h2 className="mb-1 text-sm text-neutral-400">Speed (km/h) along the lap</h2>{/* Chart title. */}
        <svg viewBox={`0 0 ${W} ${H}`} className="h-48 w-full" preserveAspectRatio="none">{/* The speed chart. */}
          {[la, lb].map((l, i) => ( // One line per driver.
            <path key={i} d={path(l.points.map((p) => p.distance_m), l.points.map((p) => p.speed), xMax, Math.min(...speeds), Math.max(...speeds))} // The line for this driver...
              fill="none" stroke={i ? COL_B : COL_A} strokeWidth={1.5} vectorEffect="non-scaling-stroke" /> // ...in their colour.
          ))}
        </svg>
      </section>
      <section className="rounded-xl border border-line bg-pit p-4"> {/* Gap chart. */}
        <h2 className="mb-1 text-sm text-neutral-400">Time gap: line going up = {b} losing time to {a} (estimated from speed, ±{dMax.toFixed(2)} s scale)</h2>{/* Chart title. */}
        <svg viewBox={`0 0 ${W} ${H}`} className="h-40 w-full" preserveAspectRatio="none">{/* The gap chart. */}
          <line x1={0} x2={W} y1={H / 2} y2={H / 2} stroke="#525252" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" /> {/* Zero line. */}
          <path d={path(delta.map((p) => p.distance_m), delta.map((p) => p.delta), xMax, -dMax, dMax)} // The gap line.
            fill="none" stroke="#fafafa" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
        </svg>
        <div className="flex justify-between text-xs text-neutral-500"><span>Start line</span><span>{(xMax / 1000).toFixed(2)} km</span></div>{/* Distance scale. */}
      </section>
    </Page>
  )
}
