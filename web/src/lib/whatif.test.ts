// WHAT: tests for the what-if maths, on a tiny made-up season: Ann leads Bob, a safety car comes out, Bob stops for new tyres and wins on the last lap.
import initSqlJs, { type Database } from 'sql.js' // SQLite.
import { beforeAll, describe, expect, it } from 'vitest' // The test tools.
import { evidence, findRace } from './whatif' // The code under test.

let db: Database // The tiny database.
beforeAll(async () => { // Build it once.
  db = new (await initSqlJs()).Database() // Empty.
  db.run(`create table races(race_id, season, round, grand_prix, circuit, country, date); -- the races
    create table results(race_id, season, round, grand_prix, driver, driver_name, team, car_number, grid, position, points, laps, status); -- the official results
    create table driver_standings(season, position, driver, driver_name, team, points, wins); -- the championship
    create table laps(race_id, driver, lap, lap_time, compound, tyre_age, is_clean, is_pit_in, race_time, position); -- every lap
    create table track_status(race_id, status, seconds, start_lap, end_lap); -- safety cars and red flags
    create table overtake_odds(min_edge, max_edge, fresh, chances, passes); -- how often a close car gets past
    insert into races values (1, 2021, 1, 'São Paulo Grand Prix', 'Interlagos', 'Brazil', '2021-01-01'); -- a name with an accent, on purpose
    insert into results values (1, 2021, 1, 'x', 'BOB', 'Bob Pérez', 'B', 2, 2, 1, 26, 12, 'Finished'), (1, 2021, 1, 'x', 'ANN', 'Ann Lee', 'A', 1, 1, 2, 18, 12, 'Finished'), (1, 2021, 1, 'x', 'CAT', 'Cat Ray', 'C', 3, 3, 3, 15, 11, '+1 Lap'); -- Bob wins, Ann is second, Cat third
    insert into driver_standings values (2021, null, 'ZED', 'Zed Null', 'Z', 0, 0), (2021, 1, 'BOB', 'Bob Pérez', 'B', 106, 3), (2021, 2, 'ANN', 'Ann Lee', 'A', 98, 4), (2021, 3, 'CAT', 'Cat Ray', 'C', 15, 0); -- Bob is champion; Zed has no place
    insert into track_status values (1, 'SC', 300, 9, 11); -- a safety car from lap 9 to lap 11
    insert into overtake_odds values (-3, 3, 0, 100, 10), (10, 99, 1, 100, 60);`) // Bob's 26 points include one for the fastest lap; Zed has no place in the championship.
  db.run(`insert into races values (2, 2020, 1, 'Test Grand Prix', 'Test', 'Test', '2020-01-01'); -- A second race, two years of data.
    insert into results values (2, 2020, 1, 'x', 'BOB', 'Bob Pérez', 'B', 2, 2, 1, 25, 10, 'Finished'), (2, 2020, 1, 'x', 'ANN', 'Ann Lee', 'A', 1, 1, null, 0, 6, 'Engine')`) // A second race: Ann leads by 20 s without a stop, then breaks down.
  for (let lap = 1; lap <= 10; lap++) for (const [who, last, late] of [['ANN', 6, 0], ['BOB', 10, 20]] as const) if (lap <= last) // Bob has already stopped on lap 3.
    db.run('insert into laps values (2,?,?,90,?,?,1,?,?,?)', [who, lap, 'HARD', lap, who === 'BOB' && lap === 3 ? 1 : 0, lap * 90 + late, late ? 2 : 1]) // Bob stops on lap 3.
  for (let lap = 1; lap <= 12; lap++) { // Ann is 10 s ahead until lap 8, then the field closes up.
    const gap = lap <= 8 ? 10 : lap === 12 ? -2 : lap === 11 ? 0.5 : 5, clean = lap <= 8 || lap === 12 ? 1 : 0 // Bob passes on lap 12.
    db.run('insert into laps values (1,?,?,90,?,?,?,?,?,?)', ['ANN', lap, 'HARD', lap + 9, clean, 0, lap * 90, lap === 12 ? 2 : 1]) // Ann never stops.
    db.run('insert into laps values (1,?,?,90,?,?,?,?,?,?)', ['BOB', lap, lap > 9 ? 'SOFT' : 'HARD', lap > 9 ? lap - 9 : lap + 9, clean, lap === 9 ? 1 : 0, lap * 90 + gap, lap === 12 ? 1 : 2]) // Bob stops on lap 9.
    if (lap <= 11) db.run('insert into laps values (1,?,?,98,?,?,?,0,?,3)', ['CAT', lap, 'HARD', lap, clean, lap === 9 ? 902 : lap * 98]) // Cat is a lap down: ends lap 9 between Ann (900 s) and Bob (905 s) on their lap 10.
  }
})
const about = (drivers: string[], lap = 0) => evidence(db, { season: 2021, race: 'Sao Paulo Grand Prix', drivers, lap, searches: [] }).facts.join('\n') // All facts as one text.

