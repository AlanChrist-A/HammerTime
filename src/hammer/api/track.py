"""
WHAT: circuit outlines for the website's track map. OpenF1 gives the x/y position of one car on the race's fastest clean
      lap; we turn it into ~400 evenly spaced points inside a 0-1 box. MultiViewer's free circuit info adds the official
      map turn and the numbered corners (same x/y system). No login needed (FastF1 needs a paid F1TV account).
WHY: our replay knows how far round the lap each car is (progress 0-1) but not where on the map. With the outline,
     progress 0.5 = the point half way along the outline. Car places are still ESTIMATES (the website says so).
USED BY: `hammer tracks` (cli.py) fetches; api/queries.py track() reads the saved files; tests/test_api.py.
OUTPUT: data/lake/tracks/{circuit_short_name}.json, one per circuit (the layout of the latest race we have there).
LICENCE: positions come from OpenF1 (CC BY-NC-SA 4.0), like the rest of our data.
SAFE TO CHANGE: N_POINTS. Delete a file in data/lake/tracks/ to fetch that circuit again.
"""

import json  # Saves and reads the outline files.
import math  # cos and sin, to rotate the map.
from datetime import UTC  # Lap times are turned into UTC for OpenF1.

import numpy as np  # Fast maths on whole lists of numbers at once.

from hammer.config import LAKE_DIR  # Where our tables live.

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
    x, y = resample(x, y)  # Evenly spaced points, starting at the timing line (where the lap starts).
    marks = []  # Each corner as a fraction of the lap.
    for number, px, py in corners:  # Find the outline point closest to each corner marker.
        i = int(np.argmin(np.hypot(x - px, y - py)))  # Index of the nearest point.
        marks.append({"number": number, "progress": round(i / len(x), 4)})  # 0-1, like a car's progress.
    x, y = rotate(x, y, rotation)  # Turn the map (corners are saved as progress, so they need no turning).
    x, y, aspect = normalise(x, y)  # Fit into 0-1.
    return {"aspect": round(aspect, 4), "points": [[round(a, 4), round(b, 4)] for a, b in zip(x, y, strict=True)], "corners": marks}  # Shape, points (4 decimals) and corner marks.


MULTIVIEWER = "https://api.multiviewer.app/api/v1/circuits/{circuit_key}/{year}"  # Free public circuit info (map turn + corner numbers).


def circuit_info(session_key: int, season: int) -> tuple[float, list[tuple[int, float, float]]]:  # Official map turn + corners, if available.
    import httpx  # Downloads web pages.

    from hammer.sources import openf1  # Our polite OpenF1 client (cached).

    key = openf1.get("sessions", session_key=session_key)[0]["circuit_key"]  # MultiViewer names circuits by this number.
    try:  # It is a free service: carry on without it if it is down.
        r = httpx.get(MULTIVIEWER.format(circuit_key=key, year=season), timeout=30, headers={"User-Agent": "hammer-time"})  # One request.
        r.raise_for_status()  # Stop on an HTTP error (404 = no info for that year).
        info = r.json()  # The circuit info as a dictionary.
        corners = [(int(c["number"]), float(c["trackPosition"]["x"]), float(c["trackPosition"]["y"])) for c in info["corners"]]  # (n, x, y).
        return float(info["rotation"]), corners  # Same x/y system as OpenF1 positions, so corners line up.
    except (httpx.HTTPError, KeyError, TypeError, ValueError):  # Down, changed, or no data.
        return 0.0, []  # No turn, no corner numbers: the map still works.


def fetch_outline(session_key: int, season: int, driver_number: int, lap_start: str, lap_end: str) -> dict:  # One real lap -> outline.
    from hammer.sources import openf1  # Our polite OpenF1 client (cached, rate-limited).

    pos = openf1.get("location", session_key=session_key, driver_number=driver_number,  # Where the car was, ~4 times a second...
                     **{"date>": lap_start, "date<": lap_end})  # ...during that one lap only ("date>" is not a Python name, hence **{}).
    if len(pos) < 50:  # Too few points to draw a circuit (missing data).
        raise ValueError(f"only {len(pos)} position points for session {session_key}")  # Skip this circuit loudly.
    rotation, corners = circuit_info(session_key, season)  # Official turn and corner numbers.
    return build_outline([p["x"] for p in pos], [p["y"] for p in pos], rotation, corners)  # The outline.


def fetch_all(con, force: bool = False) -> list[str]:  # Saves one outline per circuit we have races for; returns new names.
    TRACKS_DIR.mkdir(parents=True, exist_ok=True)  # Make the folder once.
    races = con.execute("""select circuit_short_name, session_key, season from dim_session  -- every race and its circuit
                           where session = 'R' order by circuit_short_name, date_start desc""").fetchall()  # Newest race first per circuit.
    done = []  # Circuits fetched this run.
    for name, session_key, season in races:  # Each race, newest first within a circuit.
        path = TRACKS_DIR / f"{name}.json"  # Where it goes.
        if (path.exists() and not force) or name in done:  # Already have it (from before, or from a newer race just now).
            continue  # Safe to re-run: skip finished circuits.
        lap = con.execute("""select driver_number, lap_start, lap_end from fct_lap  -- who, and when the lap began and ended
                             where session_key = ? and is_clean and lap_end is not null  -- clean, finished laps of this race
                             order by lap_duration limit 1""", [session_key]).fetchone()  # The race's fastest clean lap.
        if lap is None:  # No clean lap (e.g. a race in the rain behind the safety car).
            continue  # Try this circuit's next-older race.
        iso = [t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f") for t in lap[1:]]  # Start and end as UTC text for OpenF1.
        print(f"track: {name} (session {session_key})", flush=True)  # Progress line.
        try:  # One bad race must not stop the rest.
            outline = fetch_outline(session_key, season, lap[0], *iso)  # Download and build.
        except (ValueError, RuntimeError) as e:  # Too few points or OpenF1 failed.
            print(f"  skipped: {e}", flush=True)  # Say why; the circuit's next-older race is tried next.
            continue  # Next race.
        out = {"circuit": name, "season": season, "session_key": session_key, **outline}  # What is saved.
        path.write_text(json.dumps(out), encoding="utf-8")  # Save.
        done.append(name)  # Remember it, so older races at this circuit are skipped.
    return done  # What was new.
