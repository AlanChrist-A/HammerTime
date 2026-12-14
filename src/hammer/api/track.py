"""
WHAT: circuit outlines for the website's track map. FastF1 downloads the x/y position data of one fast lap per circuit;
      we turn it into ~400 evenly spaced points inside a 0-1 box, plus where each numbered corner is.
WHY: our replay knows how far round the lap each car is (progress 0-1) but not where on the map. With the outline,
     progress 0.5 = the point half way along the outline. Car places are still ESTIMATES (the website says so).
USED BY: `hammer tracks` (cli.py) fetches; api/queries.py track() reads the saved files; tests/test_api.py.
OUTPUT: data/lake/tracks/{circuit_short_name}.json, one per circuit (the layout of the latest race we have there).
SAFE TO CHANGE: N_POINTS. Delete a file in data/lake/tracks/ to fetch that circuit again.
"""

import json  # Saves and reads the outline files.
import math  # cos and sin, to rotate the map.

import numpy as np  # Fast maths on whole lists of numbers at once.

from hammer.config import CACHE_DIR, LAKE_DIR  # Where downloads and our tables live.

TRACKS_DIR = LAKE_DIR / "tracks"  # One small JSON file per circuit.
N_POINTS = 400  # CHANGE ME: points per outline. More = smoother corners, bigger files.


def resample(x, y, n: int = N_POINTS) -> tuple[np.ndarray, np.ndarray]:  # Makes n points evenly spaced along the path.
    x, y = np.asarray(x, float), np.asarray(y, float)  # Lists -> number arrays.
    step = np.hypot(np.diff(x), np.diff(y))  # Distance between each pair of neighbouring points.
    dist = np.concatenate([[0.0], np.cumsum(step)])  # Distance from the start to each point.
    want = np.linspace(0, dist[-1], n, endpoint=False)  # n distances spread evenly round the lap (the end = the start).
    return np.interp(want, dist, x), np.interp(want, dist, y)  # x and y at those distances (straight lines between points).


def rotate(x, y, degrees: float) -> tuple[np.ndarray, np.ndarray]:  # Turns the map so it looks like the official one.
    a = math.radians(degrees)  # Degrees -> radians, which cos and sin expect.
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)  # Standard 2D rotation.


def normalise(x, y) -> tuple[np.ndarray, np.ndarray, float]:  # Fits the outline into a box from 0 to 1, keeping its shape.
    x, y = x - x.min(), y - y.min()  # Move the lowest point to 0.
    size = max(x.max(), y.max())  # The longer side.
    return x / size, y / size, float(y.max() / x.max())  # Both sides scaled by the same amount; aspect = height / width.


def build_outline(x, y, rotation: float, corners: list[tuple[int, float, float]]) -> dict:  # Raw x/y -> the saved outline.
    x, y = resample(x, y)  # Evenly spaced points, starting at the finish line (FastF1 laps start there).
    marks = []  # Each corner as a fraction of the lap.
    for number, px, py in corners:  # Find the outline point closest to each corner marker.
        i = int(np.argmin(np.hypot(x - px, y - py)))  # Index of the nearest point.
        marks.append({"number": number, "progress": round(i / len(x), 4)})  # 0-1, like a car's progress.
    x, y = rotate(x, y, rotation)  # Turn the map (corners are saved as progress, so they need no turning).
    x, y, aspect = normalise(x, y)  # Fit into 0-1.
    return {"aspect": round(aspect, 4), "points": [[round(a, 4), round(b, 4)] for a, b in zip(x, y)], "corners": marks}  # Shape, points (4 decimals) and corner marks.


def fetch_outline(season: int, round_number: int) -> dict:  # Downloads one race with FastF1 and builds its outline.
    import fastf1  # Imported here: it is slow to load and only this command needs it.

    cache = CACHE_DIR / "fastf1"  # FastF1 keeps its own download cache (disposable, like ours).
    cache.mkdir(parents=True, exist_ok=True)  # FastF1 refuses a cache folder that does not exist.
    fastf1.Cache.enable_cache(str(cache))  # Re-runs read from disk instead of downloading again.
    session = fastf1.get_session(season, round_number, "R")  # The race of that weekend.
    session.load(laps=True, telemetry=True, weather=False, messages=False)  # Laps and position data only.
    pos = session.laps.pick_fastest().get_pos_data()  # x/y of the fastest lap, about 4 points per second.
    info = session.get_circuit_info()  # Official map rotation and corner markers.
    corners = [(int(r.Number), float(r.X), float(r.Y)) for r in info.corners.itertuples()]  # (number, x, y) per corner.
    return build_outline(pos["X"].to_numpy(), pos["Y"].to_numpy(), float(info.rotation), corners)  # The outline.


def fetch_all(con, force: bool = False) -> list[str]:  # Saves one outline per circuit we have races for; returns new names.
    TRACKS_DIR.mkdir(parents=True, exist_ok=True)  # Make the folder once.
    latest = con.execute("""select circuit_short_name, max_by(season, date_start) as season, max_by(round, date_start) as round
                            from dim_session where session = 'R' group by 1 order by 1""").fetchall()  # Latest race per circuit.
    done = []  # Circuits fetched this run.
    for name, season, round_number in latest:  # One circuit at a time.
        path = TRACKS_DIR / f"{name}.json"  # Where it goes.
        if path.exists() and not force:  # Already have it.
            continue  # Safe to re-run: skip finished circuits.
        print(f"track: {name} ({season} round {round_number})", flush=True)  # Progress line.
        out = {"circuit": name, "season": season, "round": round_number, **fetch_outline(season, round_number)}  # Fetch.
        path.write_text(json.dumps(out), encoding="utf-8")  # Save.
        done.append(name)  # Remember it.
    return done  # What was new.
