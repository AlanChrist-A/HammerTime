"""
WHAT: draws one chart comparing the fastest laps of two drivers in one session:
      speed, throttle and brake, plotted against distance along the lap.
WHY: the Phase 0 "done when" check, and a first look at whether the telemetry makes sense.
     Plotting against distance (not time) lines up the same corner for both drivers.
USED BY: cli.py (`hammer compare`).
USES: sources/openf1.py, pandas, matplotlib (Python's standard charting library), config.py.
SAFE TO CHANGE: the drivers (CLI options), the chart size and the panels drawn.
"""

import matplotlib  # matplotlib = the charting library.

matplotlib.use("Agg")  # "Agg" draws straight to an image file with no window, so it also works with no screen (for example in CI).
import matplotlib.pyplot as plt  # pyplot = matplotlib's simple drawing commands. Imported after .use(), as matplotlib requires.
import pandas as pd  # Table library.

from hammer.config import PHASE0_DIR, SESSION_NAMES  # Results folder and session-name mapping.
from hammer.explore.session_probe import parse_dates  # Reuses our "API rows -> table with timestamps" helper.


def add_distance(tel: pd.DataFrame) -> pd.DataFrame:  # Adds a "distance" column (metres since the lap start) to a telemetry table.
    tel = tel.sort_values("date").copy()  # Put rows in time order. copy() avoids changing the caller's table by accident.
    seconds = tel["date"].diff().dt.total_seconds().fillna(0)  # Time between each reading and the one before; the first row gets 0.
    metres_per_second = tel["speed"] / 3.6  # km/h to m/s: 1 km/h = 1000 m / 3600 s = 1/3.6 m/s.
    tel["distance"] = (metres_per_second * seconds).cumsum()  # Distance = speed x time, added up row by row (cumsum = running total).
    return tel  # The table with the new column. This is an ESTIMATE: speed only arrives ~3.7 times per second.


def fastest_lap_telemetry(openf1, session_key: int, driver_number: int):  # Returns (lap row, telemetry of that lap) for one driver.
    laps = pd.DataFrame(openf1.get("laps", session_key=session_key, driver_number=driver_number))  # All laps of this driver.
    laps = laps[laps["lap_duration"].notna() & (laps["is_pit_out_lap"] != True)]  # Keep timed laps, and drop laps leaving the pits (slow by design).
    lap = laps.loc[laps["lap_duration"].idxmin()]  # idxmin() finds the row with the smallest lap time: the fastest lap.
    start = pd.Timestamp(lap["date_start"])  # When the lap started.
    end = start + pd.Timedelta(seconds=float(lap["lap_duration"]))  # Start + lap time = when it ended.
    car = parse_dates(openf1.get("car_data", session_key=session_key, driver_number=driver_number))  # All car data (cached after the probe).
    tel = car[(car["date"] >= start) & (car["date"] <= end)]  # Keep only readings inside the lap window.
    return lap, add_distance(tel)  # The lap facts and its telemetry with distance.


def compare_fastest_laps(year: int, location: str, session_type: str, d1: str | None = None, d2: str | None = None):  # Draws and saves the chart.
    from hammer.sources import openf1  # Our OpenF1 client.

    session = openf1.find_session(year, location, SESSION_NAMES[session_type])  # Which session.
    key = session["session_key"]  # Its OpenF1 ID.
    drivers = {d["name_acronym"]: d for d in openf1.get("drivers", session_key=key)}  # 3-letter code -> driver info, e.g. "LEC" -> {...}.
    by_number = {d["driver_number"]: code for code, d in drivers.items()}  # Car number -> code, e.g. 16 -> "LEC".

    if d1 is None or d2 is None:  # No drivers given, so use the top two finishers.
        results = sorted(  # Session results with a position, best first.
            (r for r in openf1.get("session_result", session_key=key) if r.get("position")),  # Skip rows with no position (e.g. did not start).
            key=lambda r: r["position"],  # Sort by finishing position.
        )
        d1 = d1 or by_number[results[0]["driver_number"]]  # Winner's code, unless given.
        d2 = d2 or by_number[results[1]["driver_number"]]  # Runner-up's code, unless given.

    fig, (ax_speed, ax_throttle, ax_brake) = plt.subplots(  # One figure with three panels stacked vertically.
        3, 1, figsize=(12, 8), sharex=True, gridspec_kw={"height_ratios": [3, 1, 1]}  # sharex = same distance axis; speed panel 3x taller.
    )
    used_colours = set()  # Colours already used, so the two lines never look the same.
    for code, line_style in ((d1, "-"), (d2, "--")):  # One pass per driver. The second driver is also drawn dashed ("--"), so teammates stay apart.
        info = drivers[code]  # That driver's details.
        colour = f"#{info.get('team_colour') or '888888'}".lower()  # Team colour as hex, e.g. "#e8002d". lower() so "00D2BE" and "00d2be" count as the same.
        if colour in used_colours:  # Same team colour as the first driver (teammates)?
            colour = "#000000" if colour != "#000000" else "#ff8700"  # Use black instead (or orange if the team colour is black). The chart background is white.
        used_colours.add(colour)  # Remember it.
        lap, tel = fastest_lap_telemetry(openf1, key, info["driver_number"])  # Fastest lap and its telemetry.
        label = f"{code} {float(lap['lap_duration']):.3f}s (lap {int(lap['lap_number'])})"  # e.g. "LEC 81.432s (lap 40)". :.3f = 3 decimals.
        ax_speed.plot(tel["distance"], tel["speed"], color=colour, linestyle=line_style, label=label)  # Speed line.
        ax_throttle.plot(tel["distance"], tel["throttle"].clip(upper=100), color=colour, linestyle=line_style)  # Throttle 0-100 %. clip() caps bad values above 100.
        ax_brake.plot(tel["distance"], tel["brake"], color=colour, linestyle=line_style)  # Brake: 0 = off, 100 = on.

    ax_speed.set_ylabel("Speed (km/h)")  # Axis labels with units.
    ax_throttle.set_ylabel("Throttle %")  # Throttle axis label.
    ax_brake.set_ylabel("Brake")  # Brake axis label.
    ax_brake.set_xlabel("Distance along lap (m, estimated from speed)")  # Shared bottom axis; distance is an estimate.
    ax_speed.legend()  # Show which colour is which driver.
    ax_speed.set_title(f"{session['year']} {session['circuit_short_name']} {SESSION_NAMES[session_type]}: fastest laps, {d1} vs {d2}")  # Title.
    fig.text(0.99, 0.005, "Data: OpenF1 (CC BY-NC-SA 4.0). Unofficial, not associated with Formula 1.", ha="right", fontsize=7)  # Credit line.
    fig.tight_layout()  # Shrink gaps so labels do not overlap.

    PHASE0_DIR.mkdir(parents=True, exist_ok=True)  # Make sure the results folder exists.
    out_file = PHASE0_DIR / f"compare_{year}_{session['circuit_short_name']}_{session_type}_{d1}_{d2}.png"  # Image file name.
    fig.savefig(out_file, dpi=110)  # Save it. dpi = dots per inch, i.e. image sharpness.
    plt.close(fig)  # Free the memory the figure used.
    return out_file  # Return where it was saved.
