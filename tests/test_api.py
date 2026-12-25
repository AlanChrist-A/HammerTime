"""
WHAT: tests for Phase 7: every API endpoint, the replay clock (including an 8x WebSocket replay), the /ask SQL guard,
      and that the exported JSON files equal the API's answers. A tiny made-up database is used; no real data or network.
RUN: `uv run pytest tests/test_api.py`.
"""

import json  # Builds WebSocket messages.

import duckdb  # Builds the tiny test database.
import pytest  # Test runner: fixtures and "expect an error" checks.
from fastapi.testclient import TestClient  # Calls the API in-process, without a real server.
from starlette.websockets import WebSocketDisconnect  # Raised when the server refuses a WebSocket.

from hammer.api import ask as A  # The /ask guard.
from hammer.api import clock, moments  # Lap time repairs and key moments.
from hammer.api import export as E  # The exporter.
from hammer.api import queries as Q  # The shared reads.
from hammer.api import recap as R  # The race recap.
from hammer.api import track as TR  # Circuit outlines.
from hammer.api.app import create_app  # The app factory.
from hammer.api.replay import FileReplaySource, ReplayClock  # The replay.

T0 = "2026-01-01 12:00:00+00"  # Made-up race start time.


@pytest.fixture(autouse=True)  # Used by every test here.
def no_official_results(monkeypatch):  # The tiny race is made up, so the real official results on this computer must not be read.
    for module in (Q, R):  # Both use it.
        monkeypatch.setattr(module, "official_places", lambda season: {})  # Nothing known: the order on the road counts.


@pytest.fixture()  # A fresh tiny warehouse for each test.
def db(tmp_path):  # tmp_path = an empty temporary folder pytest gives us.
    path = tmp_path / "w.duckdb"  # The test database file.
    c = duckdb.connect(str(path))  # Writable here, only to build it.
    c.execute(f"""  -- A tiny database with the same tables as the real one.
        create table dim_event as select 1 as meeting_key, 2026 as season, 1 as round, 'Test GP' as meeting_name,  -- one race weekend
            'Test' as circuit_short_name, 'Race' as circuit_type, 'Nowhere' as country_name, 'Test' as location,  -- where it was
            timestamptz '{T0}' as date_start, timestamptz '{T0}' as date_end;  -- start and end
        create table dim_session as select * from (values (100, 2026, 1, 'R', 'Race', 1, 'Test', 'Nowhere', timestamptz '{T0}', timestamptz '{T0}', 5000.0))  -- one race on a 5 km track
            t(session_key, season, round, session, session_name, meeting_key, circuit_short_name, country_name, date_start, date_end, track_length_m);  -- the column names
        create table dim_driver as select * from (values (2026, 1, 'AAA', 'A A', 'Team', 'ffffff'), (2026, 2, 'BBB', 'B B', 'Team', '000000'))  -- two drivers
            t(season, driver_number, name_acronym, full_name, team_name, team_colour);  -- the column names
        -- Two drivers, two 100 s laps each; BBB is 0.5 s behind AAA.
        create table fct_lap as select 100 as session_key, 2026 as season, 1 as round, 'R' as session, d as driver_number, n as lap_number,
            'Team' as team_name, timestamptz '{T0}' + to_seconds((n - 1) * 100 + (d - 1) * 0.5) as lap_start,  -- car 2 starts half a second after car 1
            timestamptz '{T0}' + to_seconds(n * 100 + (d - 1) * 0.5) as lap_end, 100.0 as lap_duration,  -- every lap takes 100 seconds
            30.0 + d as duration_sector_1, 40.0 as duration_sector_2, 30.0 - d as duration_sector_3, 300 as i1_speed, 300 as i2_speed,  -- three sectors that add up to 100
            300 as st_speed, false as is_pit_out_lap, false as is_pit_in_lap, 1 as stint_number, 'SOFT' as compound,  -- no pit stops, one set of soft tyres
            n as tyre_age_laps, n as lap_in_stint, false as under_neutralisation, false as under_yellow, 0 as frozen_samples,  -- no flags and no broken readings
            0.0 as max_power_kw, false as has_glitch, true as is_clean  -- every lap is clean
            from range(1, 3) a(d), range(1, 3) b(n);  -- two drivers, two laps each
        create table fct_position as select * from (values (100, 1, timestamptz '{T0}', 1), (100, 2, timestamptz '{T0}', 2),  -- car 1 leads at first
            (100, 2, timestamptz '{T0}' + interval 150 second, 1), (100, 1, timestamptz '{T0}' + interval 150 second, 2))  -- car 2 takes the lead after 150 seconds
            t(session_key, driver_number, changed_at, position);  -- the column names
        create table fct_track_status as select 100 as session_key, 'SC' as status, null::bigint as sector,  -- one safety car
            timestamptz '{T0}' + interval 50 second as period_start, timestamptz '{T0}' + interval 60 second as period_end, 10.0 as duration_s,  -- out from 50 to 60 seconds
            timestamptz '{T0}' + interval 58 second as called_in_at  -- called in at 58 seconds
            union all select 100, 'DOUBLE YELLOW', 7, timestamptz '{T0}' + interval 10 second, timestamptz '{T0}' + interval 20 second, 10.0, null  -- a double yellow in sector 7
            union all select 100, 'RED', null, timestamptz '{T0}' + interval 70 second, timestamptz '{T0}' + interval 75 second, 5.0, null;  -- and a red flag
        create table fct_race_event as select 100 as session_key, 'BLUE' as kind, 2::bigint as driver_number,  -- a blue flag for car 2
            timestamptz '{T0}' + interval 30 second as happened_at, null::timestamptz as ends_at, null::varchar as detail  -- shown at 30 seconds
            union all select 100, 'RESTART', null, timestamptz '{T0}' + interval 90 second, timestamptz '{T0}' + interval 95 second, 'rolling';  -- and a rolling restart
        create table fct_stint as select 100 as session_key, 2026 as season, 1 as round, 'R' as session, d as driver_number, 1 as stint_number,  -- one stint per driver
            'SOFT' as compound, 1 as lap_start, 2 as lap_end, 2 as stint_laps, 0 as tyre_age_at_start from range(1, 3) a(d);  -- soft tyres for both laps
        create table fct_corner as select 100 as session_key, d::int as driver_number, 1 as lap_number, 1 as corner, 500 as corner_distance_m,  -- one corner, 500 m into the lap
            100.0 + d as min_speed_kmh, 0 as min_speed_offset_m, 400 as brake_start_m, 600 as full_throttle_m from range(1, 3) a(d);  -- car 2 is 1 km/h faster there
        create table fct_weather as select 100 as session_key, timestamptz '{T0}' as minute, 20.0 as air_temperature, 30.0 as track_temperature,  -- one weather reading
            50.0 as humidity, 1000.0 as pressure, 0 as rainfall, 1.0 as wind_speed, 90.0 as wind_direction;  -- dry, with a light wind
        create table fct_telemetry_dist as select 100 as session_key, d as driver_number, n as lap_number, x * 10 as distance_m,  -- telemetry every 10 metres
            200.0 + d as speed, 100.0 as throttle, 0 as brake, 7 as n_gear, 11000 as rpm, 0::smallint as drs  -- steady speed at full throttle
            from range(1, 3) a(d), range(1, 3) b(n), range(0, 61) c(x);  -- 0 to 600 m, past the corner at 500 m
        create table fct_lap_style as select 100 as session_key, 1 as driver_number, 1 as lap_number, 1.0 as brake_point_m,  -- driving style of one lap
            1.0 as throttle_pickup_m, 1.0 as min_corner_speed_kmh, 0.1 as coasting_share, 0.6 as full_throttle_share, 0.1 as throttle_wobble;  -- made-up values
    """)  # Every gold table, with just enough rows.
    c.close()  # Done writing.
    return path  # Tests open it read-only.


