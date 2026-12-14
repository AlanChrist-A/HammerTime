// WHAT: the small building blocks every page shares: page header, panel, headline number, footnote, loading/error line.
// WHY: one look everywhere, and each page only writes what is special about it.
import type { ReactNode } from 'react' // The type of "anything React can show".
import { Link } from 'react-router-dom' // Links between pages.

export function Page({ title, back, tools, children }: { title: string; back?: number; tools?: ReactNode; children: ReactNode }) { // The frame of a page: title, optional back link and controls.
  return ( // A page: wide heading, optional controls, optional link back to the race replay, then the content.
    <div className="space-y-5">{/* Space between the blocks. */}
      <header className="flex flex-wrap items-end gap-x-4 gap-y-2 border-b border-line pb-3">{/* Heading row with a hairline under it. */}
        <h1 className="display text-2xl sm:text-3xl">{title}</h1>{/* The page title. */}
        {tools} {/* Pickers and filters for this page. */}
        {back != null && <Link to={`/replay/${back}`} className="ml-auto text-sm text-neutral-400 hover:text-white">← Replay</Link>}{/* Link back to this race's replay. */}
      </header>
      {children}{/* The page body. */}
    </div>
  )
}

export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) { // A bordered box.
  return <section className={`rounded-xl border border-line bg-pit p-4 ${className}`}>{children}</section> // A bordered dark box.
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) { // One headline number.
  return ( // One headline number:
    <Panel>{/* in a box, */}
      <div className="label">{label}</div>{/* its name, */}
      <div className="mt-1 text-2xl font-semibold">{value}</div>{/* the value, large, */}
      {note && <div className="text-xs text-neutral-500">{note}</div>}{/* and an optional note. */}
    </Panel>
  )
}

export function Note({ children }: { children: ReactNode }) { // The small "how this works / limits" text under a chart.
  return <p className="max-w-[75ch] text-xs leading-relaxed text-neutral-500">{children}</p> // Small grey footnote text.
}

export function Status({ error, what = 'data' }: { error: string; what?: string }) { // Shown while loading or after a failure.
  return error // An error, if there is one...
    ? <p className="text-hammer">Could not load the {what}: {error}</p> // ...in red...
    : <p className="animate-pulse text-neutral-500">Loading {what}…</p> // ...otherwise a pulsing "Loading" line.
}
