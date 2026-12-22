"""
WHAT: downloads the races from before OpenF1 (2000 to 2022) and gives each one the same bronze "done" marker as a modern race.
WHY: OpenF1 starts in 2023. Two open sources cover the years before it:
       2000-2017  Jolpica's free database file: every lap time and position (pit stops from 2011). No tyres, weather or car data.
       2018-2022  Igor Moreira's f1-lab-data (built from TracingInsights): also sectors, tyres, weather, flags and car telemetry.
     A 2018-2022 race that f1-lab-data does not have (e.g. 2018 round 1) falls back to Jolpica.
HOW IT STAYS SAFE TO RE-RUN: a file that is already on disk is not downloaded again; markers are written last.
USED BY: cli.py (`hammer history`). clean/history.py turns these files into silver; api/track.py uses the track files.
LICENCES: Jolpica CC BY-NC-SA 4.0; f1-lab-data non-commercial with attribution; track drawings (julesr0y/f1-circuits-svg) CC BY 4.0.
SAFE TO CHANGE: WORKERS. Changing CIRCUITS names also needs `hammer build` and `hammer export` again.
"""

import json  # Writes the markers.
import re  # Reads circuit names out of file names.
import zipfile  # The Jolpica database arrives as one zip file.
from concurrent.futures import ThreadPoolExecutor  # Downloads a few files at the same time.
from datetime import timedelta  # Adds hours to a start time.
from functools import lru_cache  # Remembers a result, so the big file is read once.
from pathlib import Path  # File paths.

import httpx  # Downloads files.
import polars as pl  # Tables.

from hammer.config import BRONZE_DIR  # Where raw data lives.

RAW = BRONZE_DIR / "history"  # Every file from the two sources, exactly as received.
FIRST, LAST, FIRST_FULL = 2000, 2022, 2018  # First season we show (lap positions exist from 1996, but we start at 2000); last before OpenF1; first with telemetry.
WORKERS = 4  # CHANGE ME: downloads at once. Keep it small to be polite.
JOLPICA = "https://api.jolpi.ca/data/dumps/download/delayed/?dump_type=csv"  # The free database file (14 days old at most when published).
LAB = "https://huggingface.co/datasets/Igor-Moreira/f1-lab-data/resolve/main/"  # The 2018-2022 files.
DRAWINGS = "https://raw.githubusercontent.com/julesr0y/f1-circuits-svg/main/circuits/minimal/black/"  # Every track layout as a drawing.
LAB_TABLES = ("laps", "stints", "pit", "weather", "race_control", "drivers")  # One file per table per season.

CIRCUITS = {  # Jolpica's circuit id -> (short name, country), spelled like OpenF1 so old and new races at one track match.
    "albert_park": ("Melbourne", "Australia"), "americas": ("Austin", "United States"), "bahrain": ("Sakhir", "Bahrain"),  # A-B.
    "baku": ("Baku", "Azerbaijan"), "buddh": ("Buddh", "India"), "catalunya": ("Catalunya", "Spain"),  # B-C.
    "fuji": ("Fuji", "Japan"), "hockenheimring": ("Hockenheim", "Germany"),  # F-H.
    "hungaroring": ("Hungaroring", "Hungary"), "imola": ("Imola", "Italy"), "indianapolis": ("Indianapolis", "United States"),  # H-I.
    "interlagos": ("Interlagos", "Brazil"), "istanbul": ("Istanbul", "Turkey"), "jeddah": ("Jeddah", "Saudi Arabia"),  # I-J.
    "losail": ("Lusail", "Qatar"), "magny_cours": ("Magny-Cours", "France"), "marina_bay": ("Singapore", "Singapore"), "miami": ("Miami", "United States"),  # L-M.
    "monaco": ("Monte Carlo", "Monaco"), "monza": ("Monza", "Italy"), "mugello": ("Mugello", "Italy"), "nurburgring": ("Nürburgring", "Germany"),  # M-N.
    "portimao": ("Portimão", "Portugal"), "red_bull_ring": ("Spielberg", "Austria"), "ricard": ("Paul Ricard", "France"), "rodriguez": ("Mexico City", "Mexico"),  # P-R.
    "sepang": ("Sepang", "Malaysia"), "shanghai": ("Shanghai", "China"), "silverstone": ("Silverstone", "United Kingdom"), "sochi": ("Sochi", "Russia"),  # S.
    "spa": ("Spa-Francorchamps", "Belgium"), "suzuka": ("Suzuka", "Japan"), "valencia": ("Valencia", "Spain"), "villeneuve": ("Montreal", "Canada"),  # S-V.
    "yas_marina": ("Yas Marina Circuit", "United Arab Emirates"), "yeongam": ("Yeongam", "South Korea"), "zandvoort": ("Zandvoort", "Netherlands"),  # Y-Z.
}
STREET = {"baku", "albert_park", "jeddah", "marina_bay", "miami", "monaco", "valencia"}  # Street circuits; the rest are permanent.