@pytest.fixture()  # The API on the tiny database, with an instant sleep and a fake LLM.
def client(db):  # A test web client for the API, using the small test database.
    async def no_wait(_):  # Replaces asyncio.sleep so the replay test does not take real seconds.
        return None  # No real AI in this test.
    fake_llm = lambda prompt: "```sql\nselect name_acronym from dim_driver order by 1;\n```"  # Always the same safe answer.
    return TestClient(create_app(db_path=db, complete=fake_llm, sleep=no_wait))  # In-process client.


def test_core_endpoints(client):  # health, seasons, events and laps answer with the right data.
    assert client.get("/health").json() == {"status": "ok"}  # The API is up.
    assert client.get("/seasons").json() == [2026]  # The test database has one season.
    ev = client.get("/seasons/2026/events").json()  # One weekend with one race.
    assert ev[0]["sessions"] == [{"session_key": 100, "session": "R", "session_name": "Race"}]  # Its one race weekend has one Race session.
    assert len(client.get("/sessions/100/laps").json()) == 4  # 2 drivers x 2 laps.
    assert client.get("/sessions/999/laps").status_code == 404  # Unknown session.


def test_feature_endpoints(client):  # Each feature endpoint returns sensible numbers.
    ideal = client.get("/sessions/100/ideal-lap").json()  # Best sectors summed: 31+40+29 = 100.
    assert ideal[0]["ideal_lap"] == 100.0 and ideal[0]["time_lost"] == 0.0  # Ideal lap = sum of best sectors; nothing lost when every lap is the same.
    battles = client.get("/sessions/100/battles").json()  # BBB crosses 0.5 s after AAA on both laps.
    assert [(b["driver"], b["ahead_driver"], b["gap_s"]) for b in battles] == [("BBB", "AAA", 0.5)] * 2  # BBB is 0.5 s behind AAA on both laps.
    corners = client.get("/sessions/100/corners").json()  # Two drivers, one corner at 500 m.
    assert [(c["min_speed_kmh"], c["exit_speed_kmh"], c["track_length_m"]) for c in corners] == [(101.0, 201.0, 5000.0), (102.0, 202.0, 5000.0)]  # Corner speeds and track length read through correctly.
    assert len(client.get("/sessions/100/tyres").json()) == 2 and len(client.get("/sessions/100/weather").json()) == 1  # Tyre stints and weather rows come back too.
    traces = client.get("/sessions/100/compare", params={"d1": "aaa", "d2": "BBB"}).json()["traces"]  # Lower case works too.
    assert [len(t["points"]) for t in traces] == [61, 61] and traces[0]["points"][1]["distance_m"] == 10  # Each lap trace has 61 points, 10 m apart.
    best = client.get("/sessions/100/fastest-laps").json()  # Phase 10: one best lap per driver, each with its trace.
    assert [(b["driver"], b["lap_number"], len(b["points"])) for b in best] == [("AAA", 1, 61), ("BBB", 1, 61)]  # Each driver's best lap, with its trace.
    assert client.get("/results/core").status_code == 200  # Returns the report (or {} if not built).


