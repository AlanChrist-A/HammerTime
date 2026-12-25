"""
WHAT: writes the static JSON files for the public website, gzip-compressed (.json.gz), for every RACE session.
WHY: the public site has no backend (ARCHITECTURE section 2). It reads these files instead of calling the API.
     The files come from the SAME functions in queries.py as the API, so they always match (tests/test_api.py checks).
USED BY: `hammer export` (cli.py), tests/test_api.py.
OUTPUT: web/public/data/
          seasons.json.gz, races.json.gz, results_core.json.gz, seasons/{year}/{events,pace}.json.gz,
          sessions/{session_key}/{laps,corners,ideal-lap,tyres,battles,weather,replay-timeline,track,fastest-laps,anomalies}.json.gz
NOT EXPORTED: /compare (any driver pair and lap, too many files) and /ask (needs a live LLM); both stay local only.
             recap.json.gz is written by `hammer recaps` (Phase 20, slow LLM calls) into the same folders, not by this file.
SAFE TO CHANGE: SESSION_FILES (add a new per-session file by adding its query function).
"""

import gzip  # Compresses each file; browsers and Cloudflare handle .gz natively.
import json  # Turns Python lists/dicts into JSON text.
from pathlib import Path  # File paths.

from hammer.api import queries as Q  # The shared data reads.
from hammer.config import PROJECT_ROOT  # The repo root.

EXPORT_DIR = PROJECT_ROOT / "web" / "public" / "data"  # CHANGE ME: where the website expects its data files.
SESSION_FILES = {  # File name -> the function that makes it. Names match the API URLs.
    "laps": Q.laps, "corners": Q.corners, "ideal-lap": Q.ideal_lap, "tyres": Q.tyres,  # Per-race files: laps, corners, ideal lap, tyres.
    "battles": Q.battles, "weather": Q.weather, "replay-timeline": Q.replay_timeline, "track": Q.track,  # More per-race files: battles, weather, replay, track.
    "fastest-laps": Q.fastest_laps,  # Phase 10: every driver's best lap, for the Driver compare page.
    "anomalies": Q.anomalies,  # Phase 18: unusual laps (Isolation Forest).
}

LAPS_ONLY = ("laps", "tyres", "battles", "replay-timeline", "track")  # The files that mean something for a race with lap times only (see queries.is_full).


def write(path: Path, data) -> int:  # Saves one gzip JSON file; returns its size in bytes.
    path.parent.mkdir(parents=True, exist_ok=True)  # Make the folder if needed.
    text = json.dumps(data, separators=(",", ":"))  # Compact JSON: no spaces.
    path.write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))  # mtime=0: same data -> identical bytes (clean git diffs).
    return path.stat().st_size  # Size on disk.


def read(path: Path):  # Loads one gzip JSON file back (used by tests).
    return json.loads(gzip.decompress(path.read_bytes()))  # Unzip, then parse.


def run_export(con=None, out_dir: Path = EXPORT_DIR, core_path=None) -> dict:  # Writes every file; returns a small summary.
    con = con or Q.connect()  # The real database unless a test passes its own.
    total, files = 0, 0  # Running totals for the summary.
    seasons = Q.seasons(con)  # Every season.
    total += write(out_dir / "seasons.json.gz", seasons); files += 1  # The season list.
    total += write(out_dir / "races.json.gz", Q.race_names(con)); files += 1  # The name of every race.
    core = Q.core_result(core_path) if core_path else Q.core_result()  # The Phase 6 report.
    total += write(out_dir / "results_core.json.gz", core); files += 1  # The core ML result.
    for year in seasons:  # One calendar per season.
        total += write(out_dir / "seasons" / str(year) / "events.json.gz", Q.events(con, year)); files += 1  # Write this season's race list; count bytes and files.
        total += write(out_dir / "seasons" / str(year) / "pace.json.gz", Q.season_pace(con, year)); files += 1  # Phase 17: season dashboard.
    races = Q.race_sessions(con)  # Race sessions only (locked races were never downloaded).
    for key in races:  # One folder per race.
        full = Q.is_full(con, key)  # Has it telemetry?
        for name, fn in SESSION_FILES.items():  # Each file type.
            if not full and name not in LAPS_ONLY:  # It would be an empty file.
                continue  # Skip it.
            total += write(out_dir / "sessions" / str(key) / f"{name}.json.gz", fn(con, key)); files += 1  # Write one race file; count bytes and files.
    return {"races": len(races), "files": files, "megabytes": round(total / 1e6, 1), "out_dir": str(out_dir)}  # Summary.
