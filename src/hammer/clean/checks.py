"""
WHAT: the data-quality rules every silver table must pass, written with Pandera (a library that checks tables).
WHY: cleaning (rules.py) removes bad rows; these checks prove the result is right. If a check fails, the build STOPS,
     because a wrong silver table would quietly poison every gold table and model built on it.
USED BY: clean/silver.py, which calls validate() on each table before writing it.
USES: pandera.polars.
SAFE TO CHANGE: add a Field rule or a new model. Loosening a rule needs a reason in the commit message.
"""

import pandera.polars as pa  # Pandera's Polars version. A "DataFrameModel" is a class that describes what a good table looks like.
import polars as pl  # Tables.


class TelemetryDist(pa.DataFrameModel):  # Telemetry every 10 m of every lap.
    driver_number: int = pa.Field(ge=1, le=399)  # Car numbers are 1-99; +100 marks a stand-in who shared a car number that season (clean/history.py). ge = greater or equal, le = less or equal.
    lap_number: int = pa.Field(ge=1)  # Laps count from 1.
    distance_m: int = pa.Field(ge=0)  # Metres from the line; never negative.
    speed: float = pa.Field(ge=0, le=400)  # km/h.
    throttle: float = pa.Field(ge=0, le=100)  # %.
    brake: int = pa.Field(isin=[0, 1])  # Off or on.
    n_gear: int = pa.Field(ge=0, le=8)  # 0 = neutral, 8 = top gear.

    class Config:  # Rules about the whole table.
        unique = ["driver_number", "lap_number", "distance_m"]  # One row per car, lap and point.
        coerce = True  # Convert column types if needed (e.g. 32-bit to 64-bit numbers) instead of failing.


class Laps(pa.DataFrameModel):  # One row per car per lap.
    driver_number: int = pa.Field(ge=1, le=399)  # Car number (+100 = a stand-in, see above).
    lap_number: int = pa.Field(ge=1)  # Lap number.
    lap_duration: float = pa.Field(gt=0, nullable=True)  # Seconds; empty for untimed laps. gt = greater than. No upper limit: Qualifying laps that include garage time can last over 1,000 s.
    is_pit_in_lap: bool  # Entered the pits on this lap.
    has_glitch: bool  # Frozen readings or impossible power found in this lap.

    class Config:  # Table rules.
        unique = ["driver_number", "lap_number"]  # No lap twice.
        coerce = True  # Convert types if needed.


class TrackStatus(pa.DataFrameModel):  # Yellow, safety car, VSC and red-flag periods.
    status: str = pa.Field(isin=["YELLOW", "DOUBLE YELLOW", "SC", "VSC", "RED"])  # Only these kinds.

    @pa.dataframe_check  # A rule that looks at several columns at once.
    def ends_after_start(cls, data) -> pl.LazyFrame:  # A period cannot end before it starts.
        return data.lazyframe.select(pl.col("end") >= pl.col("start"))  # True for good rows.


class RaceEvent(pa.DataFrameModel):  # Blue flags, black and white flags, restarts and other news.
    kind: str = pa.Field(isin=["BLUE", "BLACK AND WHITE", "RESTART", "MESSAGE"])  # Only these kinds.

    @pa.dataframe_check  # A rule that looks at several columns at once.
    def flags_have_a_car(cls, data) -> pl.LazyFrame:  # A flag is shown to one car; a restart or a message is for everybody.
        return data.lazyframe.select(pl.col("kind").is_in(["RESTART", "MESSAGE"]) == pl.col("driver_number").is_null())  # True for good rows.


class Corners(pa.DataFrameModel):  # One row per lap per corner.
    corner: int = pa.Field(ge=1)  # Corners count from 1.
    min_speed_kmh: float = pa.Field(ge=0, le=400)  # Slowest speed in the corner.
    brake_start_m: int = pa.Field(nullable=True)  # Metres from the corner point where braking started (negative = before it). Empty = no braking.

    @pa.dataframe_check  # Cross-column rule.
    def brakes_before_slowest_point(cls, data) -> pl.LazyFrame:  # Braking must start at or before this lap's own slowest point.
        return data.lazyframe.select((pl.col("brake_start_m") <= pl.col("min_speed_offset_m")).fill_null(True))  # No braking counts as fine.

    class Config:  # Table rules.
        unique = ["driver_number", "lap_number", "corner"]  # One row per lap and corner.
        coerce = True  # Convert types if needed.


class Stints(pa.DataFrameModel):  # Tyre stints.
    stint_number: int = pa.Field(ge=1)  # First stint is 1.
    tyre_age_at_start: int = pa.Field(ge=0, nullable=True)  # Laps already on the tyre.

    @pa.dataframe_check  # Cross-column rule.
    def ends_after_start(cls, data) -> pl.LazyFrame:  # A stint cannot end before it starts (when both are known).
        return data.lazyframe.select((pl.col("lap_end") >= pl.col("lap_start")).fill_null(True))  # Unknown counts as fine.

    class Config:  # Table rules.
        coerce = True  # Convert types if needed.


class Weather(pa.DataFrameModel):  # Weather readings, about one per minute.
    track_temperature: float = pa.Field(ge=-10, le=80, nullable=True)  # Degrees C.
    humidity: float = pa.Field(ge=0, le=100, nullable=True)  # %.

    class Config:  # Table rules.
        coerce = True  # Convert types if needed.


MODELS = {"telemetry_dist": TelemetryDist, "laps": Laps, "track_status": TrackStatus, "race_event": RaceEvent,  # Silver table name -> its rules.
          "corners": Corners, "stints": Stints, "weather": Weather}  # Tables not listed here are checked only for duplicates in silver.py.


def validate(table: str, df: pl.DataFrame) -> pl.DataFrame:  # Checks one table; raises an error (stopping the build) if it fails.
    if table not in MODELS or df.is_empty():  # No rules for it, or nothing to check.
        return df  # Hand it back unchanged.
    return MODELS[table].validate(df, lazy=True)  # lazy=True: collect ALL failures before raising, so the error lists every problem at once.
