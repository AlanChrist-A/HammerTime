"""
WHAT: repairs the lap clock of one race before it is replayed.
WHY: the lap sources have small holes: a lap 1 without a start time, a lap 1 dated after lap 2 (2024 Suzuka, restarted after a crash),
     a last lap that was never timed, or slow laps after the flag. Each one made a car vanish, jump or look retired in the replay.
USED BY: queries.replay_timeline(). Only the replay uses these repairs; the ML data keeps the source's own times.
SAFE TO CHANGE: nothing here is a setting.
"""


def repair(laps: list[dict], length: int | None, official: dict[int, int], finishers: dict[int, int]) -> list[dict]:  # Laps sorted by car and lap, with "t_start", "t_end" and "duration" in seconds (None = unknown).
    """length = laps in the race. official = car -> laps it completed. finishers = the same, only for cars that saw the flag."""
    cars: dict[int, list[dict]] = {}  # Car number -> its laps.
    for lap in laps:  # Every lap.
        if lap["lap_number"] <= min(length or 999, official.get(lap["driver_number"], 999)):  # Laps after the finish are the drive back to the pits, not the race.
            cars.setdefault(lap["driver_number"], []).append(dict(lap))  # A copy, so the caller's list stays as it was.
    for own in cars.values():  # Car by car.
        for lap, after in zip(own, own[1:], strict=False):  # Each lap and the one after it.
            if after["lap_number"] != lap["lap_number"] + 1 or after["t_start"] is None:  # We do not know when the next lap began.
                continue  # Nothing to compare with.
            if lap["t_start"] is not None and lap["t_start"] > after["t_start"]:  # It cannot begin after the next lap does.
                lap["t_start"] = None if lap["duration"] is None else after["t_start"] - lap["duration"]  # So count back from the next lap.
                lap["t_end"] = after["t_start"]  # One lap ends where the next begins.
            if lap["t_end"] is None:  # No lap time was recorded.
                lap["t_end"] = after["t_start"]  # Same rule.
    grid = min((own[0]["t_start"] for own in cars.values() if own and own[0]["lap_number"] == 1 and own[0]["t_start"] is not None), default=None)  # Lights out: the earliest lap 1.
    for own in cars.values():  # Cars whose lap 1 has no start time, or one that is a moment too late.
        if own[0]["lap_number"] == 1 and (own[0]["t_start"] is None or own[0]["t_start"] < grid + 1):  # They started with everybody else.
            own[0]["t_start"] = grid  # So use the same moment.
    cars = {d: kept for d, own in cars.items() if (kept := [x for x in own if x["t_start"] is not None and x["t_end"] is not None])}  # What is still unknown cannot be drawn.
    last = max((own[-1]["lap_number"] for own in cars.values()), default=0)  # Laps in the race.
    flag = min((own[-1]["t_end"] for own in cars.values() if own[-1]["lap_number"] == last), default=0.0)  # When the winner crossed the line.
    for d, own in cars.items():  # Cars that finished, but whose last lap was not timed.
        while 0 < finishers.get(d, 0) - own[-1]["lap_number"] <= 2:  # One or two laps short: without them the car would look retired.
            prev = own[-1]  # The last lap we know.
            end = prev["t_end"] + prev["t_end"] - prev["t_start"]  # ESTIMATE: the missing lap took as long as that one.
            done = prev["lap_number"] + 1 == finishers[d]  # Is this the lap on which it took the flag?
            own.append({**prev, "lap_number": prev["lap_number"] + 1, "t_start": prev["t_end"], "t_end": max(end, flag) if done else end, "s1": None, "s2": None})  # Nobody takes the flag before the winner.
    return [lap for own in cars.values() for lap in own]  # Back to one list.


def splits(laps: list[dict]) -> list[float] | None:  # Where the two timing lines inside the lap are: the usual share of the lap time used up at each, e.g. [0.29, 0.71].
    shares = [(x["s1"] / x["duration"], (x["s1"] + x["s2"]) / x["duration"]) for x in laps if x["s1"] and x["s2"] and x["duration"] and x["s1"] > 0]  # Per lap.
    if not shares:  # No sector times before 2018.
        return None  # Then a car moves evenly round the whole lap.
    middle = len(shares) // 2  # The middle one of a sorted list is typical; pit laps and slow laps do not disturb it.
    return [round(sorted(s[i] for s in shares)[middle], 4) for i in (0, 1)]  # Both lines.
