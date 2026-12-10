// WHAT: Tyre degradation page (Phase 13). Every clean lap as a dot: tyre age (x) vs fuel-corrected time against the
//       driver's normal pace (y), coloured by compound, with a fitted wear line per compound and a table of rates.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; link back.
import { laps as loadLaps } from '../lib/data' // Data loader.
import { COMPOUND_COLOUR, degFits, degPoints, FUEL_S_PER_LAP } from '../lib/degradation' // Maths and colours.
import type { LapRow } from '../lib/types' // Data shape.

const W = 720, H = 320, PAD = 40 // Chart size in SVG units and room for the axis labels.

export default function Degradation() { // The page.
  const key = Number(useParams().key) // Race session key from /tyres/:key.
  const [rows, setRows] = useState<LapRow[]>([]) // Every lap of the race.
  const [error, setError] = useState('') // Load error.
  const [driver, setDriver] = useState('') // '' = all drivers, otherwise one driver's code.

  useEffect(() => { loadLaps(key).then(setRows).catch((e) => setError(String(e))) }, [key]) // Load once per race.

  const drivers = useMemo(() => [...new Set(rows.map((r) => r.driver))].sort(), [rows]) // For the picker.
  const points = useMemo(() => degPoints(rows.filter((r) => !driver || r.driver === driver)), [rows, driver]) // Chart dots.
  const fits = useMemo(() => degFits(points), [points]) // Wear lines.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!rows.length) return <p className="text-zinc-400">Loading laps…</p>

  const maxAge = Math.max(10, ...points.map((p) => p.age)) // Right end of the x axis.
  const lo = Math.min(-1, ...points.map((p) => p.delta)), hi = Math.max(1, ...points.map((p) => p.delta)) // y range.
  const x = (age: number) => PAD + (age / maxAge) * (W - 2 * PAD) // Tyre age -> SVG x.
  const y = (d: number) => H - PAD - ((d - lo) / (hi - lo)) * (H - 2 * PAD) // Delta -> SVG y (slower = higher up).

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm">
        <span className="font-semibold">Tyre degradation</span>
        <select value={driver} onChange={(e) => setDriver(e.target.value)} className="rounded bg-zinc-800 px-2 py-1"> {/* Driver filter. */}
          <option value="">All drivers</option>
          {drivers.map((d) => <option key={d}>{d}</option>)}
        </select>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      <section className="rounded-xl bg-pit p-3">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full"> {/* The chart. */}
          <line x1={PAD} x2={W - PAD} y1={y(0)} y2={y(0)} stroke="#52525b" strokeDasharray="4 4" /> {/* 0 = normal pace. */}
          {[0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50].filter((a) => a <= maxAge).map((a) => ( // x axis ticks.
            <text key={a} x={x(a)} y={H - PAD + 16} fill="#a1a1aa" fontSize="11" textAnchor="middle">{a}</text>
          ))}
          {[Math.ceil(lo), 0, Math.floor(hi)].map((d) => ( // y axis ticks.
            <text key={d} x={PAD - 6} y={y(d) + 4} fill="#a1a1aa" fontSize="11" textAnchor="end">{d > 0 ? `+${d}` : d}s</text>
          ))}
          <text x={W / 2} y={H - 4} fill="#a1a1aa" fontSize="11" textAnchor="middle">Tyre age (laps)</text>
          {points.map((p, i) => ( // One dot per lap.
            <circle key={i} cx={x(p.age)} cy={y(p.delta)} r="2.5" fill={COMPOUND_COLOUR[p.compound] ?? '#a1a1aa'} opacity="0.45" />
          ))}
          {fits.map((f) => ( // One wear line per compound, only where it has data.
            <line key={f.compound} x1={x(0)} y1={y(f.intercept)} x2={x(f.maxAge)} y2={y(f.intercept + f.slope * f.maxAge)}
                  stroke={COMPOUND_COLOUR[f.compound] ?? '#a1a1aa'} strokeWidth="3" />
          ))}
        </svg>
      </section>
      <section className="rounded-xl bg-pit p-3">
        <table className="w-full text-right text-sm">
          <thead className="text-xs text-zinc-400">
            <tr><th className="text-left">Compound</th><th>Laps</th><th>Wear per lap</th><th>Lost after 20 laps</th></tr>
          </thead>
          <tbody className="font-mono">
            {fits.map((f) => (
              <tr key={f.compound} className="border-t border-zinc-800">
                <td className="py-1 text-left font-sans" style={{ color: COMPOUND_COLOUR[f.compound] }}>{f.compound}</td>
                <td>{f.laps}</td>
                <td>{f.slope >= 0 ? '+' : ''}{f.slope.toFixed(3)} s</td>
                <td>{f.slope >= 0 ? '+' : ''}{(f.slope * 20).toFixed(2)} s</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!fits.length && <p className="text-sm text-zinc-400">Not enough clean laps to fit a line.</p>}
        <p className="mt-2 text-xs text-zinc-500">
          Clean laps only. Each lap time gets {FUEL_S_PER_LAP} s added back per lap already run (an assumed fuel effect), then is
          compared with that driver's normal lap, so fast and slow cars sit on the same scale. Lines are straight-line fits; laps
          more than 3 s off pace are left out. A negative rate means the track got faster than the tyres wore.
        </p>
      </section>
    </div>
  )
}
