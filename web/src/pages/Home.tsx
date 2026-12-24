// WHAT: the home page, laid out like the cover of a race-day programme. The circuit name runs down the left edge, a
//       fold-out map replays the race in the middle, the running order sits on the right, and the season's rounds run
//       along the foot as tabs (click one to put that race on the cover). Below: the race index, the one ML result, and
//       how the data is made.
import { useEffect, useMemo, useState, type CSSProperties } from 'react' // State, side effects, cached values; a style type.
import { Link } from 'react-router-dom' // Links to other pages.
import TrackMap from '../components/TrackMap' // The canvas map.
import { RaceMessage, Status, YearPicker } from '../components/ui' // Race control message, loading / error line, season menu.
import { coreResult, events, seasons, stints, timeline, track } from '../lib/data' // Data loaders.
import { randomMoment, ReplaySource } from '../lib/replay' // Browser replay, and where to join it.
import { towerRows } from '../lib/tower' // Gaps between cars.
import { outline } from '../lib/track' // Outline or oval.
import { useData } from '../lib/useData' // Shared loader hook.
import { usePlayer } from '../lib/usePlayer' // The player.
import type { RaceEvent } from '../lib/types' // Data shape.

const raceKey = (ev: RaceEvent) => ev.sessions.find((s) => s.session === 'R')?.session_key // The race session of a weekend, if any.
const dateText = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) // "7 Dec 2026".

export default function Home() { // The page.
  const years = useData(seasons, []) // Seasons we have.
  const [year, setYear] = useState<number | null>(null) // The chosen season (null = newest).
  const shown = year ?? years.data?.at(-1) ?? null // The season on screen.
  const list = useData(() => (shown ? events(shown) : Promise.resolve([])), [shown]) // Its race weekends.
  const races = (list.data ?? []).filter((ev) => raceKey(ev)) // Weekends with race data.
  const [pick, setPick] = useState<number | null>(null) // The round put on the cover (null = the newest).
  const cover = races.find((ev) => ev.meeting_key === pick) ?? races.at(-1) // The race on the cover.

  return ( // The page:
    <div className="space-y-24">{/* Big gaps between the programme's sections. */}
      <div className="space-y-6">{/* The cover and its tabs belong together. */}
        {cover ? <Cover ev={cover} total={races.length} /> : <Status error={years.error || list.error} what="season" />}{/* The cover, or loading. */}
        <Timetable years={years.data ?? []} shown={shown} races={races} cover={cover} // The rounds as tabs:
          onYear={(y) => { setYear(y); setPick(null) }} onRace={(ev) => setPick(ev.meeting_key)} />{/* a new season starts on its newest race. */}
      </div>{/* End: the cover and its tabs belong together. */}
      {shown && <RaceIndex year={shown} list={list.data ?? []} />}{/* Every race of the season. */}
      <Result />{/* The ML finding. */}
      <Making />{/* How the data is made. */}
    </div> // End: big gaps between the programme's sections.
  )
}

const NAME_FONT = '800 100px "Big Shoulders Variable"' // The headline type, at a size that is easy to measure.

function useNameWidth(name: string) { // How long a name is in headline capitals, in type sizes (7.6 = 7.6 times the type size).
  const [ready, setReady] = useState(() => document.fonts.check(NAME_FONT)) // Has the headline font arrived?
  useEffect(() => { document.fonts.load(NAME_FONT).then(() => setReady(true)) }, []) // Measure again once it has.
  return useMemo(() => { // Measured once per name.
    if (!ready) return name.length * 0.56 // Not yet: assume wide letters, so the name cannot overflow.
    const ctx = document.createElement('canvas').getContext('2d')! // A hidden canvas can measure text.
    ctx.font = NAME_FONT // In the headline type...
    return ctx.measureText(name.toUpperCase()).width / 100 // ...the real length, because an I is far narrower than an M.
  }, [ready, name]) // Again when the font arrives or the race changes.
}

