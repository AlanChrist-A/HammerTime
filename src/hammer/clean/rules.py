"""
WHAT: the cleaning rules that turn raw bronze tables into tidy silver tables. Every function here is "pure":
      it takes tables or arrays in and gives tables or arrays back, with no files and no internet, so each one is easy to test.
WHY: keeping the rules apart from the file handling (silver.py) means you can read and test each rule on its own.
USED BY: clean/silver.py.
USES: polars (tables), numpy (fast maths on arrays), explore/noise_test.py (the 1-second line fit from Phase 1).
SAFE TO CHANGE: the CHANGE ME numbers. Changing a rule changes every silver and gold table, so re-run `hammer build --force` after.
"""

import re  # Finds car numbers and start types in race control messages.

import numpy as np  # Fast maths on whole arrays of numbers at once.
import polars as pl  # Tables.

from hammer.explore.noise_test import rolling_fit  # Phase 1's rolling straight-line fit, reused to measure acceleration.

TIME_FORMAT = "%Y-%m-%dT%H:%M:%S%.f%:z"  # How OpenF1 writes times, e.g. 2024-03-02T15:03:42.341000+00:00. %.f = optional fraction, %:z = "+00:00".
GRID_STEP_M = 10  # CHANGE ME: distance between aligned telemetry points, in metres (ARCHITECTURE 5.3).
MASS_KG = 800  # Car + driver mass used for power = mass x acceleration x speed (same as Phase 1).
MAX_POWER_KW = 1000.0  # CAREFUL: a lap whose measured power goes above this has a speed glitch (question.md, clean-lap rule).
MAX_SPEED_KMH = 400  # No F1 car reaches 400 km/h; anything above is a bad reading.
MIN_SAMPLES_PER_LAP = 10  # A lap with fewer telemetry readings than this cannot be aligned by distance.
CORNER_SEARCH_M = 150  # CHANGE ME: a corner is the slowest point within this many metres either side.
CORNER_MIN_DROP_KMH = 20  # CHANGE ME: ...and the car must have slowed by at least this much in the 300 m before it.
CORNER_BEFORE_M, CORNER_AFTER_M = 300, 400  # How far before/after a corner we look for the braking point and full throttle.
FULL_THROTTLE = 98  # Throttle at or above this counts as full (same as Phase 1).


def parse_time(col: str) -> pl.Expr:  # Turns an OpenF1 time text column into a real UTC timestamp column.
    return pl.col(col).str.to_datetime(TIME_FORMAT, time_unit="ms", time_zone="UTC")  # ms = millisecond precision.


def clean_car_data(car: pl.DataFrame) -> tuple[pl.DataFrame, dict]:  # Drops bad telemetry rows and counts them per rule.
    counts = {}  # Rule name -> rows dropped.
    car = car.with_columns(parse_time("date").alias("date"))  # Text time -> timestamp.
    before = car.height  # Rows before removing duplicates.
    car = car.unique(subset=["driver_number", "date"], keep="first", maintain_order=True)  # Same car, same moment, twice = duplicate.
    counts["car_data_duplicate"] = before - car.height  # How many were duplicates.
    frozen = pl.col("throttle") > 100  # The 104 placeholder (Phase 1 found it frozen mid-lap). Real throttle is 0-100 %.
    counts["car_data_throttle_over_100"] = car.filter(frozen).height  # Count them...
    car = car.filter(~frozen)  # ...and drop them. ~ means "not".
    bad_speed = (pl.col("speed") < 0) | (pl.col("speed") > MAX_SPEED_KMH)  # Physically impossible speeds.
    counts["car_data_speed_out_of_range"] = car.filter(bad_speed).height  # Count...
    car = car.filter(~bad_speed)  # ...and drop.
    bad_gear = (pl.col("n_gear") < 0) | (pl.col("n_gear") > 8)  # Gears are 0 (neutral) to 8; values like 128 are corrupt readings.
    counts["car_data_gear_out_of_range"] = car.filter(bad_gear).height  # Count...
    car = car.filter(~bad_gear)  # ...and drop.
    bad_brake = ~pl.col("brake").is_in([0, 1, 100])  # Brake is sent as 0 (off) or 100 (on); 104 is the same placeholder as throttle 104.
    counts["car_data_brake_placeholder"] = car.filter(bad_brake).height  # Count...
    car = car.filter(~bad_brake)  # ...and drop. CAREFUL: without this rule, 104 would be read as "brake on".
    car = car.with_columns((pl.col("brake") > 0).cast(pl.Int8).alias("brake"))  # Brake is on/off: 100 -> 1, 0 -> 0.
    return car.sort("driver_number", "date"), counts  # Sorted by car then time, which the lap matching needs.


