// WHAT: Pit what-if page (Phase 19). You are the strategist: pick a driver, then choose the lap they pit on (slider or a
//       click on the chart) and the tyre they take. The page works out the race time gained or lost, how sure that is,
//       and where they would have finished.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Stat, Status } from '../components/ui' // Shared page frame, headline number, loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo, useState } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back.
import { laps as loadLaps, stints as loadStints, timeline } from '../lib/data' // Data loaders.
import { COMPOUND_COLOUR, degFits, degPoints } from '../lib/degradation' // Clean-lap points, wear lines and tyre colours.
import { driverStints, finishPlace, pitLoss, SIMS, whatIf } from '../lib/pitwhatif' // The maths.

const W = 720, H = 300, PAD = 44 // Chart size in SVG units and room for the axis labels.
const sign = (s: number) => `${s > 0 ? '+' : s < 0 ? '−' : ''}${Math.abs(s).toFixed(1)} s` // "+1.2 s" / "−3.4 s".

export default function PitWhatIf() { // The page.
  const key = Number(useParams().key) // Race session key from /pit/:key.
  const { data, error } = useData(() => Promise.all([loadLaps(key), loadStints(key), timeline(key)]), [key]) // The three files, once per race.
  const [laps, stintRows] = useMemo(() => data ?? [[], []], [data]) // Every lap; every tyre stint.
  const [pick, setPick] = useState('') // Chosen driver's code ('' = the first one).
  const [stop, setStop] = useState(1) // Chosen stop (1 = first).
  const [lap, setLap] = useState<number | null>(null) // Your pit lap (null = start on the best one).
  const [tyrePick, setTyre] = useState('') // Your tyre for the next stint ('' = the one they really took).
  const change = (d: string, s: number) => { setPick(d); setStop(s); setLap(null); setTyre('') } // Another driver or stop: start again.

  const lastLap = useMemo(() => Math.max(0, ...laps.map((l) => l.lap_number)), [laps]) // Race length.
  const drivers = useMemo(() => // Drivers who stopped at least once, so there is a stop to move.
    [...new Set(stintRows.filter((r) => r.stint_number > 1).map((r) => r.driver))].sort(), [stintRows]) // Unique, sorted.
  const driver = pick || drivers[0] || '' // Shown driver: the picked one, else the first.
  const plan = useMemo(() => driverStints(stintRows, driver, lastLap), [stintRows, driver, lastLap]) // Their tyre sets.
  const points = useMemo(() => degPoints(laps), [laps]) // Every driver's clean laps feed the wear lines.
  const loss = useMemo(() => pitLoss(laps), [laps]) // Measured cost of a stop.
  const fits = useMemo(() => degFits(points), [points]) // Wear line per tyre: these tyres can be chosen.
  const tyre = tyrePick || plan[stop]?.compound || '' // The tyre fitted at the stop.
  const res = useMemo(() => (plan.length > stop ? whatIf(plan, stop, points, tyre) : null), [plan, stop, points, tyre]) // The simulation.

  if (!data) return <Status error={error} what="laps" /> // Not loaded yet: show loading or the error.

  const realLap = plan[stop - 1]?.end // The lap they really pitted on.
  const best = res?.reduce((a, b) => (b.median < a.median ? b : a)) // The lap with the biggest estimated gain.
  const you = res?.find((r) => r.lap === lap) ?? best // Your lap.
  const place = you && finishPlace(data[2].laps, driver, you.median) // Where they would have finished.
  const before = plan[stop - 1], after = plan[stop] // The stints on each side of the stop.
  const wear = (c: string) => fits.find((f) => f.compound === c) // A tyre's wear line.
  const old = [[before?.compound, before && you ? before.age0 + you.lap - before.start : 0], [tyre, after && you ? (tyre === after.compound ? after.age0 : 0) + after.end - you.lap - 1 : 0]] as [string, number][] // How old each set gets.
  const guess = old.filter(([c, age]) => age > (wear(c)?.maxAge ?? Infinity)) // Sets run longer than anyone ran them.
  const lo = Math.min(-1, ...(res ?? []).map((r) => r.p10)), hi = Math.max(1, ...(res ?? []).map((r) => r.p90)) // y range.
  const first = res?.[0].lap ?? 0, last = res?.at(-1)?.lap ?? 1 // x range.
  const x = (lap: number) => PAD + ((lap - first) / Math.max(1, last - first)) * (W - 2 * PAD) // Lap -> SVG x.
  const y = (s: number) => PAD / 2 + ((s - lo) / (hi - lo)) * (H - 1.5 * PAD) // Seconds -> SVG y (slower = lower down).

  const marks: Mark[] = (res ?? []).map((r) => ({ x: x(r.lap), title: `Pit on lap ${r.lap}`, rows: [ // Exact numbers of each lap:
    { colour: '#ef4444', y: y(r.median), text: `${sign(r.median)} (${r.median < 0 ? 'faster' : r.median > 0 ? 'slower' : 'no change'})` }, // the estimate,
    { text: `80% of runs: ${sign(r.p10)} to ${sign(r.p90)}` }, { text: `Faster in ${Math.round(r.faster * 100)}% of runs` }] })) // and how sure it is.

  return ( // The page:
    <Page title="Pit what-if" back={key} tools={<><select value={driver} onChange={(e) => change(e.target.value, 1)} aria-label="Driver" className="btn">{/* Title, and the driver menu. */}
          {drivers.map((d) => <option key={d}>{d}</option>)} {/* Driver picker. */}
        </select>{/* End of the menu. */}
        {plan.length > 2 && ( // Stop picker, only for two or more stops.
          <select value={stop} onChange={(e) => change(driver, Number(e.target.value))} aria-label="Pit stop" className="btn">{/* Stop menu. */}
            {plan.slice(1).map((_, i) => <option key={i} value={i + 1}>Stop {i + 1} (lap {plan[i].end})</option>)}{/* One option per stop. */}
          </select> // End: stop menu.
        )}
        <span className="flex gap-1"> {/* The real plan as coloured tyre chips. */}
          {plan.map((s, i) => ( // One tag per stint:
            <span key={i} className="px-1.5 text-xs text-black" style={{ background: COMPOUND_COLOUR[s.compound] ?? '#aaa599' }}>{/* In the colour of the tyre. */}
              {s.compound[0]} {s.start}–{s.end}{/* tyre letter and laps. */}
            </span> // End of the label.
          ))}
        </span></>}>{/* End of the controls. */}

      {!drivers.length && <p className="text-neutral-400">No pit stops in this race.</p>}{/* No stops to move. */}
      {drivers.length > 0 && !res && <p className="text-neutral-400">Not enough clean laps on these tyres to fit wear lines.</p>}{/* Not enough data. */}

      {res && best && you && realLap != null && ( // A result:
        <>{/* A group with no box of its own. */}
          <section className="grid items-end gap-x-10 gap-y-4 sm:grid-cols-[minmax(0,1fr)_auto]">{/* Your two decisions. */}
            <label className="block">{/* The pit lap. */}
              <span className="flex items-baseline justify-between gap-4"><span className="label">Choose the pit lap</span><span className="display text-4xl">Lap {you.lap}</span></span>{/* The chosen lap, large. */}
              <input type="range" min={first} max={last} step={1} value={you.lap} onChange={(e) => setLap(Number(e.target.value))} className="mt-2 w-full" />{/* The slider: every lap this stop could move to. */}
            </label>{/* End: the pit lap. */}
            <div className="flex flex-wrap items-center gap-1">{/* The tyre, and two shortcuts. */}
              {fits.map((f) => <button key={f.compound} onClick={() => setTyre(f.compound)} aria-pressed={f.compound === tyre} className={`btn capitalize ${f.compound === tyre ? 'btn-on' : ''}`}>{/* One per tyre used in this race. */}
                <span className="h-2.5 w-2.5 rounded-full ring-1 ring-black" style={{ background: COMPOUND_COLOUR[f.compound] }} />{f.compound.toLowerCase()}</button>)}{/* Its colour and name. */}
              <button onClick={() => { setLap(realLap); setTyre('') }} className="btn ml-3">Real stop</button>{/* Back to what happened. */}
              <button onClick={() => setLap(null)} className="btn">Best lap</button>{/* The best lap for this tyre. */}
            </div>{/* End: the tyre, and two shortcuts. */}
          </section>{/* End: your two decisions. */}
          <p className="max-w-[75ch] text-[15px] leading-relaxed text-neutral-300">{/* The result in words. */}
            {driver} really stopped on lap {realLap} for {after.compound.toLowerCase()} tyres. Stopping on lap {you.lap} for {tyre.toLowerCase()} tyres{' '}{/* What really happened, and the plan you chose. */}
            {Math.abs(you.median) < 0.05 ? 'would have taken about the same time' : `would have been about ${Math.abs(you.median).toFixed(1)} s ${you.median < 0 ? 'faster' : 'slower'}`}.{' '}{/* Faster or slower, and by how much. */}
            {place && (place.cars.length ? `That is enough to ${place.to < place.from ? 'finish ahead of' : 'fall behind'} ${place.cars.join(', ')}.` : 'That does not change the finishing place.')}{' '}{/* What it does to the finishing place. */}
            {old.map(([c, age]) => `The ${c.toLowerCase()} set would reach ${age} laps old and lose ${(wear(c)?.slope ?? 0).toFixed(3)} s per lap.`).join(' ')}{/* How old the tyres would get. */}
            {guess.length > 0 && <span className="text-hammer-ink"> Nobody ran {guess.map(([c]) => `${c.toLowerCase()} tyres past ${wear(c)!.maxAge} laps`).join(' or ')} here, so this is a guess.</span>}{/* Beyond the data: say so. */}
          </p>{/* End: the result in words. */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4"> {/* Headline numbers. */}
            <Stat label="Race time" value={sign(you.median)} note={`80% of runs: ${sign(you.p10)} to ${sign(you.p90)}`} />{/* Your result. */}
            <Stat label="Finish (estimated)" value={place ? `P${place.from} → P${place.to}` : '—'} note={place ? 'if every other car raced the same' : 'did not reach the finish'} />{/* The place. */}
            <Stat label="Best estimated lap" value={`lap ${best.lap}`} note={`${sign(best.median)}, faster in ${Math.round(best.faster * 100)}% of runs`} />{/* The best stop lap found. */}
            <Stat label="Measured pit stop" value={loss != null ? `${loss.toFixed(1)} s` : '—'} note="typical, this race" />{/* What a stop costs here. */}
          </div>{/* End: headline numbers. */}
          <section className="border-t border-ink/60 pt-4">{/* Chart box. */}
            <Chart box={[0, 0, W, H]} label="Race time gained or lost by pit lap" marks={marks} onPick={(i) => setLap(res[i].lap)}> {/* The chart; click a lap to choose it. */}
              <polygon fill="#ef4444" opacity="0.15" // Band: 10th to 90th percentile of the runs.
                points={[...res.map((r) => `${x(r.lap)},${y(r.p10)}`), ...[...res].reverse().map((r) => `${x(r.lap)},${y(r.p90)}`)].join(' ')} />{/* The band: up along the 10th percent, back along the 90th. */}
              <line x1={PAD} x2={W - PAD} y1={y(0)} y2={y(0)} stroke="#6b675e" strokeDasharray="4 4" /> {/* 0 = the real plan. */}
              <polyline fill="none" stroke="#ef4444" strokeWidth="2.5" points={res.map((r) => `${x(r.lap)},${y(r.median)}`).join(' ')} />{/* The middle estimate for every lap you could stop on. */}
              <line x1={x(realLap)} x2={x(realLap)} y1={PAD / 2} y2={H - PAD} stroke="#aaa599" /> {/* Real pit lap. */}
              <text x={x(realLap) + 4} y={PAD / 2 + 10} fill="#aaa599" fontSize="11">real</text>{/* Marks the lap of the real stop. */}
              <circle cx={x(best.lap)} cy={y(best.median)} r="5" fill="#22c55e" /> {/* Best estimated lap. */}
              <line x1={x(you.lap)} x2={x(you.lap)} y1={PAD / 2} y2={H - PAD} stroke="#f4f1ea" strokeWidth="2" /> {/* Your lap. */}
              <circle cx={x(you.lap)} cy={y(you.median)} r="6" fill="#f4f1ea" stroke="#000" strokeWidth="2" /> {/* Your result. */}
              {res.filter((r) => r.lap % 5 === 0).map((r) => ( // x axis ticks.
                <text key={r.lap} x={x(r.lap)} y={H - PAD + 16} fill="#aaa599" fontSize="11" textAnchor="middle">{r.lap}</text> // Lap numbers under the chart.
              ))}
              {[lo, 0, hi].filter((s) => s === 0 || Math.abs(y(s) - y(0)) > 14).map((s) => ( // y axis ticks (skip ones crowding the 0 line).
                <text key={s} x={PAD - 6} y={y(s) + 4} fill="#aaa599" fontSize="11" textAnchor="end">{sign(s)}</text> // Seconds beside the chart.
              ))}
              <text x={W / 2} y={H - 4} fill="#aaa599" fontSize="11" textAnchor="middle">Pit on lap (click to choose; above the dashed line = faster; green = best)</text>{/* The name of the axis. */}
            </Chart>{/* End: the chart. */}
          </section>{/* End: chart box. */}
        </>
      )}

      <p className="text-xs text-neutral-500">{/* What this is, and its limits: */}
        An estimate, not a replay of what would have happened. Each lap gets slower as its tyre ages, by the wear lines of the
        Tyre wear page (all drivers' clean laps). Moving the stop changes how old the tyres are on each lap; the line adds that
        up. The model is re-fitted {SIMS} times on random resamples of the laps (a Monte Carlo bootstrap): the band holds the
        middle 80% of the runs. The stop itself costs the same in both plans, so it cancels out here; an extra stop would need
        to win back about the measured stop time. The finishing place adds the change to the driver's real finish time and leaves every other car as it was; it can differ from the official result, which includes penalties. The rule that a dry race needs two kinds of tyre is not checked. Left out: traffic, safety cars, undercut and track position, tyre warm-up. In a wet race a switch between rain and dry tyres follows the weather, which this model does not know, so treat those results with care.
      </p>{/* End: what this is, and its limits. */}
    </Page> // End of the controls.
  )
}

