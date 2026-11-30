"""
WHAT: the Phase 1 K4 Energy noise test. It looks for "clipping" (the car slowing down while the
      driver is still at full throttle) in Suzuka 2026, and checks it is mostly missing in Suzuka 2024.
WHY: the result decides the core project question (pass -> Energy Story, fail -> Driver DNA).
     Every rule here was written down first in docs/results/phase1/PREREGISTRATION.md.
USED BY: cli.py (`hammer noise-test`), tests/test_noise_test.py.
USES: sources/openf1.py, explore/session_probe.py (parse_dates), explore/compare_chart.py (add_distance), numpy, pandas, matplotlib.
SAFE TO CHANGE: the chart look. CAREFUL: the LOCKED numbers below are pre-registered; changing them
                after seeing the data makes the test dishonest, so any change must be listed in the results.
"""

import json  # Saves the results file in a readable text format.

import matplotlib  # The charting library.

matplotlib.use("Agg")  # Draw straight to image files, with no window (works without a screen).
import matplotlib.pyplot as plt  # matplotlib's simple drawing commands. Imported after .use(), as matplotlib requires.
import numpy as np  # Fast maths on whole columns of numbers at once.
import pandas as pd  # Table library.

from hammer.config import RESULTS_DIR, SESSION_NAMES  # Results folder and session-name mapping.
from hammer.explore.compare_chart import add_distance  # Adds "metres along the lap" to a telemetry table.
from hammer.explore.session_probe import parse_dates  # API rows -> table with real timestamps.

PHASE1_DIR = RESULTS_DIR / "phase1"  # Where Phase 1 results and charts are saved.

MASS_KG = 800  # LOCKED: car mass estimate used to turn acceleration into kW, same for both years.
THROTTLE_MIN = 98  # LOCKED: throttle at or above this (and at most 100) counts as full throttle.
MIN_STRAIGHT_S = 6.0  # LOCKED: a full-throttle run must last at least this many seconds to count as a straight.
MAX_GAP_S = 1.0  # LOCKED: a gap between readings longer than this ends the straight.
WINDOW_S = 1.0  # LOCKED: smoothing window (seconds) for the signal and the noise.
TREND_WINDOW_S = 3.0  # LOCKED: the slower window the 1 s line is compared against, to measure noise.
SPEED_NOISE_FLOOR_KMH = 1.0  # LOCKED: speed noise is never below the 1 km/h resolution of the data.
SIGNAL_TO_NOISE = 3.0  # LOCKED: a lap shows the signature if its signal is at least 3x the noise.
MIN_SIGNAL_LAPS = 3  # LOCKED: the signal test needs at least this many 2026 laps with the signature.
MAX_CONTROL_SHARE = 0.10  # LOCKED: the absence test allows at most 10 % of 2024 laps with the signature.
LOCATION = "Suzuka"  # LOCKED: the published case we rebuild (Japanese GP).
TEST_YEAR, CONTROL_YEAR = 2026, 2024  # LOCKED: 2026 must show it; 2024 should not.
SESSIONS = ("Q", "R")  # LOCKED: Qualifying and Race (practice is not in our data).


def rolling_fit(t: np.ndarray, v: np.ndarray, window_s: float):  # For each reading: a straight-line fit of v against t over a centred window.
    t = np.asarray(t, dtype=float)  # Times in seconds, as a numpy array of decimals.
    v = np.asarray(v, dtype=float)  # Values (speed in m/s), same length.
    lo = np.searchsorted(t, t - window_s / 2, side="left")  # Index of the first reading inside each window. searchsorted = fast lookup in sorted times.
    hi = np.searchsorted(t, t + window_s / 2, side="right")  # Index just after the last reading inside each window.
    zero = np.zeros(1)  # A single 0, put in front of the running totals below.
    c1 = np.concatenate([zero, np.cumsum(np.ones_like(t))])  # Running count of readings. With these running totals, any window's sum = total[hi] - total[lo].
    ct = np.concatenate([zero, np.cumsum(t)])  # Running total of t.
    cv = np.concatenate([zero, np.cumsum(v)])  # Running total of v.
    ctt = np.concatenate([zero, np.cumsum(t * t)])  # Running total of t squared.
    ctv = np.concatenate([zero, np.cumsum(t * v)])  # Running total of t times v.
    n = c1[hi] - c1[lo]  # Number of readings in each window.
    st, sv = ct[hi] - ct[lo], cv[hi] - cv[lo]  # Sum of t and sum of v in each window.
    stt, stv = ctt[hi] - ctt[lo], ctv[hi] - ctv[lo]  # Sum of t*t and sum of t*v in each window.
    denom = n * stt - st * st  # Bottom of the least-squares slope formula. 0 if the window has under 2 different times.
    with np.errstate(divide="ignore", invalid="ignore"):  # Silence numpy's warning when dividing by 0; we fix those cases next.
        slope = np.where((n >= 3) & (denom > 0), (n * stv - st * sv) / denom, np.nan)  # Slope = rate of change. Needs 3+ readings, else NaN (= "no value").
        mean = sv / n  # Average value in the window (the smoothed value).
    return mean, slope  # Smoothed value and slope for every reading.


