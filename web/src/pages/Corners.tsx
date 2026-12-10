// WHAT: Corner analysis (Phase 11). Pick a driver; the map colours each corner by how much apex speed they lost
//       to the best driver there, and the table lists braking point, minimum and exit speed.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; links to other pages.
import { corners, track } from '../lib/data' // Data loaders.
import { cornerView, heat } from '../lib/corners' // Comparison maths and colours.
import { outline, pointAt } from '../lib/track' // Circuit outline (or an oval) and progress -> x/y.
import type { CornerRow, Track } from '../lib/types' // Data shapes.

const S = 400 // Map size in SVG units.

export default function Corners() { // The page.
  const key = Number(useParams().key) // Race session key from /corners/:key.
  const [rows, setRows] = useState<CornerRow[]>([]) // Every driver x corner.
  const [trk, setTrk] = useState<Track | null>(null) // Outline.
  const [driver, setDriver] = useState('') // Picked driver.
  const [error, setError] = useState('') // Load error.

  useEffect(() => { // Load once per race.
    corners(key).then((r) => { setRows(r); setDriver(r[0]?.driver ?? '') }).catch((e) => setError(String(e))) // Corner numbers.
    track(key).then(setTrk).catch(() => setTrk(null)) // Outline (optional).
  }, [key])

  const { points, real } = useMemo(() => outline(trk), [trk]) // Points to draw.
  const view = useMemo(() => cornerView(rows, driver), [rows, driver]) // This driver's corners.
  const drivers = [...new Set(rows.map((r) => r.driver))].sort() // Driver menu.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!rows.length) return <p className="text-zinc-400">Loading corners…</p>

  const xy = (p: [number, number]) => [p[0] * S, p[1] * S * (trk?.aspect ?? 1)] // 0-1 point -> SVG units.
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${xy(p).join(',')}`).join('') + 'Z' // The circuit as one closed line.

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm"> {/* Driver picker and links. */}
        <span className="font-semibold">Corners for</span>
        <select value={driver} onChange={(e) => setDriver(e.target.value)} className="rounded bg-zinc-800 px-2 py-1">
          {drivers.map((d) => <option key={d}>{d}</option>)}
        </select>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_1fr]"> {/* Map and table side by side on big screens. */}
        <section className="rounded-xl bg-pit p-3"> {/* Heatmap. */}
          <svg viewBox={`-20 -20 ${S + 40} ${S * (trk?.aspect ?? 1) + 40}`} className="w-full">
            <path d={line} fill="none" stroke="#3f3f46" strokeWidth={6} strokeLinejoin="round" /> {/* Track. */}
            {view.map((c) => { const [x, y] = xy(pointAt(points, c.progress)); return ( // One dot per corner.
              <g key={c.corner}>
                <circle cx={x} cy={y} r={11} fill={heat(c.lost)} />
                <text x={x} y={y + 4} textAnchor="middle" fontSize={11} fontWeight={700} fill="#000">{c.corner}</text>
              </g>
            ) })}
          </svg>
          <p className="text-xs text-zinc-500">Green = as fast as the best driver at the apex, red = 8+ km/h slower. {real ? '' : 'Schematic oval: run `hammer tracks` for the real circuit.'} Corners are found from the speed trace, so numbers may differ from official turns.</p>
        </section>
        <section className="overflow-x-auto rounded-xl bg-pit p-3"> {/* Table. */}
          <table className="w-full text-right text-sm">
            <thead className="text-xs text-zinc-400">
              <tr><th className="text-left">Corner</th><th>Brakes at</th><th>Min km/h</th><th>Best (who)</th><th>Lost</th><th>Exit km/h</th></tr>
            </thead>
            <tbody>
              {view.map((c) => (
                <tr key={c.corner} className="border-t border-zinc-800">
                  <td className="py-1 text-left"><span className="inline-block h-2 w-2 rounded-full" style={{ background: heat(c.lost) }} /> {c.corner}</td>
                  <td>{c.brake == null ? '—' : `${-c.brake} m before`}</td>
                  <td>{c.min.toFixed(1)}</td>
                  <td className="text-zinc-400">{c.best.toFixed(1)} ({c.bestDriver})</td>
                  <td>{c.lost ? `−${c.lost.toFixed(1)}` : 'best'}</td>
                  <td>{c.exit?.toFixed(1) ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-zinc-500">Medians over each driver's clean laps. Exit speed is measured 100 m after the slowest point.</p>
        </section>
      </div>
    </div>
  )
}
