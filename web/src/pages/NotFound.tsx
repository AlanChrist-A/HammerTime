// WHAT: the 404 page, shown for any address that is not a page. Set like a race classification: this page did not finish.
import { Link, useLocation } from 'react-router-dom' // Links; the address that was asked for.

const PAGES = [['/', 'Races', 'Every race since 2000, replayed'], ['/season', 'Season', 'Standings and pace'], // Where to go instead:
  ['/results', 'The result', 'What the model found'], ['/ask', 'Ask', 'Questions in plain English']] // address, name, what is there.

export default function NotFound() { // The page.
  const { pathname } = useLocation() // The address that does not exist.
  return ( // The page: a huge number on the left, the ways back on the right.
    <section className="grid items-end gap-x-16 gap-y-10 lg:min-h-[calc(100svh-16rem)] lg:grid-cols-[auto_minmax(0,1fr)]">{/* Two columns on large screens. */}
      <p aria-hidden className="display text-[clamp(9rem,34vw,30rem)] !leading-[0.75]">4<span className="text-hammer">0</span>4</p>{/* The number, with the one spot of red. */}
      <div className="min-w-0">{/* The words and links. */}
        <h1 className="display text-5xl sm:text-6xl">Did not finish</h1>{/* The heading. */}
        <p className="mt-4 text-[15px] leading-relaxed text-neutral-300">There is no page at <span className="break-all text-ink">{pathname}</span>. The link may be old or mistyped.</p>{/* What went wrong. */}
        <ol className="mt-8 border-t-2 border-ink">{/* The pages that do exist. */}
          {PAGES.map(([to, name, what]) => ( // One row each.
            <li key={to} className="border-b border-line">{/* Ruled. */}
              <Link to={to} className="flex items-baseline justify-between gap-4 py-3 transition-colors hover:bg-neutral-950">{/* The whole row is the link. */}
                <span className="display text-2xl">{name}</span>{/* Page name. */}
                <span className="text-right text-xs text-neutral-400">{what}</span>{/* What is there. */}
              </Link>{/* End: the whole row is the link. */}
            </li> // End: ruled.
          ))}
        </ol>{/* End: the pages that do exist. */}
      </div>{/* End: the words and links. */}
    </section> // End: two columns on large screens.
  )
}
