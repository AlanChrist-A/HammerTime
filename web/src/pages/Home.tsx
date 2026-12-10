// WHAT: the home page. Pick a season, see its races, click one to open the replay.
import { useEffect, useState } from 'react' // State and loading.
import { Link } from 'react-router-dom' // Links to the replay page.
import { events, seasons } from '../lib/data' // Data loaders.
import type { RaceEvent } from '../lib/types' // Data shape.

export default function Home() { // The page.
  const [years, setYears] = useState<number[]>([]) // Seasons we have.
  const [year, setYear] = useState<number | null>(null) // The chosen one.
  const [list, setList] = useState<RaceEvent[]>([]) // Its races.
  const [error, setError] = useState('') // Message if loading fails.

  useEffect(() => { // On first show: load the seasons and pick the newest.
    seasons().then((s) => { setYears(s); setYear(s[s.length - 1] ?? null) }).catch((e) => setError(String(e)))
  }, [])
  useEffect(() => { // When the season changes: load its races.
    if (year !== null) events(year).then(setList).catch((e) => setError(String(e)))
  }, [year])

  return (
    <div className="space-y-4"> {/* Vertical gaps between blocks. */}
      <div className="flex items-center"> {/* Title, plus a link to the chosen season's dashboard. */}
        <h1 className="text-2xl font-bold">Race replays</h1>
        {year !== null && <Link to={`/season/${year}`} className="ml-auto text-sm text-zinc-400 hover:text-white">{year} season dashboard →</Link>}
      </div>
      {error && <p className="text-hammer">Could not load data: {error}. Run `hammer export` or `hammer serve`.</p>}
      <div className="flex flex-wrap gap-2"> {/* Season buttons, wrapping on phones. */}
        {years.map((y) => (
          <button key={y} onClick={() => setYear(y)}
            className={`rounded px-3 py-1 text-sm ${y === year ? 'bg-hammer' : 'bg-zinc-800 hover:bg-zinc-700'}`}>{y}</button>
        ))}
      </div>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3"> {/* 1 column on phones, 2-3 on bigger screens. */}
        {list.map((ev) => {
          const race = ev.sessions.find((s) => s.session === 'R') // The race of the weekend.
          return (
            <li key={ev.meeting_key}>
              {race ? ( // Clickable if we have the race.
                <Link to={`/replay/${race.session_key}`} className="block rounded-lg bg-pit p-3 hover:ring-1 hover:ring-hammer">
                  <div className="text-xs text-zinc-400">Round {ev.round} · {ev.date}</div>
                  <div className="font-semibold">{ev.meeting_name}</div>
                  <div className="text-sm text-zinc-400">{ev.circuit_short_name}, {ev.country_name}</div>
                </Link>
              ) : ( // Weekend without race data.
                <div className="rounded-lg bg-pit p-3 opacity-50">{ev.meeting_name} (no race data)</div>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
