// WHAT: the small building blocks every page shares: page header, panel, headline number, footnote, loading/error line.
// WHY: one look everywhere, and each page only writes what is special about it.
import type { ReactNode } from 'react' // The type of "anything React can show".
import { Link } from 'react-router-dom' // Links between pages.

export function Page({ title, back, tools, children }: { title: string; back?: number; tools?: ReactNode; children: ReactNode }) {
  return ( // A page: wide heading, optional controls, optional link back to the race replay, then the content.
    <div className="space-y-5">
      <header className="flex flex-wrap items-end gap-x-4 gap-y-2 border-b border-line pb-3">
        <h1 className="display text-2xl sm:text-3xl">{title}</h1>
        {tools} {/* Pickers and filters for this page. */}
        {back != null && <Link to={`/replay/${back}`} className="ml-auto text-sm text-neutral-400 hover:text-white">← Replay</Link>}
      </header>
      {children}
    </div>
  )
}

export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) { // A bordered box.
  return <section className={`rounded-xl border border-line bg-pit p-4 ${className}`}>{children}</section>
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) { // One headline number.
  return (
    <Panel>
      <div className="label">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value}</div>
      {note && <div className="text-xs text-neutral-500">{note}</div>}
    </Panel>
  )
}

export function Note({ children }: { children: ReactNode }) { // The small "how this works / limits" text under a chart.
  return <p className="max-w-[75ch] text-xs leading-relaxed text-neutral-500">{children}</p>
}

export function Status({ error, what = 'data' }: { error: string; what?: string }) { // Shown while loading or after a failure.
  return error
    ? <p className="text-hammer">Could not load the {what}: {error}</p>
    : <p className="animate-pulse text-neutral-500">Loading {what}…</p>
}