def test_safety_car(db):  # Same cases as "safety car" in web/src/lib/replay.test.ts.
    tl = Q.replay_timeline(Q.connect(db), 100)  # Two cars, 100 s laps, half a second apart.
    assert tl["status"] == [{"status": "SC", "t_start": 50.0, "t_end": 60.0, "t_in": 58.0},  # The call-in time comes through.
                            {"status": "RED", "t_start": 70.0, "t_end": 90.0, "t_in": None}]  # Stopped until the restart at 90 s, not until "track clear" at 75 s.
    src = FileReplaySource(tl)  # The race with everything in it.
    assert [src.frame(t)["yellow"] for t in (15, 25)] == [[{"sector": 7, "double": True}], []]  # On, then clear.
    assert [src.frame(t)["car_flags"] for t in (31, 46)] == [{2: {"kind": "BLUE", "detail": None}}, {}]  # Shown for 15 s.
    assert [src.frame(t)["flag"] for t in (80, 91, 154, 156, 200)] == ["RED", "ROLLING", "ROLLING", "GREEN", "CHEQUERED"]  # Stopped, restarting, racing, finished.
    tl = {**tl, "events": [], "splits": None}  # The safety car tests below need no restart, and an even speed keeps the sums simple.
    src = FileReplaySource({**tl, "status": [{"status": "SC", "t_start": 50, "t_end": 199, "t_in": 150}]})  # Out at 50 s, called in at 150 s.
    got = [(src.frame(t)["flag"], src.frame(t)["safety_car"]) for t in (49, 55, 120, 160, 198.5)]  # The whole outing.
    assert got == [("GREEN", None), ("SC", 0.02), ("SC", 0.22), ("SC_IN", 0.62), ("SC_IN", None)]  # Not out, at the pit exit, ahead of the leader (twice), in the pits.
    src = FileReplaySource({**tl, "status": [{"status": "VSC", "t_start": 50, "t_end": 80, "t_in": 80}]})  # Ending announced at 80 s.
    assert [src.frame(t)["flag"] for t in (55, 85, 94)] == ["VSC", "VSC_END", "GREEN"] and src.frame(55)["safety_car"] is None  # No real car.
    src = FileReplaySource({**tl, "status": [{"status": "SC", "t_start": 50, "t_end": 199}, {"status": "RED", "t_start": 70, "t_end": 199}]})  # Stopped at 70 s.
    assert (src.frame(80)["flag"], src.frame(80)["safety_car"]) == ("RED", None)  # A red flag wins.


def test_order_without_a_feed():  # Same cases as "running order" in web/src/lib/replay.test.ts.
    def lap(d, n, a, b, **more):  # One lap from a to b seconds.
        return {"driver_number": d, "driver": f"D{d}", "lap_number": n, "t_start": a, "t_end": b, "compound": None, **more}  # Tyres do not matter here.

    places = [{"driver_number": d, "t": t, "position": p} for d, t, p in ((1, 0, 1), (2, 0, 2), (3, 0, 3), (2, 190, 1), (1, 192, 2))]  # The grid and the result, as in races before 2023.
    tl = {"laps": [lap(1, 1, 0, 100), lap(1, 2, 100, 192), lap(2, 1, 0, 100.4), lap(2, 2, 100.4, 190), lap(3, 1, 0, 105)], "positions": places, "status": [], "feed": False}  # Abu Dhabi 2021 in small.
    src = FileReplaySource(tl)  # Car 2 is faster on the last lap; car 3 retires after lap 1.
    assert [src.frame(t)["cars"][0]["number"] for t in (0, 50, 105, 150, 189)] == [1, 1, 1, 2, 2]  # The pass shows during the lap, not at the line.
    assert [(c["number"], c["position"]) for c in src.frame(150)["cars"]] == [(2, 1), (1, 2), (3, 3)]  # Retired cars last, every place once.
    src = FileReplaySource({**tl, "feed": True, "result": [1, 2]})  # Car 2 wins on the road and gets a penalty.
    assert [src.frame(t)["cars"][0]["number"] for t in (191, 193)] == [2, 1]  # The official order, once everybody is home.
    src = FileReplaySource({**tl, "laps": [lap(1, 1, 0, 100, s1=60, s2=20)], "splits": [0.3, 0.7]})  # Slow in sector 1.
    assert [src.car_at(1, t)["progress"] for t in (30, 60, 70, 90)] == [0.15, 0.3, 0.5, 0.85]  # Placed with the sector times.


