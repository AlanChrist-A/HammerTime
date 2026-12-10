// WHAT: Lap anomaly finder page (Phase 18). A dot chart (lap across, driver down; red = more unusual) and a table of the
//       flagged laps, each with its main reason and a "Watch" link that opens the replay just before that lap.
import { useEffect, useState } from 'react' // State and loading.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; links.
import { anomalies as loadAnomalies } from '../lib/data' // Data loader.
import { reasonText, replayLink, type AnomalyRow } from '../lib/anomalies' // Helpers.

const W = 720, ROW = 18, PAD = 44 // Chart width, height of one driver row, room for labels.

export default function Anomalies() { // The page.
  const key = Number(useParams().key) // Race session key from /anomalies/:key.
  const [rows, setRows] = useState<AnomalyRow[] | null>(null) // Flagged laps, most unusual first.
  const [error, setError] = useState('') // Load error.

  useEffect(() => { loadAnomalies(key).then(setRows).catch((e) => setError(String(e))) }, [key]) // Load once per race.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!rows) return <p className="text-zinc-400">Loading unusual laps…</p>

  const drivers = [...new Set(rows.map((r) => r.driver))].sort() // One chart row per flagged driver, A to Z.
  const maxLap = Math.max(10, ...rows.map((r) => r.lap_number)) // x-axis end.
  const H = PAD + drivers.length * ROW // Chart height grows with the number of drivers.
  const x = (lap: number) => PAD + (lap / maxLap) * (W - PAD - 10) // Lap -> SVG x.
  const y = (d: string) => 14 + drivers.indexOf(d) * ROW // Driver -> SVG y.
  const sMin = Math.min(...rows.map((r) => r.score)), sMax = Math.max(...rows.map((r) => r.score)) // Score range.
  const heat = (s: number) => (sMax > sMin ? (s - sMin) / (sMax - sMin) : 1) // 0 = least of the flagged, 1 = most unusual.

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm">
        <span className="font-semibold">Unusual laps</span>
        <span className="text-zinc-400">{rows.length} flagged</span>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      {!rows.length && <p className="text-zinc-400">Too few racing laps in this race for the model to learn what normal looks like.</p>}
      {rows.length > 0 && (
        <section className="rounded-xl bg-pit p-3">
          <div className="mb-1 text-xs text-zinc-400">Each dot is a flagged lap; bigger and redder = more unusual. Click a dot to watch it.</div>
          <svg viewBox={`0 0 ${W} ${H}`} className="w-full"> {/* Dot chart. */}
            {drivers.map((d) => (
              <g key={d}>
                <line x1={PAD} x2={W - 10} y1={y(d)} y2={y(d)} stroke="#27272a" /> {/* Faint row line. */}
                <text x={PAD - 6} y={y(d) + 4} fill="#a1a1aa" fontSize="11" textAnchor="end">{d}</text>
              </g>
            ))}
            {rows.map((r) => ( // One dot per flagged lap, linked to the replay.
              <Link key={`${r.driver}-${r.lap_number}`} to={replayLink(key, r)}>
                <circle cx={x(r.lap_number)} cy={y(r.driver)} r={3 + 4 * heat(r.score)} fill="#e10600" opacity={0.35 + 0.65 * heat(r.score)}>
                  <title>{`${r.driver} lap ${r.lap_number}: ${reasonText(r)}`}</title> {/* Hover text. */}
                </circle>
              </Link>
            ))}
            {Array.from({ length: Math.floor(maxLap / 10) + 1 }, (_, i) => i * 10).map((l) => ( // Lap labels every 10 laps.
              <text key={l} x={x(l)} y={H - 8} fill="#a1a1aa" fontSize="11" textAnchor="middle">L{l}</text>
            ))}
          </svg>
        </section>
      )}
      {rows.length > 0 && (
        <section className="overflow-x-auto rounded-xl bg-pit p-3">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-zinc-400">
              <tr><th>#</th><th>Driver</th><th className="text-right">Lap</th><th className="text-right">Lap time</th>
                <th className="text-right">vs normal</th><th className="pl-4">Main reason</th><th className="pl-4">Tyre</th><th className="text-right">Score</th><th /></tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={`${r.driver}-${r.lap_number}`} className="border-t border-zinc-800">
                  <td className="text-zinc-500">{i + 1}</td>
                  <td className="font-semibold">{r.driver}</td>
                  <td className="text-right font-mono">{r.lap_number}</td>
                  <td className="text-right font-mono">{r.lap_time?.toFixed(3) ?? '—'}</td>
                  <td className={`text-right font-mono ${r.lap_delta > 0 ? 'text-hammer' : 'text-green-400'}`}>
                    {r.lap_delta > 0 ? '+' : ''}{r.lap_delta.toFixed(2)} s</td>
                  <td className="pl-4">{reasonText(r)}{r.yellow && <span className="ml-2 rounded bg-yellow-400 px-1 text-xs text-black">yellow</span>}</td>
                  <td className="pl-4 text-zinc-400">{r.compound ?? '—'}{r.tyre_age != null ? ` · ${r.tyre_age} laps` : ''}</td>
                  <td className="text-right font-mono">{r.score.toFixed(2)}</td>
                  <td className="text-right"><Link to={replayLink(key, r)} className="rounded bg-zinc-800 px-2 hover:bg-zinc-700">Watch</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      <p className="text-xs text-zinc-500">
        How it works: an Isolation Forest (a machine-learning model that finds odd ones out by how few random splits it takes to
        separate a point from the rest) looks at every racing lap: the lap time, the three sector times and the three speed traps,
        each compared with the same driver's median, so a slow car is not "unusual" just for being slow. The 2 % of laps that are
        easiest to separate are shown. The main reason is the reading furthest from that driver's normal. Lap 1, pit laps and
        safety-car laps are left out. Unusual is not the same as a mistake: traffic, a yellow flag, rain, a lock-up or a
        quick lap on new tyres can all be flagged. Watch the replay to see which.
      </p>
    </div>
  )
}
