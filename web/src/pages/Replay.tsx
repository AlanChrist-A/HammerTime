// WHAT: one race replay: track map on black, timing tower, play/pause/speed/seek controls, and links to every analysis.
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react' // State, side effects, cached values, the map's box.
import { Link, useParams, useSearchParams } from 'react-router-dom' // Race key and ?t= start time from the URL; links.
import TrackMap from '../components/TrackMap' // The canvas map.
import { RaceMessage, Status } from '../components/ui' // Safety car and flag message; loading / error line.
import { hasApi, stints as loadStints, timeline, track } from '../lib/data' // Data loaders.
import { momentAt } from '../lib/moments' // The key moment to show now.
import { ReplaySource, SPEEDS } from '../lib/replay' // Browser replay.
import { towerRows } from '../lib/tower' // Phase 14: gaps, tyre age, pit stops.
import { fit, outline } from '../lib/track' // Size of the map; outline or oval.
import { useData } from '../lib/useData' // Shared loader hook.
import type { Frame } from '../lib/types' // Data shape.
import { usePlayer, type Mode } from '../lib/usePlayer' // The player hook.

const TYRE: Record<string, string> = { SOFT: 'bg-red-500', MEDIUM: 'bg-yellow-400', HARD: 'bg-neutral-100', INTERMEDIATE: 'bg-green-500', WET: 'bg-blue-500', // The colour of each tyre's dot.
  SUPERSOFT: 'bg-orange-500', ULTRASOFT: 'bg-purple-500', HYPERSOFT: 'bg-pink-400' } // Pirelli colours (data); the last three existed only in 2018.
const LAPS_ONLY = ['battles'] // The analysis that works from lap times alone (most races before 2018).
const FLAG: Record<string, string> = { SC: 'bg-yellow-400', VSC: 'bg-yellow-200', RED: 'bg-hammer' } // Colours of the flag strip under the slider.
const TOOLS = [['compare', 'Compare'], ['corners', 'Corners'], ['ideal', 'Ideal lap'], ['tyres', 'Tyre wear'], ['battles', 'Battles'], // Analysis pages for this race: URL part and button name.
  ['weather', 'Weather'], ['anomalies', 'Unusual laps'], ['pit', 'Pit what-if'], ['recap', 'Race recap']] // Analysis pages (Phases 10-20).

const clockText = (t: number) => `${Math.floor(t / 3600)}:${String(Math.floor((t % 3600) / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}` // 3725 -> "1:02:05".

function CarFlagMark({ flag }: { flag?: Frame['car_flags'][number] }) { // A small flag beside the driver it was shown to.
  if (!flag) return null // None now.
  const blue = flag.kind === 'BLUE' // Blue, or black and white?
  const words = blue ? 'Blue flag: let the faster car past' : `Black and white flag, a warning${flag.detail ? `: ${flag.detail}` : ''}` // What it means.
  return <span role="img" aria-label={words} title={words} className="h-3 w-4 shrink-0 ring-1 ring-neutral-500" // A square-cornered flag...
    style={{ background: blue ? '#3b82f6' : 'linear-gradient(to bottom right, #000 50%, #fff 50%)' }} /> // ...in blue, or half black and half white like the real one.
}

