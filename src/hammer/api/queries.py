"""
WHAT: every read the API and the exporter make on the gold tables. Each function takes a DuckDB connection and returns
      plain Python lists/dicts that can be turned into JSON.
WHY: the API (app.py) and the exporter (export.py) call the SAME functions, so the local API and the public static
     site can never disagree (ARCHITECTURE section 8).
USED BY: api/app.py, api/export.py, api/replay.py, tests/test_api.py.
SAFE TO CHANGE: the SQL inside a function, or add a new function. Keep the return values JSON-friendly
                (numbers, strings, None, lists, dicts), because rows() is the only place that converts types.
"""

import json  # Reads the saved Phase 6 report.
import math  # math.isnan spots "not a number" floats, which JSON cannot store.
from datetime import date, datetime  # Date and time types that JSON cannot store directly.
from decimal import Decimal  # Exact decimal numbers (DuckDB returns them for some sums); JSON cannot store them.
from pathlib import Path  # File paths.

import duckdb  # The database that holds the gold tables.

from hammer.api import clock, moments  # Repairs small holes in the lap times; finds the key moments.
from hammer.config import BRONZE_DIR, LAKE_DIR, RESULTS_DIR, WAREHOUSE_FILE  # Where the official results, the Phase 6 report and the gold database live.

MIN_PACE_LAPS = 10  # CHANGE ME: a driver needs at least this many clean laps in a race to get a season-pace value (Phase 17).
BATTLE_GAP_S = 1.0  # CHANGE ME: two cars count as "in a battle" on a lap when they cross the line less than this many seconds apart.


def connect(path=WAREHOUSE_FILE) -> duckdb.DuckDBPyConnection:  # Opens the gold database.
    return duckdb.connect(str(path), read_only=True)  # read_only: the API can never change data, and dbt can still read it.


def clean(value):  # Turns one database value into something JSON can hold.
    if isinstance(value, float) and math.isnan(value):  # NaN ("not a number") is not valid JSON.
        return None  # So it becomes null.
    if isinstance(value, Decimal):  # Exact decimals...
        return float(value)  # ...become ordinary numbers.
    if isinstance(value, (datetime, date)):  # Dates and times...
        return value.isoformat()  # ...become text like "2026-10-04T08:33:00+00:00".
    return value  # Numbers, text, True/False and None pass through unchanged.


def rows(con, sql: str, params: list | None = None) -> list[dict]:  # Runs SQL and returns a list of {column: value} dicts.
    cur = con.execute(sql, params or [])  # params fill the ? marks safely (never paste user input into SQL text).
    cols = [d[0] for d in cur.description]  # The column names of the result.
    return [{c: clean(v) for c, v in zip(cols, r, strict=True)} for r in cur.fetchall()]  # One dict per row, every value cleaned.


def session_exists(con, session_key: int) -> bool:  # True if this session is in the gold tables.
    return bool(rows(con, "select 1 as ok from dim_session where session_key = ?", [session_key]))  # Empty list = not found.


def seasons(con) -> list[int]:  # GET /seasons: every season we have data for.
    return [r["season"] for r in rows(con, "select distinct season from dim_session order by season")]  # Oldest first.


