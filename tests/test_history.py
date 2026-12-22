"""
WHAT: tests for the races before 2023 (ingest/history.py + clean/history.py), on a tiny made-up race.
WHY: old races have no clock times and share car numbers, so our own rules fill those in; a mistake would look like real data.
RUN: `uv run pytest tests/test_history.py`. No download needed.
"""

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
