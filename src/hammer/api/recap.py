"""
WHAT: "AI race recap" (Phase 20). We compute the facts of a race with SQL, an LLM (Gemini, or local Ollama without a key) writes
      a short recap from those facts only, and a checker rejects the draft if it holds any number or name that is not in the facts.
WHY: LLMs are good at sentences and bad at numbers; they can invent a lap time or a position. Here the numbers come only
     from our data, and the checker catches any number the model made up. If every try fails, we publish the facts alone.
USED BY: `hammer recaps` (cli.py) writes sessions/{key}/recap.json.gz for the website; GET /sessions/{key}/recap reads it.
LIMITS: the checker reads digits and number words up to twenty ("three", "tenth"). It only asks "is this number in the
        facts?", so a real number used for the wrong thing ("3 stops" when 3 is a grid place) or a made-up non-number
        claim ("a late charge") is not caught. The prompt tells the model to use digits and stick to the facts.
SAFE TO CHANGE: TRIES, the prompt wording.
"""

import difflib  # Spots misspelt names.
import re  # Finds numbers in text.
import time  # Waits between requests.

import httpx  # Calls Google Gemini.

from hammer.api.ask import env, ollama_complete  # Reads a setting; the local LLM (no key, nothing leaves the computer).
from hammer.api.queries import official_places, race_length, rows  # Official results; shared SQL row reader.
from hammer.config import PROJECT_ROOT  # The project folder.

GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")  # CHANGE ME: same models as the Ask page; the second steps in when the first is busy.
COMMON = set("celsius c grand prix gp formula one f vsc drs".split())  # Words that may have a capital letter in any recap.
TRIES = 3  # CHANGE ME: how many drafts the LLM gets before we fall back to the facts alone.
NUMBER = re.compile(r"\d+(?:\.\d+)?")  # A number written in digits, e.g. 53, 1.5 or the 21.123 of 1:21.123.
WORDS = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "  # Number words the AI might write instead of digits...
         "eighteen nineteen twenty").split()  # Number words, so "three stops" is checked like "3 stops".
ORDINALS = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "  # ...and place words ("third"), so they are checked too.
            "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth").split()  # "tenth" = 10.


def gemini_key() -> str | None:  # The key of the Ask page, if you have one on this computer. Never printed or logged.
    path = PROJECT_ROOT / "web" / ".dev.vars"  # The git-ignored file the website code uses.
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []  # One KEY=value per line.
    return env("GEMINI_API_KEY") or next((x.partition("=")[2].strip().strip('"') for x in lines if x.startswith("GEMINI_API_KEY=")), None)  # A setting on this computer first, then the file; None = no key.


def gemini_complete(prompt: str) -> str:  # Google Gemini writes the draft. Only public race facts are sent.
    for attempt in range(4):  # "Too busy" usually passes quickly.
        time.sleep(5)  # Stay under the free limit per minute.
        r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODELS[attempt % 2]}:generateContent", timeout=60,  # Ask Google; the two models take turns.
                       headers={"x-goog-api-key": gemini_key()}, json={"contents": [{"parts": [{"text": prompt}]}]})  # The key goes in a header, never in the address.
        if r.status_code not in (429, 503):  # 429 = too many questions, 503 = too busy: try the other model.
            break  # Any other answer: carry on.
    r.raise_for_status()  # Stop on an error.
    return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])  # The answer text.


def default_complete(prompt: str) -> str:  # Gemini if there is a key, otherwise local Ollama.
    return gemini_complete(prompt) if gemini_key() else ollama_complete(prompt)  # Gemini if there is a key, else the model on this computer.


def lap_time(s: float) -> str:  # 81.123 -> "1:21.123".
    return f"{int(s // 60)}:{s % 60:06.3f}"


