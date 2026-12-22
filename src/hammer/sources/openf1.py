"""
WHAT: a small, polite client for the OpenF1 web API (https://openf1.org), our main data source.
      It downloads JSON, saves each answer to data/cache, and never calls faster than the free limit.
WHY: FastF1 now needs a paid F1TV login (checked 2026-11-29). OpenF1 historical data (2023+) is free with no account.
     The free tier allows 3 requests per second and 30 per minute, so we wait about 2 s between calls.
USED BY: locked.py, ingest/bronze.py, explore/session_probe.py, explore/compare_chart.py.
USES: httpx (downloads web pages), config.py.
SAFE TO CHANGE: OPENF1_MIN_SECONDS_BETWEEN_CALLS in config.py (but not below 2.0), and MAX_RETRIES below.
DATA LICENCE: OpenF1 data is CC BY-NC-SA 4.0: non-commercial use, and anything we publish from it must keep that licence.
"""

import hashlib  # Makes a short fingerprint (hash) of the request, used as the cache file name.
import json  # Reads and writes JSON, the text format the API answers in.
import time  # Waits between calls (time.sleep) and measures time (time.monotonic).

import httpx  # The library that sends web requests.

from hammer.config import CACHE_DIR, OPENF1_BASE_URL, OPENF1_MIN_SECONDS_BETWEEN_CALLS  # Settings.

MAX_RETRIES = 5  # CHANGE ME: how many times to retry a failed call before giving up.
_last_call_at = 0.0  # When we last called the API. The leading "_" means "private to this file".


def _cache_file(endpoint: str, params: dict):  # Works out where the cached answer for this request lives.
    key = json.dumps(params, sort_keys=True)  # Turn the parameters into text, in a fixed order, so the same request gives the same text.
    digest = hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()[:16]  # A 16-character fingerprint of that text. Same request -> same name.
    return CACHE_DIR / "openf1" / endpoint / f"{digest}.json"  # For example data/cache/openf1/car_data/3f2a....json.


def _wait_for_rate_limit() -> None:  # Sleeps just long enough to stay under the free limit.
    global _last_call_at  # "global" lets this function change the variable defined at the top of the file.
    wait = OPENF1_MIN_SECONDS_BETWEEN_CALLS - (time.monotonic() - _last_call_at)  # Time still to wait since the last call.
    if wait > 0:  # Only sleep if the last call was too recent.
        time.sleep(wait)  # Pause the program.
    _last_call_at = time.monotonic()  # Remember this call's time. monotonic() is a clock that never jumps backwards.


def get(endpoint: str, **params) -> list[dict]:  # Fetches one endpoint, e.g. get("laps", session_key=9590). **params = any named filters.
    cache_file = _cache_file(endpoint, params)  # Where this answer is (or will be) saved.
    if cache_file.exists():  # Already downloaded before?
        return json.loads(cache_file.read_text(encoding="utf-8"))  # Then read it from disk; no internet call needed.

    for attempt in range(1, MAX_RETRIES + 1):  # Try up to MAX_RETRIES times. range(1, 6) gives 1, 2, 3, 4, 5.
        _wait_for_rate_limit()  # CAREFUL: always wait first, so retries also respect the limit.
        try:  # "try" means: run this, and if it fails, jump to "except" instead of crashing.
            response = httpx.get(f"{OPENF1_BASE_URL}/{endpoint}", params=params, timeout=120)  # Send the request. timeout = give up after 120 s.
        except httpx.TransportError:  # A network problem (no internet, connection dropped).
            time.sleep(5 * attempt)  # Back off: wait longer after each failure (5 s, 10 s, ...).
            continue  # Go round the loop again.
        if response.status_code == 404:  # 404 here means "no data matches", e.g. a driver with no laps.
            data = []  # Treat it as an empty answer.
            break  # Stop retrying; this is a valid answer.
        if response.status_code == 429 or response.status_code >= 500:  # 429 = "too many requests"; 5xx = a server problem.
            time.sleep(10 * attempt)  # Back off longer (10 s, 20 s, ...), then retry.
            continue  # Go round the loop again.
        response.raise_for_status()  # Any other error code (for example 400 bad request) stops the program with a clear message.
        data = response.json()  # Turn the JSON text into Python lists and dictionaries.
        break  # Success, so leave the loop.
    else:  # This "else" belongs to the for loop: it runs only if we never hit "break", i.e. every attempt failed.
        raise RuntimeError(f"OpenF1 {endpoint} {params} failed after {MAX_RETRIES} attempts")  # Stop loudly.

    cache_file.parent.mkdir(parents=True, exist_ok=True)  # Make the cache folder if needed.
    cache_file.write_text(json.dumps(data), encoding="utf-8")  # Save the answer for next time.
    return data  # Hand back the rows, a list of dictionaries (one per row).


def forget(endpoint: str, **params) -> None:  # Deletes the cached answer for one request, to free disk (used by ingest/bronze.py).
    _cache_file(endpoint, params).unlink(missing_ok=True)  # unlink = delete the file. missing_ok=True: no error if it is already gone.


def find_session(year: int, location: str, session_name: str) -> dict:  # Finds one session, e.g. (2024, "Monza", "Race").
    sessions = get("sessions", year=year, session_name=session_name)  # Every session of that name in that season.
    wanted = location.lower()  # Compare in lower case so "monza" and "Monza" both match.
    matches = [  # Keep sessions whose circuit, location or country contains the text we typed.
        s for s in sessions  # Go through each session.
        if wanted in f"{s['circuit_short_name']} {s['location']} {s['country_name']}".lower()  # Search all three names at once.
    ]
    if len(matches) != 1:  # Zero matches (typo) or several (for example "United States" has 3 races).
        found = [f"{s['circuit_short_name']} ({s['date_start'][:10]})" for s in matches]  # Readable list of what matched.
        raise ValueError(f"'{location}' matched {len(matches)} {session_name} sessions in {year}: {found}")  # Ask for a clearer name.
    return matches[0]  # The single matching session.


def race_calendar(year: int) -> list[dict]:  # Every race of a season that was not cancelled, in date order.
    races = [s for s in get("sessions", year=year, session_name="Race") if not s.get("is_cancelled")]  # Drop cancelled races.
    return sorted(races, key=lambda s: s["date_start"])  # Sort by start time. ISO date text sorts correctly as plain text.