def lap_windows(laps: pl.DataFrame, pit: pl.DataFrame) -> pl.DataFrame:  # Typed laps with start, end and pit-in flag.
    laps = laps.unique(subset=["driver_number", "lap_number"], keep="first").drop(  # One row per car per lap...
        [c for c in laps.columns if c.startswith("segments_")])  # ...without the mini-sector colour codes (not used, and lists are awkward).
    laps = laps.with_columns(parse_time("date_start").alias("start")).drop("date_start")  # Text -> timestamp, renamed to "start".
    laps = laps.with_columns(  # Lap end = start + lap time. Untimed laps get no end.
        (pl.col("start") + pl.duration(milliseconds=(pl.col("lap_duration") * 1000).round())).alias("end"))  # pl.duration builds a time span.
    pit_laps = pit.select("driver_number", "lap_number").unique().with_columns(pl.lit(True).alias("is_pit_in_lap")) if pit.height else None  # Laps where the car entered the pits.
    if pit_laps is None:  # No pit stops at all (e.g. some sprints).
        return laps.with_columns(pl.lit(False).alias("is_pit_in_lap"))  # Nobody pitted.
    laps = laps.join(pit_laps, on=["driver_number", "lap_number"], how="left")  # Add the flag where it matches.
    return laps.with_columns(pl.col("is_pit_in_lap").fill_null(False))  # No match = not a pit-in lap.


def attach_laps(car: pl.DataFrame, laps: pl.DataFrame) -> pl.DataFrame:  # Labels each telemetry reading with its lap; drops readings outside timed laps.
    windows = laps.filter(pl.col("end").is_not_null()).select("driver_number", "lap_number", "start", "end").sort("start")  # Timed laps only.
    joined = car.sort("date").join_asof(windows, left_on="date", right_on="start", by="driver_number", strategy="backward", check_sortedness=False)  # Sorted by time just before, so the check is skipped. For each reading: the latest lap that started before it.
    return joined.filter(pl.col("date") < pl.col("end")).sort("driver_number", "lap_number", "date")  # Keep readings before that lap ended.


def lap_distance(t_s: np.ndarray, v_kmh: np.ndarray, duration_s: float) -> tuple[np.ndarray, float]:  # Distance of each reading from the lap start, plus the lap length.
    v = v_kmh / 3.6  # km/h -> m/s.
    d = np.concatenate([[v[0] * t_s[0]], 0.5 * (v[1:] + v[:-1]) * np.diff(t_s)])  # Metres covered before each reading: first gap at the first speed, then trapezoids (average speed x time).
    d = np.cumsum(d)  # Running total = distance at each reading.
    return d, float(d[-1] + v[-1] * (duration_s - t_s[-1]))  # Lap length adds the bit after the last reading.


def max_power_kw(t_s: np.ndarray, v_kmh: np.ndarray) -> float:  # Highest power = mass x acceleration x speed over the lap (1 s fit).
    mean, slope = rolling_fit(t_s, v_kmh / 3.6, 1.0)  # Smoothed speed (m/s) and acceleration (m/s^2) at each reading.
    return float(np.nanmax(MASS_KG * slope * mean) / 1000)  # Watts -> kW. nanmax ignores readings where the fit was not possible.


def resample(d: np.ndarray, cols: dict, grid: np.ndarray) -> dict:  # Values at fixed distances along the lap.
    out = {}  # Column name -> values on the grid.
    idx = np.clip(np.searchsorted(d, grid, side="right") - 1, 0, len(d) - 1)  # For each grid point, the last reading at or before it.
    for name, values in cols.items():  # Each telemetry column...
        if name in ("speed", "throttle", "rpm"):  # Smooth quantities: draw a straight line between readings.
            out[name] = np.interp(grid, d, values)  # Linear interpolation.
        else:  # On/off or step values (brake, gear, DRS): no in-between values exist.
            out[name] = values[idx]  # Take the last reading's value.
    return out  # The aligned columns.


