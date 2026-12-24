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
    evs = rows(con, """select meeting_key, round, meeting_name, circuit_short_name, country_name, location,
                              cast(date_start as date) as date
                       from dim_event where season = ? order by round""", [season])  # One row per race weekend.
    sess = rows(con, """select meeting_key, session_key, session, session_name
                        from dim_session where season = ? order by date_start""", [season])  # Every session of the season.
    road = {r["session_key"]: r["driver_number"] for r in rows(con, """select session_key, driver_number
                                           from (select session_key, driver_number, arg_max(position, changed_at) as finish from fct_position group by all)
                                           where finish = 1""")}  # The car that crossed the line first, in every race.
    first = {rnd: car for (rnd, car), r in official_places(season).items() if r["position"] == 1}  # The official winner of each round.
    cars = {r["driver_number"]: r for r in rows(con, "select driver_number, name_acronym, team_colour from dim_driver where season = ?", [season])}  # Their codes and colours.
    won = {}  # Winner and race length per weekend.
    for r in rows(con, """select s.meeting_key, s.session_key, s.round
                          from dim_session s where s.season = ? and s.session = 'R'""", [season]):  # Each race of the season.
        d = cars.get(first.get(r["round"], road.get(r["session_key"])), {})  # The official winner; the first car home until the official result is in.
        won[r["meeting_key"]] = {"winner": d.get("name_acronym"), "winner_colour": d.get("team_colour"), "race_laps": race_length(con, r["session_key"], season, r["round"])}
    for ev in evs:  # Attach each weekend's sessions to it.
        ev["sessions"] = [{k: s[k] for k in ("session_key", "session", "session_name")}  # Only the useful fields.
                          for s in sess if s["meeting_key"] == ev["meeting_key"]]  # Sessions of this weekend only.
        w = won.get(ev["meeting_key"], {})  # This weekend's winner, if its race is in the data.
        ev.update(winner=w.get("winner"), winner_colour=w.get("winner_colour"), race_laps=w.get("race_laps"))  # Empty when unknown.
    return [ev for ev in evs if ev["sessions"]]  # Drop weekends with no data (the locked races were never downloaded).


def official_place(x: dict) -> int | None:  # One line of an official result -> the finishing place; None = retired, or disqualified (the source still numbers some of those).
    return int(x["positionText"]) if x["positionText"].isdigit() and x["status"] != "Disqualified" else None


def official_places(season: int, folder: Path = BRONZE_DIR / "official") -> dict:  # (round, car number) -> official result, from the files `hammer askdb` downloads.
    path = folder / f"{season}.json"  # Results after all penalties and disqualifications.
    if not path.exists():  # Never downloaded: the callers then use the order on the road.
        return {}  # Nothing known.
    return {(int(race["round"]), int(x["number"])): {"position": official_place(x), "status": x["status"], "grid": int(x["grid"]), "laps": int(x["laps"]),
                                                     "name": f"{x['Driver']['givenName']} {x['Driver']['familyName']}", "team": x["Constructor"]["name"]}
            for race in json.loads(path.read_text(encoding="utf-8"))["races"] for x in race["Results"]}  # position None = retired or disqualified.


def race_length(con, session_key: int, season: int, rnd: int) -> int | None:  # How many laps the race had.
    official = [r["laps"] for (n, _), r in official_places(season).items() if n == rnd]  # What each car completed, officially.
    if official:  # Best source: our data also holds the slow lap back to the pits in some races.
        return max(official)  # The winner's laps.
    return rows(con, "select max(lap_number) as n from fct_lap where session_key = ? and lap_end is not null", [session_key])[0]["n"]  # Otherwise the last lap that was timed.


def race_sessions(con) -> list[int]:  # Every race session key; the exporter writes one folder per race.
    return [r["session_key"] for r in rows(con, "select session_key from dim_session where session = 'R' order by date_start")]  # Every race's session key, oldest first.


def is_full(con, session_key: int) -> bool:  # True if the race has car telemetry. False = lap times only (2000-2017 and three later races), so the website hides the pages that need more.
    return bool(rows(con, "select 1 as ok from dim_session where session_key = ? and track_length_m is not null", [session_key]))  # Track length is measured from telemetry.


