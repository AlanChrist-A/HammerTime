"""
WHAT: circuit outlines for the website's track map. OpenF1 gives the x/y position of one car on the race's fastest clean
      lap; we turn it into ~400 evenly spaced points inside a 0-1 box. MultiViewer's free circuit info adds the official
      map turn and the numbered corners (same x/y system). No login needed (FastF1 needs a paid F1TV account).
WHY: our replay knows how far round the lap each car is (progress 0-1) but not where on the map. With the outline,
     progress 0.5 = the point half way along the outline. Car places are still ESTIMATES (the website says so).
USED BY: `hammer tracks` (cli.py) fetches; api/queries.py track() reads the saved files; tests/test_api.py.
OUTPUT: data/lake/tracks/{circuit_short_name}.json, one per circuit (the layout of the latest race we have there).
        Races before 2023 get data/lake/tracks/{session_key}.json each: the layout that was used that year (write_old_outlines).
LICENCE: positions come from OpenF1 (CC BY-NC-SA 4.0), like the rest of our data. Old layouts: see ingest/history.py.
SAFE TO CHANGE: N_POINTS. Delete a file in data/lake/tracks/ to fetch that circuit again.
"""

import json  # Saves and reads the outline files.
import math  # cos and sin, to rotate the map.
import re  # Finds the line inside a drawing file.
from datetime import UTC  # Lap times are turned into UTC for OpenF1.

import numpy as np  # Fast maths on whole lists of numbers at once.

from hammer.config import CONFIG_DIR, LAKE_DIR, SEASONS  # Where our tables and small settings live; OpenF1's seasons.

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
    races = [r for r in races if r[2] >= SEASONS.start]  # OpenF1's races only; older ones are handled by write_old_outlines().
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


def sector_starts(info: dict, corners: list[dict]) -> list[float]:  # MultiViewer's circuit info -> where each marshal sector starts, as a fraction of the lap. [] = another layout.
    x, y = np.array(info["x"], float), np.array(info["y"], float)  # Its own line round the track.
    dist = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])  # Distance from the line's first point to each point.

    def place(mark: dict) -> float:  # A corner or sector marker -> fraction of the lap on their line.
        return float(dist[np.argmin(np.hypot(x - mark["trackPosition"]["x"], y - mark["trackPosition"]["y"]))] / dist[-1])  # At the nearest point of the line.

    theirs, ours = {c["number"]: place(c) for c in info["corners"]}, {c["number"]: c["progress"] for c in corners}  # The same corners on their line and on our map.
    sectors = sorted(info.get("marshalSectors", []), key=lambda s: s["number"])  # In number order.
    if not ours or not sectors or ours.keys() != theirs.keys():  # Nothing to compare with, or other corners.
        return []  # The website then prints the sector number and draws nothing.
    away = [(theirs[n] - ours[n] + 0.5) % 1 - 0.5 for n in ours]  # How far apart each corner is (-0.5 to 0.5 of a lap).
    shift = float(np.median(away))  # Their line may start at another point (Spielberg: 6 % of a lap away). The same shift for every corner.
    if max(abs(a - shift) for a in away) > 0.02:  # Some corner is still more than 2 % of a lap off.
        return []  # Another layout.
    return [round((place(s) - shift) % 1, 4) for s in sectors]  # Sector 1 first. A sector runs to the start of the next one.


def highest_sectors(con) -> dict[tuple[str, int], int]:  # (circuit, season) -> the highest marshal sector number race control used there.
    import polars as pl  # Tables.

    from hammer.config import BRONZE_DIR  # Raw downloads.
    from hammer.ingest.history import LAST, RAW, lab  # Races before 2023.

    out = {}  # The answer.
    sessions = con.execute("select session_key, circuit_short_name, season, round from dim_session").fetchall()  # Every session.
    by_key, by_round = {k: (c, s) for k, c, s, _ in sessions}, {(s, r): (c, s) for _, c, s, r in sessions}  # Two ways to look one up.
    for path in (BRONZE_DIR / "race_control").rglob("data.parquet"):  # Seasons from 2023. Raw messages, because "clear in sector 24" counts too.
        df = pl.read_parquet(path, columns=["session_key", "sector"])  # One session.
        where = by_key.get(df["session_key"][0]) if df.height else None  # Its circuit and season.
        out[where] = max(out.get(where, 0), df["sector"].max() or 0)  # Keep the highest.
    for season in range(2018, LAST + 1) if RAW.exists() else ():  # 2018 to 2022.
        df = pl.read_parquet(lab(f"sessions/race_control/{season}.parquet")).filter(pl.col("session_id").str.ends_with("-R"))  # Races only.
        for key, top in df.group_by("session_id").agg(pl.col("sector").max()).iter_rows():  # One race at a time, e.g. "2021-05-R".
            where = by_round.get((season, int(key.split("-")[1])))  # Its circuit and season.
            out[where] = max(out.get(where, 0), int(top or 0))  # Keep the highest.
    return out  # e.g. {("Monza", 2024): 15}.


