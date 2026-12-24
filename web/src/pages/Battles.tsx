// WHAT: Battle detector page (Phase 15). A timeline with one row per battle (two cars within 1 s at the line for several
//       laps), a bar for how long it lasted and a marker on each lap where one car passed the other. A table below.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back.
import { closePairs, laps as loadLaps, timeline as loadTimeline } from '../lib/data' // Data loaders.
import { detectBattles, MIN_LAPS } from '../lib/battles' // The detector.

const W = 720, ROW = 22, LEFT = 90, TOP = 24 // Chart width, row height, room for the names and the lap axis.
const SHOW = 20 // CHANGE ME: how many battles the timeline draws (longest first).

export default function Battles() { // The page.
  const key = Number(useParams().key) // Race session key from /battles/:key.
  const { data, error } = useData(async () => { // Load the three files together, once per race.
    const [rows, tl, laps] = await Promise.all([closePairs(key), loadTimeline(key), loadLaps(key)]) // Fetch all three at once.
    return { rows, tl, laps } // Keep them together.
  }, [key]) // Load again when the race changes.
  const battles = useMemo(() => (data ? detectBattles(data.rows, data.tl.laps, data.laps) : []), [data]) // Run the detector.
  if (!data) return <Status error={error} what="battles" /> // Not loaded yet: show loading or the error.

  const shown = battles.slice(0, SHOW) // Rows on the timeline.
  const maxLap = Math.max(1, ...data.tl.laps.map((l) => l.lap_number)) // Race length.
  const x = (lap: number) => LEFT + ((lap - 0.5) / maxLap) * (W - LEFT - 10) // Lap -> SVG x (lap n sits in its own slot).
  const H = TOP + shown.length * ROW + 8 // Chart height grows with the rows.
  const passes = battles.reduce((n, b) => n + b.passes.length, 0) // Total overtakes found.

  const gaps = new Map(data.rows.map((r) => [`${[r.driver, r.ahead_driver].sort().join()} ${r.lap_number}`, r])) // Pair and lap -> the gap at the line.
  const marks: Mark[] = shown.flatMap((b, i) => Array.from({ length: b.end - b.start + 1 }, (_, k) => { // Every lap of every battle drawn:
    const lap = b.start + k, g = gaps.get(`${[b.a, b.b].sort().join()} ${lap}`) // That lap's gap, if they were close.
    return { x: x(lap), title: `Lap ${lap}: ${b.a} – ${b.b}`, rows: [ // The lap,
      { y: TOP + i * ROW + ROW / 2, colour: '#e10600', text: g ? `${g.driver} ${g.gap_s.toFixed(3)} s behind ${g.ahead_driver}` : 'More than 1 s apart' }, // the exact gap,
      ...b.passes.filter((p) => p.lap === lap).map((p) => ({ text: `${p.by} passed ${p.on}` }))] } // and a pass, if there was one.
  }))

  return ( // The page:
    <Page title="Battles" back={key} tools={<><span className="text-neutral-400">{battles.length} battles · {passes} passes</span></>}>{/* Frame with the counts. */}
      <section className="border-t border-ink/60 pt-4">{/* The chart box. */}
        {!shown.length && <p className="text-sm text-neutral-400">No two cars stayed within 1 s for {MIN_LAPS} laps.</p>}{/* None found. */}
        {!!shown.length && ( // Some found: the chart.
          <Chart box={[0, 0, W, H]} label="Battles lap by lap" marks={marks} by="point"> {/* The timeline. */}
            {[1, ...Array.from({ length: Math.floor(maxLap / 10) }, (_, i) => (i + 1) * 10)].map((l) => ( // Lap ticks.
              <g key={l}>{/* A lap grid line. */}
                <line x1={x(l)} x2={x(l)} y1={TOP - 6} y2={H} stroke="#2f2d29" /> {/* Faint grid line. */}
                <text x={x(l)} y={TOP - 10} fill="#aaa599" fontSize="11" textAnchor="middle">L{l}</text>{/* The lap number above the line. */}
              </g> // End: a lap grid line.
            ))}
            {shown.map((b, i) => { // One row per battle.
              const y = TOP + i * ROW + ROW / 2 // Middle of the row.
              return ( // One bar per battle:
                <g key={`${b.a}-${b.b}-${b.start}`}>{/* The battle's group. */}
                  <text x={LEFT - 8} y={y + 4} fill="#e2ded4" fontSize="11" textAnchor="end">{b.a} – {b.b}</text>{/* The two drivers' codes beside the row. */}
                  <rect x={x(b.start) - 4} y={y - 6} width={x(b.end) - x(b.start) + 8} height="12" rx="6" fill="#e10600" opacity="0.35" /> {/* How long. */}
                  {b.passes.map((p) => ( // A white diamond on each lap with a pass.
                    <g key={p.lap}>{/* One pass mark. */}
                      <path d={`M${x(p.lap)} ${y - 7} l6 7 l-6 7 l-6 -7 z`} fill="#f4f1ea" />{/* A white diamond where they swapped places. */}
                    </g> // End: one pass mark.
                  ))}
                </g> // End: the battle's group.
              )
            })}
          </Chart> // End: the timeline.
        )}
        {battles.length > SHOW && <p className="text-xs text-neutral-500">Showing the {SHOW} longest of {battles.length}.</p>}{/* Only the longest are drawn. */}
      </section>{/* End: the chart box. */}
      <section className="border-t border-ink/60 pt-4">{/* The table box. */}
        <table className="w-full text-right text-sm">{/* The table. */}
          <thead className="text-xs text-neutral-400">{/* Column titles. */}
            <tr><th className="text-left">Cars</th><th>Laps</th><th>Close laps</th><th>Closest</th><th className="text-left pl-4">Passes</th></tr>{/* The titles. */}
          </thead>{/* End: column titles. */}
          <tbody >{/* The rows. */}
            {battles.map((b) => ( // One row per battle.
              <tr key={`${b.a}-${b.b}-${b.start}`} className="border-t border-line">{/* The row. */}
                <td className="py-1 text-left font-sans">{b.a} – {b.b}</td>{/* The two cars. */}
                <td>L{b.start}–L{b.end}</td>{/* First and last lap. */}
                <td>{b.closeLaps}</td>{/* Close laps. */}
                <td>{b.minGap.toFixed(2)} s</td>{/* Smallest gap. */}
                <td className="pl-4 text-left font-sans text-neutral-300">{/* Passes: */}
                  {b.passes.map((p) => `L${p.lap} ${p.by} on ${p.on}`).join(', ') || '—'}{/* each as "L5 BBB on AAA". */}
                </td>{/* End: passes. */}
              </tr> // End: the row.
            ))}
          </tbody>{/* End: the rows. */}
        </table>{/* End: the table. */}
        <p className="mt-2 text-xs text-neutral-500">{/* What counts as a battle: */}
          A battle = the same two cars crossing the line less than 1 s apart on at least {MIN_LAPS} laps (one lap further apart
          is allowed). 1 s is the range where the car behind may use DRS / overtake mode, but this data cannot see whether it
          was actually used. A pass = the order at the line swapped between two laps; swaps caused by a pit stop are left out.
          Gaps are measured only at the finish line, so a battle that was close elsewhere on the lap can be missed.
        </p>{/* End: what counts as a battle. */}
      </section>{/* End: the table box. */}
    </Page> // End: frame with the counts.
  )
}
