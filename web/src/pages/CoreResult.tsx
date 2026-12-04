// WHAT: the core ML result (Phase 6 report): how well each model predicts next-lap time, and whether adding
//       driving-style features (M1) beats the same model without them (M0). Every number has its 95% range.
import { useEffect, useState } from 'react' // State and loading.
import { coreResult } from '../lib/data' // Loader.

interface Range { gain?: number; mae?: number; low: number; high: number; weekends?: number } // A value with its range.
interface Split extends Range { rows: number; season?: number; compound?: string; session?: string } // One split row.
interface Report { // The parts of report.json this page shows.
  rows: number; weekends: number; mae: Record<string, Range>; gain_all: Range; gain_2025_2026: Range
  by_season: Split[]; by_compound: Split[]; by_session: Split[]; ablation: Record<string, Range>
}

const ms = (s: number) => `${(s * 1000).toFixed(1)} ms` // Seconds -> "1.1 ms".
const MODELS: Record<string, string> = { B0: 'Last lap time', B1: 'Average of last 3 laps', M0: 'LightGBM, no style features', M1: 'LightGBM + style features' } // Plain names.

function GainBar({ label, r }: { label: string; r: Range }) { // One row: a range bar around zero.
  const g = r.gain ?? 0 // The gain.
  const span = 0.03 // The bar shows -30 ms to +30 ms.
  const pct = (v: number) => `${50 + (Math.max(-span, Math.min(span, v)) / span) * 50}%` // Value -> % across the bar.
  const sure = r.low > 0 || r.high < 0 // Range does not cross zero = a clear result.
  return (
    <div className="grid grid-cols-[110px_1fr_70px] items-center gap-2 text-sm"> {/* Label | bar | number. */}
      <span className="truncate text-zinc-400">{label}</span>
      <div className="relative h-4 rounded bg-zinc-800"> {/* The bar track. */}
        <div className="absolute inset-y-0 left-1/2 w-px bg-zinc-500" /> {/* Zero line. */}
        <div className={`absolute inset-y-1 rounded ${sure ? 'bg-hammer' : 'bg-zinc-500'}`} style={{ left: pct(r.low), right: `calc(100% - ${pct(r.high)})` }} /> {/* 95% range. */}
        <div className="absolute inset-y-0 w-0.5 bg-white" style={{ left: pct(g) }} /> {/* The estimate. */}
      </div>
      <span className="text-right font-mono">{ms(g)}</span>
    </div>
  )
}

export default function CoreResult() { // The page.
  const [r, setR] = useState<Report | null>(null) // The report.
  const [error, setError] = useState('') // Load error.
  useEffect(() => { coreResult().then((d) => setR(d as unknown as Report)).catch((e) => setError(String(e))) }, []) // Load once.

  if (error) return <p className="text-hammer">Could not load the result: {error}</p>
  if (!r) return <p className="text-zinc-400">Loading…</p>
  if (!r.mae) return <p className="text-zinc-400">No report yet. Run `hammer report`.</p> // Empty {}.

  return (
    <div className="max-w-3xl space-y-6"> {/* Readable width. */}
      <section>
        <h1 className="text-2xl font-bold">Core result</h1>
        <p className="mt-2 text-zinc-300">
          Question: do driving-style features (braking point, throttle pick-up, coasting…) help predict the next lap time?
          Tested walk-forward on {r.rows.toLocaleString()} laps from {r.weekends} race weekends, each predicted using only earlier data.
        </p>
      </section>
      <section className="rounded-xl bg-pit p-4">
        <h2 className="mb-2 font-semibold">Average error per lap (lower is better)</h2>
        <table className="w-full text-sm"><tbody>
          {Object.entries(r.mae).map(([m, v]) => (
            <tr key={m} className="border-t border-zinc-800">
              <td className="py-1 font-mono">{m}</td><td className="text-zinc-400">{MODELS[m] ?? m}</td>
              <td className="text-right font-mono">{v.mae?.toFixed(3)} s</td>
              <td className="text-right text-xs text-zinc-500">{/* 95% range. */}{v.low.toFixed(3)}–{v.high.toFixed(3)}</td>
            </tr>
          ))}
        </tbody></table>
      </section>
      <section className="space-y-2 rounded-xl bg-pit p-4">
        <h2 className="font-semibold">Gain from style features (M0 error − M1 error)</h2>
        <p className="text-xs text-zinc-500">White line = estimate; bar = 95% range. Red bar = clearly above or below zero; grey = could be zero.</p>
        <GainBar label="All laps" r={r.gain_all} />
        <GainBar label="2025–2026" r={r.gain_2025_2026} />
        {r.by_season.map((s) => <GainBar key={s.season} label={String(s.season)} r={s} />)}
        {r.by_compound.map((s) => <GainBar key={s.compound} label={s.compound ?? ''} r={s} />)}
        {r.by_session.map((s) => <GainBar key={s.session} label={s.session === 'R' ? 'Races' : 'Sprints'} r={s} />)}
      </section>
      <section className="space-y-2 rounded-xl bg-pit p-4">
        <h2 className="font-semibold">Ablation: gain when each feature is removed</h2>
        {Object.entries(r.ablation).map(([k, v]) => <GainBar key={k} label={k.replace('M1_no_', '')} r={v} />)}
      </section>
    </div>
  )
}