def robust_std(x) -> float:  # A spread measure that a few big outliers cannot inflate.
    x = np.asarray(x, dtype=float)  # As numpy decimals.
    x = x[np.isfinite(x)]  # Drop NaN and infinity.
    if x.size == 0:  # Nothing left?
        return float("nan")  # Then there is no answer.
    return float(1.4826 * np.median(np.abs(x - np.median(x))))  # 1.4826 x median distance from the median; equals the normal std for clean noise.


def find_straights(lap_tel: pd.DataFrame) -> list[pd.DataFrame]:  # Splits one lap's telemetry into full-throttle straights.
    full = (lap_tel["throttle"] >= THROTTLE_MIN) & (lap_tel["throttle"] <= 100) & (lap_tel["brake"] == 0)  # True for full-throttle, brake-off readings. <= 100 drops the 104 placeholder.
    gap = lap_tel["date"].diff().dt.total_seconds().fillna(0)  # Seconds since the previous reading.
    new_run = (~full) | (gap > MAX_GAP_S)  # A reading that is not full throttle, or comes after a long gap, breaks the run. ~ means "not".
    run_id = new_run.cumsum()  # Every break starts a new number, so readings in one run share an id.
    straights = []  # The straights we keep.
    for _, run in lap_tel[full].groupby(run_id[full]):  # Each run of full-throttle readings. "_" = the id, which we do not need.
        seconds = (run["date"].iloc[-1] - run["date"].iloc[0]).total_seconds()  # How long the run lasted.
        if seconds >= MIN_STRAIGHT_S:  # Long enough to count?
            straights.append(run)  # Keep it.
    return straights  # A list of small tables, one per straight.


def straight_signal(run: pd.DataFrame) -> dict:  # Measures one straight: lost power, speed lost, and the wobble used for noise.
    t = (run["date"] - run["date"].iloc[0]).dt.total_seconds().to_numpy()  # Seconds since the straight started.
    v = run["speed"].to_numpy(dtype=float) / 3.6  # Speed in m/s (km/h / 3.6).
    v1, a1 = rolling_fit(t, v, WINDOW_S)  # 1 s smoothed speed and acceleration (m/s per second).
    v3, a3 = rolling_fit(t, v, TREND_WINDOW_S)  # 3 s versions, the slow trend.
    power = MASS_KG * a1 * v1 / 1000  # Power in kW: mass x acceleration x speed, / 1000 for kilo.
    trend_power = MASS_KG * a3 * v3 / 1000  # The same with the slow trend.
    lost_kw = max(0.0, -np.nanmin(power)) if np.isfinite(power).any() else 0.0  # Most negative power, turned positive; 0 if the car never slows.
    kmh = v1 * 3.6  # Smoothed speed back in km/h.
    peak = int(np.nanargmax(kmh))  # Position of the highest smoothed speed.
    lost_kmh = float(kmh[peak] - np.nanmin(kmh[peak:]))  # Peak speed minus the lowest speed after the peak.
    return {  # Everything measured for this straight.
        "lost_kw": float(lost_kw),  # Signal 1.
        "lost_kmh": lost_kmh,  # Signal 2.
        "power_wobble": power - trend_power,  # 1 s power minus 3 s power, reading by reading: the noise sample.
        "speed_wobble": (v1 - v3) * 3.6,  # The same for speed, in km/h.
    }