def laps(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/laps: the lap table of one session.
    return rows(con, """select l.driver_number, d.name_acronym as driver, l.lap_number, l.lap_duration,
                               l.duration_sector_1 as s1, l.duration_sector_2 as s2, l.duration_sector_3 as s3,
                               l.compound, l.tyre_age_laps, l.is_pit_out_lap, l.is_pit_in_lap, l.is_clean
                        from fct_lap l
                        left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                        where l.session_key = ? order by l.driver_number, l.lap_number""", [session_key])  # Sorted so output is stable.


def fastest_lap(con, session_key: int, driver: str) -> int | None:  # The driver's fastest clean lap number, used by compare().
    r = rows(con, """select l.lap_number from fct_lap l
                     join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                     where l.session_key = ? and d.name_acronym = ? and l.is_clean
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
    return rows(con, f"""select {cols}
                         from fct_telemetry_dist t
                         join dim_session s on s.session_key = t.session_key
                         join dim_driver d on d.season = s.season and d.driver_number = t.driver_number
                         where t.session_key = ? and d.name_acronym = ? and t.lap_number = ?
                         order by t.distance_m""", [session_key, driver, lap])  # Values go in as ? parameters.


def fastest_laps(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/fastest-laps: every driver's best clean lap trace.
    best = rows(con, """select d.name_acronym as driver, l.lap_number, l.lap_duration as lap_time
                        from fct_lap l
                        join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                        where l.session_key = ? and l.is_clean
                        qualify row_number() over (partition by l.driver_number order by l.lap_duration, l.lap_number) = 1
                        order by l.lap_duration, d.name_acronym""", [session_key])  # One row per driver (shortest clean lap), fastest first.
    for b in best:  # Add each driver's speed trace (one point every 10 m).
        b["points"] = telemetry(con, session_key, b["driver"], b["lap_number"])  # Gear left out to keep files small.
    return best  # The website picks any two of these and draws the gap between them.


EXIT_M = 100  # CHANGE ME: "exit speed" = speed this many metres after the corner's slowest point (a multiple of 10).


def corners(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/corners: each driver's typical corner numbers.
    return rows(con, f"""select c.driver_number, d.name_acronym as driver, c.corner, any_value(c.corner_distance_m) as corner_distance_m,
                               round(median(c.min_speed_kmh), 1) as min_speed_kmh, median(c.brake_start_m) as brake_start_m,
                               median(c.full_throttle_m) as full_throttle_m,
                               round(median(t.speed), 1) as exit_speed_kmh,  -- Phase 11: speed {EXIT_M} m after the corner
                               any_value(s.track_length_m) as track_length_m,  -- Phase 11: lap length, to place corners on the map
                               count(*) as laps
                        from fct_corner c
                        join dim_session s on s.session_key = c.session_key
                        left join dim_driver d on d.season = s.season and d.driver_number = c.driver_number
                        left join fct_telemetry_dist t on t.session_key = c.session_key and t.driver_number = c.driver_number
                             and t.lap_number = c.lap_number and t.distance_m = c.corner_distance_m + {EXIT_M}  -- same lap, 100 m later
                        where c.session_key = ? group by all order by c.driver_number, c.corner""", [session_key])  # Median over laps.


def ideal_lap(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/ideal-lap: best sectors added up vs best real lap.
    return rows(con, """select l.driver_number, any_value(d.name_acronym) as driver,
                               min(l.lap_duration) as best_lap,
                               min(l.duration_sector_1) as best_s1, min(l.duration_sector_2) as best_s2, min(l.duration_sector_3) as best_s3,
                               round(min(l.duration_sector_1) + min(l.duration_sector_2) + min(l.duration_sector_3), 3) as ideal_lap,
                               round(min(l.lap_duration) - (min(l.duration_sector_1) + min(l.duration_sector_2) + min(l.duration_sector_3)), 3) as time_lost
                        from fct_lap l
                        left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                        where l.session_key = ? and l.is_clean group by l.driver_number order by ideal_lap""", [session_key])  # Clean laps only.


def tyres(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/tyres: every stint (which tyre, which laps).
    return rows(con, """select t.driver_number, d.name_acronym as driver, t.stint_number, t.compound,
                               t.lap_start, t.lap_end, t.stint_laps, t.tyre_age_at_start
                        from fct_stint t
                        left join dim_driver d on d.season = t.season and d.driver_number = t.driver_number
                        where t.session_key = ? order by t.driver_number, t.stint_number""", [session_key])  # Stint by stint.


def battles(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/battles: laps where a car finished close behind another.
    return rows(con, f"""with crossed as (  -- When each car crossed the line at the end of each lap.
                            select l.lap_number, l.driver_number, epoch(l.lap_end) as t, l.season
                            from fct_lap l where l.session_key = ? and l.lap_end is not null),
                         ordered as (  -- Crossing order on each lap = race order, so the car just ahead is the previous row.
                            select *, lag(driver_number) over w as ahead, t - lag(t) over w as gap_s
                            from crossed window w as (partition by lap_number order by t))
                         select o.lap_number, o.driver_number, d1.name_acronym as driver,
                                o.ahead as ahead_number, d2.name_acronym as ahead_driver, round(o.gap_s, 3) as gap_s
                         from ordered o
                         left join dim_driver d1 on d1.season = o.season and d1.driver_number = o.driver_number
                         left join dim_driver d2 on d2.season = o.season and d2.driver_number = o.ahead
                         where o.gap_s < {BATTLE_GAP_S} order by o.lap_number, o.t""", [session_key])  # Close pairs only.


def weather(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/weather: one row per minute.
    return rows(con, """select minute, air_temperature, track_temperature, humidity, pressure, rainfall, wind_speed, wind_direction,
                               round(epoch(minute) - (select min(epoch(lap_start)) from fct_lap where session_key = ?)) as t
                        from fct_weather where session_key = ? order by minute""", [session_key, session_key])  # Oldest first; t = seconds since the race start, the same clock as the replay timeline (Phase 16).


def anomalies(con, session_key: int) -> list[dict]:  # GET /sessions/{id}/anomalies: unusual laps found by an Isolation Forest (Phase 18).
    from hammer.api.anomaly import flag_laps  # Imported here so the API starts fast; scikit-learn loads only when needed.
    laps = con.execute("""select l.driver_number, d.name_acronym as driver, l.lap_number, l.lap_duration,
                                 l.duration_sector_1 as s1, l.duration_sector_2 as s2, l.duration_sector_3 as s3,
                                 l.i1_speed, l.i2_speed, l.st_speed, l.compound, l.tyre_age_laps, l.under_yellow,
                                 epoch(l.lap_start) - (select min(epoch(lap_start)) from fct_lap where session_key = ?) as t
                          from fct_lap l
                          left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                          where l.session_key = ? and l.lap_number > 1 and not l.is_pit_in_lap and not l.is_pit_out_lap
                                and not l.under_neutralisation and l.lap_duration is not null
                          order by l.driver_number, l.lap_number""", [session_key, session_key]).df()  # Racing laps only: no lap 1, pit or SC/VSC laps.
    return flag_laps(laps)  # The model does the rest.


def season_pace(con, season: int) -> list[dict]:  # GET /seasons/{y}/pace: every driver's race pace and finish place, race by race (Phase 17).
    out = rows(con, f"""with med as (  -- Each driver's median clean lap in each race.
                            select session_key, round, driver_number, any_value(team_name) as team_name,
                                   median(lap_duration) as med, count(*) as laps
                            from fct_lap where season = ? and session = 'R' and is_clean
                            group by session_key, round, driver_number having count(*) >= {MIN_PACE_LAPS}),
                         best as (select session_key, min(med) as best from med group by session_key),  -- The quickest driver's median.
                         fin as (  -- Each driver's last known place in the race = the finish place.
                            select session_key, driver_number, arg_max(position, changed_at) as finish
                            from fct_position group by session_key, driver_number)
                         select m.round, m.session_key, s.circuit_short_name as circuit, d.name_acronym as driver,
                                m.team_name as team, d.team_colour as colour, round(100 * (m.med / b.best - 1), 3) as pace_pct,
                                m.laps, f.finish, m.driver_number
                         from med m join best b using (session_key)
                         join dim_session s on s.session_key = m.session_key
                         left join dim_driver d on d.season = ? and d.driver_number = m.driver_number
                         left join fin f on f.session_key = m.session_key and f.driver_number = m.driver_number
                         order by m.round, pace_pct, m.driver_number""", [season, season])  # pace_pct = % slower than the quickest driver that race (0 = quickest).
    places = official_places(season)  # After penalties.
    known = {rnd for rnd, _ in places}  # Rounds with an official result.
    for r in out:  # Use the official place where there is one.
        car = r.pop("driver_number")  # Only needed here.
        if r["round"] in known:  # The official result is in...
            r["finish"] = places.get((r["round"], car), {}).get("position")  # ...so use it (None = not classified).
    return out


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


def replay_timeline(con, session_key: int) -> dict:  # The raw inputs of a race replay; replay.py turns them into frames.
    start = rows(con, "select min(epoch(lap_start)) as t0 from fct_lap where session_key = ?", [session_key])[0]["t0"]  # Race start.
    if start is None:  # No timed laps at all.
        return {"session_key": session_key, "full": False, "laps": [], "positions": [], "status": [], "yellow": [], "events": []}  # Nothing to play.
    lap_rows = rows(con, """select l.driver_number, d.name_acronym as driver, l.lap_number,
                                   round(epoch(l.lap_start) - ?, 3) as t_start,
                                   round(coalesce(epoch(l.lap_end), epoch(l.lap_start) + l.lap_duration) - ?, 3) as t_end,
                                   l.compound, d.team_colour
                            from fct_lap l
                            left join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                            where l.session_key = ? and l.lap_start is not null
                            order by l.driver_number, l.lap_number""", [start, start, session_key])  # Times in seconds since the start.
    pos_rows = rows(con, """select driver_number, round(epoch(changed_at) - ?, 3) as t, position
                            from fct_position where session_key = ? order by t, driver_number""", [start, session_key])  # Position changes.
    status_rows = rows(con, """select status, round(epoch(period_start) - ?, 3) as t_start, round(epoch(period_end) - ?, 3) as t_end,
                                      round(epoch(called_in_at) - ?, 3) as t_in
                               from fct_track_status where session_key = ? and sector is null
                               order by t_start""", [start, start, start, session_key])  # Track-wide flags only (SC, VSC, red), not one-sector yellows. t_in = its end was announced.
    yellow_rows = rows(con, """select sector, status = 'DOUBLE YELLOW' as double, round(epoch(period_start) - ?, 3) as t_start, round(epoch(period_end) - ?, 3) as t_end
                               from fct_track_status where session_key = ? and sector is not null
                               order by t_start, sector""", [start, start, session_key])  # Yellow flags, each in one marshal sector.
    event_rows = rows(con, """select kind, driver_number, round(epoch(happened_at) - ?, 3) as t, round(epoch(ends_at) - ?, 3) as t_end, detail
                              from fct_race_event where session_key = ? and epoch(happened_at) >= ? order by t, driver_number""", [start, start, session_key, start])  # Blue flags, black and white flags, restarts. Not from before the start (Spa 2025: a delayed start is not a restart).
    for red in (s for s in status_rows if s["status"] == "RED"):  # A red flag period ends at "track clear", but the race stays stopped until the restart.
        next_red = min((s["t_start"] for s in status_rows if s["status"] == "RED" and s["t_start"] > red["t_start"]), default=float("inf"))  # The red flag after this one.
        red["t_end"] = next((e["t"] for e in event_rows if e["kind"] == "RESTART" and red["t_start"] < e["t"] < next_red), red["t_end"])  # So show it until then.
    return {"session_key": session_key, "full": is_full(con, session_key), "laps": [r for r in lap_rows if r["t_end"] is not None],  # Drop laps with no end time.
            "positions": pos_rows, "status": status_rows, "yellow": yellow_rows, "events": event_rows}  # Everything the replay needs, small enough to export.
