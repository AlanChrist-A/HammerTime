// WHAT: Ideal lap builder (Phase 12). Each driver's best sector 1 + best sector 2 + best sector 3 is the lap they
//       could have done; the gap to their real best lap is "time left on the table". The dream lap uses the
//       best sector from anyone in the field.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; link back.
import { idealLap } from '../lib/data' // Data loader.
import { dreamLap, lapTime, ranked, SECTORS } from '../lib/ideal' // Maths and formatting.
import type { IdealRow } from '../lib/types' // Data shape.

export default function Ideal() { // The page.
  const key = Number(useParams().key) // Race session key from /ideal/:key.
  const [rows, setRows] = useState<IdealRow[]>([]) // One row per driver.
  const [error, setError] = useState('') // Load error.

  useEffect(() => { idealLap(key).then(setRows).catch((e) => setError(String(e))) }, [key]) // Load once per race.

  const list = useMemo(() => ranked(rows), [rows]) // Fastest ideal first.
  const dream = useMemo(() => dreamLap(rows), [rows]) // Whole-field best sectors.

  if (error) return <p className="text-hammer">Could not load race {key}: {error}</p>
  if (!rows.length) return <p className="text-zinc-400">Loading ideal laps…</p>

  const realBest = Math.min(...rows.map((r) => r.best_lap)) // Fastest real lap of the race.
  const maxLost = Math.max(0.001, ...list.map((r) => r.time_lost ?? 0)) // Longest bar = full width.

  return (
    <div className="space-y-4">
      <div className="flex items-center text-sm">
        <span className="font-semibold">Ideal lap builder</span>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      {dream && ( // The dream lap box.
        <section className="rounded-xl bg-pit p-3 text-sm">
          <p>
            <span className="text-zinc-400">Dream lap (best sector from anyone): </span>
            <span className="font-mono text-lg font-bold text-purple-400">{lapTime(dream.total)}</span>
            <span className="text-zinc-400"> = </span>
            {dream.sectors.map((x, i) => (
              <span key={i}>{i ? ' + ' : ''}S{i + 1} {x.time.toFixed(3)} ({x.driver})</span>
            ))}
          </p>
          <p className="text-zinc-400">Fastest real lap: {lapTime(realBest)}, so the dream lap is {(realBest - dream.total).toFixed(3)} s quicker.</p>
        </section>
      )}
      <section className="overflow-x-auto rounded-xl bg-pit p-3">
        <table className="w-full text-right text-sm">
          <thead className="text-xs text-zinc-400">
            <tr><th className="text-left">Driver</th><th>S1</th><th>S2</th><th>S3</th><th>Ideal lap</th><th>Real best</th><th className="w-1/4 text-left pl-4">Left on the table</th></tr>
          </thead>
          <tbody className="font-mono">
            {list.map((r) => (
              <tr key={r.driver} className="border-t border-zinc-800">
                <td className="py-1 text-left font-sans">{r.driver}</td>
                {SECTORS.map((s, i) => ( // Purple = fastest of anyone in that sector (F1's colour for it).
                  <td key={s} className={dream && r[s] === dream.sectors[i].time ? 'font-bold text-purple-400' : ''}>{r[s]?.toFixed(3) ?? '—'}</td>
                ))}
                <td className="font-bold">{lapTime(r.ideal_lap!)}</td>
                <td className="text-zinc-400">{lapTime(r.best_lap)}</td>
                <td className="pl-4 text-left"> {/* Bar + number. */}
                  <div className="flex items-center gap-2">
                    <div className="h-2 rounded bg-hammer" style={{ width: `${((r.time_lost ?? 0) / maxLost) * 70}%` }} />
                    <span>{(r.time_lost ?? 0).toFixed(3)} s</span>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-xs text-zinc-500">Clean laps only. Ideal lap = the driver's own best S1 + best S2 + best S3, which may come from different laps. Purple = fastest of anyone in that sector. Sectors are the official three timing sectors.</p>
      </section>
    </div>
  )
}
