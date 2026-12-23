"""
WHAT: "AI race recap" (Phase 20). We compute the facts of a race with SQL, a local LLM writes a short recap from those
      facts only, and a checker rejects the draft if it holds any number that is not in the facts.
WHY: LLMs are good at sentences and bad at numbers; they can invent a lap time or a position. Here the numbers come only
     from our data, and the checker catches any number the model made up. If every try fails, we publish the facts alone.
USED BY: `hammer recaps` (cli.py) writes sessions/{key}/recap.json.gz for the website; GET /sessions/{key}/recap reads it.
LIMITS: the checker reads digits and number words up to twenty ("three", "tenth"). It only asks "is this number in the
        facts?", so a real number used for the wrong thing ("3 stops" when 3 is a grid place) or a made-up non-number
        claim ("a late charge") is not caught. The prompt tells the model to use digits and stick to the facts.
SAFE TO CHANGE: TRIES, the prompt wording.
"""

import re  # Finds numbers in text.

from hammer.api.ask import ollama_complete  # The local LLM (no key, nothing leaves the computer).
from hammer.api.queries import rows  # Shared SQL row reader.

TRIES = 3  # CHANGE ME: how many drafts the LLM gets before we fall back to the facts alone.
NUMBER = re.compile(r"\d+(?:\.\d+)?")  # A number written in digits, e.g. 53, 1.5 or the 21.123 of 1:21.123.
WORDS = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "  # Number words the AI might write instead of digits...
         "eighteen nineteen twenty").split()  # Number words, so "three stops" is checked like "3 stops".
ORDINALS = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "  # ...and place words ("third"), so they are checked too.
            "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth").split()  # "tenth" = 10.


def lap_time(s: float) -> str:  # 81.123 -> "1:21.123".
    return f"{int(s // 60)}:{s % 60:06.3f}"


def race_facts(con, session_key: int) -> list[str]:  # The facts of one race as short sentences.
    s = rows(con, """select s.season, s.round, e.meeting_name, s.circuit_short_name, (select max(lap_number) from fct_lap
                     where session_key = s.session_key) as laps
                     from dim_session s join dim_event e using (meeting_key) where s.session_key = ?""", [session_key])[0]
    places = rows(con, """select d.name_acronym as code, d.full_name as name, d.team_name as team,
                                 arg_min(p.position, p.changed_at) as grid, arg_max(p.position, p.changed_at) as finish
                          from fct_position p join dim_driver d on d.season = ? and d.driver_number = p.driver_number
                          where p.session_key = ? group by all order by finish""", [s["season"], session_key])  # First and last place.
    fast = rows(con, """select d.full_name as name, l.lap_duration as t, l.lap_number as lap from fct_lap l
                        join dim_driver d on d.season = l.season and d.driver_number = l.driver_number
                        where l.session_key = ? and l.is_clean order by l.lap_duration limit 1""", [session_key])  # Fastest lap.
    stops = rows(con, """select d.name_acronym as code, max(t.stint_number) - 1 as stops from fct_stint t
                         join dim_driver d on d.season = t.season and d.driver_number = t.driver_number
                         where t.session_key = ? group by all""", [session_key])  # Stops per driver.
    status = {r["status"]: r["n"] for r in rows(con, "select status, count(*) as n from fct_track_status where session_key = ? "  # How many safety cars, VSCs and red flags...
                                                     "group by status", [session_key])}  # SC, VSC, RED periods.
    w = rows(con, """select bool_or(rainfall > 0) as rain, round(min(nullif(track_temperature, 0)), 1) as lo,  -- 0 = a sensor dropout
                     round(max(track_temperature), 1) as hi from fct_weather where session_key = ?""", [session_key])[0]

    facts = [f"Race: the {s['season']} {s['meeting_name']} at {s['circuit_short_name']}, round {s['round']}, {s['laps']} laps."]  # Fact 1: which race.
    for p in places[:3]:  # The podium.
        facts.append(f"Finished P{p['finish']}{' (winner)' if p['finish'] == 1 else ''}: {p['name']} ({p['team']}), "  # One fact per podium finisher...
                     f"started from grid position {p['grid']}.")  # ...with their grid place.
    gains = [p for p in places if p["grid"] and p["finish"]]  # Drivers with both places.
    if gains:  # Biggest climb through the field.
        g = max(gains, key=lambda p: p["grid"] - p["finish"])  # The driver who gained the most places.
        if g["grid"] > g["finish"]:  # Only if they really gained places.
            facts.append(f"Biggest climb: {g['name']} from grid position {g['grid']} to finish P{g['finish']}, "  # Fact: the biggest climb...
                         f"{g['grid'] - g['finish']} places gained.")  # ...and how many places.
    if fast:  # Fastest racing lap.
        facts.append(f"Fastest lap: {fast[0]['name']}, {lap_time(fast[0]['t'])} on lap {fast[0]['lap']}.")  # Fact: the fastest lap.
    if stops:  # Pit stops.
        win = next((x["stops"] for x in stops if places and x["code"] == places[0]["code"]), None)  # Winner's stops.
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


def make_prompt(facts: list[str], rejected: list[str] | None = None) -> str:  # Instructions for the LLM.
    fix = (f"\nYour last draft used numbers that are not in the facts: {', '.join(rejected)}. Do not use them.\n"  # After a failed draft: tell the AI which numbers were wrong.
           if rejected else "")  # Feedback on a retry, so the next draft differs.
    return ("Write a short Formula 1 race recap (4 to 6 sentences) for fans, using ONLY the facts below.\n"  # The job.
            "Rules: write numbers as digits; use no number that is not in the facts; do not invent events, quotes or reasons.\n"  # The rules.
            f"{fix}Facts:\n" + "\n".join(f"- {f}" for f in facts) + "\nRecap:")  # Any correction, then the facts as a list.


def write_recap(con, session_key: int, complete=ollama_complete, tries: int = TRIES) -> dict:  # Facts -> checked recap.
    facts = race_facts(con, session_key)  # The only source of numbers.
    rejected: list[str] = []  # The last draft's bad numbers.
    for attempt in range(1, tries + 1):  # A few drafts.
        draft = complete(make_prompt(facts, rejected)).strip()  # Ask the LLM.
        rejected = bad_numbers(draft, facts)  # Check it.
        if not rejected:  # Every number is in the facts.
            return {"session_key": session_key, "facts": facts, "text": draft, "source": "llm", "tries": attempt}  # The draft passed: save it.
    return {"session_key": session_key, "facts": facts, "text": " ".join(facts), "source": "facts", "tries": tries}  # Fallback.
