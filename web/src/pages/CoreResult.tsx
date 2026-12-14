// WHAT: the core ML result (Phase 6 report): how well each model predicts next-lap time, and whether adding
//       driving-style features (M1) beats the same model without them (M0). Every number has its 95% range.
import { Status } from '../components/ui' // Loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { coreResult } from '../lib/data' // Loader.

interface Range { gain?: number; mae?: number; low: number; high: number; weekends?: number } // A value with its range.
interface Split extends Range { rows: number; season?: number; compound?: string; session?: string } // One split row.
interface Report { // The parts of report.json this page shows.
  rows: number; weekends: number; mae: Record<string, Range>; gain_all: Range; gain_2025_2026: Range // Size, error per model and the gains...
  by_season: Split[]; by_compound: Split[]; by_session: Split[]; ablation: Record<string, Range> // ...split by season, tyre and session, and the ablation.
}

const ms = (s: number) => `${(s * 1000).toFixed(1)} ms` // Seconds -> "1.1 ms".
const MODELS: Record<string, string> = { B0: 'Last lap time', B1: 'Average of last 3 laps', M0: 'LightGBM, no style features', M1: 'LightGBM + style features' } // Plain names.

function GainBar({ label, r }: { label: string; r: Range }) { // One row: a range bar around zero.
  const g = r.gain ?? 0 // The gain.
  const span = 0.03 // The bar shows -30 ms to +30 ms.
  const pct = (v: number) => `${50 + (Math.max(-span, Math.min(span, v)) / span) * 50}%` // Value -> % across the bar.
  const sure = r.low > 0 || r.high < 0 // Range does not cross zero = a clear result.
  return ( // One gain bar:
    <div className="grid grid-cols-[110px_1fr_70px] items-center gap-2 text-sm"> {/* Label | bar | number. */}
      <span className="truncate text-neutral-400">{label}</span>{/* its name, */}
      <div className="relative h-4 rounded bg-neutral-800"> {/* The bar track. */}
        <div className="absolute inset-y-0 left-1/2 w-px bg-neutral-500" /> {/* Zero line. */}
        <div className={`absolute inset-y-1 rounded ${sure ? 'bg-hammer' : 'bg-neutral-500'}`} style={{ left: pct(r.low), right: `calc(100% - ${pct(r.high)})` }} /> {/* 95% range. */}
        <div className="absolute inset-y-0 w-0.5 bg-white" style={{ left: pct(g) }} /> {/* The estimate. */}
      </div>
      <span className="text-right">{ms(g)}</span>{/* and its value in ms. */}
    </div>
  )
}

export default function CoreResult() { // The page.
  const { data, error } = useData(coreResult, []) // The report.
  const r = data as unknown as Report | null // Its known shape.
  if (!r) return <Status error={error} what="result" /> // Not loaded yet: show loading or the error.
  if (!r.mae) return <p className="text-neutral-400">No report yet. Run `hammer report`.</p> // Empty {}.

  return ( // The page:
    <div className="max-w-3xl space-y-6"> {/* Readable width. */}
      <section>{/* The question. */}
        <h1 className="display text-3xl">Core result</h1>{/* The title. */}
        <p className="mt-2 text-neutral-300">{/* What was asked and tested: */}
          Question: do driving-style features (braking point, throttle pick-up, coasting…) help predict the next lap time?
          Tested walk-forward on {r.rows.toLocaleString()} laps from {r.weekends} race weekends, each predicted using only earlier data.
        </p>
      </section>
      <section className="rounded-xl border border-line bg-pit p-4">{/* Error table box. */}
        <h2 className="mb-2 font-semibold">Average error per lap (lower is better)</h2>{/* Its title. */}
        <table className="w-full text-sm"><tbody>{/* The table. */}
          {Object.entries(r.mae).map(([m, v]) => ( // One row per model:
            <tr key={m} className="border-t border-line">{/* the row, */}
              <td className="py-1">{m}</td><td className="text-neutral-400">{MODELS[m] ?? m}</td>{/* its code and name, */}
              <td className="text-right">{v.mae?.toFixed(3)} s</td>{/* and its error. */}
              <td className="text-right text-xs text-neutral-500">{/* 95% range. */}{v.low.toFixed(3)}–{v.high.toFixed(3)}</td>
            </tr>
          ))}
        </tbody></table>{/* End of table. */}
      </section>
      <section className="space-y-2 rounded-xl border border-line bg-pit p-4">{/* Gain box. */}
        <h2 className="font-semibold">Gain from style features (M0 error − M1 error)</h2>{/* Its title. */}
        <p className="text-xs text-neutral-500">White line = estimate; bar = 95% range. Red bar = clearly above or below zero; grey = could be zero.</p>{/* How to read the bars. */}
        <GainBar label="All laps" r={r.gain_all} />{/* All laps. */}
        <GainBar label="2025–2026" r={r.gain_2025_2026} />{/* Weekends never used to tune. */}
        {r.by_season.map((s) => <GainBar key={s.season} label={String(s.season)} r={s} />)}{/* One bar per season. */}
        {r.by_compound.map((s) => <GainBar key={s.compound} label={s.compound ?? ''} r={s} />)}{/* One bar per tyre. */}
        {r.by_session.map((s) => <GainBar key={s.session} label={s.session === 'R' ? 'Races' : 'Sprints'} r={s} />)}{/* Races vs Sprints. */}
      </section>
      <section className="space-y-2 rounded-xl border border-line bg-pit p-4">{/* Ablation box. */}
        <h2 className="font-semibold">Ablation: gain when each feature is removed</h2>{/* Its title. */}
        {Object.entries(r.ablation).map(([k, v]) => <GainBar key={k} label={k.replace('M1_no_', '')} r={v} />)}{/* One bar per removed feature. */}
      </section>
    </div>
  )
}
