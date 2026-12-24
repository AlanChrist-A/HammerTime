// WHAT: works out the real numbers behind a "what if" question, for any race since 2000 and any drivers: gaps, pace, tyres, stops,
//       safety cars, lapped cars, overtaking odds and championship points. Every result is one plain sentence.
// WHY: Gemini only says WHICH race, drivers and lap the question is about, and later writes the verdict from these sentences.
//      The numbers are all worked out here, from our own data, so the AI has nothing to invent.
// LIMITS: estimates. Nobody can know how the other drivers would have reacted.
// USED BY: askdb.worker.ts, scripts/check-ask.ts. The table columns are described in worker/prompt.ts.
import type { Database } from 'sql.js' // SQLite's type.
import { median } from './degradation.ts' // The middle value. (The .ts endings let scripts/check-ask.ts use this file too.)
import { runSql, type Row } from './sql.ts' // Runs one read-only query.

export interface Scenario { season: number; race: string; drivers: string[]; lap: number; searches: { title: string; sql: string }[] } // What the question is about. race '' = a whole season; lap 0 = not said.
export interface Evidence { facts: string[]; laps: Row[]; tables: { title: string; rows: Row[] }[] } // What we found.

const WINDOW = 10 // CHANGE ME: how many normal laps count as "recent pace".
const CLOSE_S = 1.5 // CHANGE ME: closer than this and the overtaking odds are shown.
const n = (v: unknown) => Number(v) // Database value -> number.
const f = (v: number, d = 1) => String(+v.toFixed(d)) // Number -> short text: 11.90 -> 11.9.
const many = (k: number, word: string) => `${k} ${word}${k === 1 ? '' : 's'}` // 1 lap, 2 laps.

const plain = (v: unknown) => String(v).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim() // "Pérez" -> "perez", so accents never matter.

export function findRace(db: Database, season: number, race: string): Row | undefined { // "Spa", "Belgian Grand Prix" or "Abu Dhabi" -> our race.
  const want = plain(race).replace(/grand prix|\bgp\b/g, '').trim() // The useful part of the name.
  const all = want ? runSql(db, `select * from races where season = ${Math.trunc(season)} order by round desc`) : [] // That season.
  for (const field of ['grand_prix', 'circuit', 'country']) { const hit = all.find((r) => plain(r[field]).includes(want)); if (hit) return hit } // The Grand Prix name counts first.
}

function pickDrivers(results: Row[], asked: string[]): Row[] { // The two cars to compare: the ones asked about, else the first two home.
  const found = asked.map((a) => findDriver(results, a)).filter((r): r is Row => !!r) // Only drivers who were in this race.
  return [...new Set([...found, ...results])].slice(0, 2) // Fill up with the winner and the runner-up.
}

function findDriver(results: Row[], asked: string): Row | undefined { // By code, full name or surname.
  const name = plain(asked), last = name.split(/\s+/).at(-1)! // The name and its last word.
  return results.find((r) => plain(r.driver_name) === name) ?? results.find((r) => plain(r.driver) === name) ?? results.find((r) => plain(r.driver_name).endsWith(last)) // Best match first.
}

export function evidence(db: Database, s: Scenario): Evidence { // The whole job.
  const tables = s.searches.flatMap(({ title, sql }) => { // Extra searches written by Gemini for unusual questions.
    try { return [{ title, rows: runSql(db, sql).slice(0, 15) }] } catch { return [] } // One that fails is left out.
  }).filter((t) => t.rows.length) // Searches that found nothing are left out too.
  const race = s.race ? findRace(db, s.season, s.race) : undefined // The race, if the question has one.
  const found = race ? raceFacts(db, race, s) : { facts: s.season ? titleFacts(db, s.season) : [], laps: [] } // One race, or a whole season.
  return { ...found, tables } // The facts and laps, plus the extra tables.
}