def test_clock_repairs():  # Holes in the lap times (clock.py).
    def lap(d, n, a, b, took=None):  # One lap; None = unknown.
        return {"driver_number": d, "lap_number": n, "t_start": a, "t_end": b, "duration": took, "s1": None, "s2": None}  # No sectors.

    laps = [lap(1, 1, 500, 600, 100), lap(1, 2, 100, 200, 100), lap(1, 3, 200, 300, 100), lap(1, 4, 300, 400, 100),  # Lap 1 is dated after lap 2 (Suzuka 2024); lap 4 is the drive back to the pits.
            lap(2, 1, None, None), lap(2, 2, 105, 205, 100),  # Lap 1 has no times, and lap 3 is missing although the car finished.
            lap(3, 1, 0, 110, 110), lap(3, 2, None, None)]  # Out on lap 2.
    got = {(x["driver_number"], x["lap_number"]): (x["t_start"], x["t_end"]) for x in clock.repair(laps, 3, {1: 3, 2: 3, 3: 1}, {1: 3, 2: 3})}  # Three laps; cars 1 and 2 finished.
    assert got == {(1, 1): (0, 100), (1, 2): (100, 200), (1, 3): (200, 300), (2, 1): (0, 105), (2, 2): (105, 205), (2, 3): (205, 305), (3, 1): (0, 110)}  # Everything joins up.


def test_lost_laps_are_filled(monkeypatch):  # The source has no laps 1 and 2 of car 4 and no lap 2 of car 5 (Miami 2025 lost 23 laps).
    from hammer.api import askdb  # The official lap times.

    con = duckdb.connect()  # An empty database in memory.
    con.execute("create table fct_lap as select * from (values (4, 1, null), (4, 3, 300.0), (5, 1, 101.0), (5, 3, 303.0)) t(driver_number, lap_number, s), (select 100 as session_key, 2025 as season, 6 as round)")  # Two cars.
    con.execute("alter table fct_lap add column lap_start timestamptz"), con.execute("alter table fct_lap add column lap_duration double"), con.execute("update fct_lap set lap_start = to_timestamp(s)")  # Real times.
    monkeypatch.setattr(askdb, "lap_times", lambda season, rnd: {(4, 1): 99.0, (4, 2): 101.0, (5, 1): 100.0, (5, 2): 102.0})  # What the official results say.
    assert Q.missing_laps(con, 100) == {(4, 2): (199.0, 300.0), (4, 1): (100.0, 199.0), (5, 2): (201.0, 303.0)}  # Counted back from lap 3; car 5's own lap 1 stays.
    assert Q.race_start(con, 100) == 100.0  # And the race begins with the first of them.


def test_key_moments(db, tmp_path, monkeypatch):  # What happened, in words.
    (tmp_path / "moments.json").write_text(json.dumps({"2026-1": [{"at": 0.5, "text": "A famous moment", "source": "https://example.org"}]}), encoding="utf-8")  # One made-up story, halfway round lap 1.
    monkeypatch.setattr(moments, "CONFIG_DIR", tmp_path)  # Use it.
    with duckdb.connect(str(db)) as c:  # Add a message from race control.
        c.execute(f"insert into fct_race_event values (100, 'MESSAGE', null, timestamptz '{T0}' + interval 120 second, null, 'Lapped cars may overtake the safety car: only #2')")  # At 120 s.
    tl = Q.replay_timeline(Q.connect(db), 100)  # The race: BBB takes the lead at 150 s.
    assert [(m["t"], m["lap"], m["text"]) for m in tl["moments"]] == [  # In time order, with the leader's lap.
        (50.0, 1, "Safety car deployed"), (50.0, 1, "A famous moment"), (70.0, 1, "Red flag: race stopped"), (90.0, 1, "The race restarts: rolling start"),  # Lap 1.
        (120.0, 2, "Lapped cars may overtake the safety car: only B"), (150.0, 2, "B takes the lead from A"), (200.0, 2, "B wins the race")]  # Lap 2; the car number became a name.
    assert (tl["name"], tl["season"], Q.race_names(Q.connect(db))) == ("Test GP", 2026, {"100": "2026 Test GP"})  # And the race has a name.
    assert [moments.surname(n) for n in ("Lando NORRIS", "Max Verstappen", "ZHOU Guanyu", "Nyck DE VRIES")] == ["Norris", "Verstappen", "Zhou", "De Vries"]  # Every way the sources write names.
    assert moments.short_names({1: "Michael Schumacher", 2: "Ralf Schumacher", 3: "Jos Verstappen", 4: "Jos Verstappen"}) == {1: "M. Schumacher", 2: "R. Schumacher", 3: "Verstappen", 4: "Verstappen"}  # Two brothers; one driver with two numbers.


