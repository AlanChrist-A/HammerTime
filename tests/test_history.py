"""
WHAT: tests for the races before 2023 (ingest/history.py + clean/history.py), on a tiny made-up race.
WHY: old races have no clock times and share car numbers, so our own rules fill those in; a mistake would look like real data.
RUN: `uv run pytest tests/test_history.py`. No download needed.
"""

from datetime import timedelta  # A length of time.

import polars as pl  # Builds the tiny tables.

from hammer.api import track as TR  # Track outlines.
from hammer.clean import checks  # The same quality checks as real data.
from hammer.clean import history as C  # The code under test.
from hammer.ingest import history as H  # Ids and circuit names.

ENTRIES = pl.DataFrame({  # Two rounds: Häkkinen and Ralf in both; Hill and a stand-in share car 3.
    "entry_id": [1, 2, 3, 4, 5, 6], "round": [1, 1, 1, 2, 2, 2], "season": [2000] * 6, "driver_id": [10, 11, 12, 10, 11, 13],  # Who raced where.
    "number": [8, 6, 3, 8, 6, 3], "code": [None, "SCH", None, None, "SCH", None], "first": ["Mika", "Ralf", "Damon", "Mika", "Ralf", "Damon"],  # Numbers and codes.
    "last": ["Häkkinen", "Schumacher", "Hill", "Häkkinen", "Schumacher", "Hilton"], "team": ["McLaren", "Jordan", "Jordan", "McLaren", "Jordan", "Jordan"],  # Names.
    "grid": [1, 2, 3, 1, 2, 3], "position": [2, 1, 3, 1, 2, 3], "start": ["2000-03-08T03:00:00+00:00"] * 6, "date": ["2000-03-08"] * 6,  # Start and result.
})


def fake_database(monkeypatch):  # Swaps the big download for this race: car 8 laps in 90 s, car 6 in 91 s, car 3 stops after one lap.
    laps = pl.DataFrame({"entry_id": [1, 1, 2, 2, 3], "lap_number": [1, 2, 1, 2, 1], "position": [1, 1, 2, 2, 3], "lap_duration": [90.0, 90.0, 91.0, 91.0, 95.0]})  # Laps.
    stops = pl.DataFrame({"entry_id": [1], "lap_id": [1], "lap_number": [1]})  # Car 8 pits at the end of lap 1.
    monkeypatch.setattr(H, "jolpica", lambda: {"entries": ENTRIES, "laps": laps, "stops": stops})  # Use them.
    C.season_entries.cache_clear()  # Forget any earlier season.


def test_numbers_and_codes_are_unique():  # One driver per number and per code within a season.
    who = C.identities(ENTRIES)  # Decide them.
    assert who[10] == (8, "HAK") and who[11] == (6, "SCH")  # No accent; the official code is kept.
    assert who[12] == (3, "HIL") and who[13] == (103, "DHI")  # The stand-in in car 3 becomes 103, and his code avoids HIL.


def test_a_race_from_lap_times(monkeypatch):  # Lap times only -> laps with a clock, race order, stints.
    fake_database(monkeypatch)  # No download.
    s = {"season": 2000, "round": 1, "session": "R", "session_key": H.keys(2000, 1)[1], "source": "jolpica"}  # The race.
    tables, _ = C.build_tables(s)  # Build it.
    laps = tables["laps"].filter(pl.col("driver_number") == 8)  # Häkkinen's laps.
    assert (laps["end"] - laps["start"]).dt.total_seconds().to_list() == [90, 90] and laps["start"][1] == laps["end"][0]  # Lap 2 starts where lap 1 ended.
    assert laps["is_pit_in_lap"].to_list() == [True, False] and laps["is_pit_out_lap"].to_list() == [False, True]  # In on lap 1, out on lap 2.
    places = tables["position"].filter(pl.col("driver_number") == 8)["position"].to_list()  # His places over time.
    assert places == [1, 2]  # Led on the road; the official result says 2nd, e.g. after a penalty.
    stints = tables["stints"].filter(pl.col("driver_number") == 8)  # His stints.
    assert stints.select("lap_start", "lap_end").rows() == [(1, 1), (2, 2)] and stints["compound"].null_count() == 2  # Two stints, tyres unknown.
    for name, df in tables.items():  # Every table...
        checks.validate(name, df)  # ...passes the same checks as modern data.


def test_ids_never_clash_with_openf1():  # OpenF1's session keys are below 100,000.
    assert H.keys(2000, 1) == (2000010, 2000011) and H.keys(2022, 22) == (2022220, 2022221)  # Ours are about two million.


