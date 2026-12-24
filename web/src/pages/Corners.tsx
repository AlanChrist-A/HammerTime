// WHAT: Corner analysis (Phase 11). Pick a driver; the map colours each corner by how much apex speed they lost
//       to the best driver there, and the table lists braking point, minimum and exit speed.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo, useState } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; links to other pages.
import { corners, track } from '../lib/data' // Data loaders.
import { cornerView, heat } from '../lib/corners' // Comparison maths and colours.
import { outline, pointAt } from '../lib/track' // Circuit outline (or an oval) and progress -> x/y.

const S = 400 // Map size in SVG units.

export default function Corners() { // The page.
  const key = Number(useParams().key) // Race session key from /corners/:key.
  const { data, error } = useData(() => Promise.all([corners(key), track(key).catch(() => null)]), [key]) // Corners + outline (optional).
  const rows = data?.[0] ?? [], trk = data?.[1] ?? null // Every driver x corner; the outline.
  const [pick, setDriver] = useState('') // Picked driver ('' = the first one).
  const driver = pick || rows[0]?.driver || '' // Shown driver.
  const { points, real } = useMemo(() => outline(trk), [trk]) // Points to draw.
  const view = useMemo(() => cornerView(rows, driver), [rows, driver]) // This driver's corners.
  const drivers = [...new Set(rows.map((r) => r.driver))].sort() // Driver menu.
  if (!rows.length) return <Status error={error} what="corners" /> // Not loaded yet: show loading or the error.

  const xy = (p: [number, number]) => [p[0] * S, p[1] * S * (trk?.aspect ?? 1)] // 0-1 point -> SVG units.
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${xy(p).join(',')}`).join('') + 'Z' // The circuit as one closed line.

  const marks: Mark[] = view.map((c) => { const [x, y] = xy(pointAt(points, c.progress)); return { x, title: `Corner ${c.corner}`, rows: [ // Exact numbers of each corner:
    { colour: heat(c.lost), y, text: `Minimum ${c.min.toFixed(1)} km/h` }, // slowest speed,
    { text: c.lost ? `${c.lost.toFixed(1)} km/h slower than ${c.bestDriver} (${c.best.toFixed(1)})` : 'Best of all drivers' }, // against the best driver,
    { text: c.brake == null ? 'No braking' : `Brakes ${-c.brake} m before` }, { text: `Exit ${c.exit?.toFixed(1) ?? '—'} km/h` }] } }) // braking point and exit speed.

  return ( // The page:
    <Page title="Corners for" back={key} tools={<><select value={driver} onChange={(e) => setDriver(e.target.value)} className="btn">{/* Frame with the driver menu. */}
          {drivers.map((d) => <option key={d}>{d}</option>)}{/* One option per driver. */}
        </select></>}>{/* End of the menu. */}
      <div className="grid gap-4 lg:grid-cols-[1fr_1fr]"> {/* Map and table side by side on big screens. */}
        <section className="border-t border-ink/60 pt-4"> {/* Heatmap. */}
          <Chart box={[-20, -20, S + 40, S * (trk?.aspect ?? 1) + 40]} label="Circuit map with corner speeds" marks={marks} by="point">{/* The map, sized to the track shape. */}
            <path d={line} fill="none" stroke="#f4f1ea" strokeWidth={2.5} strokeLinejoin="round" /> {/* Track: a thin white-ink line, as on the other maps. */}
            {view.map((c) => { const [x, y] = xy(pointAt(points, c.progress)); return ( // One dot per corner.
              <g key={c.corner}>{/* One corner. */}
                <circle cx={x} cy={y} r={11} fill={heat(c.lost)} stroke="#000" strokeWidth={3} />{/* Its dot, green to red. */}
                <text x={x} y={y + 4} textAnchor="middle" fontSize={11} fontWeight={700} fill="#000">{c.corner}</text>{/* The corner number inside the dot. */}
              </g> // End: one corner.
            ) })}
          </Chart>{/* End: the map, sized to the track shape. */}
          <p className="text-xs text-neutral-500">Green = as fast as the best driver at the apex, red = 8+ km/h slower. {real ? '' : 'Schematic oval: run `hammer tracks` for the real circuit.'} Corners are found from the speed trace, so numbers may differ from official turns.</p>{/* How to read the colours. */}
        </section>{/* End: heatmap. */}
        <section className="overflow-x-auto border-t border-ink/60 pt-4"> {/* Table. */}
          <table className="w-full text-right text-sm">{/* The table. */}
            <thead className="text-xs text-neutral-400">{/* Column titles. */}
              <tr><th className="text-left">Corner</th><th>Brakes at</th><th>Min km/h</th><th>Best (who)</th><th>Lost</th><th>Exit km/h</th></tr>{/* The titles. */}
            </thead>{/* End: column titles. */}
            <tbody>{/* The rows. */}
              {view.map((c) => ( // One row per corner.
                <tr key={c.corner} className="border-t border-line">{/* The row. */}
                  <td className="py-1 text-left"><span className="inline-block h-2 w-2 rounded-full" style={{ background: heat(c.lost) }} /> {c.corner}</td>{/* Colour dot and corner number. */}
                  <td>{c.brake == null ? '—' : `${-c.brake} m before`}</td>{/* Braking point. */}
                  <td>{c.min.toFixed(1)}</td>{/* Slowest speed. */}
                  <td className="text-neutral-400">{c.best.toFixed(1)} ({c.bestDriver})</td>{/* Best speed and who. */}
                  <td>{c.lost ? `−${c.lost.toFixed(1)}` : 'best'}</td>{/* km/h lost. */}
                  <td>{c.exit?.toFixed(1) ?? '—'}</td>{/* Exit speed. */}
                </tr> // End: the row.
              ))}
            </tbody>{/* End: the rows. */}
          </table>{/* End: the table. */}
          <p className="mt-2 text-xs text-neutral-500">Medians over each driver's clean laps. Exit speed is measured 100 m after the slowest point.</p>{/* How it is measured. */}
        </section>{/* End: table. */}
      </div>{/* End: map and table side by side on big screens. */}
    </Page> // End: frame with the driver menu.
  )
}