def events(con, season: int) -> list[dict]:  # GET /seasons/{y}/events: the calendar of one season, with its sessions.
    evs = rows(con, """select meeting_key, round, meeting_name, circuit_short_name, country_name, location,  -- name and place of each weekend
                              cast(date_start as date) as date  -- the day without the time
                       from dim_event where season = ? order by round""", [season])  # One row per race weekend.
    sess = rows(con, """select meeting_key, session_key, session, session_name  -- every session with its weekend
                        from dim_session where season = ? order by date_start""", [season])  # Every session of the season.
    road = {r["session_key"]: r["driver_number"] for r in rows(con, """select session_key, driver_number  -- race and winning car
                                           from (select session_key, driver_number, arg_max(position, changed_at) as finish from fct_position group by all)  -- arg_max = the last position of each car
                                           where finish = 1""")}  # The car that crossed the line first, in every race.
    first = {rnd: car for (rnd, car), r in official_places(season).items() if r["position"] == 1}  # The official winner of each round.
    cars = {r["driver_number"]: r for r in rows(con, "select driver_number, name_acronym, team_colour from dim_driver where season = ?", [season])}  # Their codes and colours.
    won = {}  # Winner and race length per weekend.
    for r in rows(con, """select s.meeting_key, s.session_key, s.round  -- only the races, not qualifying or sprints
                          from dim_session s where s.season = ? and s.session = 'R'""", [season]):  # Each race of the season.
        d = cars.get(first.get(r["round"], road.get(r["session_key"])), {})  # The official winner; the first car home until the official result is in.
        won[r["meeting_key"]] = {"winner": d.get("name_acronym"), "winner_colour": d.get("team_colour"), "race_laps": race_length(con, r["session_key"], season, r["round"])}  # Winner's code and colour, and the number of laps.
    for ev in evs:  # Attach each weekend's sessions to it.
        ev["sessions"] = [{k: s[k] for k in ("session_key", "session", "session_name")}  # Only the useful fields.
                          for s in sess if s["meeting_key"] == ev["meeting_key"]]  # Sessions of this weekend only.
        w = won.get(ev["meeting_key"], {})  # This weekend's winner, if its race is in the data.
        ev.update(winner=w.get("winner"), winner_colour=w.get("winner_colour"), race_laps=w.get("race_laps"))  # Empty when unknown.
    return [ev for ev in evs if ev["sessions"]]  # Drop weekends with no data (the locked races were never downloaded).


def official_place(x: dict) -> int | None:  # One line of an official result -> the finishing place; None = retired, or disqualified (the source still numbers some of those).
    return int(x["positionText"]) if x["positionText"].isdigit() and x["status"] != "Disqualified" else None  # "3" -> 3; a letter such as "R" (retired) -> None.


def official_places(season: int, folder: Path = BRONZE_DIR / "official") -> dict:  # (round, car number) -> official result, from the files `hammer askdb` downloads.
    path = folder / f"{season}.json"  # Results after all penalties and disqualifications.
    if not path.exists():  # Never downloaded: the callers then use the order on the road.
        return {}  # Nothing known.
    return {(int(race["round"]), int(x["number"])): {"position": official_place(x), "status": x["status"], "grid": int(x["grid"]), "laps": int(x["laps"]),  # Place, status, grid and laps...
                                                     "name": f"{x['Driver']['givenName']} {x['Driver']['familyName']}", "team": x["Constructor"]["name"]}  # ...then the driver's full name and team.
            for race in json.loads(path.read_text(encoding="utf-8"))["races"] for x in race["Results"]}  # position None = retired or disqualified.


def race_length(con, session_key: int, season: int, rnd: int) -> int | None:  # How many laps the race had.
    official = [r["laps"] for (n, _), r in official_places(season).items() if n == rnd]  # What each car completed, officially.
    if official:  # Best source: our data also holds the slow lap back to the pits in some races.
        return max(official)  # The winner's laps.
    return rows(con, "select max(lap_number) as n from fct_lap where session_key = ? and lap_end is not null", [session_key])[0]["n"]  # Otherwise the last lap that was timed.


def race_sessions(con) -> list[int]:  # Every race session key; the exporter writes one folder per race.
    return [r["session_key"] for r in rows(con, "select session_key from dim_session where session = 'R' order by date_start")]  # Every race's session key, oldest first.


def race_names(con) -> dict:  # Race session key -> "2021 Abu Dhabi Grand Prix", for the page titles.
    return {str(k): f"{y} {n}" for k, y, n in con.execute("select s.session_key, s.season, e.meeting_name from dim_session s join dim_event e using (meeting_key) where s.session = 'R' order by 1").fetchall()}  # Text keys, as JSON needs.


