"""
WHAT: makes web/public/data/ask.db.gz, the small SQLite database behind the website's Ask page (races only).
WHY: on the public site Gemini only writes the SQL; the visitor's own browser runs it on this file, so no database server is needed.
     Results and points are the OFFICIAL ones (Jolpica). Our own fct_position is the order on the road, which misses later
     penalties: Russell crossed the line first at Spa 2024 but was disqualified, so Hamilton won.
USED BY: cli.py (`hammer askdb`, and `hammer update`), tests/test_askdb.py. Read by web/src/lib/askdb.worker.ts.
SAFE TO CHANGE: adding a column. CAREFUL: also describe it in web/worker/prompt.ts, or Gemini will not know it exists.
"""

import gzip  # Makes the file small enough to download.
import json  # Reads Jolpica's answers.
import sqlite3  # Writes the database file.
import tempfile  # A place for the unzipped file.
import time  # Waits between requests.
from pathlib import Path  # File paths.

import httpx  # Downloads the official results.

from hammer.api.export import EXPORT_DIR  # The website's data folder.
from hammer.api.queries import official_place  # A car's official finishing place.
from hammer.config import BRONZE_DIR  # Where raw data lives.

API = "https://api.jolpi.ca/ergast/f1"  # Jolpica: free, CC BY-NC-SA 4.0, at most 500 requests an hour.
RAW = BRONZE_DIR / "official"  # One saved file per season.
PAGE = 100  # Rows per request (their maximum).

SCHEMA = """  -- The empty tables. int, real and text are SQLite's types.
create table races(race_id integer primary key, season int, round int, grand_prix text, circuit text, country text, date text);  -- one row per race
create table results(race_id int, season int, round int, grand_prix text, driver text, driver_name text, team text, car_number int,  -- one row per car per race: the official result
                     grid int, position int, points real, laps int, status text);  -- grid 0 = started from the pit lane
create table driver_standings(season int, position int, driver text, driver_name text, team text, points real, wins int);  -- the drivers' championship of each season
create table team_standings(season int, position int, team text, points real, wins int);  -- the teams' championship of each season
create table laps(race_id int, driver text, lap int, lap_time real, sector_1 real, sector_2 real, sector_3 real, compound text,  -- one row per driver per lap
                  tyre_age int, is_clean int, is_pit_in int, race_time real, position int, primary key(race_id, driver, lap)) without rowid;  -- without rowid = smaller file, because the key already finds the row
create table stints(race_id int, driver text, stint int, compound text, first_lap int, last_lap int, laps int);  -- one row per set of tyres
create table weather(race_id int, air_temp real, track_temp real, rain int);  -- one row per race: averages, and rain as 0 or 1
create table track_status(race_id int, status text, seconds real, start_lap int, end_lap int);  -- safety cars, virtual safety cars and red flags
create table overtake_odds(min_edge int, max_edge int, fresh int, chances int, passes int);  -- how often a close car got past, by how much fresher its tyres were
"""


def get(path: str, offset: int = 0) -> dict:  # One request to Jolpica.
    for _ in range(5):  # A few tries.
        r = httpx.get(f"{API}/{path}.json", params={"limit": PAGE, "offset": offset}, timeout=60, headers={"User-Agent": "hammer-time"})  # Ask.
        time.sleep(1)  # Be polite: one request a second.
        if r.status_code != 429:  # 429 = "slow down".
            break  # Any other answer: carry on.
        time.sleep(int(r.headers.get("Retry-After", 30)))  # Wait as long as they ask, then try again.
    r.raise_for_status()  # Stop on an error page.
    return r.json()["MRData"]  # The useful part.