function Cover({ ev, total }: { ev: RaceEvent; total: number }) { // The first screen: one race, playing by itself.
  const key = raceKey(ev)! // Its race session.
  const data = useData(() => Promise.all([timeline(key), track(key).catch(() => null), stints(key).catch(() => [])]), [key]) // Replay, outline, tyres.
  const source = useMemo(() => (data.data ? new ReplaySource(data.data[0]) : null), [data.data]) // The replay engine.
  const { points } = useMemo(() => outline(data.data?.[1] ?? null), [data.data]) // Points to draw.
  const p = usePlayer(source, key, 'browser') // The running replay.
  useEffect(() => { // Join the race somewhere in the middle, at real speed, unless the visitor asked for less motion.
    if (!source) return // Not loaded yet.
    p.setSpeed(1); p.seek(randomMoment(source)) // Real speed; a new random moment on every visit, when the cars are spread out.
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return // Users who turn off motion get a still map.
    if (!p.playing) p.toggle() // Play.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- start once per race.
  }, [source]) // Run once the race has loaded.
  const f = p.frame // The moment on screen.
  const cars = f?.cars ?? [] // Running order.
  const gaps = f && source ? towerRows(source, data.data?.[2] ?? [], cars, f.t) : [] // Gap to the leader per car.
  const lap = cars.find((c) => c.status === 'running')?.lap ?? 0 // Leader's lap.
  const wide = matchMedia('(min-width: 1024px)').matches // Large screen: the map fills a fixed height beside the running order.
  const mapHeight = wide ? Math.min(560, Math.max(360, innerHeight - 290)) : undefined // As tall as the first screen allows; phones: as tall as the width needs.
  const name = ev.circuit_short_name // Set huge down the left edge.
  const ems = useNameWidth(name) // Its printed length, in type sizes.
  const size = `min(9rem, calc((100svh - 7.25rem) / ${ems.toFixed(2)}))` // As big as fits between the masthead and the bottom of the screen, so the whole name shows without scrolling.

  return ( // The cover:
    <section className="grid gap-x-10 gap-y-6 lg:min-h-[calc(100svh-14rem)] lg:grid-cols-[auto_minmax(0,1fr)_300px]">{/* Name | map | running order. */}
      <h1 className="display text-6xl lg:self-start lg:whitespace-nowrap lg:text-[length:var(--s)] lg:[writing-mode:vertical-rl] lg:rotate-180" style={{ '--s': size } as CSSProperties}>{/* The circuit, set down the edge from the top. */}
        {name}{/* The circuit's name. */}
      </h1>{/* End: the circuit, set down the edge from the top. */}
      <div className="flex min-w-0 flex-col">{/* The map column. */}
        <div className="flex flex-wrap items-center justify-between gap-x-4">{/* Issue line on the left, race control on the right. */}
          <p className="pageno">Round {ev.round} of {total} · {ev.meeting_name} · {dateText(ev.date)}</p>{/* Issue line. */}
          <RaceMessage frame={f} track={data.data?.[1] ?? null} className="text-xl" />{/* "Safety car deployed", "Yellow flag: Turn 4" and so on. */}
        </div>{/* End: issue line on the left, race control on the right. */}
        <div key={key} className="fold unfold my-4 flex flex-1 flex-col justify-center border-y border-line">{/* The fold-out map; key = re-unfold per race. */}
          {source // Loaded?
            ? <TrackMap points={points} frame={f} colours={source.colours} corners={data.data?.[1]?.corners} sectors={data.data?.[1]?.sectors} maxHeight={mapHeight} // The map, with cars and flags.
                action={<Link to={`/replay/${key}`} className="btn btn-red w-full whitespace-nowrap py-3">Watch this race</Link>} /> // The race, playing, with the one main action in an empty corner.
            : <div className="grid min-h-[320px] place-items-center" style={{ height: mapHeight }}><Status error={data.error} what="race" /></div>}{/* Loading. */}
        </div>{/* End: the fold-out map. */}
        <p className="text-[15px] leading-relaxed text-neutral-300">{/* What this is, in one sentence. */}
          Every Formula 1 race since 2000, replayed lap by lap from public timing data, with the tools to see where it was won.
        </p>{/* End: what this is, in one sentence. */}
      </div>{/* End: the map column. */}
      <aside className="min-w-0">{/* The running order, like a programme's entry list. */}
        <div className="flex items-baseline justify-between border-b-2 border-ink pb-2">{/* Its heading. */}
          <span className="label text-ink">Running order</span>{/* What it is. */}
          <span className="label">Lap {lap}{ev.race_laps ? ` / ${ev.race_laps}` : ''}</span>{/* Leader's lap. */}
        </div>{/* End: its heading. */}
        <ol>{/* One row per car. */}
          {cars.slice(0, 12).map((c, i) => ( // The first twelve fill the column.
            <li key={c.number} className={`flex items-center gap-3 border-b border-line py-[7px] ${c.status === 'stopped' ? 'opacity-40' : ''}`}>{/* One car. */}
              <span className="w-5 text-right text-xs text-neutral-500">{c.position ?? i + 1}</span>{/* Position. */}
              <span className="display w-9 text-right text-[1.6rem] leading-none">{c.number % 100}</span>{/* Car number, programme style (% 100: a stand-in in car 3 is stored as 103). */}
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: source?.colours.get(c.driver) ?? '#aaa599' }} />{/* Team dot (same as the map). */}
              <span className="text-sm font-semibold">{c.driver}</span>{/* Driver code. */}
              <span className="est ml-auto text-xs text-neutral-400">{i ? gaps[i]?.gap : 'Leader'}</span>{/* Gap (estimated). */}
            </li> // End: one car.
          ))}
        </ol>{/* End: one row per car. */}
        <p className="mt-3 text-xs text-neutral-500"><span className="est">Dashed</span> figures and car places on the map are estimated from lap timing.</p>{/* Honest note. */}
      </aside>{/* End: the running order, like a programme's entry list. */}
    </section> // End: name | map | running order.
  )
}

