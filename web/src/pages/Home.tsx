// WHAT: the home page. A live replay of the season's latest race plays at the top (white track, cars as dots on black),
//       then every race of the chosen season as a timing-sheet list; click one to open its replay.
import { useEffect, useMemo, useState } from 'react' // State, side effects, cached values.
import { Link } from 'react-router-dom' // Links to the replay page.
import TrackMap from '../components/TrackMap' // The canvas map.
import { Status } from '../components/ui' // Loading / error line.
import { events, seasons, timeline, track } from '../lib/data' // Data loaders.
import { ReplaySource } from '../lib/replay' // Browser replay.
import { outline } from '../lib/track' // Outline or oval.
import { useData } from '../lib/useData' // Shared loader hook.
import { usePlayer } from '../lib/usePlayer' // The player.
import type { RaceEvent } from '../lib/types' // Data shape.

export default function Home() { // The page.
  const years = useData(seasons, []) // Seasons we have.
  const [year, setYear] = useState<number | null>(null) // The chosen one (null = newest).
  const shown = year ?? years.data?.at(-1) ?? null // The season on screen.
  const list = useData(() => (shown ? events(shown) : Promise.resolve([])), [shown]) // Its races.
  const races = (list.data ?? []).filter((ev) => ev.sessions.some((s) => s.session === 'R')) // Weekends with race data.
  const latest = races.at(-1) // The hero race: the newest one.

  return ( // The page:
    <div className="space-y-10">{/* Big gaps between the blocks. */}
      {latest && <Hero ev={latest} />}{/* The auto-playing hero. */}
      <section className="space-y-4">{/* The race list. */}
        <div className="flex flex-wrap items-end gap-3 border-b border-line pb-3">{/* Heading row. */}
          <h2 className="display text-2xl">{shown} races</h2>{/* e.g. "2026 races". */}
          <div className="flex gap-1"> {/* Season picker. */}
            {years.data?.map((y) => <button key={y} onClick={() => setYear(y)} className={`btn ${y === shown ? 'btn-on' : ''}`}>{y}</button>)}{/* One button per season. */}
          </div>
          {shown && <Link to={`/season/${shown}`} className="ml-auto text-sm text-neutral-400 hover:text-white">Season dashboard →</Link>}{/* Link to the season dashboard. */}
        </div>
        {(years.error || list.error) && <Status error={years.error || list.error} what="races (run `hammer export`)" />}{/* A load error. */}
        <ol className="divide-y divide-line"> {/* One row per weekend, like a printed timing sheet. */}
          {(list.data ?? []).map((ev) => <RaceRow key={ev.meeting_key} ev={ev} />)}{/* One row per race weekend. */}
        </ol>
      </section>
    </div>
  )
}

function RaceRow({ ev }: { ev: RaceEvent }) { // One weekend in the list.
  const race = ev.sessions.find((s) => s.session === 'R') // The race of the weekend, if we have it.
  const body = ( // The same columns whether or not it links.
    <>{/* A group with no box of its own: */}
      <span className="w-8 text-neutral-500">{String(ev.round).padStart(2, '0')}</span> {/* Round number. */}
      <span className="flex-1">{/* Name and place. */}
        <span className="block font-semibold group-hover:text-white">{ev.meeting_name}</span>{/* Race name. */}
        <span className="text-sm text-neutral-500">{ev.circuit_short_name}, {ev.country_name}</span>{/* Circuit and country. */}
      </span>
      <span className="hidden text-sm text-neutral-500 sm:block">{ev.date}</span>{/* Date, hidden on phones. */}
      <span className="w-6 text-right text-neutral-600 transition-transform group-hover:translate-x-1 group-hover:text-hammer">→</span>{/* Arrow that slides on hover. */}
    </>
  )
  return ( // The row:
    <li>{/* One list item. */}
      {race // Has a race session?
        ? <Link to={`/replay/${race.session_key}`} className="group flex items-center gap-4 py-3 text-neutral-200 hover:bg-pit">{body}</Link> // Yes: the row links to its replay.
        : <div className="flex items-center gap-4 py-3 opacity-40">{body}</div>}{/* No race: a faded row. */}
    </li>
  )
}

function Hero({ ev }: { ev: RaceEvent }) { // The first screen: the newest race, playing by itself.
  const key = ev.sessions.find((s) => s.session === 'R')!.session_key // Its race session.
  const tl = useData(() => Promise.all([timeline(key), track(key).catch(() => null)]), [key]) // Replay data + outline.
  const source = useMemo(() => (tl.data ? new ReplaySource(tl.data[0]) : null), [tl.data]) // The replay engine.
  const { points } = useMemo(() => outline(tl.data?.[1] ?? null), [tl.data]) // Points to draw.
  const p = usePlayer(source, key, 'browser') // The running replay.
  useEffect(() => { // Start playing at 16x, a few minutes in, unless the visitor asked for less motion.
    if (!source || matchMedia('(prefers-reduced-motion: reduce)').matches) return // Users who turn off motion get a still map.
    p.setSpeed(16); p.seek(Math.min(600, source.duration / 3)); if (!p.playing) p.toggle() // 16x, a third into the race, then play.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- start once per race.
  }, [source]) // Run once the race has loaded.
  const lap = p.frame?.cars.find((c) => c.status === 'running')?.lap ?? 0 // Leader's lap.

  return ( // The hero:
    <section className="grid items-center gap-6 lg:grid-cols-[1fr_1.4fr]">{/* Text left, map right on wide screens. */}
      <div className="space-y-4">{/* The text column. */}
        <h1 className="display text-4xl leading-[1.05] sm:text-5xl">Every lap.<br />Every car.<br /><span className="text-hammer">Replayed.</span></h1>{/* The headline. */}
        <p className="max-w-[48ch] text-neutral-400">{/* The subtitle: */}
          Race replays, telemetry and race analysis for every Formula 1 Grand Prix since 2023, built from open timing data.
        </p>
        <div className="flex flex-wrap items-center gap-3">{/* Button row. */}
          <Link to={`/replay/${key}`} className="btn btn-red px-4 py-2">Watch the {ev.meeting_name}</Link>{/* Open this race. */}
          <span className="text-sm text-neutral-500">Lap {lap} · 16x</span>{/* Lap shown and speed. */}
        </div>
      </div>
      <div className="min-h-64"> {/* The live map; no box around it, just the track on black. */}
        {source ? <TrackMap points={points} frame={p.frame} colours={source.colours} /> : <Status error={tl.error} what="replay" />}{/* The moving map, or loading. */}
      </div>
    </section>
  )
}