def test_a_drawing_starts_at_the_line_and_follows_the_cars(tmp_path, monkeypatch):  # An old track drawing -> points in driving order.
    (tmp_path / "square-1.svg").write_text('<svg><path class="a" d="M0 0 L100 0 L100 100 L0 100 Z"/></svg>', encoding="utf-8")  # A square, drawn clockwise from the top left (SVG counts y downwards).
    (tmp_path / "old_tracks.json").write_text('{"square-1": {"start": 0.25, "reverse": true}}', encoding="utf-8")  # The lap starts at the top right corner and runs the other way.
    monkeypatch.setattr(H, "drawing", lambda layout: tmp_path / f"{layout}.svg")  # Use our drawing...
    monkeypatch.setattr(TR, "CONFIG_DIR", tmp_path)  # ...and our start line.
    x, y = TR.drawing_points("square-1")  # Read it.
    quarter = len(x) // 4  # One side of the square.
    assert abs(x[0] - 100) < 1 and abs(y[0]) < 1  # Starts at the top right...
    assert abs(x[quarter]) < 1 and abs(y[quarter]) < 1  # ...then goes to the top left...
    assert abs(x[2 * quarter]) < 1 and abs(y[2 * quarter] + 100) < 1  # ...then to the bottom left (y now counts upwards).


def test_laps_are_put_on_one_clock():  # Missing or wrong start times in the 2018-2022 source.
    t0 = pl.Series(["2020-09-06T13:00:00"]).str.to_datetime(time_unit="ms", time_zone="UTC")[0]  # Lights out.
    at = lambda s: None if s is None else t0 + timedelta(seconds=s)  # Seconds -> clock time.
    laps = pl.DataFrame({"driver_number": [1] * 4 + [2] * 2, "lap_number": [1, 2, 3, 4, 1, 2], "lap_ms": [90000] * 6, "start": [at(s) for s in (0, 90, 1680, 270, None, None)]})  # Car 1's lap 3 is dated 25 minutes late (Monza 2020); car 2 has no times at all (Bahrain 2018).
    got = [(s - t0).total_seconds() for s in C.one_clock(laps, t0)["start"]]  # Seconds since lights out.
    assert got == [0, 90, 180, 270, 0, 90]  # Every lap begins where the last one ended.


def test_a_missing_lap_still_takes_time(monkeypatch):  # Lap 2 of car 8 is not in the source: lap 3 must not start 90 s too early.
    fake_database(monkeypatch)  # Start from the usual race.
    data = H.jolpica()  # Its tables...
    laps = pl.DataFrame({"entry_id": [1, 1, 2, 2, 2], "lap_number": [1, 3, 1, 2, 3], "position": [1, 1, 2, 2, 2], "lap_duration": [90.0, 90.0, 91.0, 95.0, 91.0]})  # ...with a hole.
    monkeypatch.setattr(H, "jolpica", lambda: {**data, "laps": laps})  # Use it.
    tables, _ = C.build_tables({"season": 2000, "round": 1, "session": "R", "session_key": H.keys(2000, 1)[1], "source": "jolpica"})  # Build.
    car = tables["laps"].filter(pl.col("driver_number") == 8)  # Häkkinen.
    assert car["lap_number"].to_list() == [1, 3] and (car["start"][1] - car["start"][0]).total_seconds() == 185  # 90 s + the usual 95 s of lap 2; no invented lap in the table.


def test_slid_laps_are_moved_back():  # The source lost lap 3 of car A, so every later sector time and pit stop stands one lap too early (Bahrain 2018).
    times = [90000 + 100 * n for n in range(20)]  # Twenty different lap times.
    def car(name, sums, pit):  # One car; sums = its three sectors together.
        return pl.DataFrame({"driver": name, "lap": range(1, 21), "lap_ms": times, "s1_ms": [None if s is None else s - 60000 for s in sums], "s2_ms": 30000, "s3_ms": 30000,
                             "i1_kph": 200, "i2_kph": 200, "st_kph": 300, "is_pit_out": False, "is_pit_in": [n == pit for n in range(1, 21)]})  # Speeds do not matter here.

    out = C.realign(pl.concat([car("A", times[:2] + times[3:] + [None], 9), car("B", times, 9)], how="vertical_relaxed"))  # Car A slid; car B is fine.
    a, b = (out.filter(pl.col("driver") == d) for d in "AB")  # Split again.
    sums = [None if x is None else x + 60000 for x in a["s1_ms"]]  # Car A's sectors after the repair.
    assert sums == times[:2] + [None] + times[3:]  # In step again; the lost lap stays empty.
    assert a.filter("is_pit_in")["lap"].to_list() == [10] and b.filter("is_pit_in")["lap"].to_list() == [9]  # Its stop moved too; car B did not change.