def align_by_distance(car_laps: pl.DataFrame, laps: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame, dict]:  # Builds the 10 m telemetry table and per-lap measurements.
    durations = {(r["driver_number"], r["lap_number"]): (r["start"], r["lap_duration"]) for r in laps.filter(pl.col("end").is_not_null()).iter_rows(named=True)}  # Lap key -> (start, seconds).
    per_lap, measured = [], []  # Readings arrays per lap, and per-lap results.
    for (driver, lap), group in car_laps.group_by(["driver_number", "lap_number"], maintain_order=True):  # One lap at a time.
        start, duration = durations[(driver, lap)]  # When it started and how long it took.
        if group.height < MIN_SAMPLES_PER_LAP:  # Too few readings to trust.
            continue  # Skip; it is counted below as "laps_without_telemetry".
        t = (group["date"] - start).dt.total_milliseconds().to_numpy() / 1000  # Seconds since lap start for each reading.
        v = group["speed"].to_numpy().astype(float)  # Speeds in km/h.
        d, length = lap_distance(t, v, duration)  # Distance per reading and the lap's measured length.
        if not length > 0:  # The car never moved (or the times were broken), so there is no distance to align on.
            continue  # Skip; counted in "laps_without_telemetry".
        per_lap.append((driver, lap, d, length, group))  # Keep for scaling.
        measured.append({"driver_number": driver, "lap_number": lap, "raw_length_m": length, "max_power_kw": max_power_kw(t, v)})  # Per-lap facts.
    lap_facts = pl.DataFrame(measured, schema={"driver_number": pl.Int64, "lap_number": pl.Int64, "raw_length_m": pl.Float64, "max_power_kw": pl.Float64})  # As a table, even if empty.
    usable = laps.filter(~pl.col("is_pit_out_lap").fill_null(False) & ~pl.col("is_pit_in_lap")).select("driver_number", "lap_number")  # Pit laps use the pit lane, so they are left out of the track length.
    lengths = lap_facts.join(usable, on=["driver_number", "lap_number"])["raw_length_m"]  # Lengths of normal laps.
    track_len = float(lengths.median()) if lengths.len() else float("nan")  # The session's track length: the middle value, so odd laps do not move it.
    grid = np.arange(0, track_len, GRID_STEP_M) if np.isfinite(track_len) else np.array([])  # 0, 10, 20 ... metres.
    frames = []  # One aligned table per lap.
    for driver, lap, d, length, group in per_lap:  # Each lap again...
        d = d * track_len / length  # ...stretched or squeezed so every lap ends at the same track length. Laps then line up point for point.
        cols = {c: group[c].to_numpy() for c in ("speed", "throttle", "brake", "n_gear", "rpm", "drs")}  # The telemetry columns.
        values = resample(d, cols, grid)  # Values every 10 m.
        frames.append(pl.DataFrame({"driver_number": driver, "lap_number": lap, "distance_m": grid.astype(np.int32), **values}))  # One lap's rows.
    tele = pl.concat(frames) if frames else pl.DataFrame()  # All laps together.
    if frames:  # Give the columns tidy types.
        tele = tele.with_columns(pl.col("speed", "throttle").round(1), pl.col("rpm").cast(pl.Float64).fill_nan(None).round(0).cast(pl.Int32),  # Speeds and throttle to 0.1, rpm whole.
                                 pl.col("brake", "n_gear", "drs").cast(pl.Float64).fill_nan(None).cast(pl.Int16),  # NaN (missing, e.g. no DRS on 2026 cars) becomes empty (null), not a crash.
                                 pl.col("driver_number", "lap_number").cast(pl.Int32))  # Small whole numbers.
    counts = {"laps_without_telemetry": laps.filter(pl.col("end").is_not_null()).height - len(per_lap)}  # Timed laps we could not align.
    return tele, lap_facts.with_columns(pl.lit(track_len).alias("track_length_m")), counts  # Aligned telemetry, per-lap facts, counts.


