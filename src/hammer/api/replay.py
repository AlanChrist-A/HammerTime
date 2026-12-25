"""
WHAT: the race replay. FileReplaySource turns a race's timeline (laps, position changes, flags) into "frames": where every
      car is at race time t. ReplayClock is a stopwatch with play, pause, speed and seek that says which t to show.
WHY: finished races are complete files, so a clock reading them in time order replays the race without Kafka (ADR 0001).
     Car places on track are ESTIMATED from lap timing (fraction of the lap done, 0 to 1); we have no x/y data.
USED BY: api/app.py (the WebSocket), tests/test_api.py. The website will copy the same logic in TypeScript (Phase 8).
SAFE TO CHANGE: SPEEDS and TICK_SECONDS. Keep the frame keys the same, because the website reads them.
"""

from bisect import bisect_right  # Fast search in a sorted list: "which item is the last one at or before t?"
from math import ceil  # Rounds up to a whole number.

SPEEDS = (1, 2, 4, 8)  # CHANGE ME: the allowed playback speeds (8 = 8 race seconds per real second).
VSC_ENDING_S = 13  # Race control says "VSC ending" 10 to 15 s before the track goes green (13 s is the middle one of 164 in our data).
RESTART_S = 60  # The restart message stays this long after race control calls the start.
CAR_FLAG_S = 15  # CHANGE ME (and in replay.ts): how long a blue or black and white flag shows beside a driver, in race seconds.
SC_GAP = 0.02  # How far ahead of the leader the safety car is drawn, as a fraction of the lap (an estimate).
PIT_EXIT = 0.02  # Where the safety car joins the track, just after the finish line (an estimate).
GRID_GAP = 0.0015  # Distance between two places on the starting grid, as a fraction of the lap (8 m of about 5.3 km).
TICK_SECONDS = 0.25  # CHANGE ME: how often (real seconds) the server sends a frame. 0.25 = 4 frames per second.


def fraction(lap: dict, seconds: float, splits: list[float] | None) -> float:  # How far round the lap a car is, 0 to 1, this many seconds into it. An ESTIMATE.
    span = lap["t_end"] - lap["t_start"]  # How long the lap took.
    points = [(0.0, 0.0), (span, 1.0)]  # Known moments: the start and the end of the lap.
    if splits and lap.get("s1") and lap.get("s2") and 0 < lap["s1"] < lap["s1"] + lap["s2"] < span:  # Sector times known (since 2018)?
        points[1:1] = [(lap["s1"], splits[0]), (lap["s1"] + lap["s2"], splits[1])]  # Then also the two timing lines inside the lap.
    for (t0, f0), (t1, f1) in zip(points, points[1:], strict=False):  # Find the part of the lap it is in.
        if seconds < t1:  # This one.
            return f0 + (f1 - f0) * (seconds - t0) / (t1 - t0)  # Even speed between two known moments.
    return 1.0  # The lap is over.