function Timetable({ years, shown, races, cover, onYear, onRace }: { // The season's rounds as tabs along the foot of the cover.
  years: number[]; shown: number | null; races: RaceEvent[]; cover?: RaceEvent; onYear: (y: number) => void; onRace: (ev: RaceEvent) => void }) { // What it needs from the page.
  return ( // The season on the left, one tab per round on the right.
    <nav aria-label="Season and round" className="flex flex-col gap-3 border-t-2 border-ink pt-3 lg:flex-row lg:items-stretch">{/* Tabs row. */}
      <YearPicker years={years} year={shown} onYear={onYear} />{/* Season menu. */}
      <ol className="grid flex-1 grid-cols-6 gap-px sm:grid-cols-12 lg:auto-cols-fr lg:grid-flow-col lg:grid-cols-none">{/* One tab per round. */}
        {races.map((ev) => ( // Each round with race data.
          <li key={ev.meeting_key}>{/* One tab. */}
            <button onClick={() => onRace(ev)} title={ev.meeting_name} aria-pressed={ev === cover} // Put this race on the cover.
              className={`btn h-full w-full flex-col !items-start !px-2 ${ev === cover ? 'btn-on' : 'border-line'}`}>{/* Chosen: printed solid. */}
              <span className="display text-lg">{ev.round}</span>{/* Round number. */}
              <span className="hidden text-[10px] uppercase tracking-wider opacity-70 xl:block">{ev.circuit_short_name.slice(0, 3)}</span>{/* Short circuit name. */}
            </button>{/* End: put this race on the cover. */}
          </li> // End: one tab.
        ))}
      </ol>{/* End: one tab per round. */}
    </nav> // End: tabs row.
  )
}

