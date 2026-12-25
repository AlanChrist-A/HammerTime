"""
WHAT: the key moments of a race, in time order: lead changes, crashes and retirements, safety cars, what race control decided, and famous stories.
WHY: a replay of dots does not explain itself. These short lines say what just happened, like a commentator would.
     Nobody shares TV commentary freely, so every line is made from data: the replay itself, the official results and race control's
     messages (2018 on). Only the famous stories in config/moments.json are written by hand; each has a source link.
USED BY: queries.replay_timeline(). The website shows them on the replay page.
SAFE TO CHANGE: config/moments.json, and the wording here.
"""

import json  # Reads the famous stories.
import re  # Finds car numbers in race control's messages.

from hammer.api.replay import FileReplaySource  # Knows who leads at any time.
from hammer.config import CONFIG_DIR  # The config folder.

HOLD_S = 8  # CHANGE ME: a car must keep the lead this long (seconds) to count, so two cars side by side do not fill the list.
FLAGS = {"SC": "Safety car deployed", "VSC": "Virtual safety car deployed", "RED": "Red flag: race stopped"}  # Words for each interruption.


def surname(full: str) -> str:  # "Lando NORRIS" and "Lando Norris" -> "Norris"; "ZHOU Guanyu" -> "Zhou".
    words = full.split()  # The parts of the name.
    loud = [w for w in words if len(w) > 1 and w.isupper()]  # OpenF1 writes the surname in capitals, wherever it stands.
    return " ".join(w.title() for w in loud) or " ".join(words[1:]) or full  # Otherwise everything after the first name.


def short_names(crew: dict[int, str]) -> dict[int, str]:  # Car number -> surname; with an initial if two drivers share it ("M. Schumacher" and "R. Schumacher").
    last = {n: surname(full) for n, full in crew.items()}  # The surnames.
    people = {full.lower() for full in crew.values()}  # One driver can have two numbers in a season, so count people, not cars.
    shared = {s for s in last.values() if sum(surname(p.title()) == s for p in people) > 1}  # Surnames with more than one driver.
    return {n: f"{crew[n][0]}. {s}" if s in shared else s for n, s in last.items()}  # Add the initial where needed.


def together(names: list[str]) -> str:  # ["A", "B", "C"] -> "A, B and C".
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"  # One name stays as it is.


def leads(src: FileReplaySource, names: dict[int, str], pits: set[tuple[int, int]]) -> list[dict]:  # Every change of leader. pits = (car, lap) pairs that ended in the pit lane.
    def leader(t: float) -> int | None:  # The car in front at time t.
        cars = [c for d in src.laps if (c := src.car_at(d, t))]  # Every car on track.
        return min(cars, key=lambda c: src.rank(c, t))["number"] if cars else None  # The best sort key.

    def lost(car: int, other: int, lap: int) -> bool:  # Did this car lose ten seconds or more to the other one on this lap and the next? Then it was not simply overtaken.
        took = [sum(x["t_end"] - x["t_start"] for x in src.laps[c] if x["lap_number"] in (lap, lap + 1)) for c in (car, other)]  # Time of both cars over those laps.
        return took[0] > took[1] + 10  # A stop, a spin or a problem.

    out, now, t = [], leader(0.0), 1.0  # The changes, the leader on the grid, and the time.
    while t < src.finish:  # Second by second until the flag.
        new = leader(t)  # Who leads now?
        if new != now and new is not None and (leader(t + HOLD_S) == new or t + HOLD_S >= src.finish):  # Somebody else, and it lasts.
            old = src.car_at(now, t) if now is not None else None  # The car that led until now.
            stopped = old is not None and ((now, old["lap"]) in pits or (now, old["lap"] - 1) in pits)  # Did it go into the pits?
            if stopped:  # We know it pitted.
                text = f"{names[new]} leads as {names[now]} pits"  # Say why.
            elif old is None or lost(now, new, old["lap"]):  # It retired, or lost a lot of time for a reason we do not know (no pit data before 2011).
                text = f"{names[new]} now leads"  # Only the fact.
            else:  # A real fight.
                text = f"{names[new]} takes the lead from {names[now]}"  # An overtake.
            out.append({"t": t, "text": text})  # Keep it.
            now = new  # The new leader.
        t += 1.0  # Next second.
    return out  # In time order.