def download(url: str, path: Path) -> Path:  # Saves one file, unless it is already there.
    if path.exists():  # Downloaded on an earlier run.
        return path  # Nothing to do.
    path.parent.mkdir(parents=True, exist_ok=True)  # Make its folder.
    r = httpx.get(url, follow_redirects=True, timeout=120, headers={"User-Agent": "hammer-time"})  # Both sources redirect to a storage server.
    r.raise_for_status()  # Stop on an error page instead of saving it as data.
    tmp = path.with_name(path.name + ".tmp")  # A temporary name first...
    tmp.write_bytes(r.content)  # ...so a crash never leaves half a file...
    tmp.replace(path)  # ...then the real name.
    return path  # Where it is.


def lab(name: str) -> Path:  # The local path of one f1-lab-data file.
    return RAW / "lab" / name  # Same folders as the source.


def drawing(layout: str) -> Path:  # The local path of one track drawing.
    return RAW / "svg" / f"{layout}.svg"  # e.g. svg/estoril-2.svg.


def keys(season: int, round_number: int) -> tuple[int, int]:  # Our own (meeting_key, session_key) for an old race, e.g. (2005130, 2005131).
    return season * 1000 + round_number * 10, season * 1000 + round_number * 10 + 1  # OpenF1's ids are below 100,000, so they never clash.


def seconds(col: str) -> pl.Expr:  # "00:01:16.290000" -> 76.29.
    part = pl.col(col).str.split(":")  # Hours, minutes, seconds as text.
    return (part.list.get(0).cast(pl.Float64) * 3600 + part.list.get(1).cast(pl.Float64) * 60 + part.list.get(2).cast(pl.Float64)).round(3)  # Added up, to the millisecond.


@lru_cache(maxsize=1)  # Read once per run: it holds 77 seasons.
def jolpica() -> dict[str, pl.DataFrame]:  # Every race of 2000-2022 as three tables: entries (one row per car), laps, pit stops.
    archive = zipfile.ZipFile(RAW / "jolpica.zip")  # The database file.

    def table(name: str, **columns) -> pl.DataFrame:  # One table of it, keeping and renaming only the columns we use.
        df = pl.read_csv(archive.read(f"formula_one_{name}.csv"), infer_schema_length=None)  # Look at every row to pick types.
        return df.select(pl.col(old).alias(new) for new, old in columns.items())  # new name = old name.

    rounds = table("round", round_id="id", season_id="season_id", round="number", race="name", date="date", circuit_id="circuit_id", cancelled="is_cancelled")  # Race weekends.
    rounds = rounds.join(table("season", season_id="id", season="year"), on="season_id").filter(pl.col("season").is_between(FIRST, LAST))  # Our seasons only.
    rounds = rounds.join(table("circuit", circuit_id="id", circuit="reference", town="locality"), on="circuit_id")  # Where it was.
    sessions = table("session", session_id="id", round_id="round_id", type="type", start="timestamp").filter(pl.col("type") == "R")  # Races only.
    entries = table("sessionentry", entry_id="id", session_id="session_id", round_entry_id="round_entry_id", grid="grid", position="position")  # A car in a session.
    entries = entries.join(sessions, on="session_id").join(rounds, on="round_id")  # Which race.
    entries = entries.join(table("roundentry", round_entry_id="id", number="car_number", team_driver_id="team_driver_id"), on="round_entry_id")  # Its car number.
    entries = entries.join(table("teamdriver", team_driver_id="id", team_id="team_id", driver_id="driver_id"), on="team_driver_id")  # Who drove for whom.
    entries = entries.join(table("team", team_id="id", team="name"), on="team_id")  # The team's name.
    entries = entries.join(table("driver", driver_id="id", code="abbreviation", first="forename", last="surname"), on="driver_id")  # The driver's name.
    ours = entries.select("entry_id")  # Only laps of these cars.
    laps = table("lap", lap_id="id", entry_id="session_entry_id", lap_number="number", position="position", time="time").join(ours, on="entry_id")  # Laps.
    stops = table("pitstop", entry_id="session_entry_id", lap_id="lap_id").join(laps.select("lap_id", "lap_number"), on="lap_id")  # Pit stops, with their lap.
    laps = laps.with_columns(seconds("time").alias("lap_duration")).drop("time", "lap_id")  # Lap times as seconds.
    return {"entries": entries, "laps": laps, "stops": stops}  # Linked by entry_id.


def races() -> pl.DataFrame:  # One row per race: season, round, name, circuit and start time.
    e = jolpica()["entries"].filter(pl.col("cancelled").cast(pl.String).fill_null("f").str.to_lowercase().str.slice(0, 1) != "t")  # Held races. The file writes true/false as "t"/"f".
    return e.select("season", "round", "race", "circuit", "town", "date", "start").unique(["season", "round"]).sort("season", "round")  # In order.