def official(season: int, refresh: bool = False) -> dict:  # One season's results and final tables, downloaded once.
    path = RAW / f"{season}.json"  # Where it is kept.
    if path.exists() and not refresh:  # Downloaded before.
        return json.loads(path.read_text(encoding="utf-8"))  # Use it.
    races, offset, total = {}, 0, 1  # Races by round; where we are; how many rows there are.
    while offset < total:  # Page by page.
        page = get(f"{season}/results", offset)  # Up to 100 cars.
        for race in page["RaceTable"]["Races"]:  # A race can be split over two pages...
            races.setdefault(race["round"], {**race, "Results": []})["Results"] += race["Results"]  # ...so join its parts.
        total, offset = int(page["total"]), offset + PAGE  # Next page.
    lists = {k: get(f"{season}/{k}standings")["StandingsTable"]["StandingsLists"] for k in ("driver", "constructor")}  # The two championship tables.
    data = {"races": list(races.values()), "drivers": lists["driver"][0]["DriverStandings"], "teams": lists["constructor"][0]["ConstructorStandings"]}  # Together.
    path.parent.mkdir(parents=True, exist_ok=True)  # Make the folder.
    path.write_text(json.dumps(data), encoding="utf-8")  # Keep it.
    return data  # Hand it back.


def lap_times(season: int, rnd: int) -> dict[tuple[int, int], float]:  # (car, lap) -> official lap time in seconds, for one race. Only used where our own source has a hole.
    path = RAW / f"laps-{season}-{rnd}.json"  # Where it is kept.
    if not path.exists():  # Not downloaded before.
        race = next(r for r in official(season)["races"] if int(r["round"]) == rnd)  # This race...
        cars = {x["Driver"]["driverId"]: int(x["number"]) for x in race["Results"]}  # ...and who drove which car.
        found, offset, total = [], 0, 1  # The laps; where we are; how many there are.
        while offset < total:  # Page by page.
            page = get(f"{season}/{rnd}/laps", offset)  # Up to 100 lap times.
            for lap in page["RaceTable"]["Races"][0]["Laps"]:  # Every lap on this page.
                for x in lap["Timings"]:  # Every car.
                    minutes, seconds = x["time"].split(":")  # "1:31.453".
                    found.append([cars[x["driverId"]], int(lap["number"]), round(int(minutes) * 60 + float(seconds), 3)])  # In seconds.
            total, offset = int(page["total"]), offset + PAGE  # Next page.
        path.parent.mkdir(parents=True, exist_ok=True)  # Make the folder.
        path.write_text(json.dumps(found), encoding="utf-8")  # Keep it.
    return {(car, lap): took for car, lap, took in json.loads(path.read_text(encoding="utf-8"))}  # Easy to look up.


def code(driver: dict) -> str:  # A driver's three letters: VER.
    if (driver["givenName"], driver["familyName"]) == ("Giorgio", "Pantano"):  # In 2004 he raced against Olivier Panis, and both are PAN.
        return "GPA"  # The only two drivers since 2000 who share a code in one race.
    return driver.get("code") or driver["familyName"][:3].upper()  # A few old drivers have none: use their surname.


def name(driver: dict) -> str:  # Max Verstappen.
    return f"{driver['givenName']} {driver['familyName']}"


def number(text) -> int | None:  # "3" -> 3; "R" (retired) or nothing -> None.
    return int(text) if text and str(text).isdigit() else None


