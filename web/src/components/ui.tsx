// WHAT: the small building blocks every page shares: page header, ruled block, headline number, footnote, loading/error line.
// WHY: one look everywhere (a race-day programme), and each page only writes what is special about it.
import type { ReactNode } from 'react' // The type of "anything React can show".
import { Link, useLocation } from 'react-router-dom' // Links between pages; the current URL (for the page number).
import { raceNames } from '../lib/data' // The names of all races.
import { messageFor } from '../lib/flags' // The words for each flag.
import type { Frame, Track } from '../lib/types' // Data shapes.
import { useData } from '../lib/useData' // Shared loader hook.

const PAGE_NO: Record<string, number> = { '': 1, replay: 2, compare: 3, corners: 4, ideal: 5, tyres: 6, battles: 7, weather: 8, // Each page's number
  anomalies: 9, pit: 10, recap: 11, season: 12, results: 13, ask: 14 } // in the programme, in reading order.

export function usePageNo(): string { // "P. 04" for the page on screen.
  const first = useLocation().pathname.split('/')[1] ?? '' // e.g. "corners" from /corners/9590.
  return `P. ${String(PAGE_NO[first] ?? 404).padStart(2, '0')}` // Two digits, like a printed page number; unknown pages are P. 404.
}

export function Folio() { // The page number, set small and sideways in the right-hand margin like a printed folio.
  return <span aria-hidden className="pageno fixed bottom-8 right-2.5 hidden !text-xs !text-neutral-400 [writing-mode:vertical-rl] lg:block">{usePageNo()}</span> // Large screens only.
}

export function Page({ title, back, tools, children }: { title: string; back?: number; tools?: ReactNode; children: ReactNode }) { // The frame of a page.
  const race = useData(raceNames, []).data?.[String(back)] // e.g. "2021 Abu Dhabi Grand Prix".
  return ( // A page: big title, its controls, a link back to the race, a heavy rule, then the content.
    <div className="space-y-8">{/* Space between the blocks. */}
      <header className="flex flex-wrap items-end gap-x-6 gap-y-3 border-b-2 border-ink pb-4">{/* Title row over a heavy rule. */}
        <h1 className="display text-5xl sm:text-7xl">{title}</h1>{/* The page title in headline caps. */}
        {tools}{/* Pickers and filters for this page. */}
        {back != null && <Link to={`/replay/${back}`} className="display ml-auto text-2xl text-neutral-300 underline decoration-neutral-700 decoration-1 underline-offset-4 hover:text-ink sm:text-3xl" aria-label={`Back to the ${race ?? 'race'}`}>{race ?? 'Back to the race'}</Link>}{/* Which race this is; opens its replay. */}
      </header>{/* End: title row over a heavy rule. */}
      {children}{/* The page body. */}
    </div> // End: space between the blocks.
  )
}

export function YearPicker({ years, year, onYear }: { years: number[]; year?: number | null; onYear: (y: number) => void }) { // The season menu.
  return ( // A menu, because 27 seasons do not fit as buttons.
    <select value={year ?? ''} onChange={(e) => onYear(Number(e.target.value))} aria-label="Season" className="display px-3 py-1.5 text-2xl">{/* The chosen season, in headline type. */}
      {[...years].reverse().map((y) => <option key={y} value={y}>{y}</option>)}{/* Newest first. */}
    </select> // End: the chosen season, in headline type.
  )
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) { // One headline number.
  return ( // One headline number:
    <section className="border-t border-ink/60 pt-4">{/* under a rule, */}
      <div className="label">{label}</div>{/* its name, */}
      <div className="display mt-2 text-4xl">{value}</div>{/* the value in headline caps, */}
      {note && <div className="mt-1 text-xs text-neutral-500">{note}</div>}{/* and an optional note. */}
    </section> // End: under a rule.
  )
}

export function Status({ error, what = 'data' }: { error: string; what?: string }) { // Shown while loading or after a failure.
  return error // An error, if there is one...
    ? <p className="text-hammer-ink">{/* ...in red, in plain words... */}
        {error.includes('HTTP 404') ? `There is no data here for the ${what}.` : `Could not load the ${what}. Check your connection.`}{/* Missing, or a lost connection. */}
        <button onClick={() => location.reload()} className="btn ml-4">Try again</button>{/* Loads the page again. */}
      </p> // End: in red, in plain words.
    : <p className="text-neutral-500">Loading the {what}…</p> // ...otherwise a quiet "Loading" line.
}

const PLATE = { red: 'bg-hammer text-white', yellow: 'bg-yellow-400 text-black', white: 'bg-ink text-black' } // Flag, safety car, restart or finish.

export function RaceMessage({ frame, track, className = '' }: { frame: Frame | null; track: Track | null; className?: string }) { // The race control message. It keeps its space when empty, so nothing jumps.
  const m = messageFor(frame, track) // What to say now.
  return ( // role="status": screen readers read a new message aloud.
    <p role="status" className={`display flex min-h-[1.5em] items-center ${className}`}>{/* The size comes from the page that uses it. */}
      {m && <span key={m.text} className={`notice px-[0.4em] py-[0.25em] ${PLATE[m.colour]}`}>{m.text}</span>}{/* key: a new message wipes in again. */}
    </p> // End of the message.
  )
}