export default function Replay() { // The page.
  const key = Number(useParams().key) // Race session key from /replay/:key.
  const data = useData(() => Promise.all([timeline(key), track(key).catch(() => null), loadStints(key).catch(() => []), hasApi()]), [key]) // Outline, stints optional.
  const source = useMemo(() => (data.data ? new ReplaySource(data.data[0]) : null), [data.data]) // The replay engine.
  const { points, real } = useMemo(() => outline(data.data?.[1] ?? null), [data.data]) // Points to draw.
  const [mode, setMode] = useState<Mode>('browser') // Which replay mode.
  const [pick, setPick] = useState<string>() // Driver tapped in the tower, drawn bigger.
  const [all, setAll] = useState(false) // Show the key moments of the whole race, not only those so far.
  const p = usePlayer(source, key, mode) // The running replay.
  const f = p.frame // Current frame.
  const startAt = Number(useSearchParams()[0].get('t') ?? 0) // ?t=1234 = open at 1234 s (Phase 18 "Watch" links).
  useEffect(() => { if (source && startAt > 0) p.seek(startAt) }, [source, startAt]) // eslint-disable-line react-hooks/exhaustive-deps -- once per race / link.

  const box = useRef<HTMLDivElement>(null) // The map's box, to see how much of the screen is left for it.
  const [room, setRoom] = useState({ width: 0, height: 0 }) // Its width, and the tallest it may be so the controls still fit on the first screen.
  useLayoutEffect(() => { // Measure before the first paint, so the map never changes size in view.
    const measure = () => { // Look at the page as it is now.
      if (!box.current) return // Still loading.
      const width = box.current.clientWidth, top = box.current.getBoundingClientRect().top + scrollY // Where the map starts, from the top of the page.
      const height = Math.max(260, innerHeight - top - (innerWidth < 640 ? 116 : 64)) // What is left above the controls (two rows of them on phones).
      setRoom((old) => (old.width === width && innerWidth < 640 ? old : { width, height })) // Phones: scrolling hides the address bar, which must not resize the map.
    }
    measure(); document.fonts.ready.then(measure) // Now, and again when the headline font has arrived.
    addEventListener('resize', measure) // And when the window changes.
    return () => removeEventListener('resize', measure) // Stop when leaving the page.
  }, [source]) // Once per race.

  if (!source) return <Status error={data.error} what="race" /> // Not loaded yet: show loading or the error.
  if (!source.duration) return <p className="text-neutral-400">No timed laps for this race.</p> // Empty race.
  const [, , stintRows, live] = data.data! // Loaded extras.
  const leaderLap = Math.max(0, ...(f?.cars.map((c) => c.lap) ?? [])) // Lap of the leader, for the header. The highest lap, so it does not jump back after the flag.
  const tl = data.data![0], laps = Math.max(...tl.laps.map((l) => l.lap_number)) // The race file, and how many laps the race had.
  const now = f?.t ?? 0, moments = tl.moments ?? [], moment = momentAt(moments, now, p.speed) // Race time, everything that happens, and what just happened.
  const said = moment ?? moments.findLast((m) => m.t <= now) // The line to show: what just happened, or else the last thing that did.
  const listed = (all ? moments : moments.filter((m) => m.t <= now)).toReversed() // Newest first. Later ones stay hidden, so the list does not give the ending away.
  const full = data.data![0].full !== false // False = only lap times survive (most races before 2018).
  const extra = f ? towerRows(source, stintRows, f.cars, f.t) : [] // Gap, interval, tyre age, stops; same order as f.cars.

  return ( // The page:
    <div className="-mt-4 space-y-4">{/* Space between the blocks. Starts higher than other pages, so the whole race fits on the first screen. */}
      <header className="flex flex-wrap items-end justify-between gap-x-10 gap-y-2 border-b-2 border-ink pb-3 lg:flex-nowrap">{/* Which race, which lap, what time; over a heavy rule. */}
        <h1 className="display basis-full text-4xl text-balance sm:text-5xl lg:mr-auto lg:basis-auto lg:text-4xl xl:text-5xl">{tl.season} {tl.name ?? 'Race replay'}</h1>{/* The Grand Prix. Its own line on small screens; otherwise all three share one line, whatever the lap. */}
        <span className="display shrink-0 whitespace-nowrap text-3xl tabular-nums text-neutral-300 xl:text-4xl">Lap {leaderLap}<span className="text-neutral-500"> / {laps}</span></span>{/* Leader's lap, out of how many. */}
        <span className="display shrink-0 text-3xl tabular-nums xl:text-4xl">{clockText(now)}</span>{/* Race clock. */}
      </header>{/* End: which race, which lap, what time. */}
      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[minmax(0,1fr)_400px] lg:grid-rows-[auto_1fr]">{/* Phones: stacked. Large screens: map left, timing right, both starting right under the header. */}
        <section className="min-w-0 space-y-3">{/* min-w-0: lets the map column shrink below the canvas size. */}
          <div className="flex min-h-24 flex-wrap content-center items-center gap-x-5 gap-y-1 sm:min-h-12 lg:min-h-24 min-[75rem]:-mt-2 min-[75rem]:h-9 min-[75rem]:min-h-0">{/* What is happening now, right under the race header. Its space is always kept, so nothing jumps. */}
            <RaceMessage frame={f} track={data.data![1]} className="text-xl empty:hidden sm:text-2xl" />{/* "Safety car deployed" and so on. */}
            <p aria-live="polite" className={`min-w-0 flex-1 basis-72 line-clamp-3 text-base leading-snug transition-colors min-[75rem]:line-clamp-2 min-[75rem]:leading-tight ${moment ? '' : 'text-neutral-400'}`}>{/* The commentary line: white when it just happened, greyer once it is old. */}
              {said && <span key={said.t + said.text} className="notice inline-block"><span className="text-neutral-400">Lap {said.lap}: </span>{said.text}</span>}{/* The key moment, in one sentence. It stays until the next one. */}
            </p>{/* End: the commentary line. */}
          </div>{/* End: what is happening now. */}
          <nav aria-label="Analysis of this race" className="flex gap-1 overflow-x-auto [scrollbar-width:none]">{/* Every analysis of this race, in one row; scrolls sideways on phones. */}
            {TOOLS.filter(([path]) => (full || LAPS_ONLY.includes(path)) && (path !== 'recap' || key < 1e6)).map(([path, name]) => <Link key={path} to={`/${path}/${key}`} className="btn shrink-0 px-2! py-1!">{name}</Link>)}{/* One tab per analysis page. Races before 2023 (ids above a million) have no AI recap. */}
            {!full && <span className="self-center pl-2 text-xs text-neutral-500">Only lap times and positions survive for this race: no tyres, weather or car data.</span>}{/* Say why the others are missing. */}
          </nav>{/* End: every analysis of this race. */}
          <div key={key} ref={box} className="fold unfold border-y border-line">{/* The fold-out map; re-unfolds for each race. */}
            <TrackMap points={points} frame={f} colours={source.colours} highlight={pick} corners={data.data?.[1]?.corners} sectors={data.data?.[1]?.sectors}
              maxHeight={room.width ? Math.min(room.height, fit(points, room.width).h) : undefined} />{/* The race, as big as fits on the first screen. */}
          </div>{/* End: the fold-out map. */}
          <div className="flex flex-wrap items-center gap-2">{/* Controls, in one row (two on phones). */}
            <button onClick={p.toggle} className="btn btn-red w-20 py-2 sm:w-28">{p.playing ? 'Pause' : 'Play'}</button>{/* Play / pause. */}
            {SPEEDS.map((s) => <button key={s} onClick={() => p.setSpeed(s)} className={`btn ${s === p.speed ? 'btn-on' : ''}`}>{s}x</button>)}{/* One button per speed. */}
            {live && ( // Mode switch, only when the local API is up.
              <select value={mode} onChange={(e) => setMode(e.target.value as Mode)} className="px-2 py-1.5 text-[13px]">{/* Mode menu. */}
                <option value="browser">Browser replay</option>{/* Play from the exported files. */}
                <option value="live">Live API (WebSocket)</option>{/* Stream from the local API. */}
              </select> // End: mode menu.
            )}
            <div className="min-w-0 basis-full space-y-1.5 sm:ml-2 sm:flex-1 sm:basis-48 lg:ml-0 xl:ml-2">{/* The time bar takes the rest of the row. */}
              <input type="range" min={0} max={p.duration} step={1} value={f?.t ?? 0} // Time slider.
                onChange={(e) => p.seek(Number(e.target.value))} className="block w-full" aria-label="Race time" />{/* Seek bar. */}
              <div className="relative h-1.5 overflow-hidden bg-neutral-900" title="Yellow, safety car, virtual safety car and red flag periods">{/* Flag periods under the slider. */}
                {source.yellow.map((y, i) => <div key={`y${i}`} className="absolute bottom-0 h-1/2 bg-yellow-400/60" title="Yellow flag" // Yellow flags: half height, behind the rest,
                  style={{ left: `${(y.t_start / p.duration) * 100}%`, width: `${Math.max(0.15, (((y.t_end ?? p.duration) - y.t_start) / p.duration) * 100)}%` }} />)}{/* placed by their time. */}
                {source.status.map((s, i) => ( // One mark per flag period:
                  <div key={i} className={`absolute h-full ${FLAG[s.status] ?? 'bg-neutral-600'}`} title={s.status} // coloured by flag,
                    style={{ left: `${(s.t_start / p.duration) * 100}%`, width: `${Math.max(0.3, (((s.t_end ?? p.duration) - s.t_start) / p.duration) * 100)}%` }} />// placed and sized by its time. // Placed and sized by its time.
                ))}
              </div>{/* End: flag periods under the slider. */}
            </div>{/* End: the time bar. */}
          </div>{/* End: controls. */}
          <p className="text-xs text-neutral-500">{real ? '' : 'Schematic oval: this circuit has no outline yet. '}Car places on the map are estimated from lap timing{source.status.some((s) => s.status === 'SC') && ', and the safety car (SC) is drawn just ahead of the leader'}.</p>{/* Accuracy note. */}
        </section>{/* End: the map column. */}
        <section aria-label="Timing" className="lg:col-start-2 lg:row-span-2 lg:row-start-1">{/* The timing list. Large screens: the whole right column. */}
          <div className="label flex gap-2 border-b-2 border-ink pb-2">{/* Column heads. */}
            <span className="w-5 text-right">P</span><span className="ml-1 w-7 text-right">No</span><span className="ml-5">Driver</span>{/* Place, number, driver... */}
            <span className="est ml-auto w-14 text-right">Gap</span><span className="est w-12 text-right">Int</span>{/* ...gap, interval (estimated)... */}
            <span className="hidden w-8 text-right sm:block">Lap</span>{/* ...lap (no room on phones)... */}
            {full && <><span className="w-12 text-right">Tyre</span><span className="w-6 text-right">Pit</span></>}{/* ...tyre and stops, if this race has them. */}
          </div>{/* End: column heads. */}
          <ol className="text-sm">{/* One row per car. */}
            {f?.cars.map((c, i) => ( // Each car.
              <li key={c.number} className="border-b border-line">{/* Ruled row. */}
                <button onClick={() => setPick(pick === c.driver ? undefined : c.driver)} aria-pressed={c.driver === pick} // Tap to pick on the map.
                  className={`flex w-full items-center gap-2 py-1.5 text-left transition-colors ${c.driver === pick ? 'bg-ink text-black' : 'hover:bg-neutral-950'} ${extra[i]?.gap === 'OUT' ? 'opacity-40' : ''}`}>{/* Picked: printed solid. */}
                  <span className="w-5 text-right text-xs opacity-60">{c.position ?? i + 1}</span>{/* Position. */}
                  <span className="display w-7 text-right text-xl leading-none">{c.number % 100}</span>{/* Car number (% 100: a stand-in in car 3 is stored as 103). */}
                  <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: source.colours.get(c.driver) ?? '#aaa599' }} />{/* Team dot, as on the map. */}
                  <span className="font-semibold">{c.driver}</span>{/* Driver code. */}
                  <CarFlagMark flag={f.car_flags?.[c.number]} />{/* Blue or black and white flag, while it is shown. */}
                  <span className="ml-auto w-14 text-right text-xs">{extra[i]?.gap}</span>{/* Gap to the leader. */}
                  <span className="w-12 text-right text-xs opacity-70">{extra[i]?.interval}</span>{/* To the car ahead. */}
                  <span className="hidden w-8 text-right text-xs opacity-70 sm:block">L{c.lap}</span>{/* Lap. */}
                  {full && <><span className="flex w-12 items-center justify-end gap-1 text-xs opacity-80">{/* Tyre and its age in laps. */}
                    {extra[i]?.tyreAge ?? ''}{/* Tyre age. */}
                    <span className={`h-3 w-3 rounded-full ring-1 ring-black ${TYRE[c.tyre ?? ''] ?? 'bg-neutral-600'}`} title={c.tyre ?? 'unknown'} />{/* Tyre colour. */}
                  </span>{/* End: tyre and its age in laps. */}
                  <span className="w-6 text-right text-xs opacity-70">{extra[i]?.stops ?? ''}</span></>}{/* Pit stops so far. */}
                </button>{/* End: tap to pick on the map. */}
              </li> // End: ruled row.
            ))}
          </ol>{/* End: one row per car. */}
        </section>{/* End: the timing list. */}
        {moments.length > 0 && <section className="min-w-0">{/* What happened, like a written commentary. */}
          <div className="flex items-end justify-between gap-4 border-b-2 border-ink pb-2">{/* Heading over a heavy rule. */}
            <h2 className="display text-3xl">Key moments</h2>{/* The heading. */}
            <button onClick={() => setAll(!all)} aria-pressed={all} className={`btn ${all ? 'btn-on' : ''}`}>Show the whole race</button>{/* Also list what has not happened yet. */}
          </div>{/* End: heading over a heavy rule. */}
          {!listed.length && <p className="py-3 text-sm text-neutral-400">Nothing yet. Lead changes, crashes and race control decisions appear here as the race goes on.</p>}{/* Before the first one. */}
          <ol className="max-h-[28rem] overflow-y-auto text-[15px]">{/* One row per moment; scrolls inside its own block. */}
            {listed.map((m) => ( // Each moment:
              <li key={m.t + m.text} className="flex items-baseline gap-4 border-b border-line">{/* Ruled row. */}
                <button onClick={() => p.seek(m.t)} title="Jump to this moment" className="flex min-w-0 flex-1 items-baseline gap-4 py-2 text-left transition-colors hover:bg-neutral-950">{/* Click = go there. */}
                  <span className="w-12 shrink-0 text-xs text-neutral-500">Lap {m.lap}</span>{/* The leader's lap. */}
                  <span className={m.t > now ? 'text-neutral-400' : ''}>{m.text}</span>{/* What happened; greyer if still to come. */}
                </button>{/* End: click = go there. */}
                {m.source && <a href={m.source} target="_blank" rel="noreferrer" className="shrink-0 pr-2 text-xs text-neutral-400 underline decoration-neutral-700 hover:text-ink">Source</a>}{/* Where a famous story comes from. */}
              </li> // End: ruled row.
            ))}
          </ol>{/* End: one row per moment. */}
          <p className="pt-3 text-xs text-neutral-500">{tl.season! >= 2018 ? 'From race control messages, official results and lap timing.' : 'From official results and lap timing. Race control messages are only available from 2018.'}</p>{/* Where the lines come from. */}
        </section>}{/* End: what happened. */}
      </div>{/* End: phones. */}
    </div> // End: space between the blocks.
  )
}