def lap_windows(laps: pd.DataFrame) -> pd.DataFrame:  # Keeps timed, non-pit-out laps and adds each lap's end time.
    laps = laps[laps["lap_duration"].notna() & (laps["is_pit_out_lap"] != True)].copy()  # Timed laps only, no laps leaving the pits.
    laps["start"] = pd.to_datetime(laps["date_start"], format="ISO8601", utc=True)  # Lap start as a timestamp.
    laps["end"] = laps["start"] + pd.to_timedelta(laps["lap_duration"], unit="s")  # Start + lap time = lap end.
    return laps  # The usable laps.


def measure_session(year: int, session_type: str, location: str = LOCATION):  # Downloads one session and measures every lap. Returns (lap table, noise dict). location: which track (default Suzuka).
    from hammer.sources import openf1  # Our OpenF1 client. Imported here so tests can run without it.

    session = openf1.find_session(year, location, SESSION_NAMES[session_type])  # Which session.
    key = session["session_key"]  # Its OpenF1 ID.
    drivers = {d["driver_number"]: d["name_acronym"] for d in openf1.get("drivers", session_key=key)}  # Car number -> code.
    laps = lap_windows(pd.DataFrame(openf1.get("laps", session_key=key)))  # All drivers' usable laps.
    rows, power_wobble, speed_wobble = [], [], []  # One row per lap, plus all noise samples.
    for number, code in drivers.items():  # One driver at a time, to keep RAM low.
        car = parse_dates(openf1.get("car_data", session_key=key, driver_number=number))  # This driver's telemetry.
        if car.empty:  # No telemetry (e.g. did not take part)?
            continue  # Skip the driver.
        car = car.sort_values("date")  # Time order.
        for _, lap in laps[laps["driver_number"] == number].iterrows():  # Each of this driver's laps.
            lap_tel = car[(car["date"] >= lap["start"]) & (car["date"] <= lap["end"])]  # Readings inside the lap.
            signals = [straight_signal(s) for s in find_straights(lap_tel)]  # Measure every straight of the lap.
            if not signals:  # No straight long enough (e.g. a slow lap behind the safety car)?
                continue  # The lap cannot be judged; skip it.
            power_wobble += [s["power_wobble"] for s in signals]  # Collect noise samples.
            speed_wobble += [s["speed_wobble"] for s in signals]  # Same for speed.
            rows.append({  # One row for this lap.
                "track": location, "year": year, "session": session_type, "driver": code,  # Which lap.
                "lap": int(lap["lap_number"]),  # Lap number.
                "lost_kw": max(s["lost_kw"] for s in signals),  # The lap's signal = its biggest straight value.
                "lost_kmh": max(s["lost_kmh"] for s in signals),  # Same for speed.
            })
    noise = {  # This session's noise, measured the pre-registered way.
        "power_kw": robust_std(np.concatenate(power_wobble)) if power_wobble else float("nan"),  # Power noise.
        "speed_kmh": max(SPEED_NOISE_FLOOR_KMH, robust_std(np.concatenate(speed_wobble))) if speed_wobble else float("nan"),  # Speed noise, floored at 1 km/h.
    }
    table = pd.DataFrame(rows)  # The lap table.
    if not table.empty:  # Only if any laps were measured.
        table["shows_signature"] = (  # True if the lap passes both pre-registered checks.
            (table["lost_kw"] >= SIGNAL_TO_NOISE * noise["power_kw"])  # Lost power at least 3x the power noise...
            & (table["lost_kmh"] >= SIGNAL_TO_NOISE * noise["speed_kmh"])  # ...AND speed lost at least 3x the speed noise.
        )
    return table, noise  # Lap table and noise.


