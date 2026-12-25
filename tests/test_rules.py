"""
WHAT: tests for clean/rules.py and clean/checks.py on tiny made-up tables with answers we can work out by hand.
WHY: every gold table and the clean-lap flag depend on these rules being right.
RUN: `uv run pytest`.
"""

from datetime import UTC, datetime, timedelta  # To build test timestamps.

import numpy as np  # Arrays.
import pandera.polars as pa  # Pandera, the rules library: its error type is checked below.
import polars as pl  # Tables.
import pytest  # Test runner; pytest.raises checks that an error happens.

from hammer.clean import checks, rules  # The code under test.

T0 = datetime(2024, 9, 1, 13, 0, tzinfo=UTC)  # A fixed start time for made-up data.


def iso(seconds: float) -> str:  # Time T0 + seconds, written the way OpenF1 writes it.
    return (T0 + timedelta(seconds=seconds)).isoformat()  # e.g. 2024-09-01T13:00:01.500000+00:00.


def test_clean_car_data_drops_and_counts():  # Duplicates, the 104 placeholder and impossible speeds are removed and counted.
    car = pl.DataFrame({"driver_number": 1, "date": [iso(0), iso(0), iso(1), iso(2), iso(3), iso(4)],  # Row 2 repeats row 1.
                        "throttle": [50, 50, 104, 100, 90, 90], "speed": [200, 200, 210, 500, 220, 230],  # Throttle 104 and speed 500 are bad.
                        "n_gear": [7, 7, 7, 7, 128, 7], "brake": [100, 100, 0, 0, 0, 104]})  # Gear 128 and brake 104 are bad.
    clean, counts = rules.clean_car_data(car)  # Run it.
    assert counts == {"car_data_duplicate": 1, "car_data_throttle_over_100": 1, "car_data_speed_out_of_range": 1,  # One of each...
                      "car_data_gear_out_of_range": 1, "car_data_brake_placeholder": 1}  # ...rule.
    assert clean.height == 1 and clean["brake"].to_list() == [1]  # One good row left; brake 100 became 1.


def test_lap_distance_constant_speed():  # 36 km/h = 10 m/s, readings at 0.5 s, 1.5 s ... 9.5 s, lap lasts 10 s.
    t = np.arange(0.5, 10, 1.0)  # Reading times.
    d, length = rules.lap_distance(t, np.full(t.size, 36.0), 10.0)  # Run it.
    assert d[0] == pytest.approx(5) and d[-1] == pytest.approx(95)  # 0.5 s x 10 m/s, then 9.5 s x 10 m/s.
    assert length == pytest.approx(100)  # 10 s x 10 m/s.


def test_resample_step_and_linear():  # Speed is drawn as a line between readings; brake keeps the last value.
    out = rules.resample(np.array([0.0, 20.0]), {"speed": np.array([100, 200]), "brake": np.array([0, 1])}, np.array([0, 10, 20]))  # Two readings, three points.
    assert out["speed"].tolist() == [100, 150, 200]  # Half-way = half-way speed.
    assert out["brake"].tolist() == [0, 0, 1]  # Brake changes only at the reading where it changed.


def test_attach_laps_labels_and_drops():  # Readings get their lap; readings outside timed laps are dropped.
    laps = pl.DataFrame({"driver_number": [1, 1], "lap_number": [2, 3], "start": [T0, T0 + timedelta(seconds=10)],  # Two laps of 10 s.
                         "end": [T0 + timedelta(seconds=10), None]})  # Lap 3 is untimed (no end).
    car = pl.DataFrame({"driver_number": [1, 1, 1], "date": [T0 - timedelta(seconds=1), T0 + timedelta(seconds=5), T0 + timedelta(seconds=12)]})  # Before, in lap 2, in lap 3.
    out = rules.attach_laps(car, laps)  # Run it.
    assert out["lap_number"].to_list() == [2]  # Only the reading inside the timed lap is kept.


def test_track_status_periods():  # Yellow, SC, VSC and red are turned into periods.
    rc = pl.DataFrame({"date": [iso(0), iso(5), iso(10), iso(20), iso(30), iso(40), iso(50)],  # Seven messages in time order.
                       "flag": ["YELLOW", "CLEAR", None, "GREEN", None, None, "RED"],  # Their flags.
                       "scope": ["Sector", "Sector", None, "Track", None, None, "Track"],  # Their scopes.
                       "sector": [3, 3, None, None, None, None, None],  # Marshal sector for the yellow.
                       "message": ["YELLOW IN TRACK SECTOR 3", "CLEAR IN TRACK SECTOR 3", "SAFETY CAR DEPLOYED", "TRACK CLEAR",  # The texts.
                                   "VIRTUAL SAFETY CAR DEPLOYED", "VIRTUAL SAFETY CAR ENDING", "RED FLAG"]})  # More texts.
    out = rules.track_status_periods(rc, T0 + timedelta(seconds=60))  # The session ends at 60 s.
    got = [(r["status"], int((r["start"] - T0).total_seconds()), int((r["end"] - T0).total_seconds())) for r in out.iter_rows(named=True)]  # Simplify for comparison.
    assert got == [("YELLOW", 0, 5), ("SC", 10, 20), ("VSC", 30, 40), ("RED", 50, 60)]  # Red runs to the session end.
    assert out["called_in"].to_list() == [None, None, T0 + timedelta(seconds=40), None]  # Only the VSC had its end announced.


