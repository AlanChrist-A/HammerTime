// WHAT: Weather & track evolution page (Phase 16). Top chart: track and air temperature lap by lap, rain laps shaded blue.
//       Bottom chart: the field's pace per lap with fuel and tyre wear taken out, plus its trend line. Headline numbers above.
import Chart, { type Mark } from '../components/Chart' // Chart frame that shows exact values on hover.
import { Page, Stat, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useMemo } from 'react' // State, loading, cached values.
import { useParams } from 'react-router-dom' // Race key from the URL; link back.
import { laps as loadLaps, timeline as loadTimeline, weather as loadWeather } from '../lib/data' // Data loaders.
import { fitLine } from '../lib/degradation' // Straight-line fit.
import { lapWeather, summary } from '../lib/weather' // The maths.

const W = 720, H = 180, PAD = 40 // Size of each chart and room for the axis labels.

export default function Weather() { // The page.
  const key = Number(useParams().key) // Race session key from /weather/:key.
  const { data: rows, error } = useData(async () => { // Load the three files together, once per race: one row per lap.
    const [w, tl, laps] = await Promise.all([loadWeather(key), loadTimeline(key), loadLaps(key)]) // Fetch all three at once.
    return lapWeather(w, tl.laps, laps) // One row per lap.
  }, [key]) // Load again when the race changes.
  const s = useMemo(() => (rows ? summary(rows) : null), [rows]) // Headline numbers.
  if (!rows || !s) return <Status error={error} what="weather" /> // Not loaded yet: show loading or the error.
  if (!rows.length) return <p className="text-neutral-400">No timed laps in this race.</p> // No laps: say so.

  const maxLap = rows[rows.length - 1].lap // Race length.
  const x = (lap: number) => PAD + ((lap - 1) / Math.max(1, maxLap - 1)) * (W - 2 * PAD) // Lap -> SVG x.
  const temps = rows.flatMap((r) => [r.track, r.air]).filter((v): v is number => v != null) // Every temperature.
  const tLo = Math.floor(Math.min(...temps, 99)) - 1, tHi = Math.ceil(Math.max(...temps, 0)) + 1 // Temperature range.
  const yT = (v: number) => H - PAD + 10 - ((v - tLo) / (tHi - tLo)) * (H - PAD - 10) // °C -> SVG y.
  const paced = rows.filter((r) => r.pace != null) // Laps with a pace value.
  const pLo = Math.min(-0.5, ...paced.map((r) => r.pace!)), pHi = Math.max(0.5, ...paced.map((r) => r.pace!)) // Pace range.
  const yP = (v: number) => H - PAD + 10 - ((v - pLo) / (pHi - pLo)) * (H - PAD - 10) // Seconds -> SVG y (slower = higher).
  const fit = paced.length >= 2 ? fitLine(paced.map((r) => r.lap), paced.map((r) => r.pace!)) : null // Trend line.
  const line = (pts: [number, number][]) => pts.map(([a, b], i) => `${i ? 'L' : 'M'}${a} ${b}`).join(' ') // Points -> SVG path.
  const ticks = [1, ...Array.from({ length: Math.floor(maxLap / 10) }, (_, i) => (i + 1) * 10)] // L1, L10, L20 ...
  const axis = ticks.map((l) => <text key={l} x={x(l)} y={H - 6} fill="#aaa599" fontSize="11" textAnchor="middle">L{l}</text>) // Lap numbers under both charts.
  const rain = rows.filter((r) => r.rain).map((r) => ( // Blue band on each rain lap.
    <rect key={r.lap} x={x(r.lap) - (W - 2 * PAD) / maxLap / 2} y={10} width={(W - 2 * PAD) / maxLap} height={H - PAD} fill="#3b82f6" opacity="0.25" /> // A blue band on every wet lap.
  ))
  const card = (label: string, value: string) => <Stat label={label} value={value} /> // One headline number.
  const sign = (v: number) => `${v >= 0 ? '+' : ''}${v.toFixed(2)}` // +0.12 / -0.30.

  const tempMarks: Mark[] = rows.map((r) => ({ x: x(r.lap), title: `Lap ${r.lap}${r.rain ? ', rain' : ''}`, rows: [ // Each lap's temperatures:
    ...(r.track != null ? [{ colour: '#fb923c', y: yT(r.track), text: `Track ${r.track.toFixed(1)}\u00a0°C` }] : []), // track,
    ...(r.air != null ? [{ colour: '#7dd3fc', y: yT(r.air), text: `Air ${r.air.toFixed(1)}\u00a0°C` }] : [])] })) // and air.
  const paceMarks: Mark[] = paced.map((r) => ({ x: x(r.lap), title: `Lap ${r.lap}${r.rain ? ', rain' : ''}`, rows: [ // Each lap's pace:
    { colour: '#e2ded4', y: yP(r.pace!), text: `Field pace ${r.pace! >= 0 ? '+' : ''}${r.pace!.toFixed(3)} s` }, // the dot,
    ...(fit ? [{ colour: '#e10600', y: yP(fit.intercept + fit.slope * r.lap), text: `Trend ${sign(fit.intercept + fit.slope * r.lap)} s` }] : [])] })) // and the trend line.

  return ( // The page:
    <Page title="Weather & track evolution" back={key}>{/* Frame. */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{/* Headline numbers. */}
        {card('Track temperature', s.trackMin != null ? `${s.trackMin.toFixed(1)}–${s.trackMax!.toFixed(1)}\u00a0°C` : '—')}{/* Track temperature range. */}
        {card('Track evolution per 10 laps', s.evoPerLap != null ? `${sign(s.evoPerLap * 10)} s` : '—')}{/* Track gain per 10 laps. */}
        {card('Track temp vs pace (r)', s.tempPaceR != null ? sign(s.tempPaceR) : '—')}{/* Temperature link. */}
        {card('Rain laps', String(s.rainLaps))}{/* Rain laps. */}
      </div>{/* End: headline numbers. */}
      <section className="border-t border-ink/60 pt-4">{/* Temperature chart box. */}
        <div className="mb-1 text-xs text-neutral-400">Temperature, °C — <span className="text-orange-400">track</span> · <span className="text-sky-300">air</span>{s.rainLaps ? ' · blue = rain' : ''}</div>{/* Its legend. */}
        <Chart box={[0, 0, W, H]} label="Track and air temperature by lap" marks={tempMarks}> {/* Temperature chart. */}
          {rain}{/* Rain shading. */}
          {[tLo, Math.round((tLo + tHi) / 2), tHi].map((v) => <text key={v} x={PAD - 6} y={yT(v) + 4} fill="#aaa599" fontSize="11" textAnchor="end">{v}</text>)}{/* Degrees beside the chart. */}
          <path d={line(rows.filter((r) => r.track != null).map((r) => [x(r.lap), yT(r.track!)]))} fill="none" stroke="#fb923c" strokeWidth="2" />{/* The track: a solid orange line. */}
          <path d={line(rows.filter((r) => r.air != null).map((r) => [x(r.lap), yT(r.air!)]))} fill="none" stroke="#7dd3fc" strokeWidth="2" strokeDasharray="4 3" />{/* The air: a dashed blue line. */}
          {axis}{/* Lap axis. */}
        </Chart>{/* End: temperature chart. */}
      </section>{/* End: temperature chart box. */}
      <section className="border-t border-ink/60 pt-4">{/* Pace chart box. */}
        <div className="mb-1 text-xs text-neutral-400">Field pace, seconds vs normal (fuel and tyre wear taken out; lower = faster)</div>{/* Its legend. */}
        <Chart box={[0, 0, W, H]} label="Field pace by lap" marks={paceMarks}> {/* Pace chart. */}
          {rain}{/* Rain shading. */}
          <line x1={PAD} x2={W - PAD} y1={yP(0)} y2={yP(0)} stroke="#6b675e" strokeDasharray="4 4" /> {/* 0 = normal pace. */}
          {[pLo, 0, pHi].map((v) => <text key={v} x={PAD - 6} y={yP(v) + 4} fill="#aaa599" fontSize="11" textAnchor="end">{sign(v)}</text>)}{/* Seconds beside the chart. */}
          {paced.map((r) => <circle key={r.lap} cx={x(r.lap)} cy={yP(r.pace!)} r="3" fill="#e2ded4" />)} {/* One dot per lap. */}
          {fit && <line x1={x(paced[0].lap)} y1={yP(fit.intercept + fit.slope * paced[0].lap)} x2={x(paced[paced.length - 1].lap)} // The trend line.
                        y2={yP(fit.intercept + fit.slope * paced[paced.length - 1].lap)} stroke="#e10600" strokeWidth="2" />} {/* Trend. */}
          {axis}{/* Lap axis. */}
        </Chart>{/* End: pace chart. */}
        <p className="mt-2 text-xs text-neutral-500">{/* How it is worked out: */}
          Each dot is the median of the clean laps run on that lap, compared with each driver's normal pace, after adding back
          an assumed 0.06 s per lap of fuel and removing each compound's wear rate (from the Tyre wear page). The red trend
          line is the track evolution: below zero and falling = the track got quicker. A temp-vs-pace r near +1 means hotter
          track, slower laps; near 0 means no clear link. Weather is one reading a minute from the circuit's station. These are
          estimates: fuel, wear and track grip all change together over a race, so they cannot be fully separated.
        </p>{/* End: how it is worked out. */}
      </section>{/* End: pace chart box. */}
    </Page> // End: frame.
  )
}
