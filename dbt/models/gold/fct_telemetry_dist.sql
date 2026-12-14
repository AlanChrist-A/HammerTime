-- WHAT: telemetry every 10 m of every timed lap (aligned by distance, see clean/rules.py). Tens of millions of rows.
-- WHY A VIEW: stored as a saved query over the silver Parquet files instead of a copy, so it costs no extra disk.
-- Its uniqueness is already checked by Pandera in silver (checks.py), so dbt only checks that keys are not empty.
{{ config(materialized='view') }}  -- A view: a saved query, not a copied table, because this table is huge.
select  -- Pick the columns below.
    i.session_key,  -- which session
    t.driver_number, t.lap_number, t.distance_m,  -- which car, lap and point (metres from the line)
    t.speed, t.throttle, t.brake, t.n_gear, t.rpm, t.drs  -- km/h, %, 0/1, gear, engine rpm, DRS code
from {{ ref('stg_telemetry_dist') }} as t  -- silver aligned telemetry
join {{ ref('stg_session_index') }} as i using (season, round, session)  -- add session_key
