// WHAT: Tyre degradation page (Phase 13). Every clean lap as a dot: tyre age (x) vs fuel-corrected time against the
//       driver's normal pace (y), coloured by compound, with a fitted wear line per compound and a table of rates.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo, useState } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back.
import { laps as loadLaps } from '../lib/data' // Data loader.
import { COMPOUND_COLOUR, degFits, degPoints, FUEL_S_PER_LAP } from '../lib/degradation' // Maths and colours.

const W = 720, H = 320, PAD = 40 // Chart size in SVG units and room for the axis labels.

export default function Degradation() { // The page.
  const key = Number(useParams().key) // Race session key from /tyres/:key.
  const { data, error } = useData(() => loadLaps(key), [key]) // Every lap of the race.
  const rows = useMemo(() => data ?? [], [data]) // Empty while loading.
  const [driver, setDriver] = useState('') // '' = all drivers, otherwise one driver's code.
  const drivers = useMemo(() => [...new Set(rows.map((r) => r.driver))].sort(), [rows]) // For the picker.
  const points = useMemo(() => degPoints(rows.filter((r) => !driver || r.driver === driver)), [rows, driver]) // Chart dots.
  const fits = useMemo(() => degFits(points), [points]) // Wear lines.

  if (!rows.length) return <Status error={error} what="laps" /> // Not loaded yet: show loading or the error.

  const maxAge = Math.max(10, ...points.map((p) => p.age)) // Right end of the x axis.
  const lo = Math.min(-1, ...points.map((p) => p.delta)), hi = Math.max(1, ...points.map((p) => p.delta)) // y range.
  const x = (age: number) => PAD + (age / maxAge) * (W - 2 * PAD) // Tyre age -> SVG x.
  const y = (d: number) => H - PAD - ((d - lo) / (hi - lo)) * (H - 2 * PAD) // Delta -> SVG y (slower = higher up).

  const signed = (v: number, n: number) => `${v >= 0 ? '+' : ''}${v.toFixed(n)} s` // "+0.412 s".
  const marks: Mark[] = points.map((p) => ({ x: x(p.age), title: `${p.driver} lap ${p.lap}`, rows: [ // Exact numbers of each dot:
    { colour: COMPOUND_COLOUR[p.compound] ?? '#aaa599', y: y(p.delta), text: `${signed(p.delta, 3)} vs own normal pace` }, // the lap,
    { text: `${p.compound.toLowerCase()}, ${p.age} laps old` }] })) // and the tyre it was on.

  return ( // The page:
    <Page title="Tyre degradation" back={key} tools={<><select value={driver} onChange={(e) => setDriver(e.target.value)} className="btn"> {/* Driver filter. */}
          <option value="">All drivers</option>{/* Default: every driver. */}
          {drivers.map((d) => <option key={d}>{d}</option>)}{/* One option per driver. */}
        </select></>}>{/* End of the menu. */}
      <section className="border-t border-ink/60 pt-4">{/* The chart box. */}
        <Chart box={[0, 0, W, H]} label="Lap time against tyre age" marks={marks} by="point"> {/* The chart. */}
          <line x1={PAD} x2={W - PAD} y1={y(0)} y2={y(0)} stroke="#6b675e" strokeDasharray="4 4" /> {/* 0 = normal pace. */}
          {[0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50].filter((a) => a <= maxAge).map((a) => ( // x axis ticks.
            <text key={a} x={x(a)} y={H - PAD + 16} fill="#aaa599" fontSize="11" textAnchor="middle">{a}</text> // Tyre ages under the chart.
          ))}
          {[Math.ceil(lo), 0, Math.floor(hi)].map((d) => ( // y axis ticks.
            <text key={d} x={PAD - 6} y={y(d) + 4} fill="#aaa599" fontSize="11" textAnchor="end">{d > 0 ? `+${d}` : d}s</text> // Seconds lost beside the chart.
          ))}
          <text x={W / 2} y={H - 4} fill="#aaa599" fontSize="11" textAnchor="middle">Tyre age (laps)</text>{/* The name of the axis. */}
          {points.map((p, i) => ( // One dot per lap.
            <circle key={i} cx={x(p.age)} cy={y(p.delta)} r="2.5" fill={COMPOUND_COLOUR[p.compound] ?? '#aaa599'} opacity="0.45" /> // One dot per clean lap, in the colour of its tyre.
          ))}
          {fits.map((f) => ( // One wear line per compound, only where it has data.
            <line key={f.compound} x1={x(0)} y1={y(f.intercept)} x2={x(f.maxAge)} y2={y(f.intercept + f.slope * f.maxAge)} // A tyre's wear line, from new to its oldest lap.
                  stroke={COMPOUND_COLOUR[f.compound] ?? '#aaa599'} strokeWidth="3" /> // In the colour of the tyre.
          ))}
        </Chart>{/* End: the chart. */}
      </section>{/* End: the chart box. */}
      <section className="border-t border-ink/60 pt-4">{/* The table box. */}
        <table className="w-full text-right text-sm">{/* The table. */}
          <thead className="text-xs text-neutral-400">{/* Column titles. */}
            <tr><th className="text-left">Compound</th><th>Laps</th><th>Wear per lap</th><th>Lost after 20 laps</th></tr>{/* The titles. */}
          </thead>{/* End: column titles. */}
          <tbody >{/* The rows. */}
            {fits.map((f) => ( // One row per tyre.
              <tr key={f.compound} className="border-t border-line">{/* The row. */}
                <td className="py-1 text-left font-sans" style={{ color: COMPOUND_COLOUR[f.compound] }}>{f.compound}</td>{/* Tyre name in its colour. */}
                <td>{f.laps}</td>{/* Laps used. */}
                <td>{f.slope >= 0 ? '+' : ''}{f.slope.toFixed(3)} s</td>{/* Seconds lost per lap. */}
                <td>{f.slope >= 0 ? '+' : ''}{(f.slope * 20).toFixed(2)} s</td>{/* Seconds lost after 20 laps. */}
              </tr> // End: the row.
            ))}
          </tbody>{/* End: the rows. */}
        </table>{/* End: the table. */}
        {!fits.length && <p className="text-sm text-neutral-400">Not enough clean laps to fit a line.</p>}{/* Too few laps. */}
        <p className="mt-2 text-xs text-neutral-500">{/* How it is worked out: */}
          Clean laps only. Each lap time gets {FUEL_S_PER_LAP} s added back per lap already run (an assumed fuel effect), then is
          compared with that driver's normal lap, so fast and slow cars sit on the same scale. Lines are straight-line fits; laps
          more than 3 s off pace are left out. A negative rate means the track got faster than the tyres wore.
        </p>{/* End: how it is worked out. */}
      </section>{/* End: the table box. */}
    </Page> // End: driver filter.
  )
}
