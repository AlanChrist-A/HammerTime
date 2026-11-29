"""
WHAT: picks the last 6 races of 2026 and writes them to config/locked_races.toml.
WHY: these races are our final, honest test. We lock them now, before building any model,
     so no choice we make later can be tuned to them (see docs/adr/0004).
USED BY: cli.py (`hammer lock-races`) and, from Phase 5 on, the ML code, which must skip these races.
USES: the OpenF1 race calendar (sources/openf1.py), config.py.
SAFE TO CHANGE: LOCKED_COUNT in config.py, but only BEFORE the file is written. Never after.
"""

from dataclasses import dataclass  # dataclass = a quick way to make a small class that just holds values.
from datetime import date  # date = a calendar day, with no time of day.

from hammer.config import LOCKED_COUNT, LOCKED_RACES_FILE, LOCKED_SEASON  # Settings for the lock.


@dataclass(frozen=True)  # frozen=True means a Race cannot be changed after it is created, which prevents accidents.
class Race:  # One race weekend in the calendar.
    round_number: int  # The race's number in the season, for example 13.
    name: str  # The event name, for example "Italian Grand Prix".
    race_date: date  # The day of the main race.


def pick_locked(races: list[Race], count: int) -> list[Race]:  # Returns the last `count` races of the season.
    if count <= 0:  # A lock of zero or fewer races makes no sense.
        raise ValueError("count must be at least 1")  # Stop loudly instead of quietly locking nothing.
    ordered = sorted(races, key=lambda r: r.round_number)  # Sort by round number so "last" really means the end of the season.
    if len(ordered) < count:  # The season has fewer races than we want to lock.
        raise ValueError(f"season has {len(ordered)} races, cannot lock {count}")  # Stop loudly.
    return ordered[-count:]  # [-count:] takes the last `count` items of the list.


def to_toml(season: int, races: list[Race], today: date) -> str:  # Builds the text of the locked_races.toml file.
    lines = [  # The file's opening lines. TOML is a simple settings-file format, and lines starting with # are comments.
        "# CAREFUL: the final-test races. Written once in Phase 0, opened once in Phase 6. Never edit by hand.",  # A warning for humans.
        "# Why: if we tune anything after seeing these races, the final score is no longer honest.",  # The reason.
        "# Scope: the WHOLE weekend is locked (Race, Qualifying and Sprint), so no session of it leaks into training.",  # What "locked" covers.
        f"# Written on {today.isoformat()} by `hammer lock-races`.",  # When it was written. isoformat() gives YYYY-MM-DD.
        "",  # A blank line, for readability.
        f"season = {season}",  # Which season the races belong to.
        f"count = {len(races)}",  # How many races are locked.
        "",  # A blank line.
    ]
    for race in races:  # Add one block for each locked race.
        status = "run" if race.race_date <= today else "not yet run"  # Has this race happened yet, as of today?
        lines += [  # "[[races]]" in TOML means "one more item in a list called races".
            "[[races]]",  # Start a new race entry.
            f"round = {race.round_number}",  # Its round number.
            f'name = "{race.name}"',  # Its name, in quotes because it is text.
            f"date = {race.race_date.isoformat()}",  # Its race date; TOML understands YYYY-MM-DD dates.
            f'status_when_locked = "{status}"',  # Whether it had run when we locked it.
            "",  # A blank line between entries.
        ]
    return "\n".join(lines)  # Join all lines with newline characters into one text.


def load_schedule(season: int) -> list[Race]:  # Downloads a season's race calendar from OpenF1 and returns Race objects.
    from hammer.sources import openf1  # Imported here, not at the top, so tests of pick_locked() run without internet.

    races = openf1.race_calendar(season)  # Every non-cancelled race, in date order.
    return [  # Build one Race per calendar entry.
        Race(  # Round number = position in the season, counting only races that really happen.
            round_number=i,  # i starts at 1 (see enumerate below).
            name=f"{s['country_name']} - {s['circuit_short_name']}",  # A readable name, e.g. "Italy - Monza".
            race_date=date.fromisoformat(s["date_start"][:10]),  # The first 10 characters are YYYY-MM-DD.
        )
        for i, s in enumerate(races, start=1)  # enumerate gives (1, first race), (2, second race), ...
    ]


def write_locked_file(today: date, force: bool = False) -> list[Race]:  # Picks the locked races and saves the file.
    # CAREFUL: refuse to overwrite. A silent rewrite could swap the final-test races after we have seen results.
    if LOCKED_RACES_FILE.exists() and not force:  # The file already exists, and the user did not force a rewrite.
        raise FileExistsError(f"{LOCKED_RACES_FILE} already exists; the lock is permanent")  # Stop loudly.
    races = pick_locked(load_schedule(LOCKED_SEASON), LOCKED_COUNT)  # Get the calendar and keep the last races.
    LOCKED_RACES_FILE.parent.mkdir(parents=True, exist_ok=True)  # Make sure the config/ folder exists.
    LOCKED_RACES_FILE.write_text(to_toml(LOCKED_SEASON, races, today), encoding="utf-8")  # Save the file as UTF-8 text.
    return races  # Return the races so the CLI can print them.