class FileReplaySource:  # Answers "where is every car at time t?" from a timeline dict (queries.replay_timeline).
    def __init__(self, timeline: dict):  # timeline = {"laps": [...], "positions": [...], "status": [...]}.
        self.laps: dict[int, list[dict]] = {}  # driver number -> that driver's laps in order.
        self.names: dict[int, str] = {}  # driver number -> three-letter code, e.g. 1 -> VER.
        for lap in timeline["laps"]:  # Group laps by driver.
            self.laps.setdefault(lap["driver_number"], []).append(lap)  # Laps arrive sorted by driver then lap number.
            self.names[lap["driver_number"]] = lap["driver"]  # Remember the code.
        self.starts = {d: [x["t_start"] for x in ls] for d, ls in self.laps.items()}  # Lap start times per driver, for bisect.
        self.pos: dict[int, tuple[list[float], list[int]]] = {}  # driver -> (change times, positions), for bisect.
        for p in timeline["positions"]:  # Position changes arrive sorted by time.
            times, values = self.pos.setdefault(p["driver_number"], ([], []))  # Get or create this driver's lists.
            times.append(p["t"])  # When it changed...
            values.append(p["position"])  # ...and what it became.
        self.feed = timeline.get("feed", True)  # True = places come from a live feed (2023 on). False = we only know them at the end of each lap.
        self.splits = timeline.get("splits")  # Where the timing lines are, or None.
        self.result = {d: i for i, d in enumerate(timeline.get("result") or [])}  # Car number -> official place (0 = winner), after penalties.
        self.status = timeline["status"]  # Track-wide flag periods (SC, VSC, RED).
        self.yellow = timeline.get("yellow", [])  # Yellow flags, each in one marshal sector.
        self.events = timeline.get("events", [])  # Flags for one car, and restarts.
        total = max((x["lap_number"] for x in timeline["laps"]), default=0)  # Laps in the race.
        self.finish = min((x["t_end"] for x in timeline["laps"] if x["lap_number"] == total), default=float("inf"))  # When the winner crossed the line.
        self.duration = max((ls[-1]["t_end"] for ls in self.laps.values()), default=0.0)  # Race length = last lap end.
        self.all_home = max((e for d in self.laps if (e := self.laps[d][-1]["t_end"]) >= self.finish), default=float("inf"))  # When the last car took the flag.

    def car_at(self, driver: int, t: float) -> dict | None:  # One car's state at time t; None before its first lap.
        i = bisect_right(self.starts[driver], t) - 1  # Index of the lap that started at or before t.
        if i < 0:  # t is before this driver's first lap.
            return None  # Not on track yet.
        lap = self.laps[driver][i]  # That lap.
        running = t <= lap["t_end"] or i + 1 < len(self.laps[driver])  # After the last lap's end the car has stopped.
        progress = fraction(lap, t - lap["t_start"], self.splits)  # Fraction of the lap done.
        times, values = self.pos.get(driver, ([], []))  # This driver's position changes.
        j = bisect_right(times, t) - 1  # Latest change at or before t.
        return {"driver": self.names[driver], "number": driver, "lap": lap["lap_number"],  # Who and which lap.
                "progress": round(progress, 4), "position": values[j] if j >= 0 else None,  # Where on the lap, place in the race.
                "tyre": lap["compound"], "status": "running" if running else "stopped"}  # Tyre and whether still going.

    def rank(self, car: dict, t: float) -> tuple:  # Sort key of one car at time t: the smallest is the leader.
        d, end = car["number"], self.laps[car["number"]][-1]["t_end"]  # Its number, and when its race ended.
        done = car["lap"] - 1 + car["progress"]  # Laps covered so far.
        if car["status"] == "stopped" and end < self.finish:  # It retired.
            return (2, -done, end)  # Below every car still in the race; who got furthest comes first.
        if t >= self.all_home:  # Everybody has finished: show the official order, after penalties.
            place = self.result.get(d, 999) if self.result else car["position"] or 999  # A disqualified car has no place.
            return (1, place, end)  # Best place first.
        if self.feed:  # The live feed knows every change of place.
            return (1, car["position"] or 999, -done)  # Unknown places last.
        grid = self.pos[d][1][0] if d in self.pos and self.pos[d][0][0] <= 0 else len(self.laps)  # Its place on the grid; a pit lane start comes last.
        back = GRID_GAP * grid * (1 - car["progress"]) if car["lap"] == 1 else 0.0  # The grid is spread out behind the line; that head start wears off during lap 1.
        return (1, -(done - back), end)  # No feed: whoever has covered more ground is ahead, so a pass shows during the lap. Level = first across the line.

    def flag_at(self, t: float) -> str:  # The track-wide flag at time t.
        if t >= self.finish:  # The race is over.
            return "CHEQUERED"  # The chequered flag.
        on = {s["status"]: s for s in self.status if s["t_start"] <= t and (s["t_end"] is None or t < s["t_end"])}  # Every period that contains t.
        if "RED" in on:  # A red flag beats everything: the race is stopped.
            return "RED"  # Even if a safety car was out before it.
        if "SC" in on:  # The safety car is out.
            t_in = on["SC"].get("t_in")  # When it was called in, if it was.
            return "SC" if t_in is None or t < t_in else "SC_IN"  # SC_IN = "safety car in this lap".
        if "VSC" in on:  # Virtual safety car.
            return "VSC"  # Still on.
        for e in self.events:  # Restarting after a red flag?
            if e["kind"] == "RESTART" and e["t"] <= t < (e["t"] if e["t_end"] is None else e["t_end"]) + RESTART_S:  # Yes, now.
                return {"standing": "STANDING", "rolling": "ROLLING"}.get(e["detail"], "RESTART")  # And how.
        ending = any(s["status"] == "VSC" and s.get("t_in") is not None and 0 <= t - s["t_in"] < VSC_ENDING_S for s in self.status)  # Announced a few seconds ago?
        return "VSC_END" if ending else "GREEN"  # No flag = normal racing.

    def lead_at(self, t: float) -> float | None:  # Laps done by the car furthest ahead, e.g. 12.4; None if nobody is running.
        cars = [c for d in self.laps if (c := self.car_at(d, t)) and c["status"] == "running"]  # Cars still going.
        return max((c["lap"] - 1 + c["progress"] for c in cars), default=None)  # The furthest one.

    def safety_car_at(self, t: float) -> float | None:  # Where the safety car is on the lap (0 to 1), or None if it is not on track. An ESTIMATE.
        if self.flag_at(t) not in ("SC", "SC_IN"):  # Only during a safety car, and not under a red flag.
            return None  # Not on track.
        s = next(s for s in self.status if s["status"] == "SC" and s["t_start"] <= t and (s["t_end"] is None or t < s["t_end"]))  # This period.
        out, now = self.lead_at(max(0.0, s["t_start"])), self.lead_at(t)  # The leader when it came out, and now.
        if out is None or now is None:  # Nobody is running.
            return None  # Nothing to lead.
        joined = ceil(out + SC_GAP - PIT_EXIT) + PIT_EXIT  # It waits at the pit exit until the leader next comes round...
        place = max(joined, now + SC_GAP)  # ...then stays just ahead of the leader.
        if s.get("t_in") is not None and t >= s["t_in"]:  # Called in?
            if place >= ceil(max(joined, self.lead_at(s["t_in"]) + SC_GAP)):  # It has reached the end of that lap.
                return None  # In the pits.
        return round(place % 1, 4)  # Fraction of the lap.

    def yellow_at(self, t: float) -> list[dict]:  # Marshal sectors under a yellow flag at t.
        if t >= self.finish:  # After the finish they no longer matter.
            return []  # None.
        return [{"sector": y["sector"], "double": y["double"]} for y in self.yellow if y["t_start"] <= t and (y["t_end"] is None or t < y["t_end"])]  # Usually none, one or two.

    def car_flags_at(self, t: float) -> dict:  # Car number -> the flag shown to that driver in the last few seconds.
        return {e["driver_number"]: {"kind": e["kind"], "detail": e["detail"]} for e in self.events  # The latest one wins.
                if e["driver_number"] is not None and e["t"] <= t < e["t"] + CAR_FLAG_S}  # Just shown.

    def frame(self, t: float) -> dict:  # Everything the website draws at time t.
        cars = [c for d in self.laps if (c := self.car_at(d, t))]  # Every car already on track.
        cars.sort(key=lambda c: self.rank(c, t))  # Leader first.
        for place, car in enumerate(cars, 1):  # Number them 1, 2, 3...
            car["position"] = place  # ...so no two cars share a place.
        return {"t": round(t, 3), "flag": self.flag_at(t), "safety_car": self.safety_car_at(t),  # The race now,
                "yellow": self.yellow_at(t), "car_flags": self.car_flags_at(t), "cars": cars}  # One frame.