def test_replay_source_frames(db):  # Cars are placed by lap fraction, position changes and flags apply.
    src = FileReplaySource(Q.replay_timeline(Q.connect(db), 100))  # The replay source for race 100.
    assert src.duration == 200.5  # BBB's second lap ends at 200.5 s.
    f = src.frame(55)  # 55 s: under the safety car (50-60 s).
    assert f["flag"] == "SC" and [c["progress"] for c in f["cars"]] == [0.56, 0.55]  # Under a safety car, with each car's progress around the lap. Both start at lights out.
    f = src.frame(160)  # After the 150 s position swap.
    assert [c["driver"] for c in f["cars"]] == ["BBB", "AAA"] and f["cars"][0]["lap"] == 2  # Cars are sorted by position, leader first.
    assert src.frame(200.2)["cars"][1]["status"] == "stopped"  # AAA finished at 200 s.


def test_clock():  # play, pause, speed and seek.
    clk = ReplayClock(100)  # A replay clock for a 100-second race.
    assert clk.tick(1) == 0  # Paused: time does not move.
    clk.play(); clk.set_speed(8)  # Start it at 8x.
    assert clk.tick(0.25) == 2  # 8x: 0.25 real s = 2 race s.
    clk.seek(99); clk.tick(1)  # Jump near the end and tick past it.
    assert clk.t == 100 and not clk.playing  # Stops at the end.
    with pytest.raises(ValueError):  # A bad speed must be refused.
        clk.set_speed(3)  # Not an allowed speed.


def test_websocket_replay_at_8x(client):  # The Phase 7 "done when": a WebSocket replay plays at 8x.
    with client.websocket_connect("/sessions/100/replay") as ws:  # Open a replay connection.
        assert ws.receive_json() == {"type": "meta", "duration": 200.5}  # The first message says how long the race is.
        assert ws.receive_json()["t"] == 0  # The grid, before playing.
        ws.send_text(json.dumps({"cmd": "speed", "value": 8}))  # Ask for 8x...
        assert ws.receive_json()["t"] == 0  # Still paused: the same moment again.
        ws.send_text(json.dumps({"cmd": "play"}))  # ...and press play.
        times = [ws.receive_json()["t"] for _ in range(3)]  # Three ticks.
        assert times == [2, 4, 6]  # Each 0.25 s tick moves 2 race seconds.
        ws.send_text(json.dumps({"cmd": "bogus"}))  # A bad command.
        for _ in range(200):  # Frames keep coming; read until the error shows up (the race ends after ~100 ticks).
            if ws.receive_json()["type"] == "error":  # The error arrived and the stream did not break.
                break  # Got the error message: done.
        else:  # Loop ended without finding it.
            pytest.fail("no error message")  # Loop ended without an error message: fail.


def test_other_sites_are_refused(client):  # Security: a page from another site cannot use the local API through your browser.
    evil = {"origin": "https://evil.example"}  # What a browser sends when another site's page calls us.
    with pytest.raises(WebSocketDisconnect):  # The replay refuses the connection...
        with client.websocket_connect("/sessions/100/replay", headers=evil):  # ...from that page.
            pass  # Never reached.
    assert client.post("/ask", json={"question": "Which drivers?"}, headers=evil).status_code == 403  # /ask refuses too.
    with client.websocket_connect("/sessions/100/replay", headers={"origin": "http://localhost:5173"}) as ws:  # Our own dev site...
        assert ws.receive_json()["type"] == "meta"  # ...still works.


def test_ask_guard():  # Unsafe SQL is rejected; safe SQL gets a row limit.
    assert A.guard("select * from fct_lap").endswith(f"limit {A.MAX_ROWS}")  # A safe query gets a row limit added.
    for bad in ["drop table fct_lap", "select 1; drop table fct_lap", "select * from read_csv('x.csv')",  # Harmful or off-limits queries...
                "select * from secret_table", "select 42", "copy fct_lap to 'x.csv'"]:  # ...continued.
        with pytest.raises(A.UnsafeSQL):  # ...must each be refused.
            A.guard(bad)  # Check one.
    assert A.extract_sql("```sql\nselect 1;\n```") == "select 1"  # SQL is cut out of a ```sql block.