def build(timeline: dict, names: dict[int, str], outs: dict[int, dict], pits: set, season: int, rnd: int, notes: list[dict]) -> list[dict]:  # Every key moment of one race.
    """outs = car -> {"status", "laps"} from the official results, only for cars that dropped out. notes = race control's own words: [{"t", "text"}]."""
    if not timeline["laps"]:  # Nothing to replay.
        return []  # No moments.
    src = FileReplaySource(timeline)  # The race.
    found = leads(src, names, pits)  # Who took the lead.
    found += [{"t": s["t_start"], "text": FLAGS[s["status"]]} for s in timeline["status"] if s["status"] in FLAGS]  # Safety cars and red flags.
    found += [{"t": e["t"], "text": "The race restarts" + (f": {e['detail']} start" if e["detail"] else "")} for e in timeline["events"] if e["kind"] == "RESTART"]  # After a red flag.
    found += [{"t": n["t"], "text": re.sub(r"#(\d+)", lambda m: names.get(int(m[1]), f"car {m[1]}"), n["text"])} for n in notes]  # Race control's messages, with names for numbers.
    ends = {}  # Lap number -> when the first car finished it.
    for lap in timeline["laps"]:  # Every lap.
        ends[lap["lap_number"]] = min(ends.get(lap["lap_number"], lap["t_end"]), lap["t_end"])  # The earliest.
    gone = {}  # (laps done, reason) -> the cars, so two team-mates who crash share one line.
    for car, x in outs.items():  # Every retirement.
        gone.setdefault((x["laps"], x["status"]), []).append(car)  # Grouped.
    for (laps, why), cars in gone.items():  # Say when they were out.
        t = max((src.laps[c][-1]["t_end"] for c in cars if c in src.laps), default=ends.get(laps + 1, 0.0))  # After the last lap they finished; if they finished none, when the leader ends lap 1 (nobody recorded the exact second).
        found.append({"t": t, "text": f"{together([names.get(c, f'car {c}') for c in cars])} out of the race" + ("" if why == "Retired" else f": {why.lower()}")})  # With the official reason.
    stories = json.loads((CONFIG_DIR / "moments.json").read_text(encoding="utf-8")).get(f"{season}-{rnd}", [])  # Famous moments of this race.
    for s in stories:  # "at" = laps done by the leader, e.g. 57.3 = 30 % round lap 58.
        lap = int(s["at"]) + 1  # That lap...
        a, b = ends.get(lap - 1, 0.0), ends.get(lap, src.finish)  # ...ran from here to here.
        found.append({"t": a + (s["at"] % 1) * (b - a), "text": s["text"], "source": s["source"]})  # With its source.
    if winner := (timeline["result"] or [src.frame(src.duration)["cars"][0]["number"]])[0]:  # Who won, after all decisions.
        found.append({"t": src.finish, "text": f"{names.get(winner, winner)} wins the race"})  # At the flag.
    out = []  # The final list.
    for m in sorted(found, key=lambda m: m["t"]):  # In time order.
        if 0 <= m["t"] <= src.duration and not any(o["text"] == m["text"] and m["t"] - o["t"] < 120 for o in out[-6:]):  # Inside the race, and not the same message twice.
            out.append({**m, "text": m["text"][:1].upper() + m["text"][1:], "t": round(m["t"], 1), "lap": sum(e <= m["t"] for e in ends.values() if e < src.finish) + 1})  # Plus the leader's lap.
    return out  # Ready to show.