def add_sectors(con) -> int:  # Adds the marshal sectors to the outlines, and the seasons they are right for; returns how many outlines can show yellow flags.
    import httpx  # Downloads web pages.

    from hammer.sources import openf1  # Our polite OpenF1 client (cached).

    highest, infos, good = highest_sectors(con), {}, 0  # Sector numbers in use; circuit -> MultiViewer's answer; the count.
    for path in sorted(TRACKS_DIR.glob("[!0-9]*.json")) + sorted(TRACKS_DIR.glob("[0-9]*.json")):  # Current circuits first: they know the circuit's number.
        t = json.loads(path.read_text(encoding="utf-8"))  # One outline.
        name, own = t["circuit"], path.stem.isdigit()  # Its circuit; is it one old race's own outline?
        if t["season"] < 2018:  # No flag data that early.
            continue  # Next one.
        if not own and name not in infos:  # Ask once per circuit.
            key = openf1.get("sessions", session_key=t["session_key"])[0]["circuit_key"]  # MultiViewer names circuits by this number.
            r = httpx.get(MULTIVIEWER.format(circuit_key=key, year=t["season"]), timeout=30, headers={"User-Agent": "hammer-time"})  # One request.
            infos[name] = r.json() if r.status_code == 200 else None  # 404 = a new circuit it does not know.
        t["sectors"] = sector_starts(infos[name], t["corners"]) if infos.get(name) else []  # Checked against our own map.
        t["sector_seasons"] = sorted(s for (c, s), top in highest.items() if c == name and top <= len(t["sectors"]) and (s == t["season"] if own else s >= SEASONS.start)) if t["sectors"] else []  # Some circuits were renumbered (Silverstone in 2024): a number past the end of our list gives that away.
        path.write_text(json.dumps(t), encoding="utf-8")  # Save.
        good += bool(t["sector_seasons"])  # Count it.
    return good  # How many.


