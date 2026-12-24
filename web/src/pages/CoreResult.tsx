// WHAT: the core ML result (Phase 6 report): how well each model predicts next-lap time, and whether adding
//       driving-style features (M1) beats the same model without them (M0). Every number has its 95% range.
import Chart from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Status } from '../components/ui' // Page frame; loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { coreResult } from '../lib/data' // Loader.

interface Range { gain?: number; mae?: number; low: number; high: number; weekends?: number } // A value with its range.
interface Split extends Range { rows: number; season?: number; compound?: string; session?: string } // One split row.
interface Report { // The parts of report.json this page shows.
  rows: number; weekends: number; mae: Record<string, Range>; gain_all: Range; gain_2025_2026: Range // Size, error per model and the gains...
  by_season: Split[]; by_compound: Split[]; by_session: Split[]; ablation: Record<string, Range> // ...split by season, tyre and session, and the ablation.
  locked?: { opened_on: string; rows: number; mae: Record<string, number>; gain: Range } // The one-time score on the sealed races.
}

const FEATURE: Record<string, string> = { brake_point_m: 'Braking point', throttle_pickup_m: 'Throttle pick-up point', coasting_share: 'Time coasting', // Plain names
  full_throttle_share: 'Time at full throttle', throttle_wobble: 'Throttle steadiness', min_corner_speed_kmh: 'Slowest corner speed', // for the ablation rows.
  fingerprint: 'Driver fingerprint', recent: 'Recent laps' } // The rest of the names.
const ms = (s: number) => `${(s * 1000).toFixed(1)} ms` // Seconds -> "1.1 ms".
const MODELS: Record<string, string> = { B0: 'Last lap time', B1: 'Average of last 3 laps', M0: 'LightGBM, no style features', M1: 'LightGBM + style features' } // Plain names.

function GainBar({ label, r }: { label: string; r: Range }) { // One row: a range bar around zero.
  const g = r.gain ?? 0 // The gain.
  const span = 0.03 // The bar shows -30 ms to +30 ms.
  const at = (v: number) => 50 + (Math.max(-span, Math.min(span, v)) / span) * 50 // Value -> 0-100 across the bar.
  const sure = r.low > 0 || r.high < 0 // Range does not cross zero = a clear result.
  return ( // One gain bar:
    <div className="grid grid-cols-[170px_1fr_70px] items-center gap-3 text-sm"> {/* Label | bar | number. */}
      <span className="text-neutral-400">{label}</span>{/* its name, */}
      <Chart box={[0, 0, 100, 16]} label={label} className="h-4 w-full bg-neutral-900" stretch marks={[{ x: at(g), title: label, // The bar; hover for the exact range:
        rows: [{ text: `Gain ${ms(g)}` }, { text: `95% range: ${ms(r.low)} to ${ms(r.high)}` }] }]}>{/* the estimate and how sure it is. */}
        <rect x={50} width={0.15} height={16} fill="#8d887d" />{/* Zero line. */}
        <rect x={at(r.low)} width={at(r.high) - at(r.low)} y={4} height={8} fill={sure ? '#e10600' : '#8d887d'} />{/* 95% range. */}
        <rect x={at(g)} width={0.35} height={16} fill="#fff" />{/* The estimate. */}
      </Chart>{/* End: the bar. */}
      <span className="text-right">{ms(g)}</span>{/* and its value in ms. */}
    </div> // End: label | bar | number.
  )
}