def decide(test_laps: pd.DataFrame, control_laps: pd.DataFrame) -> dict:  # Applies the pre-registered pass/fail rule.
    test_count = int(test_laps["shows_signature"].sum())  # 2026 laps with the signature.
    control_share = float(control_laps["shows_signature"].mean())  # Share (0-1) of 2024 laps with it.
    signal_ok = test_count >= MIN_SIGNAL_LAPS  # Signal test: at least 3 laps.
    absence_ok = control_share <= MAX_CONTROL_SHARE  # Absence test: at most 10 %.
    return {  # The verdict and the numbers behind it.
        "test_laps_with_signature": test_count,  # How many 2026 laps.
        "test_laps_total": len(test_laps),  # Out of how many.
        "control_share_with_signature": round(control_share, 4),  # 2024 share.
        "control_laps_total": len(control_laps),  # Out of how many.
        "signal_test": "PASS" if signal_ok else "FAIL",  # First test.
        "absence_test": "PASS" if absence_ok else "FAIL",  # Second test.
        "K4": "PASS" if (signal_ok and absence_ok) else "FAIL",  # Both must pass.
    }


def fastest_lap(year: int, session_type: str):  # Telemetry of the fastest lap of a session, with distance, for the chart.
    from hammer.sources import openf1  # Our OpenF1 client.

    session = openf1.find_session(year, LOCATION, SESSION_NAMES[session_type])  # Which session.
    key = session["session_key"]  # Its ID.
    laps = lap_windows(pd.DataFrame(openf1.get("laps", session_key=key)))  # Usable laps.
    lap = laps.loc[laps["lap_duration"].idxmin()]  # The fastest one.
    drivers = {d["driver_number"]: d["name_acronym"] for d in openf1.get("drivers", session_key=key)}  # Number -> code.
    car = parse_dates(openf1.get("car_data", session_key=key, driver_number=int(lap["driver_number"])))  # That driver's telemetry.
    tel = add_distance(car[(car["date"] >= lap["start"]) & (car["date"] <= lap["end"])])  # Lap readings with distance.
    t = (tel["date"] - tel["date"].iloc[0]).dt.total_seconds().to_numpy()  # Seconds since lap start.
    v1, a1 = rolling_fit(t, tel["speed"].to_numpy(dtype=float) / 3.6, WINDOW_S)  # 1 s smoothed speed and acceleration.
    tel["power_kw"] = MASS_KG * a1 * v1 / 1000  # Smoothed power (for the whole lap, for display only).
    tel["full"] = (tel["throttle"] >= THROTTLE_MIN) & (tel["throttle"] <= 100) & (tel["brake"] == 0)  # Full-throttle readings.
    label = f"{year} {drivers[int(lap['driver_number'])]} {float(lap['lap_duration']):.3f}s"  # e.g. "2026 VER 88.123s".
    return label, tel  # Label and telemetry.


