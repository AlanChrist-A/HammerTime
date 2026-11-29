"""
WHAT: tests for the small measuring functions in explore/session_probe.py and explore/compare_chart.py.
WHY: the Phase 0 numbers (sample rate, resolution, distance) drive later design, so the math must be right.
HOW TO RUN: `uv run pytest`. No internet needed: every test uses made-up data with a known answer.
"""

import pandas as pd  # Table library, used to build fake telemetry.

from hammer.explore.compare_chart import add_distance  # Distance-from-speed function.
from hammer.explore.session_probe import sample_intervals_ms, value_resolution  # Rate and resolution functions.


def test_sample_interval_of_steady_4hz_data():  # Readings exactly every 250 ms should measure as 4 Hz.
    times = pd.Series(pd.date_range("2024-09-01", periods=100, freq="250ms", tz="UTC"))  # 100 timestamps, 250 ms apart.
    result = sample_intervals_ms(times)  # Measure.
    assert result["median_ms"] == 250.0  # Typical gap is 250 ms.
    assert result["approx_hz"] == 4.0  # 1000 / 250 = 4 readings per second.


def test_sample_interval_ignores_duplicates_and_order():  # Duplicate and shuffled timestamps must not break the measurement.
    texts = ["2024-01-01T00:00:00.500", "2024-01-01T00:00:00", "2024-01-01T00:00:00", "2024-01-01T00:00:01"]  # Shuffled, with one duplicate.
    times = pd.Series(pd.to_datetime(texts, format="ISO8601"))  # Text -> timestamps. ISO8601 = the standard YYYY-MM-DDTHH:MM:SS format.
    assert sample_intervals_ms(times)["median_ms"] == 500.0  # Real gaps are 500 ms and 500 ms.


def test_value_resolution_finds_smallest_step():  # Speeds in whole km/h should give a resolution of 1.
    speeds = pd.Series([300, 302, 301, 301, None, 305])  # Includes a duplicate and a blank on purpose.
    assert value_resolution(speeds) == 1.0  # Smallest step between distinct values is 1 km/h.


def test_add_distance_at_constant_speed():  # 360 km/h = 100 m/s, so 10 seconds should cover 1000 m.
    tel = pd.DataFrame({  # Fake telemetry: 11 readings, 1 second apart, all at 360 km/h.
        "date": pd.date_range("2024-09-01", periods=11, freq="1s", tz="UTC"),  # 0 s to 10 s.
        "speed": [360] * 11,  # Same speed every reading.
    })
    out = add_distance(tel)  # Add the distance column.
    assert out["distance"].iloc[0] == 0  # Distance starts at 0. iloc[0] = first row.
    assert abs(out["distance"].iloc[-1] - 1000) < 1e-9  # Ends at 1000 m (allowing a tiny rounding error). iloc[-1] = last row.
