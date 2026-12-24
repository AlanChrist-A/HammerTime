// WHAT: Lap anomaly finder page (Phase 18). A dot chart (lap across, driver down; red = more unusual) and a table of the
//       flagged laps, each with its main reason and a "Watch" link that opens the replay just before that lap.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; links.
import { anomalies as loadAnomalies } from '../lib/data' // Data loader.
import { reasonText, replayLink } from '../lib/anomalies' // Helpers.

const W = 720, ROW = 18, PAD = 44 // Chart width, height of one driver row, room for labels.

export default function Anomalies() { // The page.
  const key = Number(useParams().key) // Race session key from /anomalies/:key.
  const { data: rows, error } = useData(() => loadAnomalies(key), [key]) // Flagged laps, most unusual first.
  if (!rows) return <Status error={error} what="unusual laps" /> // Not loaded yet: show loading or the error.

  const drivers = [...new Set(rows.map((r) => r.driver))].sort() // One chart row per flagged driver, A to Z.
  const maxLap = Math.max(10, ...rows.map((r) => r.lap_number)) // x-axis end.
  const H = PAD + drivers.length * ROW // Chart height grows with the number of drivers.
  const x = (lap: number) => PAD + (lap / maxLap) * (W - PAD - 10) // Lap -> SVG x.
  const y = (d: string) => 14 + drivers.indexOf(d) * ROW // Driver -> SVG y.
  const sMin = Math.min(...rows.map((r) => r.score)), sMax = Math.max(...rows.map((r) => r.score)) // Score range.
  const heat = (s: number) => (sMax > sMin ? (s - sMin) / (sMax - sMin) : 1) // 0 = least of the flagged, 1 = most unusual.

  const marks: Mark[] = rows.map((r) => ({ x: x(r.lap_number), title: `${r.driver} lap ${r.lap_number}`, rows: [ // Exact numbers of each dot:
    { colour: '#e10600', y: y(r.driver), text: reasonText(r) }, // why it was flagged,
    { text: `${r.lap_time?.toFixed(3) ?? '—'} s, ${r.lap_delta > 0 ? '+' : ''}${r.lap_delta.toFixed(3)} s vs normal` }, // its time,
    { text: `Score ${r.score.toFixed(3)}` }] })) // and how unusual it was.

  return ( // The page:
    <Page title="Unusual laps" back={key} tools={<><span className="text-neutral-400">{rows.length} flagged</span></>}>{/* Frame with the count of flagged laps. */}
      {!rows.length && <p className="text-neutral-400">Too few racing laps in this race for the model to learn what normal looks like.</p>}{/* Nothing flagged. */}
      {rows.length > 0 && ( // Some flagged: the chart.
        <section className="border-t border-ink/60 pt-4">{/* The chart box. */}
          <div className="mb-1 text-xs text-neutral-400">Each dot is a flagged lap; bigger and redder = more unusual. Click a dot to watch it.</div>{/* How to read it. */}
          <Chart box={[0, 0, W, H]} label="Unusual laps" marks={marks} by="point"> {/* Dot chart. */}
            {drivers.map((d) => ( // One row per driver.
              <g key={d}>{/* The driver's row. */}
                <line x1={PAD} x2={W - 10} y1={y(d)} y2={y(d)} stroke="#2f2d29" /> {/* Faint row line. */}
                <text x={PAD - 6} y={y(d) + 4} fill="#aaa599" fontSize="11" textAnchor="end">{d}</text>{/* The driver's code beside the row. */}
              </g> // End: the driver's row.
            ))}
            {rows.map((r) => ( // One dot per flagged lap, linked to the replay.
              <Link key={`${r.driver}-${r.lap_number}`} to={replayLink(key, r)} aria-label={`${r.driver} lap ${r.lap_number}: ${reasonText(r)}. Watch it`}>{/* Each dot links to the replay. */}
                <circle cx={x(r.lap_number)} cy={y(r.driver)} r={3 + 4 * heat(r.score)} fill="#e10600" opacity={0.35 + 0.65 * heat(r.score)} />{/* Redder and bigger = more unusual. */}
              </Link> // End: each dot links to the replay.
            ))}
            {Array.from({ length: Math.floor(maxLap / 10) + 1 }, (_, i) => i * 10).map((l) => ( // Lap labels every 10 laps.
              <text key={l} x={x(l)} y={H - 8} fill="#aaa599" fontSize="11" textAnchor="middle">L{l}</text> // Lap numbers under the chart.
            ))}
          </Chart>{/* End: dot chart. */}
        </section> // End: the chart box.
      )}
      {rows.length > 0 && ( // The table of flagged laps.
        <section className="overflow-x-auto border-t border-ink/60 pt-4">{/* Scrolls sideways on a phone. */}
          <table className="w-full text-sm">{/* The table. */}
            <thead className="text-left text-xs text-neutral-400">{/* Column titles. */}
              <tr><th>#</th><th>Driver</th><th className="text-right">Lap</th><th className="text-right">Lap time</th>{/* Column names. */}
                <th className="text-right">vs normal</th><th className="pl-4">Main reason</th><th className="pl-4">Tyre</th><th className="text-right">Score</th><th /></tr>{/* More column titles. */}
            </thead>{/* End: column titles. */}
            <tbody>{/* The rows. */}
              {rows.map((r, i) => ( // One row per flagged lap.
                <tr key={`${r.driver}-${r.lap_number}`} className="border-t border-line">{/* The row. */}
                  <td className="text-neutral-500">{i + 1}</td>{/* Rank. */}
                  <td className="font-semibold">{r.driver}</td>{/* Driver. */}
                  <td className="text-right">{r.lap_number}</td>{/* Lap number. */}
                  <td className="text-right">{r.lap_time?.toFixed(3) ?? '—'}</td>{/* Lap time. */}
                  <td className={`text-right ${r.lap_delta > 0 ? 'text-hammer-ink' : 'text-green-400'}`}>{/* vs normal: red if slower, green if faster. */}
                    {r.lap_delta > 0 ? '+' : ''}{r.lap_delta.toFixed(2)} s</td>{/* e.g. +4.43 s. */}
                  <td className="pl-4">{reasonText(r)}{r.yellow && <span className="ml-2 bg-yellow-400 px-1 text-xs text-black">yellow</span>}</td>{/* The main reason, and a yellow-flag tag. */}
                  <td className="pl-4 text-neutral-400">{r.compound ?? '—'}{r.tyre_age != null ? ` · ${r.tyre_age} laps` : ''}</td>{/* Tyre and its age. */}
                  <td className="text-right">{r.score.toFixed(2)}</td>{/* How unusual. */}
                  <td className="text-right"><Link to={replayLink(key, r)} className="btn">Watch</Link></td>{/* Jump to this lap in the replay. */}
                </tr> // End: the row.
              ))}
            </tbody>{/* End: the rows. */}
          </table>{/* End: the table. */}
        </section> // End: scrolls sideways on a phone.
      )}
      <p className="text-xs text-neutral-500">{/* How it works: */}
        How it works: an Isolation Forest (a machine-learning model that finds odd ones out by how few random splits it takes to
        separate a point from the rest) looks at every racing lap: the lap time, the three sector times and the three speed traps,
        each compared with the same driver's median, so a slow car is not "unusual" just for being slow. The 2 % of laps that are
        easiest to separate are shown. The main reason is the reading furthest from that driver's normal. Lap 1, pit laps and
        safety-car laps are left out. Unusual is not the same as a mistake: traffic, a yellow flag, rain, a lock-up or a
        quick lap on new tyres can all be flagged. Watch the replay to see which.
      </p>{/* End: how it works. */}
    </Page> // End: frame with the count of flagged laps.
  )
}