def test_ask_endpoint(client):  # The fake LLM's SQL runs and is shown.
    r = client.post("/ask", json={"question": "Which drivers?"}).json()  # Ask a question with the fake AI.
    assert r["sql"] == "select name_acronym from dim_driver order by 1" and r["rows"] == [{"name_acronym": "AAA"}, {"name_acronym": "BBB"}]  # The fake AI's SQL ran and returned both drivers.


def test_season_pace(client, monkeypatch):  # Phase 17: equal 100 s laps = both 0 % off; finish = last known place.
    monkeypatch.setattr(Q, "MIN_PACE_LAPS", 1)  # The tiny race has only 2 laps per driver.
    pace = client.get("/seasons/2026/pace").json()  # The season pace numbers.
    assert [(p["driver"], p["pace_pct"], p["laps"], p["finish"]) for p in sorted(pace, key=lambda p: p["driver"])] == [("AAA", 0.0, 2, 2), ("BBB", 0.0, 2, 1)]  # Same pace for both, 2 laps each, BBB won.


def test_anomaly_finder():  # Phase 18: one lap with a lost sector 2 among 300 normal laps is flagged first, with the right reason.
    import numpy as np  # Fake lap data is built with numpy...
    import pandas as pd  # ...and pandas.

    from hammer.api.anomaly import flag_laps  # The function under test.
    rng = np.random.default_rng(0)  # Fixed random numbers.
    n = 300  # 3 drivers x 100 laps.
    laps = pd.DataFrame({"driver_number": np.repeat([1, 2, 3], 100), "driver": np.repeat(["AAA", "BBB", "CCC"], 100),  # 300 normal laps for 3 drivers: sector times...
                         "lap_number": np.tile(np.arange(2, 102), 3), "s1": 30 + rng.normal(0, 0.1, n), "s2": 40 + rng.normal(0, 0.1, n),  # ...lap numbers and sectors...
                         "s3": 30 + rng.normal(0, 0.1, n), "i1_speed": 300 + rng.normal(0, 2, n), "i2_speed": 280 + rng.normal(0, 2, n),  # ...speed traps...
                         "st_speed": 320 + rng.normal(0, 2, n), "compound": "SOFT", "tyre_age_laps": 5, "t": np.arange(n) * 90.0})  # ...top speed, tyre and lap start times.
    laps.loc[150, "s2"] += 4.0  # BBB lap 52: 4 s lost in sector 2.
    laps["lap_duration"] = laps.s1 + laps.s2 + laps.s3  # Lap time = the three sectors added up.
    flags = flag_laps(laps, share=0.01)  # Top 1 % = 3 laps.
    assert len(flags) == 3 and (flags[0]["driver"], flags[0]["lap_number"], flags[0]["reason"]) == ("BBB", 52, "sector 2")  # The planted slow sector-2 lap is found first.
    assert flags[0]["reason_delta"] > 3.5 and flag_laps(laps.head(50)) == []  # Too few laps -> nothing flagged.


def test_export_matches_api(client, db, tmp_path):  # The Phase 7 "done when": exported JSON equals the API output.
    out = tmp_path / "data"  # Export into a temporary folder.
    summary = E.run_export(Q.connect(db), out)  # Write every file.
    assert summary["races"] == 1 and summary["files"] == 5 + len(E.SESSION_FILES)  # One race; 5 shared files plus one per race file.
    assert E.read(out / "seasons.json.gz") == client.get("/seasons").json()  # Each exported file must equal what the API returns.
    assert E.read(out / "seasons" / "2026" / "events.json.gz") == client.get("/seasons/2026/events").json()  # Same for the events file...
    assert E.read(out / "seasons" / "2026" / "pace.json.gz") == client.get("/seasons/2026/pace").json()  # ...and the pace file.
    for name in E.SESSION_FILES:  # Every per-session file.
        assert E.read(out / "sessions" / "100" / f"{name}.json.gz") == client.get(f"/sessions/100/{name}").json(), name  # And every per-race file.


def test_marshal_sectors():  # Where yellow flags are drawn on the map.
    from hammer.api.track import sector_starts  # The function under test.

    mark = lambda n, x, y: {"number": n, "trackPosition": {"x": x, "y": y}}  # One corner or sector marker.
    info = {"x": [0, 10, 10, 0, 0], "y": [0, 0, 10, 10, 0], "corners": [mark(1, 10, 0), mark(2, 10, 10)], "marshalSectors": [mark(2, 10, 10), mark(1, 0, 0)]}  # A square lap of 40 m.
    ours = [{"number": 1, "progress": 0.25}, {"number": 2, "progress": 0.5}]  # The same corners on our map.
    assert sector_starts(info, ours) == [0.0, 0.5]  # In number order.
    assert sector_starts(info, [{"number": 1, "progress": 0.15}, {"number": 2, "progress": 0.4}]) == [0.9, 0.4]  # Their line starts 10 % of a lap earlier than ours: everything moves with it.
    assert sector_starts(info, [{"number": 1, "progress": 0.4}, {"number": 2, "progress": 0.5}]) == []  # Another layout.


