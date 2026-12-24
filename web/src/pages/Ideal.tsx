// WHAT: Ideal lap builder (Phase 12). Each driver's best sector 1 + best sector 2 + best sector 3 is the lap they
//       could have done; the gap to their real best lap is "time left on the table". The dream lap uses the
//       best sector from anyone in the field.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back.
import { idealLap } from '../lib/data' // Data loader.
import { dreamLap, lapTime, ranked, SECTORS } from '../lib/ideal' // Maths and formatting.

export default function Ideal() { // The page.
  const key = Number(useParams().key) // Race session key from /ideal/:key.
  const { data, error } = useData(() => idealLap(key), [key]) // One row per driver.
  const rows = useMemo(() => data ?? [], [data]) // Empty while loading.
  const list = useMemo(() => ranked(rows), [rows]) // Fastest ideal first.
  const dream = useMemo(() => dreamLap(rows), [rows]) // Whole-field best sectors.
  if (!rows.length) return <Status error={error} what="ideal laps" /> // Not loaded yet: show loading or the error.

  const realBest = Math.min(...rows.map((r) => r.best_lap)) // Fastest real lap of the race.
  const maxLost = Math.max(0.001, ...list.map((r) => r.time_lost ?? 0)) // Longest bar = full width.

  return ( // The page:
    <Page title="Ideal lap builder" back={key}>{/* Frame. */}
      {dream && ( // The dream lap box.
        <section className="border-t border-ink/60 pt-4 text-sm">{/* Dream lap box. */}
          <p>{/* One line: */}
            <span className="text-neutral-400">Dream lap (best sector from anyone): </span>{/* its name, */}
            <span className="text-lg font-bold text-hammer-ink">{lapTime(dream.total)}</span>{/* the time in red, */}
            <span className="text-neutral-400"> = </span>{/* equals... */}
            {dream.sectors.map((x, i) => ( // ...each sector:
              <span key={i}>{i ? ' + ' : ''}S{i + 1} {x.time.toFixed(3)} ({x.driver})</span> // S1 time (who) + ...
            ))}
          </p>{/* End: one line. */}
          <p className="text-neutral-400">Fastest real lap: {lapTime(realBest)}, so the dream lap is {(realBest - dream.total).toFixed(3)} s quicker.</p>{/* How far it is from the fastest real lap. */}
        </section> // End: dream lap box.
      )}
      <section className="overflow-x-auto border-t border-ink/60 pt-4">{/* Table box. */}
        <table className="w-full text-right text-sm">{/* The table. */}
          <thead className="text-xs text-neutral-400">{/* Column titles. */}
            <tr><th className="text-left">Driver</th><th>S1</th><th>S2</th><th>S3</th><th>Ideal lap</th><th>Real best</th><th className="w-1/4 text-left pl-4">Left on the table</th></tr>{/* The titles. */}
          </thead>{/* End: column titles. */}
          <tbody >{/* The rows. */}
            {list.map((r) => ( // One row per driver.
              <tr key={r.driver} className="border-t border-line">{/* The row. */}
                <td className="py-1 text-left font-sans">{r.driver}</td>{/* Driver. */}
                {SECTORS.map((s, i) => ( // Red = fastest of anyone in that sector.
                  <td key={s} className={dream && r[s] === dream.sectors[i].time ? 'font-bold text-hammer-ink' : ''}>{r[s]?.toFixed(3) ?? '—'}</td> // Sector time; red if it is the best of all.
                ))}
                <td className="font-bold">{lapTime(r.ideal_lap!)}</td>{/* Ideal lap. */}
                <td className="text-neutral-400">{lapTime(r.best_lap)}</td>{/* Real best lap. */}
                <td className="pl-4 text-left"> {/* Bar + number. */}
                  <div className="flex items-center gap-2">{/* Bar and number: */}
                    <div className="h-2 bg-hammer" style={{ width: `${((r.time_lost ?? 0) / maxLost) * 70}%` }} />{/* bar as wide as the time lost, */}
                    <span>{(r.time_lost ?? 0).toFixed(3)} s</span>{/* and the seconds. */}
                  </div>{/* End: bar and number. */}
                </td>{/* End: bar + number. */}
              </tr> // End: the row.
            ))}
          </tbody>{/* End: the rows. */}
        </table>{/* End: the table. */}
        <p className="mt-2 text-xs text-neutral-500">Clean laps only. Ideal lap = the driver's own best S1 + best S2 + best S3, which may come from different laps. Red = fastest of anyone in that sector. Sectors are the official three timing sectors.</p>{/* How it is worked out. */}
      </section>{/* End: table box. */}
    </Page> // End: frame.
  )
}
