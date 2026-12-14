"""
WHAT: the race replay. FileReplaySource turns a race's timeline (laps, position changes, flags) into "frames": where every
      car is at race time t. ReplayClock is a stopwatch with play, pause, speed and seek that says which t to show.
WHY: finished races are complete files, so a clock reading them in time order replays the race without Kafka (ADR 0001).
     Car places on track are ESTIMATED from lap timing (fraction of the lap done, 0 to 1); we have no x/y data.
USED BY: api/app.py (the WebSocket), tests/test_api.py. The website will copy the same logic in TypeScript (Phase 8).
SAFE TO CHANGE: SPEEDS and TICK_SECONDS. Keep the frame keys the same, because the website reads them.
"""

from bisect import bisect_right  # Fast search in a sorted list: "which item is the last one at or before t?"

SPEEDS = (1, 2, 4, 8, 16)  # CHANGE ME: the allowed playback speeds (8 = 8 race seconds per real second).
TICK_SECONDS = 0.25  # CHANGE ME: how often (real seconds) the server sends a frame. 0.25 = 4 frames per second.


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
        self.status = timeline["status"]  # Track-wide flag periods (SC, VSC, RED).
        self.duration = max((ls[-1]["t_end"] for ls in self.laps.values()), default=0.0)  # Race length = last lap end.

    def car_at(self, driver: int, t: float) -> dict | None:  # One car's state at time t; None before its first lap.
        i = bisect_right(self.starts[driver], t) - 1  # Index of the lap that started at or before t.
        if i < 0:  # t is before this driver's first lap.
            return None  # Not on track yet.
        lap = self.laps[driver][i]  # That lap.
        span = lap["t_end"] - lap["t_start"]  # How long the lap took.
        running = t <= lap["t_end"] or i + 1 < len(self.laps[driver])  # After the last lap's end the car has stopped.
        progress = min(1.0, (t - lap["t_start"]) / span) if span > 0 else 0.0  # Fraction of the lap done (straight-line guess).
        times, values = self.pos.get(driver, ([], []))  # This driver's position changes.
        j = bisect_right(times, t) - 1  # Latest change at or before t.
        return {"driver": self.names[driver], "number": driver, "lap": lap["lap_number"],  # Who and which lap.
                "progress": round(progress, 4), "position": values[j] if j >= 0 else None,  # Where on the lap, place in the race.
                "tyre": lap["compound"], "status": "running" if running else "stopped"}  # Tyre and whether still going.

    def flag_at(self, t: float) -> str:  # The track-wide flag at time t.
        for s in self.status:  # Few periods per race, so a simple loop is fine.
            if s["t_start"] <= t and (s["t_end"] is None or t < s["t_end"]):  # t falls inside this period.
                return s["status"]  # e.g. "SC".
        return "GREEN"  # No flag = normal racing.

    def frame(self, t: float) -> dict:  # Everything the website draws at time t.
        cars = [c for d in self.laps if (c := self.car_at(d, t))]  # Every car already on track.
        cars.sort(key=lambda c: (c["position"] is None, c["position"] or 0))  # Leader first; unknown positions last.
        return {"t": round(t, 3), "flag": self.flag_at(t), "cars": cars}  # One frame.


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