function RaceIndex({ year, list }: { year: number; list: RaceEvent[] }) { // Every race of the season: winner, Grand Prix, one stat.
  return ( // The index:
    <section>{/* Its block. */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink pb-4">{/* Heading over a heavy rule. */}
        <h2 className="display text-5xl sm:text-6xl">The {year} season</h2>{/* The heading. */}
        <Link to={`/season/${year}`} className="text-sm text-neutral-400 underline decoration-neutral-700 hover:text-ink">Season standings and pace</Link>{/* The dashboard. */}
      </div>{/* End: heading over a heavy rule. */}
      <ol>{/* One row per weekend. */}
        {list.map((ev) => { // Each weekend.
          const key = raceKey(ev) // Its race, if in the data.
          const body = ( // The same row whether or not it links.
            <>{/* Columns: */}
              <span className="w-7 shrink-0 text-xs text-neutral-500">R{ev.round}</span>{/* Round. */}
              <span className="flex w-[4.5rem] shrink-0 items-center gap-2 sm:w-28">{/* Tier 1: the winner. */}
                {ev.winner && <span className="h-3 w-3 rounded-full" style={{ background: `#${ev.winner_colour ?? 'aaa599'}` }} />}{/* Team dot. */}
                <span className="display text-2xl sm:text-3xl">{ev.winner ?? "—"}</span>{/* Winner's code. */}
              </span>{/* End: tier 1: the winner. */}
              <span className="min-w-0 flex-1">{/* Tier 2: the Grand Prix. */}
                <span className="block truncate text-[15px] font-semibold text-ink">{ev.meeting_name}</span>{/* Race name. */}
                <span className="block truncate text-xs text-neutral-500">{ev.circuit_short_name}, {ev.country_name}</span>{/* Place. */}
              </span>{/* End: tier 2: the Grand Prix. */}
              <span className="hidden w-40 text-right text-xs text-neutral-400 sm:block">{ev.race_laps ? `${ev.race_laps} laps · ` : ''}{dateText(ev.date)}</span>{/* Tier 3: one stat. */}
              <svg viewBox="0 0 8 14" className="h-3.5 w-6 shrink-0 stroke-neutral-600 transition-transform group-hover:translate-x-1 group-hover:stroke-hammer" fill="none" strokeWidth="1.25" aria-hidden><path d="M1 1l6 6-6 6" /></svg>{/* Chevron: opens the replay. */}
            </>
          )
          return ( // The row:
            <li key={ev.meeting_key} className="border-b border-line">{/* Ruled. */}
              {key // Has a race?
                ? <Link to={`/replay/${key}`} className="group flex items-center gap-3 py-3 sm:gap-5 transition-colors hover:bg-neutral-950">{body}</Link> // Opens its replay.
                : <div className="flex items-center gap-3 py-3 opacity-40 sm:gap-5">{body}</div>}{/* No race data: faded. */}
            </li> // End: ruled.
          )
        })}
      </ol>{/* End: one row per weekend. */}
    </section> // End: its block.
  )
}

interface Locked { mae: Record<string, number>; gain: { gain: number; low: number; high: number }; opened_on: string } // The sealed-race score.

function Result() { // The one ML question and its honest answer.
  const r = useData(coreResult, []) // The report, with the locked test inside.
  const locked = (r.data as { locked?: Locked } | null)?.locked // The score on the sealed races.
  const ms = (s: number) => `${s >= 0 ? '+' : '−'}${Math.abs(s * 1000).toFixed(1)} ms` // 0.0001 -> "+0.1 ms".
  const rows: [string, string][] = [['B0', 'Last lap, repeated'], ['B1', 'Average of the last 3 laps'], ['M0', 'LightGBM, no driving style'], ['M1', 'LightGBM with driving style']] // Models.
  return ( // Two columns: the question and answer, then the table.
    <section className="grid gap-10 border-t-2 border-ink pt-6 lg:grid-cols-2">{/* Under a heavy rule. */}
      <div className="space-y-5">{/* The words. */}
        <h2 className="display text-5xl sm:text-6xl">Does a driver's style predict their next lap? Not measurably.</h2>{/* The finding. */}
        <p className="max-w-[60ch] text-[15px] leading-relaxed text-neutral-300">{/* Plain explanation. */}
          The question was fixed before any modelling, and the last six races of 2026 were sealed until the model was frozen.
          On those races the model beats both simple guesses, but adding how each driver brakes, steers and uses the throttle
          changes the error by {locked ? ms(locked.gain.gain) : '…'} per lap{locked ? `, with a 95% range of ${ms(locked.gain.low)} to ${ms(locked.gain.high)}` : ''}. That range includes zero.
        </p>{/* End: plain explanation. */}
        <Link to="/results" className="inline-block text-sm text-ink underline decoration-hammer decoration-2">Read the full result</Link>{/* Details. */}
      </div>{/* End: the words. */}
      <table className="w-full self-end text-sm">{/* Error per model on the sealed races. */}
        <thead><tr className="label border-b-2 border-ink text-left"><th className="py-2 font-medium">Model</th><th className="py-2 text-right font-medium">Average miss per lap</th></tr></thead>{/* Column heads. */}
        <tbody>{/* One row per model. */}
          {rows.map(([k, name]) => ( // Each model.
            <tr key={k} className="border-b border-line">{/* Ruled row. */}
              <td className="py-3"><span className="mr-3 text-xs text-neutral-500">{k}</span>{name}</td>{/* Name. */}
              <td className={`display py-3 text-right text-3xl ${k === 'M1' ? 'text-ink' : 'text-neutral-400'}`}>{locked ? `${locked.mae[k].toFixed(3)} s` : '…'}</td>{/* Error. */}
            </tr> // End: ruled row.
          ))}
        </tbody>{/* End: one row per model. */}
        <caption className="caption-bottom pt-3 text-left text-xs text-neutral-500">Scored once, on {locked?.opened_on ?? '…'}, on the six sealed races of 2026.</caption>{/* When. */}
      </table>{/* End: error per model on the sealed races. */}
    </section> // End: under a heavy rule.
  )
}

const STAGES: [string, string][] = [ // How the data is made, in order: name and one fact each.
  ['Sources', 'Free public data: lap times from 2000 (Jolpica), full timing and car telemetry from 2018 (TracingInsights, OpenF1).'], // Where it comes from.
  ['Bronze', 'Raw downloads kept as they arrived, so any step can be rebuilt.'], // Step 1: keep it raw.
  ['Silver', 'Cleaned with Polars; Pandera rules stop the build on bad rows.'], // Step 2: clean it.
  ['Gold', 'dbt models on DuckDB, each with data tests.'], // Step 3: make tables.
  ['Model', 'LightGBM trained walk-forward: it never sees a race before predicting it.'], // Step 4: predict.
  ['This site', 'Static files and a browser replay; new races added every Monday.'], // Step 5: show it.
]

function Making() { // The pipeline, as one ruled row of stages.
  return ( // The block:
    <section className="border-t-2 border-ink pt-6">{/* Under a heavy rule. */}
      <h2 className="display mb-8 text-5xl sm:text-6xl">How it is made</h2>{/* The heading. */}
      <ol className="grid gap-px sm:grid-cols-2 lg:grid-cols-6">{/* Six stages. */}
        {STAGES.map(([name, fact], i) => ( // Each stage.
          <li key={name} className="border-t border-ink/60 pt-3 lg:pr-5">{/* Ruled. */}
            <div className="flex items-baseline gap-2"><span className="text-xs text-neutral-500">{i + 1}</span><span className="display text-2xl">{name}</span></div>{/* Step and name. */}
            <p className="mt-2 text-[13px] leading-relaxed text-neutral-400">{fact}</p>{/* What happens there. */}
          </li> // End: ruled.
        ))}
      </ol>{/* End: six stages. */}
      <p className="mt-8 text-sm"><a href="https://github.com/AlanChrist-A/HammerTime" className="text-ink underline decoration-hammer decoration-2">Read the code and the tests on GitHub</a></p>{/* Proof. */}
    </section> // End: under a heavy rule.
  )
}
