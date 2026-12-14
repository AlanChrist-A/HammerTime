"""
WHAT: the lap anomaly finder (Phase 18). An Isolation Forest looks at every racing lap of one race and flags the few
      that look least like the rest (a lost sector, a slow speed trap, a lap far off the driver's normal pace).
WHY: in a race of ~1000 laps, nobody can eyeball every one. The model points at the handful worth a look,
     and the website links each one to that moment in the replay.
HOW: every feature is "this lap minus the SAME driver's median", so a slow car is not "unusual" just for being slow.
USED BY: queries.anomalies() (the API and the exporter), tests/test_api.py.
SAFE TO CHANGE: SHARE (how many laps get flagged), MIN_LAPS, the FEATURES list.
"""

import numpy as np  # Number arrays.
import pandas as pd  # Tables.
from sklearn.ensemble import IsolationForest  # The anomaly model.

SHARE = 0.02  # CHANGE ME: flag the most unusual 2 % of laps (about 20 in a 1000-lap race).
MIN_LAPS = 100  # CHANGE ME: skip races with fewer racing laps than this (too little to learn what "normal" is).
FEATURES = {  # Column -> what it means on the website. Each becomes "minus the driver's median".
    "lap_duration": "lap time", "s1": "sector 1", "s2": "sector 2", "s3": "sector 3",  # Lap time and the three sector times.
    "i1_speed": "speed at trap 1", "i2_speed": "speed at trap 2", "st_speed": "top-speed trap",  # The three speed traps.
}
UNITS = {"lap_duration": "s", "s1": "s", "s2": "s", "s3": "s", "i1_speed": "km/h", "i2_speed": "km/h", "st_speed": "km/h"}  # For the reason text.


def flag_laps(laps: pd.DataFrame, share: float = SHARE, min_laps: int = MIN_LAPS) -> list[dict]:  # Laps in, flagged laps out.
    if len(laps) < min_laps:  # Too few laps for the model to learn "normal".
        return []  # Not enough laps to judge: flag nothing.
    cols = list(FEATURES)  # The feature columns.
    delta = laps[cols] - laps.groupby("driver_number")[cols].transform("median")  # Each lap minus the driver's own median.
    delta = delta.fillna(0.0)  # A missing reading (sensor gap) counts as "normal", not as unusual.
    scale = delta.abs().median().replace(0, 1.0) * 1.4826  # Robust spread of each feature (MAD -> standard deviation).
    z = delta / scale  # Each feature in "how many typical spreads away" units, so seconds and km/h are comparable.
    model = IsolationForest(n_estimators=200, contamination=share, random_state=0)  # Fixed seed: same race -> same answer.
    model.fit(z.to_numpy())  # Learn what normal laps look like.
    score = -model.score_samples(z.to_numpy())  # Higher = more unusual (sklearn gives "normal-ness", so flip it).
    flagged = np.argsort(-score)[: max(1, round(len(laps) * share))]  # The top `share` of laps by score.
    out = []  # The flagged laps, built below.
    for i in flagged:  # Build one row per flagged lap.
        lap, d = laps.iloc[i], delta.iloc[i]  # This lap, and how far it is from the driver's normal.
        top = z.iloc[i].abs().idxmax()  # The feature furthest from normal = the main reason.
        out.append({  # One flagged lap as a dictionary.
            "driver_number": int(lap.driver_number), "driver": lap.driver, "lap_number": int(lap.lap_number),  # Who and which lap.
            "lap_time": round(float(lap.lap_duration), 3) if pd.notna(lap.lap_duration) else None,  # Lap time to 3 decimals (None if missing).
            "lap_delta": round(float(d["lap_duration"]), 3), "t": round(float(lap.t), 1),  # t = seconds since the race start.
            "score": round(float(score[i]), 3), "reason": FEATURES[top], "reason_delta": round(float(d[top]), 2),  # How unusual, and the measurement that was most off.
            "reason_unit": UNITS[top], "compound": lap.compound, "yellow": bool(lap.get("under_yellow", False)), "tyre_age": None if pd.isna(lap.tyre_age_laps) else int(lap.tyre_age_laps),  # Unit, tyre, yellow flag and tyre age, for the explanation.
        })
    return sorted(out, key=lambda r: -r["score"])  # Most unusual first.