def track_status_periods(rc: pl.DataFrame, session_end) -> pl.DataFrame:  # Turns race-control messages into periods: yellow, safety car, VSC, red.
    rc = rc.with_columns(parse_time("date").alias("date")).sort("date")  # Real timestamps, in time order.
    periods, open_ = [], {}  # Finished periods, and periods still running (key -> (status, sector, start)).
    called_in = {}  # "SC" or "VSC" -> when race control said it is about to end.
    for m in rc.iter_rows(named=True):  # Read the messages one by one, like a steward's log.
        msg, flag, scope, t = (m.get("message") or "").upper(), m.get("flag"), m.get("scope"), m["date"]  # The useful parts.
        msg = msg.replace("VSC", "VIRTUAL SAFETY CAR")  # From 2026 race control writes "VSC DEPLOYED"; use the long name everywhere.

        def close(key):  # Ends a running period at this message's time.
            if key in open_:  # Only if it is running.
                status, sector, start = open_.pop(key)  # Take it out of the running list.
                periods.append({"status": status, "sector": sector, "start": start, "end": t, "called_in": called_in.pop(key, None)})  # Save it as finished.

        if flag in ("YELLOW", "DOUBLE YELLOW") and scope == "Sector":  # A yellow in one marshal sector.
            open_.setdefault(("Y", m.get("sector")), (flag, m.get("sector"), t))  # Start it (setdefault: keep the first start if already yellow).
        elif flag == "CLEAR" and scope == "Sector":  # That sector is green again.
            close(("Y", m.get("sector")))  # End its yellow.
        elif "VIRTUAL SAFETY CAR DEPLOYED" in msg:  # VSC starts.
            open_.setdefault("VSC", ("VSC", None, t))  # Start it.
        elif "VIRTUAL SAFETY CAR ENDING" in msg:  # VSC ends.
            called_in["VSC"] = t  # Announced now; the track goes green 10 to 15 s later.
            close("VSC")  # End it.
        elif msg.startswith("SAFETY CAR DEPLOYED"):  # Real safety car starts.
            open_.setdefault("SC", ("SC", None, t))  # Start it.
            called_in.pop("SC", None)  # Sent out again before the restart: forget the earlier "in this lap".
        elif msg.startswith("SAFETY CAR IN THIS LAP"):  # It will go into the pits at the end of this lap.
            called_in["SC"] = t  # Note when; the period itself ends when the track is clear.
        elif flag == "RED":  # Red flag: session stopped.
            open_.setdefault("RED", ("RED", None, t))  # Start it.
        elif flag in ("GREEN", "CLEAR") and scope == "Track":  # Whole track green or clear: everything still running ends.
            for key in list(open_):  # list() copies the keys, because close() changes the dictionary.
                close(key)  # End it.
        elif flag == "CHEQUERED":  # Session over.
            for key in list(open_):  # Close anything left.
                close(key)  # End it.
    last_message = rc["date"].max()  # The time of the final steward message.
    t = max(x for x in (session_end, last_message) if x is not None)  # Anything still running ends at the later of the last lap's end and the last message (e.g. a red flag after the final lap, Australia 2023).
    for key in list(open_):  # Close what is left.
        status, sector, start = open_.pop(key)  # Take it out.
        periods.append({"status": status, "sector": sector, "start": start, "end": t, "called_in": called_in.get(key)})  # Save it.
    schema = {"status": pl.String, "sector": pl.Int64, "start": pl.Datetime("ms", "UTC"), "end": pl.Datetime("ms", "UTC"),  # Fixed column types, even when empty.
              "called_in": pl.Datetime("ms", "UTC")}  # Empty for yellows and red flags.
    return pl.DataFrame(periods, schema=schema)  # One row per period.


START_TYPE = re.compile(r"(?:SAFETY CAR WILL ENTER PITS: )?(STANDING|ROLLING) START(?: PROCEDURE)?\s*")  # Sent as a restart begins.
PLANNED_TYPE = re.compile(r"RESUME AT .*(STANDING|ROLLING) START")  # Sent some minutes before it.


TOLD = re.compile(r"LAPPED CARS|INCIDENT.*(UNDER INVESTIGATION|COLLISION|INVESTIGATED AFTER)|PENALTY|DRIVE.THROUGH|STOP.{0,5}GO|STOPPED AT TURN|SPUN|OFF TRACK AND CONTINUED"  # What a viewer wants to know:
                  r"|MEDICAL CAR|BLACK AND ORANGE|BLACK FLAG|THROUGH THE PIT LANE|RACE WILL (NOT )?(BE )?RESUME|DELAYED START|DISQUALIF")  # lapped cars let past, crashes, penalties, a stopped race.


