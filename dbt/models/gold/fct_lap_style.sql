-- WHAT: one row per session x driver x timed lap with the six driving-style ("DNA") measurements from docs/results/question.md section 4.
-- These are the RAW per-lap values. Making them "relative to the field" and averaging them over earlier laps or races
-- (without using the future) is done in Python, in src/hammer/model/features.py, because it needs careful time ordering.
-- USED BY: ml_features (Phase 5).
-- SAFE TO CHANGE: the thresholds below (1 %, 10 %, 98 %), but write the change in question.md "Changes" first.
-- WHY INCREMENTAL: this table reads all ~70 million telemetry rows, so it took most of the dbt build. Now a build only adds sessions
-- that are new, and redoes the ones silver cleaned again (build.py sends them as changed_sessions). `hammer build --force` redoes everything.
-- THE SETTINGS BELOW: materialized = keep the table and only add to it; incremental_strategy = add the new rows at the end;
-- on_schema_change = stop if the columns changed; pre_hook = first delete the rows of the sessions that are being redone.
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='fail',
    pre_hook="{% if is_incremental() and var('changed_sessions') %}delete from {{ this }} where session_key in ({{ var('changed_sessions') | join(', ') }}){% endif %}"
) }}
with todo as (  -- the sessions to work on
    select session_key from {{ ref('stg_session_index') }}  -- every ingested session...
    {% if is_incremental() %}where session_key not in (select session_key from {{ this }}){% endif %}  -- ...that is not in the table yet (changed ones were just deleted above)
),
tele as (  -- 10 m telemetry, with the previous point's throttle next to each point
    select session_key, driver_number, lap_number,  -- which lap
           throttle, brake,  -- throttle 0-100 %, brake 0/1
           lag(throttle) over (partition by session_key, driver_number, lap_number order by distance_m) as prev_throttle  -- lag = the value one row earlier (10 m back) in the same lap
    from {{ ref('fct_telemetry_dist') }}  -- every 10 m point of every timed lap...
    where session_key in (select session_key from todo)  -- ...of those sessions
),
tele_lap as (  -- telemetry measurements, one row per lap
    select session_key, driver_number, lap_number,  -- which lap
           avg(case when throttle < 1 and brake = 0 then 1.0 else 0.0 end) as coasting_share,  -- share of points with neither throttle nor brake (0-1)
           avg(case when throttle >= 98 then 1.0 else 0.0 end) as full_throttle_share,  -- share of points at full throttle (0-1)
           avg(case when throttle between 10 and 98 and prev_throttle between 10 and 98  -- only where both points are part-throttle...
                    then abs(throttle - prev_throttle) end) as throttle_wobble  -- ...the average jump in throttle per 10 m (bigger = less smooth). "end" with no else gives empty, which avg() skips
    from tele  -- the table above
    group by all  -- one row per lap
),
corner_lap as (  -- corner measurements, one row per lap (averaged over the lap's corners)
    select session_key, driver_number, lap_number,  -- which lap
           avg(brake_start_m) as brake_point_m,  -- where braking starts before each corner, in metres (more negative = brakes earlier)
           avg(full_throttle_m - min_speed_offset_m) as throttle_pickup_m,  -- metres from the slowest point to full throttle (smaller = quicker pickup)
           avg(min_speed_kmh) as min_corner_speed_kmh  -- slowest speed in each corner, km/h
    from {{ ref('fct_corner') }}  -- one row per lap and corner...
    where session_key in (select session_key from todo)  -- ...of those sessions
    group by all  -- one row per lap
)
select  -- Pick the columns below.
    t.session_key, t.driver_number, t.lap_number,  -- the key of this table
    c.brake_point_m, c.throttle_pickup_m, c.min_corner_speed_kmh,  -- from corners (empty if the lap had no corner rows)
    t.coasting_share, t.full_throttle_share, t.throttle_wobble  -- from telemetry
from tele_lap as t  -- every lap that has telemetry...
left join corner_lap as c using (session_key, driver_number, lap_number)  -- ...with its corner averages