def test_renumbered_sectors_are_left_out(db, tmp_path):  # Silverstone's marshal sectors got new numbers in 2024.
    con = Q.connect(db)  # Race 100 is in 2026.
    name = con.execute("select circuit_short_name from dim_session where session_key = 100").fetchone()[0]  # Its circuit.
    for seasons, want in (([2025, 2026], [0.0, 0.5]), ([2023], None)):  # Right for this race, then only for older ones.
        (tmp_path / f"{name}.json").write_text(json.dumps({"points": [], "sectors": [0.0, 0.5], "sector_seasons": seasons}), encoding="utf-8")  # The saved outline.
        assert Q.track(con, 100, tracks_dir=tmp_path).get("sectors") == want  # Kept, or left out.


def test_a_race_with_lap_times_only_exports_fewer_files(db, tmp_path):  # Most races before 2018 have no car data, so most pages have nothing to show.
    with duckdb.connect(str(db)) as c:  # Change the tiny database:
        c.execute("update dim_session set track_length_m = null")  # no telemetry means no measured track length.
    con = Q.connect(db)  # Open it for reading.
    out = tmp_path / "data"  # Export here.
    E.run_export(con, out)  # Write the files.
    assert sorted(p.name.split(".")[0] for p in (out / "sessions" / "100").iterdir()) == sorted(E.LAPS_ONLY)  # Only the files that mean something.
    assert Q.replay_timeline(con, 100)["full"] is False  # The website reads this to hide the other pages.


def test_track_outline():  # A square "circuit" becomes evenly spaced points in a 0-1 box; corners land at the right progress.
    x = [0, 1, 2, 3, 4, 4, 4, 4, 4, 3, 2, 1, 0, 0, 0, 0, 0]  # A 4 x 4 square, clockwise, back to the start.
    y = [0, 0, 0, 0, 0, 1, 2, 3, 4, 4, 4, 4, 4, 3, 2, 1, 0]  # A fake track outline, as heights.
    out = TR.build_outline(x, y, rotation=0, corners=[(1, 4, 0), (2, 4, 4)])  # Corners at the first two turns.
    assert len(out["points"]) == TR.N_POINTS and out["aspect"] == 1.0  # Square: as tall as it is wide.
    assert out["points"][0] == [0.0, 0.0] and max(max(p) for p in out["points"]) == 1.0  # Starts at the line, fits 0-1.
    assert [c["progress"] for c in out["corners"]] == [0.25, 0.5]  # A quarter and half way round.
    assert TR.build_outline(x, y, rotation=90, corners=[])["aspect"] == 1.0  # Rotating a square keeps it square.


def test_track_from_openf1_positions(monkeypatch):  # Positions -> outline; works when the circuit-info site is down.
    import httpx  # To fake a network failure.

    from hammer.sources import openf1  # The client we replace with a fake.

    square = [{"x": x, "y": y} for x, y in zip([0, 1, 2, 3, 4, 4, 4, 4, 4, 3, 2, 1, 0, 0, 0, 0] * 4,  # 64 points round a square...
                                                [0, 0, 0, 0, 0, 1, 2, 3, 4, 4, 4, 4, 4, 3, 2, 1] * 4, strict=True)]  # ...(four laps of it).
    answers = {"sessions": [{"circuit_key": 7}], "location": square}  # What the fake OpenF1 returns per endpoint.
    monkeypatch.setattr(openf1, "get", lambda endpoint, **params: answers[endpoint])  # No real network.

    def offline(*a, **k):  # Pretends the circuit-info site cannot be reached.
        raise httpx.ConnectError("offline")  # The same error a real outage gives.

    monkeypatch.setattr(httpx, "get", offline)  # Every httpx.get now fails.
    out = TR.fetch_outline(100, 2026, 1, "2026-01-01T12:00:00", "2026-01-01T12:01:30")  # Build from the fake positions.
    assert len(out["points"]) == TR.N_POINTS and out["corners"] == [] and out["aspect"] == 1.0  # Outline still made, no corners.
    answers["location"] = square[:10]  # Too few points to draw a circuit.
    with pytest.raises(ValueError, match="position points"):  # Refused with a clear reason.
        TR.fetch_outline(100, 2026, 1, "a", "b")  # Same call, too little data.


def test_race_recap(db):  # Phase 20: a draft with a made-up number is rejected; the facts are the fallback.
    assert R.bad_numbers("Won by 3.0 s after three stops on lap 12", ["lap 12, gap 3"]) == []  # "3.0", "three" = 3.
    assert R.bad_numbers("finished tenth", ["P1"]) == ["10.0"]  # Ordinal words are checked too.
    con = Q.connect(db)  # The tiny race.
    facts = R.race_facts(con, 100)  # Its facts.
    assert any(f.startswith("Finished P1 (winner)") for f in facts)  # The winner is named.
    drafts = iter(["They won by 99 laps.", "A clean race."])  # First draft invents 99, second is fine.
    r = R.write_recap(con, 100, complete=lambda p: next(drafts))  # Write a recap with fake AI drafts.
    assert (r["source"], r["tries"], r["text"]) == ("llm", 2, "A clean race.")  # Second draft accepted.
    r = R.write_recap(con, 100, complete=lambda p: "It took 999 laps.", tries=2)  # Always wrong.
    assert r["source"] == "facts" and r["text"] == " ".join(facts)  # Falls back to the facts alone.