def told(msg: str) -> str | None:  # One message in capitals -> a normal sentence, or None if it is routine (track limits, DRS and so on). "#44" stands for car 44; the website shows the name.
    if not TOLD.search(msg) or "SERVED" in msg or "FORMATION LAP" in msg:  # Routine.
        return None  # Leave it out.
    if msg.startswith("LAPPED CARS"):  # e.g. "LAPPED CARS 4 (NOR) - 14 - 31 - 16 - 5 TO OVERTAKE SAFETY CAR" (Abu Dhabi 2021).
        cars = ", ".join(f"#{n}" for n in re.findall(r"\b\d+\b", msg))  # Which cars, if it names them.
        return "Lapped cars may not overtake the safety car" if "NOT" in msg.split() else f"Lapped cars may overtake the safety car{': only ' + cars if cars and 'TO OVERTAKE' in msg else ': ' + cars if cars else ''}"  # In plain words.
    msg = re.sub(r"^FIA STEWARDS:\s*|\s*\(?\d+:\d+:\d+\)?\s*$", "", msg)  # Without the sender and the time of day.
    msg = re.sub(r"(?:\bCARS? )?\b(\d+) \([A-Z]{3}\)|\bCAR (\d+)\b", lambda m: f"#{m[1] or m[2]}", msg)  # "44 (HAM)" or "CAR 44" -> "#44".
    msg = re.sub(r"\bCARS? (?=#)", "", msg).lower().replace("reviewed no", "reviewed: no").replace(" second time", "-second time")  # "cars #44 and #33" -> "#44 and #33", in small letters.
    msg = re.sub(r"\s+-\s*", ": ", msg).strip()  # A dash before the reason becomes a colon.
    msg = re.sub(r"\b(drs|vsc)\b", lambda m: m[1].upper(), re.sub(r"\bturn (?=\d)", "Turn ", msg))  # Names keep their capitals...
    return msg[:1].upper() + msg[1:]  # ...and so does the first letter.


def race_events(rc: pl.DataFrame) -> pl.DataFrame:  # Race-control messages about one car or one moment: blue flags, black and white flags, restarts after a red flag, and other news.
    rc = rc.with_columns(parse_time("date").alias("date")).sort("date")  # Real timestamps, in time order.
    events, stopped, resumed, planned = [], False, None, None  # Rows; is the race stopped; when the cars left the pits again; the start type announced before.

    def add(kind, t, driver=None, ends=None, detail=None):  # Adds one row.
        events.append({"kind": kind, "driver_number": driver, "happened_at": t, "ends_at": ends, "detail": detail})  # Empty where it does not apply.

    for m in rc.iter_rows(named=True):  # Read the messages one by one.
        msg, flag, t = (m.get("message") or "").upper().strip(), m.get("flag"), m["date"]  # The useful parts.
        car = re.search(r"CAR (\d+)", msg)  # Which car it is about, if any.
        if news := told(msg):  # Worth telling?
            add("MESSAGE", t, detail=news)  # Keep the sentence.
        if flag in ("BLUE", "BLACK AND WHITE") and car:  # A flag shown to one driver.
            add(flag, t, int(car[1]), detail=msg.partition(" - ")[2].lower() or None)  # Detail = the reason, e.g. "track limits".
        elif flag == "RED":  # The race is stopped (again).
            if stopped and resumed:  # It had restarted, but the start type was never sent.
                add("RESTART", resumed, ends=resumed, detail=planned)  # Keep that restart.
            stopped, resumed, planned = True, None, None  # Wait for the next one.
        elif stopped and (begin := START_TYPE.fullmatch(msg)):  # The restart itself.
            add("RESTART", resumed or t, ends=t, detail=begin[1].lower())  # From leaving the pits to the start.
            stopped = False  # Racing again.
        elif stopped and (plan := PLANNED_TYPE.search(msg)):  # "Race will resume at 15:33 - standing start procedure".
            planned = plan[1].lower()  # Remember the type.
        elif stopped and not resumed and msg in ("SESSION STARTED", "GREEN LIGHT - PIT EXIT OPEN"):  # The cars leave the pits.
            resumed = t  # "TRACK CLEAR" is no use here: it can come half an hour earlier.
    if stopped and resumed:  # The last restart had no start-type message.
        add("RESTART", resumed, ends=resumed, detail=planned)  # Keep it.
    schema = {"kind": pl.String, "driver_number": pl.Int64, "happened_at": pl.Datetime("ms", "UTC"), "ends_at": pl.Datetime("ms", "UTC"), "detail": pl.String}  # Fixed column types, even when empty.
    return pl.DataFrame(events, schema=schema)  # One row per event.