def start_time(race: dict):  # When the race started, as a UTC time.
    text = race["start"] or f"{race['date']}T12:00:00+00:00"  # Some old races have no start time: use noon. Only times WITHIN a race matter to us.
    return pl.Series([text]).str.to_datetime(time_zone="UTC", time_unit="ms", strict=True)[0]  # Text -> time.


def write_calendar(season: int, rows: list[dict]) -> None:  # The season's race list, in the same shape as OpenF1's calendar tables.
    sessions, meetings = [], []  # One row each per race.
    for r in rows:  # Each race.
        meeting, session = keys(season, r["round"])  # Its ids.
        name, country = CIRCUITS[r["circuit"]]  # CAREFUL: a circuit missing from CIRCUITS stops here, so it cannot slip through unnamed.
        start = start_time(r)  # When it began...
        both = {"meeting_key": meeting, "circuit_short_name": name, "country_name": country, "location": r["town"], "year": season, "is_cancelled": False,  # Shared columns.
                "date_start": start.isoformat(), "date_end": (start + timedelta(hours=2)).isoformat()}  # ...and roughly when it ended.
        sessions.append({**both, "session_key": session, "session_type": "Race", "session_name": "Race"})  # The race.
        meetings.append({**both, "meeting_name": r["race"], "circuit_type": "Temporary - Street" if r["circuit"] in STREET else "Permanent"})  # The weekend.
    for table, data in (("sessions", sessions), ("meetings", meetings)):  # Both tables.
        folder = BRONZE_DIR / table / f"season={season}"  # Same place as the modern seasons.
        folder.mkdir(parents=True, exist_ok=True)  # Make it.
        pl.DataFrame(data).with_columns(pl.col("date_start", "date_end").str.replace(r"^(.{19})\+", "${1}.000000+")).write_parquet(folder / "data.parquet", compression="zstd")  # Times written like OpenF1's.


def ingest_history(log=print) -> int:  # `hammer history`: downloads everything and marks each race as ready to clean. Returns the number of new races.
    download(JOLPICA, RAW / "jolpica.zip")  # Laps and results.
    for name in ("dim/sessions.parquet", "dim/races.parquet", "manifest.json"):  # What f1-lab-data holds, and which track layout each race used.
        download(LAB + name, lab(name))  # Small files.
    wanted = [f"sessions/{t}/{y}.parquet" for t in LAB_TABLES for y in range(FIRST_FULL, LAST + 1)]  # The season tables.
    index = pl.read_parquet(lab("dim/sessions.parquet")).filter((pl.col("session_type") == "R") & pl.col("year").is_between(FIRST_FULL, LAST))  # Its races.
    wanted += index.filter("has_telemetry")["telemetry_path"].to_list()  # Car telemetry, one file per race.
    files = json.loads(lab("manifest.json").read_text(encoding="utf-8"))["files"]  # Every file it holds...
    wanted += re.findall(r"tracks/[\w-]+\.json", json.dumps(files))  # ...including one outline per modern circuit.
    layouts = pl.read_parquet(lab("dim/races.parquet")).filter(pl.col("year").is_between(FIRST, LAST))["layout_id"].unique().to_list()  # Track layouts used.
    jobs = [(LAB + n, lab(n)) for n in sorted(set(wanted))] + [(f"{DRAWINGS}{x}.svg", drawing(x)) for x in layouts if x != "sirius-1"]  # Sochi is the one layout without a drawing; its outline comes from f1-lab-data.
    log(f"history: {len(jobs)} files")  # Progress.
    with ThreadPoolExecutor(WORKERS) as pool:  # A few at once.
        list(pool.map(lambda job: download(*job), jobs))  # list() waits for all and passes on any error.
    have = {(r["year"], r["round"]) for r in index.iter_rows(named=True)}  # Races with full data.
    new, table = 0, races()  # Races marked now, and the full list.
    for season in range(FIRST, LAST + 1):  # Each season.
        rows = table.filter(pl.col("season") == season).to_dicts()  # Its races.
        write_calendar(season, rows)  # Its calendar.
        for r in rows:  # Each race.
            marker = BRONZE_DIR / "_manifest" / f"{season}_{r['round']:02d}_R.json"  # Same name as a modern race's marker.
            if marker.exists():  # Marked on an earlier run.
                continue  # Skip.
            marker.parent.mkdir(parents=True, exist_ok=True)  # Make the folder.
            source = "lab" if (season, r["round"]) in have else "jolpica"  # Which source cleans it.
            info = {"season": season, "round": r["round"], "session": "R", "session_key": keys(season, r["round"])[1], "source": source}  # What silver needs.
            marker.write_text(json.dumps(info, indent=2), encoding="utf-8")  # Ready to clean.
            new += 1  # Count it.
    return new  # For the caller.