def build(con, out: Path = EXPORT_DIR / "ask.db.gz", load=official) -> dict:  # Writes the file; returns the row counts. Tests pass their own `load`.
    races = con.execute("""select s.session_key, s.season, s.round, e.meeting_name, s.circuit_short_name, s.country_name, strftime(s.date_start, '%Y-%m-%d')
                           from dim_session s join dim_event e using (meeting_key) where s.session = 'R' order by s.date_start""").fetchall()  # Every race we have.
    ids = {(r[1], r[2]): r for r in races}  # (season, round) -> race.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:  # Removed afterwards. Ignoring clean-up errors keeps the real error visible on Windows.
        path = Path(folder) / "ask.db"  # The unzipped database.
        db = sqlite3.connect(path)  # Make it.
        db.executescript(SCHEMA)  # Its empty tables.

        def fill(table: str, rows: list) -> None:  # Adds rows to one table.
            if rows:  # Nothing to add otherwise.
                db.executemany(f"insert into {table} values ({','.join('?' * len(rows[0]))})", rows)  # One ? per column.

        fill("races", races)  # The race list.
        who, length = {}, {}  # (race, car number) -> driver code; race -> official number of laps.
        for season in sorted({r[1] for r in races}):  # Each season.
            data = load(season)  # Its official results.
            for race in data["races"]:  # Each race.
                ours = ids.get((season, int(race["round"])))  # The same race in our data.
                if not ours:  # We have no laps of it: still keep its result, under an id of its own (minus season and round).
                    ours = (-(season * 100 + int(race["round"])), season, int(race["round"]), race["raceName"], race["Circuit"]["circuitName"],  # Id, season, round, names...
                            race["Circuit"]["Location"]["country"], race["date"])  # So "how many wins" counts every race.
                    fill("races", [ours])  # Add it to the race list.
                rows = [(ours[0], season, ours[2], ours[3], code(x["Driver"]), name(x["Driver"]), x["Constructor"]["name"], number(x["number"]), number(x["grid"]),  # Race, driver, team and grid place...
                         official_place(x), float(x["points"]), number(x["laps"]), x["status"]) for x in race["Results"]]  # One row per car.
                fill("results", rows)  # Save them.
                length[ours[0]] = max(r[11] for r in rows)  # The winner's laps.
                who.update({(r[0], r[7]): r[4] for r in rows})  # Who drove which car.
            fill("driver_standings", [(season, number(x.get("position")), code(x["Driver"]), name(x["Driver"]), x["Constructors"][-1]["name"] if x["Constructors"] else None,  # Each driver's place and names...
                                       float(x["points"]), int(x["wins"])) for x in data["drivers"]])  # The drivers' championship (with the last team of the year).
            fill("team_standings", [(season, number(x.get("position")), x["Constructor"]["name"], float(x["points"]), int(x["wins"])) for x in data["teams"]])  # The teams' championship.

        def cars(sql: str) -> list:  # Runs a query that starts with (race, car number) and swaps the number for the driver's code.
            return [(k, who[k, n], *rest) for k, n, *rest in con.execute(sql).fetchall() if (k, n) in who]  # A car that is not in the official results is left out.

        con.execute("""create or replace temp table line as  -- Every time a car crossed the line, on one clock per race.
                       select session_key, driver_number, lap_number, tyre_age_laps, is_clean, is_pit_in_lap, is_pit_out_lap, season,  -- the columns the queries below need
                              epoch(lap_end) - min(epoch(lap_start)) over (partition by session_key) as t,  -- seconds since the start
                              case when lap_end is not null then rank() over (partition by session_key, lap_number order by lap_end nulls last) end as place  -- order on the road
                       from fct_lap where session = 'R'""")  # Used by the next three tables.

        fill("laps", [r for r in cars("""select l.session_key, l.driver_number, l.lap_number, round(lap_duration, 3), round(duration_sector_1, 3), round(duration_sector_2, 3),  -- who, which lap, and its times
                             round(duration_sector_3, 3), nullif(compound, 'UNKNOWN'), l.tyre_age_laps, l.is_clean::int, l.is_pit_in_lap::int, round(t, 1), place  -- tyres, flags, race clock and place on the road
                             from fct_lap l join line using (session_key, driver_number, lap_number) where l.session = 'R' order by 1, 2, 3""") if r[2] <= length[r[0]] or r[3]])  # Every race lap. Some races also hold the slow lap back to the pits, without a time: left out.
        fill("stints", cars("""select session_key, driver_number, stint_number, nullif(compound, 'UNKNOWN'), lap_start, lap_end, stint_laps  -- unknown tyres become empty
                               from fct_stint where session = 'R' order by all"""))  # Every tyre stint.
        fill("weather", con.execute("""select session_key, round(avg(air_temperature), 1), round(avg(nullif(track_temperature, 0)), 1), max(rainfall > 0)::int  -- one line of averages per race
                                       from fct_weather join dim_session s using (session_key) where s.session = 'R' group by 1 order by 1""").fetchall())  # One row per race; 0 degrees track = broken sensor.
        fill("track_status", [r for r in con.execute("""with lead as (select session_key, lap_number, min(t) as t from line where t is not null group by all),  -- when the leader ended each lap
                                                 start as (select session_key, min(epoch(lap_start)) as t0 from fct_lap where session = 'R' group by all)  -- when each race began, in seconds
                                            select f.session_key, status, round(duration_s),  -- the lap the leader was on when it began and ended
                                                   (select count(*) + 1 from lead where lead.session_key = f.session_key and lead.t <= epoch(period_start) - t0),  -- lap when it began: laps the leader had finished by then, plus one
                                                   (select least(count(*) + 1, (select max(lap_number) from lead m where m.session_key = f.session_key))  -- lap when it ended, never past the last lap
                                                    from lead where lead.session_key = f.session_key and lead.t <= epoch(period_end) - t0)  -- counted the same way
                                            from fct_track_status f join start using (session_key)  -- one row per interruption
                                            where sector is null and status in ('SC', 'VSC', 'RED') order by f.session_key, period_start""").fetchall() if r[3] <= length.get(r[0], r[3])])  # Safety cars and red flags; not the ones after the finish.
        fill("overtake_odds", con.execute("""with pair as (  -- Two cars less than a second apart at the end of a lap.
                                                 select b.session_key, b.lap_number, a.driver_number as ahead, b.driver_number as behind, a.tyre_age_laps - b.tyre_age_laps as edge, b.tyre_age_laps <= 8 as fresh  -- edge = how many laps fresher the tyres of the car behind are
                                                 from line a join line b on b.session_key = a.session_key and b.lap_number = a.lap_number and b.place = a.place + 1  -- b is the car right behind a
                                                 where a.season >= 2018 and b.t - a.t < 1 and not coalesce(a.is_pit_in_lap, false) and not coalesce(b.is_pit_in_lap, false))  -- under one second apart, and neither goes into the pits
                                             select case when edge >= 10 then 10 when edge >= 4 then 4 when edge > -4 then -3 else -99 end as low,  -- how many laps fresher the car behind is
                                                    case when edge >= 10 then 99 when edge >= 4 then 9 when edge > -4 then 3 else -4 end, fresh::int, count(*), count(*) filter (where y.t < x.t)  -- one racing lap later: is the car behind now in front?
                                             from pair join line x on x.session_key = pair.session_key and x.driver_number = ahead and x.lap_number = pair.lap_number + 1 and x.is_clean  -- x = the car in front, one lap later
                                             join line y on y.session_key = pair.session_key and y.driver_number = behind and y.lap_number = pair.lap_number + 1 and y.is_clean  -- y = the car behind, one lap later; both on a normal racing lap
                                             where edge is not null group by all order by 1, 3""").fetchall())  # How often a close car gets past in one lap, by how much fresher its tyres are.
        db.commit()  # Save.
        counts = {t: db.execute(f"select count(*) from {t}").fetchone()[0] for (t,) in db.execute("select name from sqlite_master where type = 'table'").fetchall()}  # Rows per table.
        db.execute("vacuum")  # Pack it tightly.
        db.close()  # Let go of the file (Windows cannot delete an open one).
        out.parent.mkdir(parents=True, exist_ok=True)  # Make the folder.
        out.write_bytes(gzip.compress(path.read_bytes(), mtime=0))  # Zip it; mtime=0: same data -> identical bytes.
    return {**counts, "megabytes": round(out.stat().st_size / 1e6, 1)}  # Summary.