def race_facts(con, session_key: int) -> list[str]:  # The facts of one race as short sentences.
    s = rows(con, """select s.season, s.round, e.meeting_name, s.circuit_short_name  -- the race's name and place
                     from dim_session s join dim_event e using (meeting_key) where s.session_key = ?""", [session_key])[0]  # the weekend's name is in another table
    drivers = {r["car"]: r for r in rows(con, """select driver_number as car, full_name as name, team_name as team from dim_driver where season = ?""",  # Everyone who drove that season.
                                         [s["season"]])}  # Car number -> driver.
    official = {car: r for (rnd, car), r in official_places(s["season"]).items() if rnd == s["round"]}  # The official result, after penalties: Russell crossed the line first at Spa 2024 but was disqualified.
    if official:  # It is in...
        places = [{"car": car, "name": r["name"], "team": r["team"], "grid": r["grid"], "finish": r["position"]} for car, r in official.items()]  # ...so use it.
    else:  # Not yet: the first and last place on the road.
        places = [{**drivers[r["car"]], **r} for r in rows(con, """select driver_number as car, arg_min(position, changed_at) as grid, arg_max(position, changed_at) as finish  -- first and last place of each car
                          from fct_position where session_key = ? group by all""", [session_key]) if r["car"] in drivers]  # Same shape.
    names = {**{car: d["name"] for car, d in drivers.items()}, **{p["car"]: p["name"] for p in places}}  # Car number -> name.
    places = sorted((p for p in places if p["finish"]), key=lambda p: p["finish"])  # Classified cars only, best first.
    fast = rows(con, """select driver_number as car, lap_duration as t, lap_number as lap from fct_lap  -- the fastest clean lap
                        where session_key = ? and is_clean order by lap_duration limit 1""", [session_key])  # Fastest lap.
    stops = rows(con, """select driver_number as car, max(stint_number) - 1 as stops from fct_stint  -- stops = sets of tyres minus one
                         where session_key = ? group by all""", [session_key])  # Stops per driver.
    status = {r["status"]: r["n"] for r in rows(con, "select status, count(*) as n from fct_track_status where session_key = ? "  # How many safety cars, VSCs and red flags...
                                                     "group by status", [session_key])}  # SC, VSC, RED periods.
    w = rows(con, """select bool_or(rainfall > 0) as rain, round(min(nullif(track_temperature, 0)), 1) as lo,  -- 0 = a sensor dropout
                     round(max(track_temperature), 1) as hi from fct_weather where session_key = ?""", [session_key])[0]  # the warmest the track got

    facts = [f"Race: the {s['season']} {s['meeting_name']} at {s['circuit_short_name']}, round {s['round']}, {race_length(con, session_key, s['season'], s['round'])} laps."]  # Fact 1: which race.
    for p in places[:3]:  # The podium.
        facts.append(f"Finished P{p['finish']}{' (winner)' if p['finish'] == 1 else ''}: {p['name']} ({p['team']}), "  # One fact per podium finisher...
                     + (f"started from grid position {p['grid']}." if p["grid"] else "started from the pit lane."))  # ...with their grid place (0 = pit lane).
    road = {r["car"]: r["place"] for r in rows(con, "select driver_number as car, arg_max(position, changed_at) as place from fct_position "  # Each car's last position on the road.
                                                    "where session_key = ? group by all", [session_key])}  # The order in which they crossed the line.
    for car, r in official.items():  # Someone who lost a podium afterwards is part of the story.
        if r["status"] == "Disqualified" and road.get(car, 99) <= 3:  # Crossed the line in the first three.
            facts.append(f"Disqualified after the race: {r['name']} ({r['team']}), who had crossed the line P{road[car]}.")  # Say so in one sentence.
    gains = [p for p in places if p["grid"]]  # Drivers with both places.
    if gains:  # Biggest climb through the field.
        g = max(gains, key=lambda p: p["grid"] - p["finish"])  # The driver who gained the most places.
        if g["grid"] > g["finish"]:  # Only if they really gained places.
            facts.append(f"Biggest climb: {g['name']} from grid position {g['grid']} to finish P{g['finish']}, "  # Fact: the biggest climb...
                         f"{g['grid'] - g['finish']} places gained.")  # ...and how many places.
    if fast:  # Fastest racing lap.
        facts.append(f"Fastest lap: {names.get(fast[0]['car'], 'unknown')}, {lap_time(fast[0]['t'])} on lap {fast[0]['lap']}.")  # Fact: the fastest lap.
    if stops:  # Pit stops.
        win = next((x["stops"] for x in stops if places and x["car"] == places[0]["car"]), None)  # Winner's stops.
        facts.append(f"Total pit stops across all cars: {sum(x['stops'] for x in stops)}.")  # Two sentences, so a small
        if win is not None:  # model does not mix up the total and the winner's own stops.
            facts.append(f"The winner's own pit stops: {win}.")  # Fact: the winner's pit stops.
    facts.append(f"Safety car periods: {status.get('SC', 0)}; virtual safety car periods: {status.get('VSC', 0)}; "  # Fact: safety cars...
                 f"red flags: {status.get('RED', 0)}.")  # ...and red flags.
    if w["lo"] is not None:  # Weather.
        facts.append(f"Weather: {'rain fell during the race' if w['rain'] else 'dry'}; track temperature "  # Fact: rain or dry...
                     f"{w['lo']} to {w['hi']} °C.")  # ...and the track temperature range.
    return facts  # The finished list of facts.


