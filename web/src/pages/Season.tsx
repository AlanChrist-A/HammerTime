// WHAT: Season dashboard (Phase 17). Team pace trend (one line per team, race by race), driver form table,
//       and a 2025 vs 2026 comparison of team pace to see what the 2026 rule change did to the field.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Stat, Status, YearPicker } from '../components/ui' // Page frame, headline number, loading line, season menu.
import { useEffect, useMemo, useState } from 'react' // State, loading, cached values.
import { Link, useNavigate, useParams } from 'react-router-dom' // Year from the URL; season buttons.
import { seasonPace, seasons as loadSeasons } from '../lib/data' // Data loaders.
import { driverForm, RECENT, ruleChange, spread, teamTrend, type PaceRow } from '../lib/season' // The maths.

const W = 720, H = 260, PAD = 40 // Chart size and room for axis labels.
const BEFORE = 2025, AFTER = 2026 // CHANGE ME: the two seasons either side of the rule change.

export default function Season() { // The page.
  const nav = useNavigate() // Changes the URL when a season button is clicked.
  const param = useParams().year // "2025", or undefined on /season.
  const [years, setYears] = useState<number[]>([]) // Seasons we have.
  const [rows, setRows] = useState<PaceRow[] | null>(null) // The chosen season's rows.
  const [pair, setPair] = useState<[PaceRow[], PaceRow[]] | null>(null) // 2025 and 2026 rows, for the rule-change table.
  const [focus, setFocus] = useState<string | null>(null) // Team picked in the legend (null = all equal).
  const [error, setError] = useState('') // Load error.
  const year = param ? Number(param) : years[years.length - 1] // No year in the URL = the newest season.

  useEffect(() => { // Once: the season list and the two rule-change seasons.
    loadSeasons().then(setYears).catch((e) => setError(String(e))) // The seasons we have.
    Promise.all([seasonPace(BEFORE), seasonPace(AFTER)]).then(setPair).catch(() => setPair(null)) // Optional section.
  }, []) // Run once.
  useEffect(() => { // Each time the season changes.
    if (!year) return // Wait for the season to be known.
    setRows(null); setFocus(null) // Show "Loading" and clear the legend pick.
    seasonPace(year).then(setRows).catch((e) => setError(String(e))) // This season's rows.
  }, [year]) // Run again when the season changes.

  const teams = useMemo(() => (rows ? teamTrend(rows) : []), [rows]) // Team lines, quickest first.
  const drivers = useMemo(() => (rows ? driverForm(rows) : []), [rows]) // Driver table, quickest first.
  const change = useMemo(() => (pair ? ruleChange(pair[0], pair[1]) : null), [pair]) // 2025 vs 2026.

  if (!rows) return <Status error={error} what="season" /> // Not loaded yet: show loading or the error.

  const rounds = [...new Set(rows.map((r) => r.round))].sort((a, b) => a - b) // Races with data.
  const lastRound = rounds[rounds.length - 1] ?? 1, firstRound = rounds[0] ?? 1 // x-axis range.
  const x = (round: number) => PAD + ((round - firstRound) / Math.max(1, lastRound - firstRound)) * (W - 2 * PAD) // Round -> SVG x.
  const pts = teams.flatMap((t) => t.points.map((p) => p.pace)) // Every plotted value.
  const top = Math.min(3, Math.ceil(Math.max(1, ...pts))) // Cap the axis at 3 % so one disaster race does not squash the rest.
  const y = (pct: number) => 12 + (Math.min(pct, top) / top) * (H - PAD - 12) // % -> SVG y; 0 % (quickest) at the top.
  const line = (ps: { round: number; pace: number }[]) => ps.map((p, i) => `${i ? 'L' : 'M'}${x(p.round)} ${y(p.pace)}`).join(' ') // SVG path.
  const hex = (c: string | null) => (c ? `#${c}` : '#aaa599') // Team colour, grey if unknown.
  const pct = (v: number | null) => (v == null ? '—' : `${v.toFixed(2)} %`) // 0.42 %.
  const card = (label: string, value: string) => <Stat label={label} value={value} /> // One headline number.

  const circuit = new Map(rows.map((r) => [r.round, r.circuit])) // Round -> circuit name.
  const marks: Mark[] = teams.filter((t) => !focus || t.team === focus).flatMap((t) => t.points.map((p) => ({ // Every team at every race (only the picked team, if one is picked):
    x: x(p.round), title: `${circuit.get(p.round)}, round ${p.round}`, // the race,
    rows: [{ colour: hex(t.colour), y: y(p.pace), text: `${t.team}: ${p.pace.toFixed(3)} % slower than the quickest` }] }))) // and the exact pace.

  return ( // The page:
    <Page title="Season" tools={<YearPicker years={years} year={year} onYear={(y) => nav(`/season/${y}`)} />}>{/* The menu opens another season. */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{/* Headline numbers. */}
        {card('Races with data', String(rounds.length))}{/* Races. */}
        {card('Quickest car', teams[0]?.team ?? '—')}{/* Quickest team. */}
        {card('Quickest driver', drivers[0] ? `${drivers[0].driver} (${drivers[0].team})` : '—')}{/* Quickest driver. */}
        {card('Field spread (car)', pct(spread(teams)))}{/* Gap between teams. */}
      </div>{/* End: headline numbers. */}

      <section className="border-t border-ink/60 pt-4">{/* Chart box. */}
        <div className="mb-1 text-xs text-neutral-400">Team pace race by race: % slower than the quickest driver (top = quickest). Click a team to pick it out.</div>{/* How to read it. */}
        <Chart box={[0, 0, W, H]} label="Team pace race by race" marks={marks} by="point"> {/* Team trend chart. */}
          {[0, top / 2, top].map((v) => ( // Grid lines at 0, half and the top of the axis.
            <g key={v}>{/* A grid line. */}
              <line x1={PAD} x2={W - PAD} y1={y(v)} y2={y(v)} stroke="#4a4741" strokeDasharray="4 4" />{/* A dashed line across the chart. */}
              <text x={PAD - 6} y={y(v) + 4} fill="#aaa599" fontSize="11" textAnchor="end">{v.toFixed(1)}%</text>{/* Per cent beside the line. */}
            </g> // End: a grid line.
          ))}
          {teams.map((t) => ( // One line per team; the picked team is bold, the others faded.
            <path key={t.team} d={line(t.points)} fill="none" stroke={hex(t.colour)} // A team's line...
              strokeWidth={focus === t.team ? 3 : 1.5} opacity={focus && focus !== t.team ? 0.15 : 0.9} /> // ...thick when picked, faded when another is.
          ))}
          {rounds.map((r) => <text key={r} x={x(r)} y={H - 10} fill="#aaa599" fontSize="10" textAnchor="middle">R{r}</text>)} {/* Round labels. */}
        </Chart>{/* End: team trend chart. */}
        <div className="mt-2 flex flex-wrap gap-2 text-xs"> {/* Legend; click to pick a team. */}
          {teams.map((t) => ( // One legend button per team:
            <button key={t.team} onClick={() => setFocus(focus === t.team ? null : t.team)} // click to pick it out,
              className={`flex items-center gap-1 px-2 py-0.5 ${focus === t.team ? 'bg-neutral-700' : 'bg-neutral-800 hover:bg-neutral-700'}`}>{/* highlighted when picked. */}
              <span className="inline-block h-2 w-2 rounded-full" style={{ background: hex(t.colour) }} />{/* Team colour dot. */}
              {t.team} <span className="text-neutral-400">{t.pace.toFixed(2)}</span>{/* Name and pace. */}
            </button> // End: click to pick it out.
          ))}
        </div>{/* End: legend. */}
      </section>{/* End: chart box. */}

      <section className="overflow-x-auto border-t border-ink/60 pt-4">{/* Driver table box. */}
        <div className="mb-2 text-xs text-neutral-400">Driver form — season pace vs their last {RECENT} races (green = getting quicker)</div>{/* How to read it. */}
        <table className="w-full text-sm">{/* The table. */}
          <thead className="text-left text-xs text-neutral-400">{/* Column titles. */}
            <tr><th>#</th><th>Driver</th><th>Team</th><th className="text-right">Races</th><th className="text-right">Season pace</th>{/* Column names. */}
              <th className="text-right">Last {RECENT}</th><th className="text-right">Change</th><th className="text-right">Avg finish</th></tr>{/* More titles. */}
          </thead>{/* End: column titles. */}
          <tbody>{/* The rows. */}
            {drivers.map((d, i) => ( // One row per driver.
              <tr key={d.driver} className="border-t border-line">{/* The row. */}
                <td className="text-neutral-500">{i + 1}</td>{/* Rank. */}
                <td className="font-semibold"><span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: hex(d.colour) }} />{d.driver}</td>{/* Colour dot and driver. */}
                <td className="text-neutral-400">{d.team}</td>{/* Team. */}
                <td className="text-right">{d.races}</td>{/* Races. */}
                <td className="text-right">{pct(d.pace)}</td>{/* Season pace. */}
                <td className="text-right">{pct(d.recent)}</td>{/* Recent pace. */}
                <td className={`text-right ${d.change < -0.05 ? 'text-green-400' : d.change > 0.05 ? 'text-hammer-ink' : 'text-neutral-400'}`}>{/* Change: green = quicker lately, red = slower. */}
                  {d.change > 0 ? '+' : ''}{d.change.toFixed(2)}{/* Below -0.05 = quicker lately; above +0.05 = slower. */}</td>
                <td className="text-right">{d.finish?.toFixed(1) ?? '—'}</td>{/* Average finish. */}
              </tr> // End: the row.
            ))}
          </tbody>{/* End: the rows. */}
        </table>{/* End: the table. */}
      </section>{/* End: driver table box. */}

      {change && ( // Only when both seasons have data.
        <section className="overflow-x-auto border-t border-ink/60 pt-4">{/* Rule-change box. */}
          <div className="mb-2 text-xs text-neutral-400">{/* Its title: */}
            Rule change: team pace {BEFORE} vs {AFTER} — field spread {pct(change.before)} → {pct(change.after)}{/* Which seasons, and how far apart the teams are. */}
            {change.before != null && change.after != null && (change.after < change.before ? ' (the field got closer)' : ' (the field spread out)')}{/* Closer or further apart. */}
          </div>{/* End: its title. */}
          <table className="w-full text-sm">{/* The table. */}
            <thead className="text-left text-xs text-neutral-400">{/* Column titles. */}
              <tr><th>Team</th><th className="text-right">{BEFORE}</th><th className="text-right">{AFTER}</th><th className="text-right">Change</th></tr>{/* The titles. */}
            </thead>{/* End: column titles. */}
            <tbody>{/* The rows. */}
              {change.teams.map((t) => { // One row per team:
                const d = t.before != null && t.after != null ? t.after - t.before : null // + = further off the quickest.
                return ( // the row...
                  <tr key={t.team} className="border-t border-line">{/* The row. */}
                    <td>{t.team}</td>{/* Team. */}
                    <td className="text-right">{pct(t.before)}</td>{/* Before. */}
                    <td className="text-right">{pct(t.after)}</td>{/* After. */}
                    <td className={`text-right ${d == null ? 'text-neutral-500' : d < 0 ? 'text-green-400' : 'text-hammer-ink'}`}>{/* Change: green = quicker. */}
                      {d == null ? 'new / gone' : `${d > 0 ? '+' : ''}${d.toFixed(2)}`}</td>{/* The change, or new / gone. */}
                  </tr> // End: the row.
                )
              })}
            </tbody>{/* End: the rows. */}
          </table>{/* End: the table. */}
        </section> // End: rule-change box.
      )}

      <p className="text-xs text-neutral-500">{/* How pace is measured, and its limits: */}
        Pace = a driver's median clean race lap (no pit, safety-car or yellow-flag laps; at least 10 of them) as % slower than
        the quickest driver's median that race. A team's pace in a race is its quicker driver. Season and recent values are
        medians, so one bad race cannot drag them far. Limits: a median race lap mixes fuel loads and tyre strategies, a wet
        race counts like a dry one, and a renamed team (for example Sauber to Audi) shows as gone + new in the rule-change table.
        {' '}<Link to="/" className="underline hover:text-white">Pick a race</Link> to see any round in detail.{/* The way to one race. */}
      </p>{/* End: how pace is measured, and its limits. */}
    </Page> // End: the menu opens another season.
  )
}