def find_corners(tele: pl.DataFrame) -> list[int]:  # Finds corners as the slowest points of the field's typical lap. Returns their distances (m).
    profile = tele.group_by("distance_m").agg(pl.col("speed").median()).sort("distance_m")  # Middle speed of all laps at each 10 m point.
    speed = profile["speed"].rolling_mean(5, center=True, min_samples=1).to_numpy()  # Smoothed over 50 m, so tiny wobbles are not corners.
    dist = profile["distance_m"].to_numpy()  # The matching distances.
    w, back = CORNER_SEARCH_M // GRID_STEP_M, CORNER_BEFORE_M // GRID_STEP_M  # Window sizes in grid points.
    corners = []  # Distances of the corners found.
    for i in range(len(speed)):  # Every point along the lap.
        lo, hi = max(0, i - w), min(len(speed), i + w + 1)  # The window around it.
        if speed[i] == speed[lo:hi].min() and speed[max(0, i - back):i + 1].max() - speed[i] >= CORNER_MIN_DROP_KMH:  # Slowest nearby AND a real slow-down before it.
            if not corners or dist[i] - corners[-1] > CORNER_SEARCH_M:  # Not a repeat of the corner just found (equal values side by side).
                corners.append(int(dist[i]))  # A corner.
    return corners  # e.g. [320, 1450, ...].


def corner_metrics(tele: pl.DataFrame, corners: list[int]) -> pl.DataFrame:  # Per lap and corner: minimum speed, braking point, full-throttle point.
    rows = []  # One dictionary per lap x corner.
    for (driver, lap), g in tele.group_by(["driver_number", "lap_number"], maintain_order=True):  # One lap at a time.
        d, v, b, thr = (g[c].to_numpy() for c in ("distance_m", "speed", "brake", "throttle"))  # Its columns as arrays.
        for number, apex in enumerate(corners, start=1):  # Each corner, numbered 1, 2, 3 ... in track order.
            near = (d >= apex - CORNER_SEARCH_M) & (d <= apex + CORNER_SEARCH_M)  # Points close to the corner.
            if not near.any():  # This lap has no data there.
                continue  # Skip it.
            i_min = np.flatnonzero(near)[np.argmin(v[near])]  # Index of this lap's slowest point near the corner.
            braking = np.flatnonzero((d >= apex - CORNER_BEFORE_M) & (d <= d[i_min]) & (b == 1))  # Braking points before the slowest point.
            brake_m = None  # Distance of the braking point, if any.
            if braking.size:  # The driver braked for this corner.
                j = braking[-1]  # The last braking point before the apex...
                while j - 1 >= 0 and b[j - 1] == 1 and d[j - 1] >= apex - CORNER_BEFORE_M:  # ...walk back while still braking...
                    j -= 1  # ...one point earlier.
                brake_m = int(d[j] - apex)  # Where braking started, in metres relative to the corner (negative = before).
            full = np.flatnonzero((d >= d[i_min]) & (d <= apex + CORNER_AFTER_M) & (thr >= FULL_THROTTLE))  # Full-throttle points after the slowest point.
            rows.append({"driver_number": driver, "lap_number": lap, "corner": number, "corner_distance_m": apex,  # Which lap and corner.
                         "min_speed_kmh": float(v[i_min]), "min_speed_offset_m": int(d[i_min] - apex),  # How slow, and where.
                         "brake_start_m": brake_m, "full_throttle_m": int(d[full[0]] - apex) if full.size else None})  # Braking point and throttle pickup.
    schema = {"driver_number": pl.Int32, "lap_number": pl.Int32, "corner": pl.Int32, "corner_distance_m": pl.Int32, "min_speed_kmh": pl.Float64,  # Fixed types,
              "min_speed_offset_m": pl.Int32, "brake_start_m": pl.Int32, "full_throttle_m": pl.Int32}  # even when empty.
    return pl.DataFrame(rows, schema=schema)  # One row per lap x corner.


def to_number(col: str) -> pl.Expr:  # Gaps arrive as numbers or text like "+1 LAP"; keep numbers, text becomes empty (null).
    return pl.col(col).cast(pl.String).cast(pl.Float64, strict=False)  # strict=False: what cannot be read as a number becomes null.