def test_safety_car_called_in():  # The 2026 short messages, and a safety car sent out again before the restart.
    text = ["VSC DEPLOYED", "VSC ENDING", "SAFETY CAR DEPLOYED", "SAFETY CAR IN THIS LAP", "SAFETY CAR DEPLOYED", "SAFETY CAR IN THIS LAP", "TRACK CLEAR"]  # In time order, 10 s apart.
    rc = pl.DataFrame({"date": [iso(i * 10) for i in range(7)], "message": text, "flag": [None] * 6 + ["CLEAR"], "scope": [None] * 6 + ["Track"]})  # As race control sends them.
    out = rules.track_status_periods(rc, T0 + timedelta(seconds=90))  # The session ends at 90 s.
    got = [(r["status"], *(int((r[k] - T0).total_seconds()) for k in ("start", "called_in", "end"))) for r in out.iter_rows(named=True)]  # Simplify for comparison.
    assert got == [("VSC", 0, 10, 10), ("SC", 20, 50, 60)]  # One safety car period; the second "in this lap" counts.


def test_race_events():  # Blue flags, warnings and restarts.
    text = ["WAVED BLUE FLAG FOR CAR 2 (SAR) TIMED AT 14:32:11", "BLACK AND WHITE FLAG FOR CAR 10 (GAS) - TRACK LIMITS", "STANDING START", "RED FLAG", "TRACK CLEAR",  # The first standing start is not a restart.
            "SESSION STARTED", "SAFETY CAR WILL ENTER PITS: ROLLING START PROCEDURE", "RED FLAG", "RACE WILL RESUME AT 15:33 - STANDING START PROCEDURE", "SESSION STARTED"]  # The second restart never says "standing start".
    flags = ["BLUE", "BLACK AND WHITE", None, "RED", "CLEAR", None, None, "RED", None, None]  # Their flags.
    out = rules.race_events(pl.DataFrame({"date": [iso(i * 10) for i in range(10)], "message": text, "flag": flags}))  # 10 s apart.
    got = [(r["kind"], r["driver_number"], *(r[k] and int((r[k] - T0).total_seconds()) for k in ("happened_at", "ends_at")), r["detail"]) for r in out.iter_rows(named=True)]  # Simplify for comparison.
    assert got == [("BLUE", 2, 0, None, None), ("BLACK AND WHITE", 10, 10, None, "track limits"), ("RESTART", None, 50, 60, "rolling"), ("MESSAGE", None, 80, None, "Race will resume at 15:33: standing start procedure"), ("RESTART", None, 90, 90, "standing")]  # All five.
    checks.validate("race_event", out)  # And they pass the quality rules.


def test_race_control_news():  # Messages worth telling become normal sentences; routine ones are left out.
    assert rules.told("LAPPED CARS WILL NOT BE ALLOWED TO OVERTAKE") == "Lapped cars may not overtake the safety car"  # Abu Dhabi 2021, lap 56...
    assert rules.told("LAPPED CARS 4 (NOR) - 14 - 31 - 16 - 5 TO OVERTAKE SAFETY CAR") == "Lapped cars may overtake the safety car: only #4, #14, #31, #16, #5"  # ...and lap 57.
    assert rules.told("FIA STEWARDS: TURN 4 INCIDENT INVOLVING CARS 44 (HAM) AND 33 (VER) UNDER INVESTIGATION - CAUSING A COLLISION") == "Turn 4 incident involving #44 and #33 under investigation: causing a collision"  # A crash.
    assert rules.told("5 SECOND TIME PENALTY FOR CAR 1 (VER) - SPEEDING IN THE PIT LANE 15:04:11") == "5-second time penalty for #1: speeding in the pit lane"  # A penalty, without the time of day.
    assert [rules.told(m) for m in ("DRS ENABLED", "CAR 44 (HAM) TIME 1:32.165 DELETED - TRACK LIMITS AT TURN 4", "PENALTY SERVED")] == [None] * 3  # Routine.


def test_corners_found_and_measured():  # One slow corner at 500 m; braking from 400 m; full throttle back at 600 m.
    d = np.arange(0, 1000, 10)  # 0-990 m every 10 m.
    speed = np.where(d < 400, 300, np.where(d <= 500, 300 - (d - 400) * 2, 100 + (d - 500) * 2))  # Flat, slow down to 100 at 500 m, speed up at the same rate (a symmetric dip, so smoothing keeps the low point at 500 m).
    speed = np.minimum(speed, 300).astype(float)  # Cap at 300 km/h.
    tele = pl.DataFrame({"driver_number": 1, "lap_number": 2, "distance_m": d, "speed": speed,  # One lap.
                         "brake": ((d >= 400) & (d < 500)).astype(int), "throttle": np.where(d >= 600, 100.0, 0.0)})  # Brake 400-490 m, full throttle from 600 m.
    corners = rules.find_corners(tele)  # Find corners.
    assert corners == [500]  # The single slow point.
    row = rules.corner_metrics(tele, corners).row(0, named=True)  # Measure the lap at that corner.
    assert (row["min_speed_kmh"], row["brake_start_m"], row["full_throttle_m"]) == (100, -100, 100)  # 100 km/h, braking 100 m before, throttle 100 m after.


def test_pandera_stops_duplicate_laps():  # A silver table that breaks a rule stops the build.
    laps = pl.DataFrame({"driver_number": [1, 1], "lap_number": [2, 2], "lap_duration": [90.0, 90.0],  # The same lap twice.
                         "is_pit_in_lap": [False, False], "has_glitch": [False, False]})  # Other required columns.
    with pytest.raises(pa.errors.SchemaErrors):  # Passes only if the code inside raises Pandera's "rules failed" error.
        checks.validate("laps", laps)  # Should fail the unique rule.