function titleFacts(db: Database, season: number): string[] { // How the championship ended.
  const top = runSql(db, `select driver_name, points, wins from driver_standings where season = ${Math.trunc(season)} order by position is null, position limit 4`) // The best four.
  return top.length ? [`Final ${season} championship: ${top.map((r, i) => `${i + 1}. ${r.driver_name} ${r.points} points (${many(n(r.wins), 'win')})`).join(', ')}.`] : [] // One sentence with the first four, or nothing.
}

function raceFacts(db: Database, race: Row, s: Scenario): { facts: string[]; laps: Row[] } { // Everything about one race.
  const facts: string[] = [], id = n(race.race_id), season = n(race.season) // The sentences so far.
  const results = runSql(db, `select * from results where race_id = ${id} order by position is null, position, laps desc`) // Official order; retired cars last.
  const [a, b] = pickDrivers(results, s.drivers) // The two cars.
  if (!a || !b) return { facts, laps: [] } // No result: nothing to say.
  const total = Math.max(...results.map((r) => n(r.laps))) // Official race length.
  const all = runSql(db, `select driver, lap, lap_time, race_time, position, compound, tyre_age, is_clean, is_pit_in from laps where race_id = ${id}`, 5000) // Every lap of every car.
  const of = new Map<string, Map<number, Row>>() // Driver -> lap number -> lap.
  for (const l of all) { const d = String(l.driver); if (!of.has(d)) of.set(d, new Map()); of.get(d)!.set(n(l.lap), l) } // Sort them in.
  const lapOf = (r: Row, lap: number) => of.get(String(r.driver))?.get(lap) // One lap of one car.
  const timeOf = (r: Row, lap: number) => { const t = lapOf(r, lap)?.race_time; return t == null ? null : n(t) } // When that car ended that lap.
  const gap = (lap: number) => { const x = timeOf(a, lap), y = timeOf(b, lap); return x == null || y == null ? null : y - x } // Seconds; above 0 = a is in front.
  const name = (r: Row) => String(r.driver_name) // Full name.
  const place = (r: Row) => (r.position == null ? `was not classified (${r.status}, ${many(n(r.laps), 'lap')} done)` : `finished ${ordinal(n(r.position))}`) // How it ended.

  facts.push(`${race.grand_prix} ${season}, ${total} laps. Official result: ${results.slice(0, 5).map((r, i) => `${i + 1}. ${name(r)} (${r.team})`).join(', ')}.`) // The top five.
  for (const d of s.drivers) if (!findDriver(results, d)) facts.push(`${d} did not take part in this race.`) // A name that does not belong here.
  for (const r of [a, b]) facts.push(`${name(r)} ${n(r.grid) ? `started ${ordinal(n(r.grid))}` : 'started from the pit lane'}, ${place(r)} and scored ${many(n(r.points), 'point')}.`) // Each car.

  const status = runSql(db, `select status, start_lap, end_lap from track_status where race_id = ${id} order by start_lap`) // Safety cars and red flags.
  const WORD: Record<string, string> = { SC: 'Safety car', VSC: 'Virtual safety car', RED: 'Red flag' } // Their names.
  for (const x of status) { // Each interruption.
    const left = total - n(x.end_lap) // Racing laps after it.
    facts.push(`${WORD[String(x.status)]} from lap ${x.start_lap} to lap ${x.end_lap}: ${left > 0 ? `racing laps left after it: ${left}` : 'the race never went back to full speed'}.`) // What it was, when, and what was left of the race.
  }
  if (season < 2018) facts.push('Our data has no safety car, tyre or weather information before 2018.') // Be honest about gaps.
  else if (!status.length) facts.push('There was no safety car, virtual safety car or red flag.') // Also useful.

  const stops = (r: Row) => [...(of.get(String(r.driver))?.values() ?? [])].filter((l) => l.is_pit_in).map((l) => n(l.lap)).sort((x, y) => x - y) // Laps on which a car pitted.
  for (const r of [a, b]) { const p = stops(r); if (season >= 2011) facts.push(p.length ? `${name(r)} pitted at the end of lap ${p.join(', ')}.` : `${name(r)} made no pit stop.`) } // Stops are known from 2011.

  const out = [a, b].filter((r) => r.position == null && n(r.laps) < total).map((r) => n(r.laps)) // Laps on which a car dropped out.
  const lastStatus = status.filter((x) => x.status !== 'VSC').at(-1) ?? status.at(-1) // The last big interruption.
  const key = Math.min(total, Math.max(1, Math.trunc(s.lap) || (out.length ? Math.max(1, Math.min(...out)) : lastStatus ? n(lastStatus.start_lap) : [...stops(a), ...stops(b)].sort((x, y) => x - y).at(-1) ?? total))) // The turning point: the lap in the question, else a retirement, the last safety car, or the last stop.
  const hit = status.find((x) => n(x.start_lap) - 1 <= key && key <= n(x.end_lap) + 1) // Was there an interruption then?
  const before = Math.max(1, Math.min(key - 1, hit ? n(hit.start_lap) - 1 : total)) // The last lap before anything happened.
  facts.push(`The turning point looked at here is lap ${key}.`) // Say which one.

  const order = all.filter((l) => n(l.lap) === before && l.position != null).sort((x, y) => n(x.position) - n(y.position)) // Running order then.
  const nameOf = (d: unknown) => name(results.find((r) => r.driver === d) ?? { driver_name: String(d) }) // Code -> name.
  if (order.length) facts.push(`Order at the end of lap ${before}: ${order.slice(0, 6).map((l, i) => `${i + 1}. ${nameOf(l.driver)}${i ? ` +${f(n(l.race_time) - n(order[0].race_time))} s` : ''}`).join(', ')}.`) // Who was where.
  for (const r of [a, b]) { const l = lapOf(r, before); if (l) facts.push(`At the end of lap ${before} ${name(r)} was ${ordinal(n(l.position))}${l.compound ? ` on ${String(l.compound).toLowerCase()} tyres that were ${many(n(l.tyre_age), 'lap')} old` : ''}.`) } // Place and tyres.

  const pace = (r: Row, from: number, to: number) => [...(of.get(String(r.driver))?.values() ?? [])].filter((l) => l.is_clean && l.lap_time != null && n(l.lap) >= from && n(l.lap) <= to).sort((x, y) => n(y.lap) - n(x.lap)).slice(0, WINDOW).map((l) => n(l.lap_time)) // Newest normal laps in a range.
  const pa = pace(a, before - 2 * WINDOW, before), pb = pace(b, before - 2 * WINDOW, before) // Recent pace of both.
  const cost = (inLap: number, r: Row) => { // Seconds one stop cost: the car's two laps against cars that did not stop.
    const mine = [lapOf(r, inLap)?.lap_time, lapOf(r, inLap + 1)?.lap_time] // In-lap and out-lap.
    const rest = [...of.values()].filter((m) => !m.get(inLap)?.is_pit_in && !m.get(inLap - 1)?.is_pit_in && !m.get(inLap + 1)?.is_pit_in && m.get(inLap)?.lap_time != null && m.get(inLap + 1)?.lap_time != null).map((m) => n(m.get(inLap)!.lap_time) + n(m.get(inLap + 1)!.lap_time)) // The same two laps of the others.
    return mine[0] == null || mine[1] == null || rest.length < 3 ? null : n(mine[0]) + n(mine[1]) - median(rest) // Too few others: unknown.
  }
  const slowLap = (lap: number) => status.some((x) => n(x.start_lap) <= lap + 1 && lap <= n(x.end_lap)) // Was it slowed by a safety car?
  const every = results.flatMap((r) => stops(r).map((lap) => ({ lap, c: cost(lap, r) }))).filter((x) => x.c != null && x.c > 0 && x.c < 60) // Every normal stop of the race.
  const g = gap(before), left = total - before // Gap and laps left at that moment.
  if (g != null) { // Both were still running.
    const [front, back] = g >= 0 ? [a, b] : [b, a], lead = Math.abs(g) // Who was ahead.
    facts.push(`At the end of lap ${before} ${name(front)} was ${f(lead)} s ahead of ${name(back)}, with ${many(left, 'lap')} to go.`) // The gap and the laps left.
    const done = (x: Row) => stops(x).filter((l) => l <= before).length // Stops made by then.
    const owed = season >= 2011 && done(front) < done(back) && (front.position == null || stops(front).some((l) => l > before)) // The leader still had a stop to make, so part of the lead was not real.
    const normal = every.filter((x) => !slowLap(x.lap)).map((x) => x.c!) // What a stop cost in this race.
    if (owed) facts.push(`Careful: ${name(front)} had made ${many(done(front), 'stop')} by then and ${name(back)} ${many(done(back), 'stop')}, so ${name(front)} still had to stop.${normal.length >= 3 ? ` A stop cost about ${f(median(normal))} s, so the real gap was about ${f(Math.abs(lead - median(normal)))} s in favour of ${name(lead >= median(normal) ? front : back)}.` : ''}`) // Say that the lead was not real, and how big it was without the stop.
    if (season < 2011) facts.push('Pit stops are not in our data before 2011, so a gap may hide a stop that one car still had to make.') // Be honest.
    if (pa.length >= 3 && pb.length >= 3) { // Enough laps to compare.
      const slow = (g >= 0 ? 1 : -1) * (median(pa) - median(pb)) // Above 0 = the car behind was faster.
      facts.push(`Over their last normal laps before that, ${name(back)} was ${f(Math.abs(slow), 2)} s a lap ${slow >= 0 ? 'faster' : 'slower'} than ${name(front)} (typical lap ${f(median(g >= 0 ? pb : pa), 2)} s against ${f(median(g >= 0 ? pa : pb), 2)} s).`) // Who was faster, and by how much.
      if (left > 0 && !owed) { // Carry that on to the flag.
        const end = lead - slow * left // The simplest forecast.
        facts.push(`Estimate: with no interruption, no more stops and the same pace, ${end >= 0 ? `${name(front)} would have finished about ${f(end)} s ahead of ${name(back)}` : `${name(back)} would have caught ${name(front)} after about ${many(Math.ceil(lead / slow), 'lap')}`}. To close the gap in time, ${name(back)} had to be ${f(lead / left, 2)} s a lap faster.`) // What that means at the finish.
      }
    }
  }

  for (const [words, list] of [['at racing speed', every.filter((x) => !slowLap(x.lap))], ['under a safety car or virtual safety car', every.filter((x) => slowLap(x.lap))]] as const) // Both kinds.
    if (season >= 2018 ? list.length >= 3 : list.length >= 3 && words === 'at racing speed') facts.push(`A pit stop ${words} cost about ${f(median(list.map((x) => x.c!)))} s in this race (${list.length} stops).`) // Only with at least three stops, so one odd stop cannot decide it.

  const restart = hit ? Math.min(n(hit.end_lap), total) : key // The lap on which racing began again.
  const between = (lap: number) => { const x = timeOf(a, lap), y = timeOf(b, lap); return x == null || y == null ? [] : all.filter((l) => l.race_time != null && n(l.race_time) > Math.min(x, y) && n(l.race_time) < Math.max(x, y) && n(l.lap) < lap).map((l) => nameOf(l.driver)) } // Lapped cars that crossed the line between the two.
  const sandwich = hit ? Array.from({ length: Math.max(0, restart - key + 2) }, (_, i) => key - 1 + i).map((lap) => ({ lap, cars: between(lap) })).filter((x) => x.cars.length) : [] // Lap by lap during the interruption.
  if (hit) for (const x of sandwich.slice(-2)) facts.push(`At the end of lap ${x.lap}, ${many(x.cars.length, 'lapped car')} ran between ${name(a)} and ${name(b)}: ${x.cars.join(', ')}.`) // Traffic between them.
  if (hit && !between(restart).length && sandwich.length) facts.push(`At the end of lap ${restart} no lapped car was between them any more.`) // They were let past.

  if (hit) { // What the field looked like at the restart.
    const then = all.filter((l) => n(l.lap) === restart && l.position != null).sort((x, y) => n(x.position) - n(y.position)) // The order.
    if (then.length) facts.push(`If the race had ended at the end of lap ${restart}, the order was: ${then.slice(0, 5).map((l, i) => `${i + 1}. ${nameOf(l.driver)}`).join(', ')}.`) // Ended under the safety car.
    const la = lapOf(a, restart), lb = lapOf(b, restart), gr = gap(restart) // Both cars then.
    if (gr != null && la?.tyre_age != null && lb?.tyre_age != null) { // Tyres are known.
      const [front, back, lf, lk] = gr >= 0 ? [a, b, la, lb] : [b, a, lb, la] // Who led whom.
      facts.push(`At the end of lap ${restart} ${name(front)} was ${f(Math.abs(gr))} s ahead of ${name(back)}; tyres: ${name(front)} ${String(lf.compound).toLowerCase()} ${many(n(lf.tyre_age), 'lap')} old, ${name(back)} ${String(lk.compound).toLowerCase()} ${many(n(lk.tyre_age), 'lap')} old.`) // The gap and both sets of tyres at the restart.
      const odds = (edge: number, fresh: boolean) => { const o = runSql(db, `select chances, passes from overtake_odds where ${edge} between min_edge and max_edge and fresh = ${fresh ? 1 : 0}`)[0]; return o ? `${f((100 * n(o.passes)) / n(o.chances), 0)}% of the time (${o.passes} of ${o.chances} cases since 2018)` : null } // Our own history of close cars.
      const edge = n(lf.tyre_age) - n(lk.tyre_age), real = odds(edge, n(lk.tyre_age) <= 8) // How much fresher the tyres behind are.
      if (Math.abs(gr) < CLOSE_S && real) facts.push(`Odds with the tyres they really had: a car less than 1 s behind on tyres like ${name(back)}'s (${many(Math.abs(edge), 'lap')} ${edge >= 0 ? 'fresher' : 'older'}) got past within one lap ${real}.`) // How often a car that close gets past.
      for (const [who, other] of [[back, front], [front, back]] as const) { // What if one of them had not stopped (or had)?
        const stop = stops(who).filter((l) => l >= before && l <= restart).at(-1), old = lapOf(who, before) // A stop during the interruption, and the tyres before it.
        if (stop && old?.tyre_age != null) { // Yes: undo it.
          const age = n(old.tyre_age) + restart - before, diff = who === back ? n(lf.tyre_age) - age : age - n(lk.tyre_age), o = odds(diff, who === back ? age <= 8 : n(lk.tyre_age) <= 8) // Tyre ages without that stop.
          facts.push(`Without the stop on lap ${stop}, ${name(who)} would have restarted on ${String(old.compound).toLowerCase()} tyres ${many(age, 'lap')} old.${Math.abs(gr) < CLOSE_S && o ? ` Odds then: the car behind gets past within one lap ${o}.` : ''}`) // Their older tyres, and what that does to the odds.
        } else if (!stop && who === front) { // No: the leader could have stopped too.
          const c = every.filter((x) => slowLap(x.lap)).map((x) => x.c!), then2 = order.findIndex((l) => l.driver === who.driver), t = lapOf(who, before)?.race_time // What it would have cost.
          if (c.length >= 3 && t != null) facts.push(`${name(who)} did not stop under this interruption. A stop would have cost about ${f(median(c))} s, and the number of cars within that distance behind was ${order.slice(then2 + 1).filter((l) => n(l.race_time) - n(t) < median(c)).length}; ${name(other)} was ${g == null ? 'not running' : `${f(Math.abs(g))} s away`}.`) // The time a stop would have cost, and who was close enough to gain from it.
        }
      }
    }
    if (hit.status === 'SC' && total - n(hit.start_lap) < 10) { // A late safety car: look at all of them.
      // How often did the leader before a late safety car still win?
      const late = runSql(db, `with late as (select t.race_id, max(t.start_lap) as s, max(t.end_lap) as e, (select max(lap) from laps l where l.race_id = t.race_id) as n from track_status t where t.status = 'SC' group by t.race_id)
        select count(*) as c, sum(e >= n) as under, sum((select driver from laps l where l.race_id = late.race_id and l.lap = late.s - 1 and l.position = 1) = (select driver from results r where r.race_id = late.race_id and r.position = 1)) as held from late where n - s < 10`)[0] // Races with one in the last ten laps.
      facts.push(`History: ${late.c} races since 2018 had a safety car in the last 10 laps. The leader before it still won ${late.held} of them, and ${late.under} finished under the safety car.`) // The answer in one sentence.
    }
  }

  const later = pace(a, key, total), laterB = pace(b, key, total) // Pace after the turning point.
  if (later.length && laterB.length) facts.push(`Best normal lap after lap ${key}: ${name(a)} ${f(Math.min(...later), 2)} s, ${name(b)} ${f(Math.min(...laterB), 2)} s.`) // The best lap of each driver.
  const end = gap(total) // The real gap at the flag.
  if (end != null) facts.push(`On the road, ${name(end >= 0 ? a : b)} crossed the line ${f(Math.abs(end))} s ahead of ${name(end >= 0 ? b : a)}.`) // Who was really ahead at the finish.

  facts.push(...titleFacts(db, season), ...pointFacts(db, season, results, a, b)) // The championship, and what a different result would do.
  const laps = Array.from({ length: 11 }, (_, i) => key - 5 + i).filter((l) => l >= 1 && l <= total).map((lap) => { // A small table around the turning point.
    const x = lapOf(a, lap), y = lapOf(b, lap), d = gap(lap) // Both cars.
    const tyre = (l?: Row) => (l?.compound ? `${String(l.compound).toLowerCase()} ${l.tyre_age}` : null) // "soft 6".
    return { lap, [`${a.driver} place`]: x?.position ?? null, [`${b.driver} place`]: y?.position ?? null, [`gap ${b.driver} to ${a.driver} (s)`]: d == null ? null : +d.toFixed(1), ...(season >= 2018 && { [`${a.driver} tyre and age`]: tyre(x), [`${b.driver} tyre and age`]: tyre(y) }) } // Tyres are known from 2018.
  })
  return { facts, laps } // The sentences, and the laps for the table on the page.
}