def test_recap_rejects_made_up_names():  # The small local model once wrote "Kimi Alesi" and "Haajar".
    facts = ["Finished P3: Kimi Antonelli (Mercedes).", "Biggest climb: Isack Hadjar."]  # The only names it may use.
    assert R.bad_names("Kimi Antonelli's Mercedes was third. The track was dry. Hadjar climbed to P9 at 30 Celsius.", facts) == []  # All fine.
    assert R.bad_names("The podium went to Kimi Alesi. Haadjar climbed.", facts) == ["Alesi", "Haadjar"]  # Made up; misspelt, also as the first word.


def test_official_result_beats_the_road(db, monkeypatch):  # BBB crossed the line first but was disqualified, like Russell at Spa 2024.
    row = {"status": "Finished", "team": "Team", "laps": 1}  # Shared parts.
    official = {(1, 1): {**row, "position": 1, "grid": 0, "name": "Ann Lee"}, (1, 2): {**row, "status": "Disqualified", "position": None, "grid": 2, "name": "Bob Ray"}}  # The official result.
    for module in (Q, R):  # Both read it.
        monkeypatch.setattr(module, "official_places", lambda season: official)  # Use it.
    monkeypatch.setattr(Q, "MIN_PACE_LAPS", 1)  # The tiny race has only 2 laps per driver.
    con = Q.connect(db)  # The tiny race.
    assert (Q.events(con, 2026)[0]["winner"], Q.events(con, 2026)[0]["race_laps"]) == ("AAA", 1)  # The race list: official winner and length.
    assert {p["driver"]: p["finish"] for p in Q.season_pace(con, 2026)} == {"AAA": 1, "BBB": None}  # The season page.
    facts = " ".join(R.race_facts(con, 100))  # The recap.
    assert "Finished P1 (winner): Ann Lee (Team), started from the pit lane." in facts and "Disqualified after the race: Bob Ray (Team), who had crossed the line P1." in facts


def test_ask_retries_broken_sql(db):  # Phase 21: SQL that fails is sent back to the LLM once with the error.
    drafts = iter(["select nope from dim_driver", "select name_acronym from dim_driver order by 1"])  # Bad column, then good.
    r = A.ask(Q.connect(db), "Which drivers?", complete=lambda p: next(drafts))  # Ask with fake drafts: the first is broken SQL.
    assert r["sql"] == "select name_acronym from dim_driver order by 1" and len(r["rows"]) == 2  # The second draft worked.
    with pytest.raises(A.UnsafeSQL, match="last SQL"):  # Always broken: a clear error with the SQL.
        A.ask(Q.connect(db), "x", complete=lambda p: "select nope from dim_driver")  # Every draft broken: refused.


def test_ask_cannot_read_files(db, client):  # Security: file-reading SQL is stopped twice, by the guard and by the lock.
    for sql in ("select * from dim_driver, read_csv_auto('pyproject.toml')", "select * from dim_driver, parquet_scan('x')",  # File-reading tricks...
                "select * from dim_driver where 1 in (select * from query('select 1'))"):  # ...including a query inside a query.
        with pytest.raises(A.UnsafeSQL):  # The guard says no.
            A.guard(sql)  # Each must be refused by the guard.
    con = Q.connect(db)  # A fresh connection...
    A.lock(con)  # ...locked like /ask locks it.
    with pytest.raises(duckdb.Error):  # Even SQL that skips the guard cannot read a file.
        con.execute("select * from read_csv_auto('pyproject.toml')")  # And the locked connection refuses to read a file too.
    assert client.get("/health", headers={"host": "evil.example"}).status_code == 400  # Unknown host name: refused.


def test_core_result_adds_locked_test(tmp_path):  # The sealed-race score rides along with the walk-forward report.
    from hammer.api import queries as Q  # The function under test.
    report = tmp_path / "report.json"  # A fake walk-forward report...
    report.write_text('{"rows": 1}', encoding="utf-8")  # ...with one field.
    assert "locked" not in Q.core_result(report)  # No locked file yet: nothing added.
    (tmp_path / "locked_test.json").write_text('{"rows": 5}', encoding="utf-8")  # Now the sealed score exists...
    assert Q.core_result(report)["locked"] == {"rows": 5}  # ...and is added under "locked".
    assert Q.core_result(tmp_path / "missing.json") == {}  # No report at all: empty answer.
