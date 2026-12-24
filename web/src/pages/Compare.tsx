// WHAT: Driver compare (Phase 10). Pick two drivers; see both fastest laps' speed, and the time gap along the lap.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo, useState } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back to the replay.
import { fastestLaps } from '../lib/data' // Data loader.
import { timeDelta } from '../lib/compare' // Gap maths.
import { lapTime } from '../lib/ideal' // 83.456 -> "1:23.456".

const W = 800, H = 200 // Chart size in SVG units (it stretches to the screen width).
const COL_A = '#e10600', COL_B = '#38bdf8' // Driver A red, driver B blue.

function path(xs: number[], ys: number[], xMax: number, yMin: number, yMax: number) { // Numbers -> an SVG line.
  const sy = (y: number) => H - ((y - yMin) / (yMax - yMin || 1)) * H // Value -> height (top of chart = yMax).
  return xs.map((x, i) => `${i ? 'L' : 'M'}${((x / xMax) * W).toFixed(1)},${sy(ys[i]).toFixed(1)}`).join('') // M = start, L = line to.
}


export default function Compare() { // The page.
  const key = Number(useParams().key) // Race session key from /compare/:key.
  const { data, error } = useData(() => fastestLaps(key), [key]) // Every driver's best lap, fastest first.
  const laps = data ?? [] // Empty while loading.
  const [pickA, setA] = useState(''), [pickB, setB] = useState('') // The two picked drivers ('' = not picked yet).
  const a = pickA || laps[0]?.driver || '', b = pickB || laps[1]?.driver || '' // Start with the two fastest.
  const la = laps.find((l) => l.driver === a), lb = laps.find((l) => l.driver === b) // The two picked laps.
  const [at, setAt] = useState<number | null>(null) // The point under the mouse, shared by both charts.
  const delta = useMemo(() => (la && lb ? timeDelta(la.points, lb.points) : []), [la, lb]) // Gap along the lap.
  if (!la || !lb) return <Status error={error} what="laps" /> // Not loaded yet: show loading or the error.

  const xMax = Math.max(...la.points.map((p) => p.distance_m), 1) // Lap length in metres.
  const speeds = [...la.points, ...lb.points].map((p) => p.speed) // Every speed, for the scale.
  const dMax = Math.max(0.1, ...delta.map((p) => Math.abs(p.delta))) // Biggest gap, for a scale centred on 0.
  const pa = new Map(la.points.map((p) => [p.distance_m, p])), pb = new Map(lb.points.map((p) => [p.distance_m, p])) // Look up a point by distance.
  const sLo = Math.min(...speeds), sHi = Math.max(...speeds) // Speed scale.
  const yOf = (v: number, lo: number, hi: number) => H - ((v - lo) / (hi - lo || 1)) * H // Value -> height in the chart.
  const speedRow = (who: string, p: { speed: number; throttle: number; brake: number }, colour: string) => ({ // One driver's line in the note.
    colour, y: yOf(p.speed, sLo, sHi), text: `${who} ${p.speed.toFixed(1)} km/h · throttle ${Math.round(p.throttle)}%${p.brake > 0 ? ' · braking' : ''}` }) // e.g. "VER 312.4 km/h · throttle 100%".
  const speedMarks: Mark[] = delta.map(({ distance_m: d }) => { // One point every 10 m where both laps have data.
    const A = pa.get(d)!, B = pb.get(d)!, diff = A.speed - B.speed // Both drivers there, and the difference.
    return { x: (d / xMax) * W, title: `${d.toFixed(0)} m`, rows: [speedRow(a, A, COL_A), speedRow(b, B, COL_B), // Their speeds,
      { text: Math.abs(diff) < 0.05 ? 'Same speed' : `${diff > 0 ? a : b} ${Math.abs(diff).toFixed(1)} km/h faster` }] } // and who is faster here.
  })
  const gapMarks: Mark[] = delta.map(({ distance_m: d, delta: s }) => ({ x: (d / xMax) * W, title: `${d.toFixed(0)} m`, // The gap at the same points.
    rows: [{ colour: '#f4f1ea', y: yOf(s, -dMax, dMax), text: s === 0 ? 'Level' : `${b} ${Math.abs(s).toFixed(3)} s ${s > 0 ? 'behind' : 'ahead of'} ${a}` }] })) // "NOR 0.123 s behind VER".
  const pick = (v: string, set: (s: string) => void, col: string) => ( // One driver menu.
    <select value={v} onChange={(e) => set(e.target.value)} className="btn" style={{ color: col }}>{/* A driver menu in that driver's colour. */}
      {laps.map((l) => <option key={l.driver} value={l.driver}>{l.driver} · {lapTime(l.lap_time)}</option>)}{/* One option per driver, with lap time. */}
    </select> // End: a driver menu in that driver's colour.
  )

  return ( // The page:
    <Page title="Fastest laps" back={key} tools={<>{pick(a, setA, COL_A)} <span className="text-neutral-500">vs</span> {pick(b, setB, COL_B)}</>}>{/* Frame with the two menus. */}
      <p className="text-sm text-neutral-400"> {/* Plain summary. */}
        {b} lap {lb.lap_number} is {Math.abs(lb.lap_time - la.lap_time).toFixed(3)} s {lb.lap_time >= la.lap_time ? 'slower' : 'faster'} than {a} lap {la.lap_number}.{/* The difference between the two laps in seconds. */}
      </p>{/* End: plain summary. */}
      <section className="border-t border-ink/60 pt-4"> {/* Speed chart. */}
        <h2 className="mb-1 text-sm text-neutral-400">Speed (km/h) along the lap</h2>{/* Chart title. */}
        <Chart box={[0, 0, W, H]} label="Speed along the lap" marks={speedMarks} at={at} onAt={setAt} className="h-48 w-full" stretch>{/* The speed chart. */}
          {[la, lb].map((l, i) => ( // One line per driver.
            <path key={i} d={path(l.points.map((p) => p.distance_m), l.points.map((p) => p.speed), xMax, sLo, sHi)} // The line for this driver...
              fill="none" stroke={i ? COL_B : COL_A} strokeWidth={1.5} vectorEffect="non-scaling-stroke" /> // ...in their colour.
          ))}
        </Chart>{/* End: the speed chart. */}
      </section>{/* End: speed chart. */}
      <section className="border-t border-ink/60 pt-4"> {/* Gap chart. */}
        <h2 className="mb-1 text-sm text-neutral-400">Time gap: line going up = {b} losing time to {a} (estimated from speed, ±{dMax.toFixed(2)} s scale)</h2>{/* Chart title. */}
        <Chart box={[0, 0, W, H]} label="Time gap along the lap" marks={gapMarks} at={at} onAt={setAt} className="h-40 w-full" stretch>{/* The gap chart; its guide moves with the speed chart's. */}
          <line x1={0} x2={W} y1={H / 2} y2={H / 2} stroke="#6b675e" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" /> {/* Zero line. */}
          <path d={path(delta.map((p) => p.distance_m), delta.map((p) => p.delta), xMax, -dMax, dMax)} // The gap line.
            fill="none" stroke="#f4f1ea" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />{/* A thin white line. */}
        </Chart>{/* End: the gap chart. */}
        <div className="flex justify-between text-xs text-neutral-500"><span>Start line</span><span>{(xMax / 1000).toFixed(2)} km</span></div>{/* Distance scale. */}
      </section>{/* End: gap chart. */}
    </Page> // End: frame with the two menus.
  )
}