function pointFacts(db: Database, season: number, results: Row[], a: Row, b: Row): string[] { // What the championship would look like with another result.
  const table = runSql(db, `select driver, driver_name, points, wins from driver_standings where season = ${season} order by position is null, position`) // Everyone's real points.
  if (table.length < 2) return [] // No championship table yet, such as at the start of a season.
  const paid = runSql(db, `select distinct position, points from results where season = ${season} and position is not null`, 5000) // Every place and what it paid this season.
  const pays = (p: unknown) => { // What this place paid in this race, without the extra point for the fastest lap.
    const here = Math.max(0, ...results.filter((x) => p != null && x.position === p).map((x) => n(x.points))) // With the extra point, if there was one.
    return p == null ? 0 : Math.min(here, ...paid.filter((x) => x.position === p && n(x.points) >= here - 1 && n(x.points) > 0).map((x) => n(x.points))) // The lowest payment close to it (a shortened race pays half, so not simply the lowest).
  }
  const swap = (changes: Map<unknown, number>, winner: unknown = results[0].driver) => table.map((r) => ({ driver: r.driver, name: String(r.driver_name), p: n(r.points) + (changes.get(r.driver) ?? 0), w: n(r.wins) + (r.driver === winner ? 1 : 0) - (r.driver === results[0].driver ? 1 : 0) })).sort((x, y) => y.p - x.p || y.w - x.w) // The new table; level on points = more wins first.
  const top = (t: { name: string; p: number; w: number }[]) => t.slice(0, 3).map((r, i) => `${i + 1}. ${r.name} ${f(r.p)}`).join(', ') + (t[0]?.p === t[1]?.p ? ` (level on points; ${t[0].w > t[1].w ? `${t[0].name} is ahead with ${t[0].w} wins against ${t[1].w}` : 'also level on wins, so second places would decide'})` : '') // Its first three.
  const out: string[] = [] // The sentences.
  if (a.position != null && b.position != null) { // Both finished: swap them.
    const pa = pays(a.position), pb = pays(b.position) // Points for both places.
    out.push(`If only these two had swapped places (${a.driver_name} ${ordinal(n(b.position))}, ${b.driver_name} ${ordinal(n(a.position))}), the final ${season} championship would be: ${top(swap(new Map([[a.driver, pb - n(a.points)], [b.driver, pa - n(b.points)]]), a === results[0] ? b.driver : b === results[0] ? a.driver : results[0].driver))} (fastest lap points left out for this race).`) // The first three with their points swapped.
  }
  const move = (r: Row, p: number | null) => { // The championship if this driver had finished in place p (null = no result) and everyone in between moved one place.
    const from = r.position == null ? Infinity : n(r.position), to = p ?? Infinity // Old and new place.
    const change = new Map<unknown, number>([[r.driver, pays(p) - n(r.points)]]) // Their own points...
    for (const x of results) if (x.position != null && x !== r) { // ...and those of the others.
      const at = n(x.position), next = at >= to && at < from ? at + 1 : at > from && at <= to ? at - 1 : at // One place back, one forward, or the same.
      if (next !== at) change.set(x.driver, pays(next) - pays(at)) // Points gained or lost.
    }
    return swap(change, p === 1 ? r.driver : from === 1 ? results[1]?.driver : results[0].driver) // Who won the race then?
  }
  const firstTwo = a.position != null && b.position != null && n(a.position) + n(b.position) === 3 // 1st and 2nd: the swap above already says it all.
  for (const r of [a, b]) if (n(r.position) !== 1 && !firstTwo) // A driver who did not win: what if they had?
    out.push(`If ${r.driver_name} had won and everyone who finished ahead dropped one place, the final ${season} championship would be: ${top(move(r, 1))}.`) // The first three if this driver had won.
  for (const r of [a, b]) if (table.slice(0, 6).some((t) => t.driver === r.driver)) { // Title contenders: which places here would have been enough?
    const champion = (p: number | null) => move(r, p)[0].driver === r.driver // Champion with that place?
    const worst = champion(null) ? 0 : Math.max(-1, ...results.filter((x) => x.position != null).map((x) => n(x.position)).filter(champion)) // 0 = even without a result; -1 = never.
    if (worst > 0) out.push(`${r.driver_name} needed to finish ${worst === 1 ? '1st' : `${ordinal(worst)} or better`} here to be the ${season} champion, with the others in the same order.`) // This place was enough.
    else if (worst === 0) out.push(`${r.driver_name} would have been the ${season} champion even without finishing here.`) // Any result was enough.
    else out.push(`No finishing place here was enough on its own to make ${r.driver_name} the ${season} champion.`) // Even a win was not enough.
    const next = r.position == null ? null : n(r.position) + 1 // One place lower...
    if (next && results.some((x) => x.position === next)) out.push(`If ${r.driver_name} had finished one place lower, ${ordinal(next)}, the final ${season} championship would be: ${top(move(r, next))}.`) // ...is often all it takes.
  }
  return out // All sentences.
}

function ordinal(k: number): string { // 1 -> 1st.
  return `${k}${k % 100 >= 11 && k % 100 <= 13 ? 'th' : (['th', 'st', 'nd', 'rd'][k % 10] ?? 'th')}` // 11th to 13th are special; otherwise the last digit decides.
}