def is_full(con, session_key: int) -> bool:  # True if the race has car telemetry. False = lap times only (2000-2017 and three later races), so the website hides the pages that need more.
    return bool(rows(con, "select 1 as ok from dim_session where session_key = ? and track_length_m is not null", [session_key]))  # Track length is measured from telemetry.


def laps(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/laps: the lap table of one session.
    return rows(con, """select l.driver_number, d.name_acronym as driver, l.lap_number, l.lap_duration,  -- who, which lap, and the lap time
                               l.duration_sector_1 as s1, l.duration_sector_2 as s2, l.duration_sector_3 as s3,  -- the three sector times
                               l.compound, l.tyre_age_laps, l.is_pit_out_lap, l.is_pit_in_lap, l.is_clean  -- tyres, pit laps and whether it was a normal racing lap
                        from fct_lap l  -- one row per car per lap
                        left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number  -- adds the driver's code
                        where l.session_key = ? order by l.driver_number, l.lap_number""", [session_key])  # Sorted so output is stable.


def fastest_lap(con, session_key: int, driver: str) -> int | None:  # The driver's fastest clean lap number, used by compare().
    r = rows(con, """select l.lap_number from fct_lap l  -- the laps of this race
                     join dim_driver d on d.season = l.season and d.driver_number = l.driver_number  -- adds the driver's code
                     where l.session_key = ? and d.name_acronym = ? and l.is_clean  -- one driver, clean laps only
                     order by l.lap_duration limit 1""", [session_key, driver.upper()])  # Shortest clean lap first.
    return r[0]["lap_number"] if r else None  # None if the driver has no clean lap.


def compare(con, session_key: int, d1: str, d2: str, lap: int | None = None) -> dict:  # GET /sessions/{id}/compare.
    out = {"session_key": session_key, "traces": []}  # One trace per driver.
    for drv in (d1, d2):  # The two drivers, e.g. VER and NOR.
        lap_no = lap if lap is not None else fastest_lap(con, session_key, drv)  # The asked lap, or the fastest clean one.
        trace = telemetry(con, session_key, drv.upper(), lap_no, gear=True)  # Every 10 m of that lap, with gear.
        out["traces"].append({"driver": drv.upper(), "lap_number": lap_no, "points": trace})  # Aligned by distance_m.
    return out  # Both traces share the same 10 m distance grid, so they line up.


def telemetry(con, session_key: int, driver: str, lap: int, gear: bool = False) -> list[dict]:  # One lap's trace, a point every 10 m.
    cols = "t.distance_m, t.speed, t.throttle, t.brake" + (", t.n_gear" if gear else "")  # Gear only when asked (keeps export files small).
    return rows(con, f"""select {cols}  -- the chosen telemetry columns
                         from fct_telemetry_dist t  -- one row per 10 metres
                         join dim_session s on s.session_key = t.session_key  -- gives us the season...
                         join dim_driver d on d.season = s.season and d.driver_number = t.driver_number  -- ...which finds the driver's name
                         where t.session_key = ? and d.name_acronym = ? and t.lap_number = ?  -- one lap of one driver
                         order by t.distance_m""", [session_key, driver, lap])  # Values go in as ? parameters.


def fastest_laps(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/fastest-laps: every driver's best clean lap trace.
    best = rows(con, """select d.name_acronym as driver, l.lap_number, l.lap_duration as lap_time  -- who, which lap, how fast
                        from fct_lap l  -- every lap of the race
                        join dim_driver d on d.season = l.season and d.driver_number = l.driver_number  -- adds the driver's code
                        where l.session_key = ? and l.is_clean  -- clean laps only
                        qualify row_number() over (partition by l.driver_number order by l.lap_duration, l.lap_number) = 1  -- keep each driver's fastest lap
                        order by l.lap_duration, d.name_acronym""", [session_key])  # One row per driver (shortest clean lap), fastest first.
    for b in best:  # Add each driver's speed trace (one point every 10 m).
        b["points"] = telemetry(con, session_key, b["driver"], b["lap_number"])  # Gear left out to keep files small.
    return best  # The website picks any two of these and draws the gap between them.


EXIT_M = 100  # CHANGE ME: "exit speed" = speed this many metres after the corner's slowest point (a multiple of 10).


def corners(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/corners: each driver's typical corner numbers.
    return rows(con, f"""select c.driver_number, d.name_acronym as driver, c.corner, any_value(c.corner_distance_m) as corner_distance_m,  -- driver, corner and where it is
                               round(median(c.min_speed_kmh), 1) as min_speed_kmh, median(c.brake_start_m) as brake_start_m,  -- typical slowest speed and braking point
                               median(c.full_throttle_m) as full_throttle_m,  -- typical point of full throttle again
                               round(median(t.speed), 1) as exit_speed_kmh,  -- Phase 11: speed {EXIT_M} m after the corner
                               any_value(s.track_length_m) as track_length_m,  -- Phase 11: lap length, to place corners on the map
                               count(*) as laps  -- how many laps the medians use
                        from fct_corner c  -- one row per car, lap and corner
                        join dim_session s on s.session_key = c.session_key  -- gives us the season...
                        left join dim_driver d on d.season = s.season and d.driver_number = c.driver_number  -- ...which finds the driver's name
                        left join fct_telemetry_dist t on t.session_key = c.session_key and t.driver_number = c.driver_number  -- the telemetry reading at the corner
                             and t.lap_number = c.lap_number and t.distance_m = c.corner_distance_m + {EXIT_M}  -- same lap, 100 m later
                        where c.session_key = ? group by all order by c.driver_number, c.corner""", [session_key])  # Median over laps.


def ideal_lap(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/ideal-lap: best sectors added up vs best real lap.
    return rows(con, """select l.driver_number, any_value(d.name_acronym) as driver,  -- one row per driver
                               min(l.lap_duration) as best_lap,  -- their fastest lap
                               min(l.duration_sector_1) as best_s1, min(l.duration_sector_2) as best_s2, min(l.duration_sector_3) as best_s3,  -- their fastest time in each sector
                               round(min(l.duration_sector_1) + min(l.duration_sector_2) + min(l.duration_sector_3), 3) as ideal_lap,  -- the three best sectors added up
                               round(min(l.lap_duration) - (min(l.duration_sector_1) + min(l.duration_sector_2) + min(l.duration_sector_3)), 3) as time_lost  -- how much slower the real best lap was
                        from fct_lap l  -- from every lap
                        left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number  -- adds the driver's code
                        where l.session_key = ? and l.is_clean group by l.driver_number order by ideal_lap""", [session_key])  # Clean laps only.


def tyres(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/tyres: every stint (which tyre, which laps).
    return rows(con, """select t.driver_number, d.name_acronym as driver, t.stint_number, t.compound,  -- driver, stint and tyre
                               t.lap_start, t.lap_end, t.stint_laps, t.tyre_age_at_start  -- first and last lap, length, and age of the tyres at the start
                        from fct_stint t  -- one row per set of tyres
                        left join dim_driver d on d.season = t.season and d.driver_number = t.driver_number  -- adds the driver's code
                        where t.session_key = ? order by t.driver_number, t.stint_number""", [session_key])  # Stint by stint.


def battles(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/battles: laps where a car finished close behind another.
    return rows(con, f"""with crossed as (  -- When each car crossed the line at the end of each lap.
                            select l.lap_number, l.driver_number, epoch(l.lap_end) as t, l.season  -- when each car crossed the line
                            from fct_lap l where l.session_key = ? and l.lap_end is not null),  -- laps with an end time only
                         ordered as (  -- Crossing order on each lap = race order, so the car just ahead is the previous row.
                            select *, lag(driver_number) over w as ahead, t - lag(t) over w as gap_s  -- the car that crossed just before, and the gap to it
                            from crossed window w as (partition by lap_number order by t))  -- compared within the same lap, in order of time
                         select o.lap_number, o.driver_number, d1.name_acronym as driver,  -- the car behind
                                o.ahead as ahead_number, d2.name_acronym as ahead_driver, round(o.gap_s, 3) as gap_s  -- the car ahead and the gap in seconds
                         from ordered o  -- every crossing
                         left join dim_driver d1 on d1.season = o.season and d1.driver_number = o.driver_number  -- name of the car behind
                         left join dim_driver d2 on d2.season = o.season and d2.driver_number = o.ahead  -- name of the car ahead
                         where o.gap_s < {BATTLE_GAP_S} order by o.lap_number, o.t""", [session_key])  # Close pairs only.


def weather(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/weather: one row per minute.
    return rows(con, """select minute, air_temperature, track_temperature, humidity, pressure, rainfall, wind_speed, wind_direction,  -- the weather columns
                               round(epoch(minute) - ?) as t  -- seconds since the start of the race
                        from fct_weather where session_key = ? order by minute""", [race_start(con, session_key), session_key])  # Oldest first; t = seconds since the race start, the same clock as the replay timeline (Phase 16).


def anomalies(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/anomalies: unusual laps found by an Isolation Forest (Phase 18).
    from hammer.api.anomaly import flag_laps  # Imported here so the API starts fast; scikit-learn loads only when needed.
    laps = con.execute("""select l.driver_number, d.name_acronym as driver, l.lap_number, l.lap_duration,  -- driver, lap and lap time
                                 l.duration_sector_1 as s1, l.duration_sector_2 as s2, l.duration_sector_3 as s3,  -- the three sector times
                                 l.i1_speed, l.i2_speed, l.st_speed, l.compound, l.tyre_age_laps, l.under_yellow,  -- speeds at three points, tyres and yellow flags
                                 epoch(l.lap_start) - ? as t  -- seconds since the start of the race
                          from fct_lap l  -- every lap of the race
                          left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number  -- adds the driver's code
                          where l.session_key = ? and l.lap_number > 1 and not l.is_pit_in_lap and not l.is_pit_out_lap  -- no first lap and no pit laps
                                and not l.under_neutralisation and l.lap_duration is not null  -- no safety car, and a real lap time
                          order by l.driver_number, l.lap_number""", [race_start(con, session_key), session_key]).df()  # Racing laps only: no lap 1, pit or SC/VSC laps.
    return flag_laps(laps)  # The model does the rest.


def season_pace(con, season: int) -> list[dict]:  # GET /seasons/{y}/pace: every driver's race pace and finish place, race by race (Phase 17).
    out = rows(con, f"""with med as (  -- Each driver's median clean lap in each race.
                            select session_key, round, driver_number, any_value(team_name) as team_name,  -- each driver in each race
                                   median(lap_duration) as med, count(*) as laps  -- the typical lap and how many laps it uses
                            from fct_lap where season = ? and session = 'R' and is_clean  -- clean race laps of one season
                            group by session_key, round, driver_number having count(*) >= {MIN_PACE_LAPS}),  -- drivers with too few laps are left out
                         best as (select session_key, min(med) as best from med group by session_key),  -- The quickest driver's median.
                         fin as (  -- Each driver's last known place in the race = the finish place.
                            select session_key, driver_number, arg_max(position, changed_at) as finish  -- each driver's last position
                            from fct_position group by session_key, driver_number)  -- one row per car per race
                         select m.round, m.session_key, s.circuit_short_name as circuit, d.name_acronym as driver,  -- race and driver
                                m.team_name as team, d.team_colour as colour, round(100 * (m.med / b.best - 1), 3) as pace_pct,  -- team, colour, and per cent slower than the best
                                m.laps, f.finish, m.driver_number  -- laps, finishing place and car number
                         from med m join best b using (session_key)  -- compare each driver with the best of that race
                         join dim_session s on s.session_key = m.session_key  -- adds the circuit
                         left join dim_driver d on d.season = ? and d.driver_number = m.driver_number  -- adds the driver's code and colour
                         left join fin f on f.session_key = m.session_key and f.driver_number = m.driver_number  -- adds the finishing place
                         order by m.round, pace_pct, m.driver_number""", [season, season])  # pace_pct = % slower than the quickest driver that race (0 = quickest).
    places = official_places(season)  # After penalties.
    known = {rnd for rnd, _ in places}  # Rounds with an official result.
    for r in out:  # Use the official place where there is one.
        car = r.pop("driver_number")  # Only needed here.
        if r["round"] in known:  # The official result is in...
            r["finish"] = places.get((r["round"], car), {}).get("position")  # ...so use it (None = not classified).
    return out  # One row per driver per race.


def core_result(path=RESULTS_DIR / "phase6" / "report.json") -> dict:  # GET /results/core: the Phase 6 ML result.
    if not path.exists():  # The report was never built.
        return {}  # Empty.
    out = json.loads(path.read_text(encoding="utf-8"))  # The walk-forward report.
    locked = path.parent / "locked_test.json"  # The one-time score on the sealed 2026 races, next to it.
    if locked.exists():  # Opened (it is written once, on 2026-12-14).
        out["locked"] = json.loads(locked.read_text(encoding="utf-8"))  # Added under "locked" for the website.
    return out  # Both results in one answer.


def track(con, session_key: int, tracks_dir=LAKE_DIR / "tracks") -> dict:  # GET /sessions/{id}/track: the circuit outline.
    r = rows(con, "select circuit_short_name, season from dim_session where session_key = ?", [session_key])  # Which circuit and season.
    path = tracks_dir / f"{r[0]['circuit_short_name']}.json" if r else None  # Its outline file (api/track.py writes it).
    own = tracks_dir / f"{session_key}.json"  # Races before 2023 have their own: the track as it was that year.
    path = own if own.exists() else path  # Prefer that one.
    if not path or not path.exists():  # Not fetched yet.
        return {}  # Empty: the website draws an oval.
    out = json.loads(path.read_text(encoding="utf-8"))  # The outline.
    if r[0]["season"] not in out.pop("sector_seasons", []):  # The marshal sectors had other numbers that season.
        out.pop("sectors", None)  # Then the website prints the sector number instead of a wrong turn.
    return out  # Points, corners and sectors.


def missing_laps(con, session_key: int) -> dict[tuple[int, int], tuple[float, float]]:  # (car, lap) -> start and end (seconds since 1970) of laps our source lost. Three races have such holes; in Miami 2025 it is laps 2 to 24.
    laps = con.execute("select driver_number, lap_number, epoch(lap_start), season, round from fct_lap where session_key = ? and season >= 2023 order by 1, 2", [session_key]).fetchall()  # OpenF1 races only: the older sources are repaired in clean/history.py.
    cars: dict[int, dict[int, float | None]] = {}  # Car -> lap -> start.
    for car, lap, begin, _, _ in laps:  # Every lap.
        cars.setdefault(car, {})[lap] = begin  # Unknown starts stay None.
    if all(max(own) - min(own) + 1 == len(own) for own in cars.values()):  # No numbers missing.
        return {}  # Nothing to do.
    from httpx import HTTPError  # Any download problem.

    from hammer.api import askdb  # The official results. Imported here because askdb itself imports this file.

    try:  # The official lap times fill the hole.
        took = askdb.lap_times(laps[0][3], laps[0][4])  # Downloaded once.
    except (HTTPError, OSError):  # No connection.
        return {}  # Then the hole stays.
    out = {}  # What we work out.
    for car, own in cars.items():  # Car by car.
        for lap in range(max(own) - 1, 0, -1):  # Backwards from its last lap.
            after = own.get(lap + 1)  # When the next lap began.
            if own.get(lap) is None and after is not None and (car, lap) in took:  # A lost lap between two known things.
                before = own.get(lap - 1)  # When the lap before it began, if we know.
                own[lap] = before + took[car, lap - 1] if before is not None and (car, lap - 1) in took else after - took[car, lap]  # Best: where the lap before it ended (the next one may be the slow lap back to the pits). Otherwise one lap time before the next.
                out[car, lap] = (own[lap], own[lap] + took[car, lap])  # Keep it.
    return out  # Only the lost laps.


def race_start(con, session_key: int) -> float | None:  # When the race began, in seconds since 1970. Every "t" in the race files counts from here.
    first = rows(con, """select min(case when next_start < lap_start then epoch(next_start) - lap_duration else epoch(lap_start) end) as t0  -- a lap dated after the next one: count back from that (see clock.py)
                        from (select lap_start, lap_duration, lead(lap_start) over (partition by driver_number order by lap_number) as next_start  -- each lap and when the next began
                              from fct_lap where session_key = ?)""", [session_key])[0]["t0"]  # The earliest start we know.
    return min([first, *(begin for begin, _ in missing_laps(con, session_key).values())]) if first is not None else None  # Or the start of a lap we had to fill in.


def replay_timeline(con, session_key: int) -> dict:  # The raw inputs of a race replay; replay.py turns them into frames.
    start = race_start(con, session_key)  # Race start.
    if start is None:  # No timed laps at all.
        return {"session_key": session_key, "full": False, "feed": False, "splits": None, "result": None, "moments": [], "laps": [], "positions": [], "status": [], "yellow": [], "events": []}  # Nothing to play.
    season, rnd, title = con.execute("select s.season, s.round, e.meeting_name from dim_session s left join dim_event e using (meeting_key) where s.session_key = ?", [session_key]).fetchone()  # Which race, and its name.
    feed = season >= 2023  # Since 2023 OpenF1 reports every change of place as it happens. Older sources only give the order at the end of each lap.
    crew = dict(con.execute("select driver_number, full_name from dim_driver where season = ?", [season]).fetchall())  # Car number -> driver.
    ours = {name: n for n, name in crew.items()}  # Driver -> our car number. Before 2014 two drivers could share a car, so those are matched by name.
    found = {n if season >= 2014 else ours.get(x["name"]): x for (r, n), x in official_places(season).items() if r == rnd}  # The official result of every car.
    lap_rows = rows(con, """select l.driver_number, d.name_acronym as driver, l.lap_number,  -- driver and lap
                                   epoch(l.lap_start) - ? as t_start,  -- start of the lap, in seconds since the race began
                                   coalesce(epoch(l.lap_end), epoch(l.lap_start) + l.lap_duration) - ? as t_end,  -- end of the lap; worked out from the lap time if it is missing
                                   l.lap_duration as duration, coalesce(l.duration_sector_1, l.lap_duration - l.duration_sector_2 - l.duration_sector_3) as s1, l.duration_sector_2 as s2,  -- lap and sector times; on lap 1 sector 1 is often missing, but it is what remains
                                   l.compound, d.team_colour  -- tyre and team colour
                            from fct_lap l  -- every lap
                            left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number  -- adds the driver's code and colour
                            where l.session_key = ?  -- this race
                            order by l.driver_number, l.lap_number""", [start, start, session_key])  # Times in seconds since the start.
    known = {(x["driver_number"], x["lap_number"]): x for x in lap_rows}  # Look up a lap.
    for (car, lap), (begin, end) in missing_laps(con, session_key).items():  # Put the lost laps back; the latest ones come first.
        after = known[car, lap + 1]  # The lap after it has the driver's code and colour.
        known[car, lap] = {**after, **known.get((car, lap), {"s1": None, "s2": None, "compound": None}), "lap_number": lap, "t_start": begin - start, "t_end": end - start, "duration": end - begin}  # No sector times.
    lap_rows = [known[k] for k in sorted(known)]  # By car and lap again.
    lap_rows = clock.repair(lap_rows, race_length(con, session_key, season, rnd), {n: x["laps"] for n, x in found.items()},  # Fill small holes in the lap clock.
                            {n: x["laps"] for n, x in found.items() if x["status"] in ("Finished", "Lapped") or x["status"].startswith("+")})  # "+1 Lap" = finished a lap down.
    lines = clock.splits(lap_rows)  # Where the timing lines are.
    for lap in lap_rows:  # Make the file small.
        del lap["duration"]  # The website does not need it.
        for name in ("t_start", "t_end", "s1", "s2"):  # Milliseconds are enough.
            lap[name] = None if lap[name] is None else round(lap[name], 3)  # Unknown stays unknown.
    result = [n for n, _ in sorted(((n, x["position"]) for n, x in found.items() if n is not None and x["position"]), key=lambda p: p[1])]  # The official order, after penalties.
    pos_rows = rows(con, """select driver_number, round(epoch(changed_at) - ?, 3) as t, position  -- each change of place, on the same clock
                            from fct_position where session_key = ? order by t, driver_number""", [start, session_key])  # Position changes.
    status_rows = rows(con, """select status, round(epoch(period_start) - ?, 3) as t_start, round(epoch(period_end) - ?, 3) as t_end,  -- track-wide flags with start and end
                                      round(epoch(called_in_at) - ?, 3) as t_in  -- when it was called in
                               from fct_track_status where session_key = ? and sector is null  -- no sector = the whole track
                               order by t_start""", [start, start, start, session_key])  # Track-wide flags only (SC, VSC, red), not one-sector yellows. t_in = its end was announced.
    yellow_rows = rows(con, """select sector, status = 'DOUBLE YELLOW' as double, round(epoch(period_start) - ?, 3) as t_start, round(epoch(period_end) - ?, 3) as t_end  -- which sector, double or not, start and end
                               from fct_track_status where session_key = ? and sector is not null  -- flags in one sector only
                               order by t_start, sector""", [start, start, session_key])  # Yellow flags, each in one marshal sector.
    event_rows = rows(con, """select kind, driver_number, round(epoch(happened_at) - ?, 3) as t, round(epoch(ends_at) - ?, 3) as t_end, detail  -- flags for one car, and restarts
                              from fct_race_event where session_key = ? and epoch(happened_at) >= ? and kind <> 'MESSAGE' order by t, driver_number""", [start, start, session_key, start])  # Blue flags, black and white flags, restarts. Not from before the start (Spa 2025: a delayed start is not a restart).
    for red in (s for s in status_rows if s["status"] == "RED"):  # A red flag period ends at "track clear", but the race stays stopped until the restart.
        next_red = min((s["t_start"] for s in status_rows if s["status"] == "RED" and s["t_start"] > red["t_start"]), default=float("inf"))  # The red flag after this one.
        red["t_end"] = next((e["t"] for e in event_rows if e["kind"] == "RESTART" and red["t_start"] < e["t"] < next_red), red["t_end"])  # So show it until then.
    timeline = {"session_key": session_key, "name": title, "season": season, "full": is_full(con, session_key), "feed": feed, "splits": lines, "result": result or None, "laps": lap_rows,  # The race, its laps and how to read them.
                "positions": pos_rows, "status": status_rows, "yellow": yellow_rows, "events": event_rows}  # Everything the replay needs, small enough to export.
    notes = rows(con, "select round(epoch(happened_at) - ?, 1) as t, detail as text from fct_race_event where session_key = ? and kind = 'MESSAGE' and detail not like '% noted%' order by t", [start, session_key])  # Race control's news. "Noted" only means they saw it; the decision follows.
    pits = set(con.execute("select driver_number, lap_number from fct_lap where session_key = ? and is_pit_in_lap", [session_key]).fetchall())  # Laps that ended in the pit lane.
    home = ("Finished", "Lapped", "Disqualified", "Did not start", "Did not qualify", "Withdrew", "Illness", "Injury", "Injured", "Safety", "Safety concerns")  # Saw the flag, or never started.
    outs = {n: x for n, x in found.items() if n is not None and x["status"] not in home and not x["status"].startswith("+")}  # Cars that dropped out ("+1 Lap" = finished a lap down). A car that stops very late can still have a place.
    timeline["moments"] = moments.build(timeline, moments.short_names(crew), outs, pits, season, rnd, notes)  # What happened, in words.
    return timeline  # One file per race.