def drawing_points(layout: str) -> tuple[np.ndarray, np.ndarray]:  # An old track drawing (SVG) -> x/y points from the start line, in driving direction.
    from fontTools.pens.recordingPen import RecordingPen  # Records the drawing's strokes.
    from fontTools.svgLib.path import parse_path  # Reads the SVG drawing language.

    from hammer.ingest.history import drawing  # Where the drawing was saved.

    path = re.search(r'<path[^>]*?\bd="([^"]+)"', drawing(layout).read_text(encoding="utf-8")).group(1)  # The one line in the file.
    pen, points = RecordingPen(), []  # The strokes, and our points.
    parse_path(path, pen)  # Text -> strokes.
    for stroke, args in pen.value:  # Each stroke.
        if stroke in ("moveTo", "lineTo"):  # A straight piece: its end point is enough.
            points.append(args[0])  # Keep it.
        elif stroke == "curveTo":  # A curve, given by its start, two pull points and its end.
            p0, (p1, p2, p3) = np.array(points[-1]), (np.array(a) for a in args)  # The four points.
            for t in np.linspace(0, 1, 9)[1:]:  # Eight points along it.
                points.append(tuple((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3))  # The standard curve formula (cubic Bezier).
    points.append(points[0])  # Close the loop.
    x, y = resample([p[0] for p in points], [-p[1] for p in points])  # Even spacing; SVG counts y downwards, we count it upwards.
    where = json.loads((CONFIG_DIR / "old_tracks.json").read_text(encoding="utf-8"))[layout]  # Where the lap starts on this drawing.
    order = np.arange(len(x)) * (-1 if where["reverse"] else 1) + round(where["start"] * len(x))  # Point numbers from the start line, in driving direction.
    return x[order % len(x)], y[order % len(x)]  # % wraps round the end of the line.


def layout_outline(layout: str, known: dict[str, dict], telemetry: dict[str, tuple]) -> dict:  # One layout -> its outline, from the best source there is.
    circuit = layout.rsplit("-", 1)[0]  # "monza-6" -> "monza".
    real = known.get(circuit)  # f1-lab-data's outline of the circuit's latest layout.
    if real and real["layout"] == layout:  # Same layout: use it, with its corner numbers.
        corners = [(c["n"], c["x"], c["y"]) for c in real["corners"] if not c["letter"]]  # Turns like "9A" have no plain number.
        return build_outline(real["x"], real["y"], real["rotation"], corners)  # Measured by real cars.
    if layout in telemetry:  # Raced in 2018-2022: one real lap.
        return build_outline(*telemetry[layout], real["rotation"] if real else 0.0, [])  # Same x/y system, so the same turn. No corner numbers.
    if layout == "suzuka-1":  # Its drawing is broken in two at the bridge, and only two corners differ slightly from the later layout.
        return layout_outline("suzuka-2", known, telemetry)  # So show that one.
    return build_outline(*drawing_points(layout), 0.0, [])  # Older: the drawing.


def write_old_outlines(con) -> int:  # Saves one outline per race before 2023; returns how many.
    import polars as pl  # Tables.

    from hammer.ingest.history import FIRST, LAST, keys, lab  # The downloaded files.

    races = pl.read_parquet(lab("dim/races.parquet"))  # Which layout each race used.
    layout = {(r["year"], r["round"]): r["layout_id"] for r in races.iter_rows(named=True)}  # (season, round) -> layout.
    latest = {(r["circuit_id"], r["year"]): r["layout_id"] for r in races.iter_rows(named=True)}  # (circuit, year) -> layout.
    known = {}  # Circuit -> f1-lab-data's outline.
    for path in lab("tracks").glob("*.json"):  # One file per circuit.
        t = json.loads(path.read_text(encoding="utf-8"))  # Points, corners and map turn.
        known[path.stem] = {**t, "layout": latest.get((t["circuit_id"], t["year"]))}  # And which layout it shows.
    telemetry = {}  # Layout -> x and y of one real lap.
    for r in pl.read_parquet(lab("dim/sessions.parquet")).filter((pl.col("session_type") == "R") & pl.col("year").is_between(FIRST, LAST) & pl.col("has_telemetry")).iter_rows(named=True):  # 2018-2022.
        name = layout[(r["year"], r["round"])]  # Its layout.
        best = con.execute("""select d.name_acronym, l.lap_number from fct_lap l join dim_driver d using (season, driver_number)  -- the driver and lap of the fastest clean lap
                              where l.session_key = ? and l.is_clean order by l.lap_duration limit 1""", [keys(r["year"], r["round"])[1]]).fetchone()  # The fastest clean lap.
        if name in telemetry or best is None:  # Have this layout, or no clean lap in this race.
            continue  # Next race.
        lap = pl.read_parquet(lab(r["telemetry_path"]), columns=["driver", "lap", "d_m", "x", "y"]).filter((pl.col("driver") == best[0]) & (pl.col("lap") == best[1])).sort("d_m").drop_nulls()  # That lap.
        if lap.height > 200:  # Enough points to draw.
            telemetry[name] = (lap["x"].to_numpy(), lap["y"].to_numpy())  # Keep it.
    TRACKS_DIR.mkdir(parents=True, exist_ok=True)  # Make the folder once.
    made = {}  # Layout -> outline, so each is built once.
    done = con.execute("select season, round, circuit_short_name, session_key from dim_session where season <= ?", [LAST]).fetchall()  # Every old race.
    for season, round_number, circuit, session_key in done:  # Each race.
        name = layout[(season, round_number)]  # Its layout.
        made[name] = made.get(name) or layout_outline(name, known, telemetry)  # Build it once.
        out = {"circuit": circuit, "season": season, "session_key": session_key, "layout": name, **made[name]}  # What is saved.
        (TRACKS_DIR / f"{session_key}.json").write_text(json.dumps(out), encoding="utf-8")  # Save.
    return len(done)  # How many.