def numbers(text: str) -> set[str]:  # Every number in a text, normalised so "3" and "3.0" match.
    found = {str(float(n)) for n in NUMBER.findall(text)}  # Digits.
    for w in re.findall(r"[a-z]+", text.lower()):  # Each word.
        for names in (WORDS, ORDINALS):  # "three" and "third" both mean 3.
            if w in names:  # The word is a number word...
                found.add(str(float(names.index(w) + 1)))  # ...so add its value, e.g. "three" -> 3.0.
    return found  # Every number found.


def bad_numbers(draft: str, facts: list[str]) -> list[str]:  # Numbers in the draft that are not in the facts (empty = pass).
    return sorted(numbers(draft) - numbers(" ".join(facts)))  # Numbers in the draft that are not in the facts.


def bad_names(draft: str, facts: list[str]) -> list[str]:  # Names in the draft that are not in the facts, such as a made-up "Kimi Alesi" or a misspelt "Haajar".
    known = set(re.findall(r"\w+", " ".join(facts).lower())) | COMMON  # Words it may use with a capital letter.
    bad = set()  # What we find.
    for m in re.finditer(r"\w+", draft):  # Each word.
        w = m.group()  # The word itself.
        if not w[0].isupper() or any(x.isdigit() for x in w) or w.lower() in known or w.lower().removesuffix("s") in known:  # A normal word, something like P1 (bad_numbers checks those), or a known name.
            continue  # Fine.
        starts = not draft[:m.start()].strip() or draft[:m.start()].rstrip()[-1] in ".!?"  # The first word of a sentence always has a capital...
        if not starts or difflib.get_close_matches(w.lower(), [k for k in known if len(k) > 3], 1, 0.75):  # ...so there we only look for near misses of a known name.
            bad.add(w)  # Not a name we gave.
    return sorted(bad)  # In a fixed order.


def make_prompt(facts: list[str], rejected: list[str] | None = None) -> str:  # Instructions for the LLM.
    fix = (f"\nYour last draft used numbers or names that are not in the facts: {', '.join(rejected)}. Do not use them.\n"  # After a failed draft: tell the AI what was wrong.
           if rejected else "")  # Feedback on a retry, so the next draft differs.
    return ("Write a short Formula 1 race recap (4 to 6 sentences) for fans, using ONLY the facts below.\n"  # The job.
            "Rules: write numbers as digits; use no number that is not in the facts; copy every name exactly; do not invent events, quotes or reasons; "  # What it must not do...
            "a safety car period is not a pit stop; leave out anything that is 0; write places as 1st, 2nd, 3rd; plain text, no headings.\n"  # The rules.
            f"{fix}Facts:\n" + "\n".join(f"- {f}" for f in facts) + "\nRecap:")  # Any correction, then the facts as a list.


def write_recap(con, session_key: int, complete=default_complete, tries: int = TRIES) -> dict:  # Facts -> checked recap.
    facts = race_facts(con, session_key)  # The only source of numbers.
    rejected: list[str] = []  # What was wrong with the last draft.
    for attempt in range(1, tries + 1):  # A few drafts.
        draft = complete(make_prompt(facts, rejected)).strip()  # Ask the LLM.
        rejected = bad_numbers(draft, facts) + bad_names(draft, facts)  # Check it.
        if draft and not rejected:  # Every number and name is in the facts.
            return {"session_key": session_key, "facts": facts, "text": draft, "source": "llm", "tries": attempt}  # The draft passed: save it.
    return {"session_key": session_key, "facts": facts, "text": " ".join(facts), "source": "facts", "tries": tries}  # Fallback.