def draw_charts(lap_tables: pd.DataFrame, noises: dict) -> list:  # Draws the two result charts and returns their paths.
    PHASE1_DIR.mkdir(parents=True, exist_ok=True)  # Make sure the folder exists.
    credit = "Data: OpenF1 (CC BY-NC-SA 4.0). Unofficial, not associated with Formula 1. Power = 800 kg x accel x speed (estimate)."  # Footer.
    paths = []  # Saved files.

    fig, (ax_v, ax_p) = plt.subplots(2, 1, figsize=(12, 7), sharex=True, gridspec_kw={"height_ratios": [2, 1]})  # Speed panel and power panel.
    for year, colour in ((TEST_YEAR, "#d62728"), (CONTROL_YEAR, "#1f77b4")):  # 2026 red, 2024 blue.
        label, tel = fastest_lap(year, "Q")  # The pole-position-style lap of each year's qualifying.
        ax_v.plot(tel["distance"], tel["speed"], color=colour, label=label)  # Speed against distance.
        ax_v.fill_between(tel["distance"], 0, 400, where=tel["full"], color=colour, alpha=0.06)  # Shade where the car is at full throttle.
        ax_p.plot(tel["distance"], tel["power_kw"], color=colour)  # Smoothed power against distance.
    ax_p.axhline(0, color="black", linewidth=0.8)  # The zero line: below it the car is slowing down.
    ax_v.set_ylim(50, 360)  # Speed axis range in km/h.
    ax_v.set_ylabel("Speed (km/h)")  # Axis label.
    ax_p.set_ylabel("Power (kW, 1 s)")  # Axis label.
    ax_p.set_xlabel("Distance along lap (m, estimated)")  # Axis label.
    ax_v.legend(loc="lower right")  # Which colour is which year.
    ax_v.set_title("Suzuka qualifying, fastest lap: shaded = full throttle. Speed falling inside shading = clipping")  # Title.
    fig.text(0.99, 0.005, credit, ha="right", fontsize=7)  # Credit line.
    fig.tight_layout()  # Tidy the gaps.
    paths.append(PHASE1_DIR / "suzuka_fastest_laps_2026_vs_2024.png")  # File name.
    fig.savefig(paths[-1], dpi=110)  # Save.
    plt.close(fig)  # Free memory.

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))  # Two histograms side by side.
    for ax, column, unit, noise_key in ((axes[0], "lost_kw", "kW", "power_kw"), (axes[1], "lost_kmh", "km/h", "speed_kmh")):  # One per signal.
        for year, colour in ((TEST_YEAR, "#d62728"), (CONTROL_YEAR, "#1f77b4")):  # Both years.
            values = lap_tables.loc[lap_tables["year"] == year, column]  # That year's lap signals.
            ax.hist(values, bins=40, color=colour, alpha=0.5, label=str(year))  # Histogram = how many laps have each value.
            worst_noise = max(noises[(year, s)][noise_key] for s in SESSIONS)  # The larger noise of that year's two sessions.
            ax.axvline(SIGNAL_TO_NOISE * worst_noise, color=colour, linestyle="--")  # The 3x-noise line for that year.
        ax.set_xlabel(f"Per-lap signal ({unit}); dashed = 3x noise")  # Axis label.
        ax.set_ylabel("Laps")  # Axis label.
        ax.legend()  # Which colour is which year.
    fig.suptitle("Suzuka Q + Race: lost power and speed at full throttle, every timed lap")  # Title.
    fig.text(0.99, 0.005, credit, ha="right", fontsize=7)  # Credit line.
    fig.tight_layout()  # Tidy.
    paths.append(PHASE1_DIR / "suzuka_signal_vs_noise.png")  # File name.
    fig.savefig(paths[-1], dpi=110)  # Save.
    plt.close(fig)  # Free memory.
    return paths  # Where the charts are.


def run_noise_test() -> dict:  # Runs the whole test, saves results, and returns the verdict.
    tables, noises = [], {}  # All lap tables, and noise per (year, session).
    for year in (TEST_YEAR, CONTROL_YEAR):  # Both years.
        for session_type in SESSIONS:  # Qualifying and Race.
            table, noise = measure_session(year, session_type)  # Measure.
            tables.append(table)  # Keep the laps.
            noises[(year, session_type)] = noise  # Keep the noise.
    laps = pd.concat(tables, ignore_index=True)  # One table of every lap.
    verdict = decide(laps[laps["year"] == TEST_YEAR], laps[laps["year"] == CONTROL_YEAR])  # Apply the rule.
    top = laps[laps["year"] == TEST_YEAR].nlargest(5, "lost_kmh")  # The 5 biggest 2026 speed losses, to compare with the media figure.
    result = {  # Everything we publish.
        "verdict": verdict,  # Pass/fail.
        "noise": {f"{y}_{s}": n for (y, s), n in noises.items()},  # Noise per session, e.g. "2026_Q".
        "laps_with_signature_by_session": laps.groupby(["year", "session"])["shows_signature"].agg(["sum", "count"]).reset_index().to_dict("records"),  # Counts per session.
        "median_signal": laps.groupby("year")[["lost_kw", "lost_kmh"]].median().round(1).reset_index().to_dict("records"),  # Typical lap per year.
        "biggest_2026_speed_losses": top[["session", "driver", "lap", "lost_kmh", "lost_kw"]].round(1).to_dict("records"),  # Top 5.
    }
    result["charts"] = [str(p.name) for p in draw_charts(laps, noises)]  # Draw and list the charts.
    PHASE1_DIR.mkdir(parents=True, exist_ok=True)  # Make sure the folder exists.
    laps.round(2).to_csv(PHASE1_DIR / "suzuka_laps.csv", index=False)  # Save every lap's numbers so anyone can recheck.
    (PHASE1_DIR / "noise_test_result.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")  # Save the result.
    return result  # Hand back the result.
