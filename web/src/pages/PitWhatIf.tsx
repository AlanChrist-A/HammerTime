// WHAT: Pit what-if page (Phase 19). Pick a driver and one of their stops; the chart shows, for every lap they could
//       have pitted on instead, the estimated race time gained or lost, with a band for how unsure the estimate is.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; link back.
import { laps as loadLaps, stints as loadStints } from '../lib/data' // Data loaders.
import { COMPOUND_COLOUR, degPoints } from '../lib/degradation' // Clean-lap points and tyre colours.
import { driverStints, pitLoss, SIMS, whatIf } from '../lib/pitwhatif' // The maths.
import type { LapRow, StintRow } from '../lib/types' // Data shapes.

const W = 720, H = 300, PAD = 44 // Chart size in SVG units and room for the axis labels.
const sign = (s: number) => `${s > 0 ? '+' : s < 0 ? '−' : ''}${Math.abs(s).toFixed(1)} s` // "+1.2 s" / "−3.4 s".

export default function PitWhatIf() { // The page.
  const key = Number(useParams().key) // Race session key from /pit/:key.
  const [laps, setLaps] = useState<LapRow[]>([]) // Every lap of the race.
  const [stintRows, setStintRows] = useState<StintRow[]>([]) // Every tyre stint.
  const [error, setError] = useState('') // Load error.
  const [driver, setDriver] = useState('') // Chosen driver's code.
  const [stop, setStop] = useState(1) // Chosen stop (1 = first).

  useEffect(() => { // Load both files once per race.
    Promise.all([loadLaps(key), loadStints(key)]).then(([l, s]) => { setLaps(l); setStintRows(s) }).catch((e) => setError(String(e)))
  }, [key])

  const lastLap = useMemo(() => Math.max(0, ...laps.map((l) => l.lap_number)), [laps]) // Race length.
  const drivers = useMemo(() => // Drivers who stopped at least once, so there is a stop to move.
    [...new Set(stintRows.filter((r) => r.stint_number > 1).map((r) => r.driver))].sort(), [stintRows])
  useEffect(() => { if (!driver && drivers.length) setDriver(drivers[0]) }, [drivers, driver]) // Pick the first by default.
  const plan = useMemo(() => driverStints(stintRows, driver, lastLap), [stintRows, driver, lastLap]) // Their tyre sets.
  const points = useMemo(() => degPoints(laps), [laps]) // Every driver's clean laps feed the wear lines.
  const loss = useMemo(() => pitLoss(laps), [laps]) // Measured cost of a stop.
  const res = useMemo(() => (plan.length > stop ? whatIf(plan, stop, points) : null), [plan, stop, points]) // The simulation.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!laps.length) return <p className="text-zinc-400">Loading laps…</p>

  const realLap = plan[stop - 1]?.end // The lap they really pitted on.
  const best = res?.reduce((a, b) => (b.median < a.median ? b : a)) // The lap with the biggest estimated gain.
  const lo = Math.min(-1, ...(res ?? []).map((r) => r.p10)), hi = Math.max(1, ...(res ?? []).map((r) => r.p90)) // y range.
  const first = res?.[0].lap ?? 0, last = res?.at(-1)?.lap ?? 1 // x range.
  const x = (lap: number) => PAD + ((lap - first) / Math.max(1, last - first)) * (W - 2 * PAD) // Lap -> SVG x.
  const y = (s: number) => PAD / 2 + ((s - lo) / (hi - lo)) * (H - 1.5 * PAD) // Seconds -> SVG y (slower = lower down).

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="font-semibold">Pit what-if</span>
        <select value={driver} onChange={(e) => { setDriver(e.target.value); setStop(1) }} className="rounded bg-zinc-800 px-2 py-1">
          {drivers.map((d) => <option key={d}>{d}</option>)} {/* Driver picker. */}
        </select>
        {plan.length > 2 && ( // Stop picker, only for two or more stops.
          <select value={stop} onChange={(e) => setStop(Number(e.target.value))} className="rounded bg-zinc-800 px-2 py-1">
            {plan.slice(1).map((_, i) => <option key={i} value={i + 1}>Stop {i + 1} (lap {plan[i].end})</option>)}
          </select>
        )}
        <span className="flex gap-1"> {/* The real plan as coloured tyre chips. */}
          {plan.map((s, i) => (
            <span key={i} className="rounded px-1.5 text-xs text-black" style={{ background: COMPOUND_COLOUR[s.compound] ?? '#a1a1aa' }}>
              {s.compound[0]} {s.start}–{s.end}
            </span>
          ))}
        </span>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>

      {!drivers.length && <p className="text-zinc-400">No pit stops in this race.</p>}
      {drivers.length > 0 && !res && <p className="text-zinc-400">Not enough clean laps on these tyres to fit wear lines.</p>}

      {res && best && realLap != null && (
        <>
          <div className="grid gap-3 sm:grid-cols-4"> {/* Headline cards. */}
            <Card label="Real stop" value={`lap ${realLap}`} />
            <Card label="Best estimated lap" value={`lap ${best.lap}`} />
            <Card label="Estimated gain" value={sign(best.median)} note={`${Math.round(best.faster * 100)}% of runs faster`} />
            <Card label="Measured pit stop" value={loss != null ? `${loss.toFixed(1)} s` : '—'} note="typical, this race" />
          </div>
          <section className="rounded-xl bg-pit p-3">
            <svg viewBox={`0 0 ${W} ${H}`} className="w-full"> {/* The chart. */}
              <polygon fill="#ef4444" opacity="0.15" // Band: 10th to 90th percentile of the runs.
                points={[...res.map((r) => `${x(r.lap)},${y(r.p10)}`), ...[...res].reverse().map((r) => `${x(r.lap)},${y(r.p90)}`)].join(' ')} />
              <line x1={PAD} x2={W - PAD} y1={y(0)} y2={y(0)} stroke="#52525b" strokeDasharray="4 4" /> {/* 0 = the real plan. */}
              <polyline fill="none" stroke="#ef4444" strokeWidth="2.5" points={res.map((r) => `${x(r.lap)},${y(r.median)}`).join(' ')} />
              <line x1={x(realLap)} x2={x(realLap)} y1={PAD / 2} y2={H - PAD} stroke="#a1a1aa" /> {/* Real pit lap. */}
              <text x={x(realLap) + 4} y={PAD / 2 + 10} fill="#a1a1aa" fontSize="11">real</text>
              <circle cx={x(best.lap)} cy={y(best.median)} r="5" fill="#22c55e" /> {/* Best estimated lap. */}
              {res.filter((r) => r.lap % 5 === 0).map((r) => ( // x axis ticks.
                <text key={r.lap} x={x(r.lap)} y={H - PAD + 16} fill="#a1a1aa" fontSize="11" textAnchor="middle">{r.lap}</text>
              ))}
              {[lo, 0, hi].filter((s) => s === 0 || Math.abs(y(s) - y(0)) > 14).map((s) => ( // y axis ticks (skip ones crowding the 0 line).
                <text key={s} x={PAD - 6} y={y(s) + 4} fill="#a1a1aa" fontSize="11" textAnchor="end">{sign(s)}</text>
              ))}
              <text x={W / 2} y={H - 4} fill="#a1a1aa" fontSize="11" textAnchor="middle">Pit on lap… (above the line = faster)</text>
            </svg>
          </section>
        </>
      )}

      <p className="text-xs text-zinc-500">
        An estimate, not a replay of what would have happened. Each lap gets slower as its tyre ages, by the wear lines of the
        Tyre wear page (all drivers' clean laps). Moving the stop changes how old the tyres are on each lap; the line adds that
        up. The model is re-fitted {SIMS} times on random resamples of the laps (a Monte Carlo bootstrap): the band holds the
        middle 80% of the runs. The stop itself costs the same in both plans, so it cancels out here; an extra stop would need
        to win back about the measured stop time. Left out: traffic, safety cars, undercut and track position, tyre warm-up. In a wet race a switch between rain and dry tyres follows the weather, which this model does not know, so treat those results with care.
      </p>
    </div>
  )
}

function Card({ label, value, note }: { label: string; value: string; note?: string }) { // One headline number.
  return (
    <div className="rounded-xl bg-pit p-3">
      <div className="text-xs text-zinc-400">{label}</div>
      <div className="font-mono text-lg">{value}</div>
      {note && <div className="text-xs text-zinc-500">{note}</div>}
    </div>
  )
}
