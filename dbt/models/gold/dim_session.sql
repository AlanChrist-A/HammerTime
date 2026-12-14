-- WHAT: one row per ingested session (Race, Qualifying or Sprint), with its round, circuit, times and measured track length.
-- USED BY: every other gold table joins to it through session_key.
select  -- Pick the columns below.
    i.session_key,  -- OpenF1's id for the session (the key of this table)
    i.season,  -- year
    i.round,  -- race weekend number within the season (cancelled races not counted, same as locked.py)
    i.session,  -- R, Q or S
    s.session_name,  -- OpenF1's name: Race, Qualifying or Sprint
    s.meeting_key,  -- the race weekend it belongs to (links to dim_event)
    s.circuit_short_name,  -- e.g. Monza
    s.country_name,  -- e.g. Italy
    s.date_start,  -- session start (UTC)
    s.date_end,  -- session end (UTC)
    l.track_length_m  -- lap length measured from telemetry (median of normal laps), in metres
from {{ ref('stg_session_index') }} as i  -- the sessions we actually ingested
join {{ ref('stg_sessions') }} as s using (session_key)  -- add names and times from the calendar; "using" joins on a column with the same name in both
left join (  -- add the measured track length, if the session had laps
    select session_key, max(track_length_m) as track_length_m  -- the same value is on every lap, so max() just picks it
    from {{ ref('stg_laps') }}  -- silver laps
    group by session_key  -- one value per session
) as l using (session_key)  -- match on session_key
