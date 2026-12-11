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

  return (
    <div className="space-y-10">
      {latest && <Hero ev={latest} />}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end gap-3 border-b border-line pb-3">
          <h2 className="display text-2xl">{shown} races</h2>
          <div className="flex gap-1"> {/* Season picker. */}
            {years.data?.map((y) => <button key={y} onClick={() => setYear(y)} className={`btn ${y === shown ? 'btn-on' : ''}`}>{y}</button>)}
          </div>
          {shown && <Link to={`/season/${shown}`} className="ml-auto text-sm text-neutral-400 hover:text-white">Season dashboard →</Link>}
        </div>
        {(years.error || list.error) && <Status error={years.error || list.error} what="races (run `hammer export`)" />}
        <ol className="divide-y divide-line"> {/* One row per weekend, like a printed timing sheet. */}
          {(list.data ?? []).map((ev) => <RaceRow key={ev.meeting_key} ev={ev} />)}
        </ol>
      </section>
    </div>
  )
}

function RaceRow({ ev }: { ev: RaceEvent }) { // One weekend in the list.
  const race = ev.sessions.find((s) => s.session === 'R') // The race of the weekend, if we have it.
  const body = ( // The same columns whether or not it links.
    <>
      <span className="w-8 text-neutral-500">{String(ev.round).padStart(2, '0')}</span> {/* Round number. */}
      <span className="flex-1">
        <span className="block font-semibold group-hover:text-white">{ev.meeting_name}</span>
        <span className="text-sm text-neutral-500">{ev.circuit_short_name}, {ev.country_name}</span>
      </span>
      <span className="hidden text-sm text-neutral-500 sm:block">{ev.date}</span>
      <span className="w-6 text-right text-neutral-600 transition-transform group-hover:translate-x-1 group-hover:text-hammer">→</span>
    </>
  )
  return (
    <li>
      {race
        ? <Link to={`/replay/${race.session_key}`} className="group flex items-center gap-4 py-3 text-neutral-200 hover:bg-pit">{body}</Link>
        : <div className="flex items-center gap-4 py-3 opacity-40">{body}</div>}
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
    if (!source || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    p.setSpeed(16); p.seek(Math.min(600, source.duration / 3)); if (!p.playing) p.toggle()
    // eslint-disable-next-line react-hooks/exhaustive-deps -- start once per race.
  }, [source])
  const lap = p.frame?.cars.find((c) => c.status === 'running')?.lap ?? 0 // Leader's lap.

  return (
    <section className="grid items-center gap-6 lg:grid-cols-[1fr_1.4fr]">
      <div className="space-y-4">
        <h1 className="display text-4xl leading-[1.05] sm:text-5xl">Every lap.<br />Every car.<br /><span className="text-hammer">Replayed.</span></h1>
        <p className="max-w-[48ch] text-neutral-400">
          Race replays, telemetry and race analysis for every Formula 1 Grand Prix since 2023, built from open timing data.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <Link to={`/replay/${key}`} className="btn btn-red px-4 py-2">Watch the {ev.meeting_name}</Link>
          <span className="text-sm text-neutral-500">Lap {lap} · 16x</span>
        </div>
      </div>
      <div className="min-h-64"> {/* The live map; no box around it, just the track on black. */}
        {source ? <TrackMap points={points} frame={p.frame} colours={source.colours} /> : <Status error={tl.error} what="replay" />}
      </div>
    </section>
  )
}
