-- WHAT: one row per race weekend we ingested (an "event", called a "meeting" by OpenF1), with its name and circuit.
select  -- Pick the columns below.
    m.meeting_key,  -- OpenF1's id for the weekend (the key)
    e.season,  -- year
    e.round,  -- weekend number in the season
    m.meeting_name,  -- e.g. Italian Grand Prix
    m.circuit_short_name,  -- e.g. Monza
    m.circuit_type,  -- Permanent, Temporary - Street, ...
    m.country_name,  -- e.g. Italy
    m.location,  -- e.g. Monza
    m.date_start,  -- weekend start (UTC)
    m.date_end  -- weekend end (UTC)
from (select distinct season, round, meeting_key from {{ ref('dim_session') }}) as e  -- weekends with at least one ingested session
join {{ ref('stg_meetings') }} as m using (meeting_key)  -- add names from the calendar