describe('what-if evidence', () => { // Group of tests.
  it('finds a race and a driver without the accents', () => { // Test: names typed without accents.
    expect(findRace(db, 2021, 'interlagos')?.race_id).toBe(1) // By circuit.
    expect(findRace(db, 2020, 'interlagos')).toBeUndefined() // Not that year.
    expect(about(['Ann Lee', 'Perez'])).toContain('Bob Pérez started 2nd') // Perez = Pérez.
    expect(about(['Max Nobody'])).toContain('Max Nobody did not take part in this race.') // Said plainly.
  })
  it('works out gap, laps left, traffic and the order under the safety car', () => { // Test: the main facts.
    const facts = about(['Ann Lee', 'Bob Pérez'], 9) // Around Bob's stop.
    expect(facts).toContain('At the end of lap 8 Ann Lee was 10 s ahead of Bob Pérez, with 4 laps to go.') // Gap and laps left.
    expect(facts).toContain('1 lapped car ran between Ann Lee and Bob Pérez: Cat Ray.') // Cars between the two.
    expect(facts).toContain('If the race had ended at the end of lap 11, the order was: 1. Ann Lee, 2. Bob Pérez') // The order without a restart.
  })
  it('compares the odds with and without the stop', () => { // Test: the tyres with and without the stop.
    const facts = about(['Ann Lee', 'Bob Pérez'], 9) // The same moment.
    expect(facts).toContain('got past within one lap 60% of the time (60 of 100 cases since 2018)') // Tyres 18 laps fresher.
    expect(facts).toContain('Without the stop on lap 9, Bob Pérez would have restarted on hard tyres 20 laps old. Odds then: the car behind gets past within one lap 10%') // Same age as Ann's.
  })
  it('does not trust a lead when the leader still had to stop', () => { // Test: a lead that is not real.
    const facts = evidence(db, { season: 2020, race: 'Test', drivers: ['Ann Lee', 'Bob Pérez'], lap: 6, searches: [] }).facts.join('\n') // Ann's breakdown.
    expect(facts).toContain('Careful: Ann Lee had made 0 stops by then and Bob Pérez 1 stop, so Ann Lee still had to stop.') // It warns about the stop still to come.
    expect(facts).not.toContain('Estimate:') // No forecast from a gap that is not real.
  })
  it('moves the points of everyone in between, without the fastest lap point, and settles ties by wins', () => { // Test: the championship with another result.
    const facts = about(['Ann Lee', 'Bob Pérez']) // 1st and 2nd.
    expect(facts).toContain('Final 2021 championship: 1. Bob Pérez 106 points (3 wins)') // Not Zed, who has no place.
    expect(facts).toContain('Ann Lee needed to finish 1st here to be the 2021 champion') // 98 - 18 + 26 = 106, Bob 106 - 26 + 18 = 98.
    expect(facts).toContain('Bob Pérez needed to finish 1st here to be the 2021 champion') // What Bob needed.
  })
})