class ReplayClock:  # A stopwatch for race time. It never sleeps itself, so tests can drive it without waiting.
    def __init__(self, duration: float):  # duration = race length in seconds.
        self.duration = duration  # The clock stops here.
        self.t = 0.0  # Current race time.
        self.speed = 1  # Current playback speed.
        self.playing = False  # Starts paused.

    def play(self) -> None:  # Start or resume.
        self.playing = True  # tick() now moves time.

    def pause(self) -> None:  # Freeze.
        self.playing = False  # tick() does nothing.

    def set_speed(self, speed: int) -> None:  # Change speed, e.g. 8.
        if speed not in SPEEDS:  # Only the allowed speeds.
            raise ValueError(f"speed must be one of {SPEEDS}")  # Reject anything else clearly.
        self.speed = speed  # Accept it.

    def seek(self, t: float) -> None:  # Jump to a time.
        self.t = min(max(0.0, t), self.duration)  # Clamp between the start and the end of the race.

    def tick(self, real_seconds: float) -> float:  # Called every TICK_SECONDS of real time; returns the new race time.
        if self.playing:  # Paused clocks do not move.
            self.seek(self.t + real_seconds * self.speed)  # At 8x, 0.25 real seconds = 2 race seconds.
            if self.t >= self.duration:  # Reached the chequered flag.
                self.playing = False  # Stop at the end.
        return self.t  # The time to draw.

    def command(self, msg: dict) -> None:  # Applies one control message from the browser.
        cmd = msg.get("cmd")  # e.g. {"cmd": "speed", "value": 8}.
        if cmd == "play":  # Start.
            self.play()  # "play" command.
        elif cmd == "pause":  # Stop.
            self.pause()  # "pause" command.
        elif cmd == "speed":  # Change speed.
            self.set_speed(int(msg["value"]))  # "speed" command, e.g. 8 for 8x.
        elif cmd == "seek":  # Jump.
            self.seek(float(msg["t"]))  # "seek" command: jump to this second.
        else:  # Anything else is a mistake by the sender.
            raise ValueError(f"unknown command {cmd!r}")  # The WebSocket sends this back as an error message.
