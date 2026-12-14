-- WHAT: one row per session x driver x lap, with tyre, track-status and quality flags, and the is_clean flag from docs/results/question.md.
-- USED BY: the ML features (Phase 5), the tyre view and anything about lap times.
with stints as (  -- tyre stints, with clearer column names
    select session_key, driver_number, stint_number, compound,  -- which stint, which tyre
           lap_start as stint_first_lap, lap_end as stint_last_lap, tyre_age_at_start  -- its laps and starting tyre age
    from {{ ref('stg_stints') }}  -- silver stints
),
status as (  -- yellow / SC / VSC / red periods, with their session_key
    select i.session_key, t.status, t.period_start, t.period_end  -- which session, what, when
    from {{ ref('stg_track_status') }} as t  -- silver periods
    join {{ ref('stg_session_index') }} as i using (season, round, session)  -- the periods table has no session_key, so look it up
),
flags as (  -- for each lap: did it overlap a neutralisation or a yellow?
    select l.session_key, l.driver_number, l.lap_number,  -- which lap
           bool_or(st.status in ('SC', 'VSC', 'RED')) as under_neutralisation,  -- bool_or = true if ANY overlapping period was SC, VSC or red
           bool_or(st.status in ('YELLOW', 'DOUBLE YELLOW')) as under_yellow  -- true if any overlapping period was a yellow
    from {{ ref('stg_laps') }} as l  -- every lap
    join status as st  -- every period...
      on st.session_key = l.session_key  -- ...of the same session...
     and st.period_start < l.lap_end and st.period_end > l.lap_start  -- ...that overlaps the lap (starts before it ends, ends after it starts)
    group by all  -- one row per lap
)
select  -- Pick the columns below.
    l.session_key, l.season, l.round, l.session,  -- which session
    l.driver_number, l.lap_number,  -- which car and lap (with session_key: the key of this table)
    d.team_name,  -- team in this session
    l.lap_start, l.lap_end, l.lap_duration,  -- when, and lap time in seconds (empty if untimed)
    l.duration_sector_1, l.duration_sector_2, l.duration_sector_3,  -- sector times in seconds
    l.i1_speed, l.i2_speed, l.st_speed,  -- speed-trap readings in km/h
    coalesce(l.is_pit_out_lap, false) as is_pit_out_lap,  -- left the pits on this lap (coalesce: empty counts as false)
    l.is_pit_in_lap,  -- entered the pits on this lap
    s.stint_number, s.compound,  -- tyre stint and compound
    s.tyre_age_at_start + l.lap_number - s.stint_first_lap as tyre_age_laps,  -- laps on this tyre set at this lap
    l.lap_number - s.stint_first_lap + 1 as lap_in_stint,  -- 1 = first lap of the stint
    coalesce(f.under_neutralisation, false) as under_neutralisation,  -- SC, VSC or red flag during the lap
    coalesce(f.under_yellow, false) as under_yellow,  -- a yellow anywhere on track during the lap (see question.md "Changes")
    l.frozen_samples, l.max_power_kw, l.has_glitch,  -- data-quality facts from silver
    (l.lap_duration is not null  -- timed
     and l.lap_number > 1  -- not lap 1
     and not coalesce(l.is_pit_out_lap, false) and not l.is_pit_in_lap  -- not a pit lap
     and not coalesce(f.under_neutralisation, false) and not coalesce(f.under_yellow, false)  -- no SC, VSC, red or yellow
     and not l.has_glitch) as is_clean  -- no data glitch. All of these together = a clean lap (question.md section 3)
from {{ ref('stg_laps') }} as l  -- every lap
left join stints as s  -- add its stint...
  on s.session_key = l.session_key and s.driver_number = l.driver_number  -- ...same session and car...
 and l.lap_number between s.stint_first_lap and s.stint_last_lap  -- ...whose laps include this one
left join {{ ref('stg_drivers') }} as d  -- add the team
  on d.session_key = l.session_key and d.driver_number = l.driver_number  -- same session and car
left join flags as f  -- add the overlap flags
  on f.session_key = l.session_key and f.driver_number = l.driver_number and f.lap_number = l.lap_number  -- same lap