export default function CoreResult() { // The page.
  const { data, error } = useData(coreResult, []) // The report.
  const r = data as unknown as Report | null // Its known shape.
  if (!r) return <Status error={error} what="result" /> // Not loaded yet: show loading or the error.
  if (!r.mae) return <p className="text-neutral-400">No report yet. Run `hammer report`.</p> // Empty {}.

  return ( // The page:
    <Page title="The result">{/* Programme page with its number. */}
    <div className="max-w-5xl space-y-10"> {/* Readable width. */}
      <section>{/* The question. */}
        <p className="text-neutral-300">{/* What was asked and tested: */}
          Question: do driving-style features (braking point, throttle pick-up, coasting…) help predict the next lap time?
          Tested walk-forward on {r.rows.toLocaleString()} laps from {r.weekends} race weekends, each predicted using only earlier data.{/* How it was tested. */}
        </p>{/* End: what was asked and tested. */}
      </section>{/* End: the question. */}
      {r.locked && ( // The one-time score on the sealed races, if opened.
        <section className="border-t-2 border-ink pt-4">{/* Under a heavy rule: the headline result. */}
          <h2 className="display text-3xl">Sealed races (scored once, {r.locked.opened_on})</h2>{/* Heading. */}
          <p className="mt-2 text-sm text-neutral-400">The last six races of 2026 ({r.locked.rows.toLocaleString()} laps) were kept out of every step until the model was frozen.</p>{/* What it is. */}
          <table className="mt-3 w-full text-sm"><tbody>{/* Error per model. */}
            {Object.entries(r.locked.mae).map(([m, v]) => ( // Each model.
              <tr key={m} className="border-t border-line">{/* Ruled row. */}
                <td className="w-10 py-1.5 font-semibold">{m}</td><td className="text-neutral-400">{MODELS[m] ?? m}</td>{/* Code and plain name. */}
                <td className="text-right font-semibold">{v.toFixed(3)} s</td>{/* Its error. */}
              </tr> // End: ruled row.
            ))}
          </tbody></table>{/* End: the table. */}
          <div className="mt-4"><GainBar label="Style gain" r={r.locked.gain} /></div>{/* The gain and its range. */}
        </section> // End: under a heavy rule.
      )}
      <section className="border-t border-ink/60 pt-4">{/* Error table box. */}
        <h2 className="display mb-3 text-3xl">Walk-forward: average error per lap (lower is better)</h2>{/* Its title. */}
        <table className="w-full text-sm"><tbody>{/* The table. */}
          {Object.entries(r.mae).map(([m, v]) => ( // One row per model:
            <tr key={m} className="border-t border-line">{/* the row, */}
              <td className="py-1">{m}</td><td className="text-neutral-400">{MODELS[m] ?? m}</td>{/* its code and name, */}
              <td className="text-right">{v.mae?.toFixed(3)} s</td>{/* and its error. */}
              <td className="text-right text-xs text-neutral-500">{/* 95% range. */}{v.low.toFixed(3)}–{v.high.toFixed(3)}</td>
            </tr> // End: the row.
          ))}
        </tbody></table>{/* End of table. */}
      </section>{/* End: error table box. */}
      <section className="space-y-2 border-t border-ink/60 pt-4">{/* Gain box. */}
        <h2 className="display text-3xl">Gain from style features (M0 error − M1 error)</h2>{/* Its title. */}
        <p className="text-xs text-neutral-500">White line = estimate; bar = 95% range. Red bar = clearly above or below zero; grey = could be zero.</p>{/* How to read the bars. */}
        <GainBar label="All laps" r={r.gain_all} />{/* All laps. */}
        <GainBar label="2025–2026" r={r.gain_2025_2026} />{/* Weekends never used to tune. */}
        {r.by_season.map((s) => <GainBar key={s.season} label={String(s.season)} r={s} />)}{/* One bar per season. */}
        {r.by_compound.map((s) => <GainBar key={s.compound} label={s.compound ?? ''} r={s} />)}{/* One bar per tyre. */}
        {r.by_session.map((s) => <GainBar key={s.session} label={s.session === 'R' ? 'Races' : 'Sprints'} r={s} />)}{/* Races vs Sprints. */}
      </section>{/* End: gain box. */}
      <section className="space-y-2 border-t border-ink/60 pt-4">{/* Ablation box. */}
        <h2 className="display text-3xl">Ablation: gain when each feature is removed</h2>{/* Its title. */}
        {Object.entries(r.ablation).map(([k, v]) => <GainBar key={k} label={FEATURE[k.replace('M1_no_', '')] ?? k.replace('M1_no_', '')} r={v} />)}{/* One bar per removed feature. */}
      </section>{/* End: ablation box. */}
    </div>{/* End: readable width. */}
    </Page> // End: programme page with its number.
  )
}
