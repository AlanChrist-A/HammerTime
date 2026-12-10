// WHAT: Battle detector page (Phase 15). A timeline with one row per battle (two cars within 1 s at the line for several
//       laps), a bar for how long it lasted and a marker on each lap where one car passed the other. A table below.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; link back.
import { closePairs, laps as loadLaps, timeline as loadTimeline } from '../lib/data' // Data loaders.
import { detectBattles, MIN_LAPS, type CloseRow } from '../lib/battles' // The detector.
import type { LapRow, Timeline } from '../lib/types' // Data shapes.

const W = 720, ROW = 22, LEFT = 90, TOP = 24 // Chart width, row height, room for the names and the lap axis.
const SHOW = 20 // CHANGE ME: how many battles the timeline draws (longest first).

export default function Battles() { // The page.
  const key = Number(useParams().key) // Race session key from /battles/:key.
  const [data, setData] = useState<{ rows: CloseRow[]; tl: Timeline; laps: LapRow[] } | null>(null) // All three files.
  const [error, setError] = useState('') // Load error.

  useEffect(() => { // Load the three files together, once per race.
    Promise.all([closePairs(key), loadTimeline(key), loadLaps(key)])
      .then(([rows, tl, laps]) => setData({ rows, tl, laps }))
      .catch((e) => setError(String(e)))
  }, [key])

  const battles = useMemo(() => (data ? detectBattles(data.rows, data.tl.laps, data.laps) : []), [data]) // Run the detector.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!data) return <p className="text-zinc-400">Loading battles…</p>

  const shown = battles.slice(0, SHOW) // Rows on the timeline.
  const maxLap = Math.max(1, ...data.tl.laps.map((l) => l.lap_number)) // Race length.
  const x = (lap: number) => LEFT + ((lap - 0.5) / maxLap) * (W - LEFT - 10) // Lap -> SVG x (lap n sits in its own slot).
  const H = TOP + shown.length * ROW + 8 // Chart height grows with the rows.
  const passes = battles.reduce((n, b) => n + b.passes.length, 0) // Total overtakes found.

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm">
        <span className="font-semibold">Battles</span>
        <span className="text-zinc-400">{battles.length} battles · {passes} passes</span>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      <section className="rounded-xl bg-pit p-3">
        {!shown.length && <p className="text-sm text-zinc-400">No two cars stayed within 1 s for {MIN_LAPS} laps.</p>}
        {!!shown.length && (
          <svg viewBox={`0 0 ${W} ${H}`} className="w-full"> {/* The timeline. */}
            {[1, ...Array.from({ length: Math.floor(maxLap / 10) }, (_, i) => (i + 1) * 10)].map((l) => ( // Lap ticks.
              <g key={l}>
                <line x1={x(l)} x2={x(l)} y1={TOP - 6} y2={H} stroke="#27272a" /> {/* Faint grid line. */}
                <text x={x(l)} y={TOP - 10} fill="#a1a1aa" fontSize="11" textAnchor="middle">L{l}</text>
              </g>
            ))}
            {shown.map((b, i) => { // One row per battle.
              const y = TOP + i * ROW + ROW / 2 // Middle of the row.
              return (
                <g key={`${b.a}-${b.b}-${b.start}`}>
                  <text x={LEFT - 8} y={y + 4} fill="#e4e4e7" fontSize="11" textAnchor="end">{b.a} – {b.b}</text>
                  <rect x={x(b.start) - 4} y={y - 6} width={x(b.end) - x(b.start) + 8} height="12" rx="6" fill="#e10600" opacity="0.35" /> {/* How long. */}
                  {b.passes.map((p) => ( // A white diamond on each lap with a pass.
                    <g key={p.lap}>
                      <path d={`M${x(p.lap)} ${y - 7} l6 7 l-6 7 l-6 -7 z`} fill="#fafafa" />
                      <title>{`Lap ${p.lap}: ${p.by} passed ${p.on}`}</title> {/* Hover text. */}
                    </g>
                  ))}
                </g>
              )
            })}
          </svg>
        )}
        {battles.length > SHOW && <p className="text-xs text-zinc-500">Showing the {SHOW} longest of {battles.length}.</p>}
      </section>
      <section className="rounded-xl bg-pit p-3">
        <table className="w-full text-right text-sm">
          <thead className="text-xs text-zinc-400">
            <tr><th className="text-left">Cars</th><th>Laps</th><th>Close laps</th><th>Closest</th><th className="text-left pl-4">Passes</th></tr>
          </thead>
          <tbody className="font-mono">
            {battles.map((b) => (
              <tr key={`${b.a}-${b.b}-${b.start}`} className="border-t border-zinc-800">
                <td className="py-1 text-left font-sans">{b.a} – {b.b}</td>
                <td>L{b.start}–L{b.end}</td>
                <td>{b.closeLaps}</td>
                <td>{b.minGap.toFixed(2)} s</td>
                <td className="pl-4 text-left font-sans text-zinc-300">
                  {b.passes.map((p) => `L${p.lap} ${p.by} on ${p.on}`).join(', ') || '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-xs text-zinc-500">
          A battle = the same two cars crossing the line less than 1 s apart on at least {MIN_LAPS} laps (one lap further apart
          is allowed). 1 s is the range where the car behind may use DRS / overtake mode, but this data cannot see whether it
          was actually used. A pass = the order at the line swapped between two laps; swaps caused by a pit stop are left out.
          Gaps are measured only at the finish line, so a battle that was close elsewhere on the lap can be missed.
        </p>
      </section>
    </div>
  )
}
