// WHAT: Season dashboard (Phase 17). Team pace trend (one line per team, race by race), driver form table,
//       and a 2025 vs 2026 comparison of team pace to see what the 2026 rule change did to the field.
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
    loadSeasons().then(setYears).catch((e) => setError(String(e)))
    Promise.all([seasonPace(BEFORE), seasonPace(AFTER)]).then(setPair).catch(() => setPair(null)) // Optional section.
  }, [])
  useEffect(() => { // Each time the season changes.
    if (!year) return
    setRows(null); setFocus(null) // Show "Loading" and clear the legend pick.
    seasonPace(year).then(setRows).catch((e) => setError(String(e)))
  }, [year])

  const teams = useMemo(() => (rows ? teamTrend(rows) : []), [rows]) // Team lines, quickest first.
  const drivers = useMemo(() => (rows ? driverForm(rows) : []), [rows]) // Driver table, quickest first.
  const change = useMemo(() => (pair ? ruleChange(pair[0], pair[1]) : null), [pair]) // 2025 vs 2026.

  if (error) return <p className="text-hammer">Could not load the season: {error}</p>
  if (!rows) return <p className="text-zinc-400">Loading season…</p>

  const rounds = [...new Set(rows.map((r) => r.round))].sort((a, b) => a - b) // Races with data.
  const lastRound = rounds[rounds.length - 1] ?? 1, firstRound = rounds[0] ?? 1 // x-axis range.
  const x = (round: number) => PAD + ((round - firstRound) / Math.max(1, lastRound - firstRound)) * (W - 2 * PAD) // Round -> SVG x.
  const pts = teams.flatMap((t) => t.points.map((p) => p.pace)) // Every plotted value.
  const top = Math.min(3, Math.ceil(Math.max(1, ...pts))) // Cap the axis at 3 % so one disaster race does not squash the rest.
  const y = (pct: number) => 12 + (Math.min(pct, top) / top) * (H - PAD - 12) // % -> SVG y; 0 % (quickest) at the top.
  const line = (ps: { round: number; pace: number }[]) => ps.map((p, i) => `${i ? 'L' : 'M'}${x(p.round)} ${y(p.pace)}`).join(' ') // SVG path.
  const hex = (c: string | null) => (c ? `#${c}` : '#a1a1aa') // Team colour, grey if unknown.
  const pct = (v: number | null) => (v == null ? '—' : `${v.toFixed(2)} %`) // 0.42 %.
  const card = (label: string, value: string) => ( // One headline number.
    <div className="rounded-xl bg-pit p-3"><div className="text-xs text-zinc-400">{label}</div><div className="font-mono text-lg">{value}</div></div>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"> {/* Title and season buttons. */}
        <h1 className="mr-2 text-2xl font-bold">Season {year}</h1>
        {years.map((yr) => (
          <button key={yr} onClick={() => nav(`/season/${yr}`)}
            className={`rounded px-3 py-1 text-sm ${yr === year ? 'bg-hammer' : 'bg-zinc-800 hover:bg-zinc-700'}`}>{yr}</button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {card('Races with data', String(rounds.length))}
        {card('Quickest car', teams[0]?.team ?? '—')}
        {card('Quickest driver', drivers[0] ? `${drivers[0].driver} (${drivers[0].team})` : '—')}
        {card('Field spread (car)', pct(spread(teams)))}
      </div>

      <section className="rounded-xl bg-pit p-3">
        <div className="mb-1 text-xs text-zinc-400">Team pace race by race: % slower than the quickest driver (top = quickest). Click a team to pick it out.</div>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full"> {/* Team trend chart. */}
          {[0, top / 2, top].map((v) => ( // Grid lines at 0, half and the top of the axis.
            <g key={v}>
              <line x1={PAD} x2={W - PAD} y1={y(v)} y2={y(v)} stroke="#3f3f46" strokeDasharray="4 4" />
              <text x={PAD - 6} y={y(v) + 4} fill="#a1a1aa" fontSize="11" textAnchor="end">{v.toFixed(1)}%</text>
            </g>
          ))}
          {teams.map((t) => ( // One line per team; the picked team is bold, the others faded.
            <path key={t.team} d={line(t.points)} fill="none" stroke={hex(t.colour)}
              strokeWidth={focus === t.team ? 3 : 1.5} opacity={focus && focus !== t.team ? 0.15 : 0.9} />
          ))}
          {rounds.map((r) => <text key={r} x={x(r)} y={H - 10} fill="#a1a1aa" fontSize="10" textAnchor="middle">R{r}</text>)} {/* Round labels. */}
        </svg>
        <div className="mt-2 flex flex-wrap gap-2 text-xs"> {/* Legend; click to pick a team. */}
          {teams.map((t) => (
            <button key={t.team} onClick={() => setFocus(focus === t.team ? null : t.team)}
              className={`flex items-center gap-1 rounded px-2 py-0.5 ${focus === t.team ? 'bg-zinc-700' : 'bg-zinc-800 hover:bg-zinc-700'}`}>
              <span className="inline-block h-2 w-2 rounded-full" style={{ background: hex(t.colour) }} />
              {t.team} <span className="font-mono text-zinc-400">{t.pace.toFixed(2)}</span>
            </button>
          ))}
        </div>
      </section>

      <section className="overflow-x-auto rounded-xl bg-pit p-3">
        <div className="mb-2 text-xs text-zinc-400">Driver form — season pace vs their last {RECENT} races (green = getting quicker)</div>
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-zinc-400">
            <tr><th>#</th><th>Driver</th><th>Team</th><th className="text-right">Races</th><th className="text-right">Season pace</th>
              <th className="text-right">Last {RECENT}</th><th className="text-right">Change</th><th className="text-right">Avg finish</th></tr>
          </thead>
          <tbody>
            {drivers.map((d, i) => (
              <tr key={d.driver} className="border-t border-zinc-800">
                <td className="text-zinc-500">{i + 1}</td>
                <td className="font-semibold"><span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: hex(d.colour) }} />{d.driver}</td>
                <td className="text-zinc-400">{d.team}</td>
                <td className="text-right font-mono">{d.races}</td>
                <td className="text-right font-mono">{pct(d.pace)}</td>
                <td className="text-right font-mono">{pct(d.recent)}</td>
                <td className={`text-right font-mono ${d.change < -0.05 ? 'text-green-400' : d.change > 0.05 ? 'text-hammer' : 'text-zinc-400'}`}>
                  {d.change > 0 ? '+' : ''}{d.change.toFixed(2)}</td> {/* Below -0.05 = quicker lately; above +0.05 = slower. */}
                <td className="text-right font-mono">{d.finish ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {change && ( // Only when both seasons have data.
        <section className="overflow-x-auto rounded-xl bg-pit p-3">
          <div className="mb-2 text-xs text-zinc-400">
            Rule change: team pace {BEFORE} vs {AFTER} — field spread {pct(change.before)} → {pct(change.after)}
            {change.before != null && change.after != null && (change.after < change.before ? ' (the field got closer)' : ' (the field spread out)')}
          </div>
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-zinc-400">
              <tr><th>Team</th><th className="text-right">{BEFORE}</th><th className="text-right">{AFTER}</th><th className="text-right">Change</th></tr>
            </thead>
            <tbody>
              {change.teams.map((t) => {
                const d = t.before != null && t.after != null ? t.after - t.before : null // + = further off the quickest.
                return (
                  <tr key={t.team} className="border-t border-zinc-800">
                    <td>{t.team}</td>
                    <td className="text-right font-mono">{pct(t.before)}</td>
                    <td className="text-right font-mono">{pct(t.after)}</td>
                    <td className={`text-right font-mono ${d == null ? 'text-zinc-500' : d < 0 ? 'text-green-400' : 'text-hammer'}`}>
                      {d == null ? 'new / gone' : `${d > 0 ? '+' : ''}${d.toFixed(2)}`}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </section>
      )}

      <p className="text-xs text-zinc-500">
        Pace = a driver's median clean race lap (no pit, safety-car or yellow-flag laps; at least 10 of them) as % slower than
        the quickest driver's median that race. A team's pace in a race is its quicker driver. Season and recent values are
        medians, so one bad race cannot drag them far. Limits: a median race lap mixes fuel loads and tyre strategies, a wet
        race counts like a dry one, and a renamed team (for example Sauber to Audi) shows as gone + new in the rule-change table.
        {' '}<Link to="/" className="underline hover:text-white">Pick a race</Link> to see any round in detail.
      </p>
    </div>
  )
}
