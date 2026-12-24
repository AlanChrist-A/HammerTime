"""WHAT: tests the Ask page's database builder (api/askdb.py) with a tiny pretend season: official results must win over the order on the road."""

import gzip  # Unzips the result.
import sqlite3  # Opens it.

import duckdb  # A tiny pretend warehouse.

from hammer.api.askdb import build  # The code under test.


def car(number, position, text, code, points):  # One line of an official result.
    return {"number": number, "position": position, "positionText": text, "points": points, "grid": "1", "laps": "1", "status": "Finished",  # The result...
            "Driver": {"code": code, "givenName": "Test", "familyName": code}, "Constructor": {"name": "Team"}}  # ...and who drove for which team.


def season(_year):  # What Jolpica would say: car 63 crossed the line first but was disqualified. Round 2 is a race we have no laps of.
    place = {"circuitName": "Track", "Location": {"country": "Land"}}  # Where round 2 was.
    results = [car("44", "1", "1", "HAM", "25"), {**car("63", "20", "20", "RUS", "0"), "status": "Disqualified"}]  # The official order.
    return {"races": [{"round": "1", "Results": results}, {"round": "2", "raceName": "Extra GP", "date": "2024-02-01", "Circuit": place, "Results": results}],  # Two races.
            "drivers": [{"position": "1", "points": "50", "wins": "2", "Driver": results[0]["Driver"], "Constructors": [{"name": "Team"}]}], "teams": []}  # One driver in the championship, no teams.


def test_build_uses_official_results(tmp_path):  # The whole builder, on two laps.
    con = duckdb.connect()  # In memory.
    con.execute("create table dim_event as select 1 meeting_key, 'First GP' meeting_name")  # One weekend.
    con.execute("""create table dim_session as select 10 session_key, 2024 season, 1 round, 'R' as session, 1 meeting_key, 'Track' circuit_short_name,  -- One race.
                   'Land' country_name, timestamp '2024-01-01 12:00' date_start""")  # Its race.
    con.execute("""create table fct_lap as select 10 session_key, 'R' as session, 2024 season, n driver_number, 1 lap_number, 90.12345::double lap_duration, 30::double duration_sector_1,  -- one lap per car
                   30::double duration_sector_2, 30::double duration_sector_3, 'UNKNOWN' compound, 1 tyre_age_laps, true is_clean, false is_pit_in_lap, false is_pit_out_lap,  -- a clean lap on unknown tyres
                   timestamp '2024-01-01 12:00' lap_start, timestamp '2024-01-01 12:01:30' + to_seconds(abs(n - 63) / 38.0) lap_end  -- car 63 crosses the line first
                   from (values (44), (63), (99)) v(n)""")  # Three cars; number 99 is not in the official result.
    con.execute("""create table fct_stint as select 10 session_key, 'R' as session, 44 driver_number, 1 stint_number, 'SOFT' compound, 1 lap_start,  -- car 44 on soft tyres
                   2 lap_end, 2 stint_laps""")  # One stint.
    con.execute("create table fct_weather as select 10 session_key, 20::double air_temperature, t track_temperature, 0 rainfall from (values (0::double), (30::double)) v(t)")  # One broken 0-degree reading.
    con.execute("create table fct_track_status as select 10 session_key, 'SC' status, 60::double duration_s, null::int sector, timestamp '2024-01-01 12:01' period_start, timestamp '2024-01-01 12:02' period_end "  # A safety car.
                "union all select 10, 'RED', 60, null, timestamp '2024-01-01 12:03', timestamp '2024-01-01 12:04'")  # One safety car, out before the leader ended lap 1.
    out = tmp_path / "ask.db.gz"  # Where to write.
    build(con, out, load=season)  # Build it.
    (tmp_path / "ask.db").write_bytes(gzip.decompress(out.read_bytes()))  # Unzip it.
    db = sqlite3.connect(tmp_path / "ask.db")  # Open it.
    assert db.execute("select driver, round from results where position = 1 order by round").fetchall() == [("HAM", 1), ("HAM", 2)]  # The official winner, also where we have no laps.
    assert db.execute("select position from results where driver = 'RUS' and round = 1").fetchone() == (None,)  # Disqualified = no position.
    assert db.execute("select driver, lap_time, compound from laps order by driver").fetchall() == [("HAM", 90.123, None), ("RUS", 90.123, None)]  # Codes, rounded times, no unknown car.
    assert db.execute("select driver, race_time, position from laps order by position").fetchall() == [("RUS", 90.0, 1), ("HAM", 90.5, 2)]  # Seconds since the start, and the order on the road.
    assert db.execute("select start_lap, end_lap from track_status").fetchall() == [(1, 1)]  # The laps of the safety car; the red flag after the finish is left out.
    assert db.execute("select track_temp from weather").fetchone() == (30.0,)  # The broken reading is ignored.
    db.close()  # Let go of the file.
