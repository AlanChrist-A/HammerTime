-- WHAT: one row per yellow, double yellow, safety car (SC), virtual safety car (VSC) or red-flag period.
select  -- Pick the columns below.
    i.session_key,  -- which session
    t.status,  -- YELLOW, DOUBLE YELLOW, SC, VSC or RED
    t.sector,  -- marshal sector for yellows (not the 3 timing sectors); empty for SC, VSC and red
    t.period_start, t.period_end,  -- when it began and ended (UTC)
    datediff('millisecond', t.period_start, t.period_end) / 1000.0 as duration_s  -- how long, in seconds
from {{ ref('stg_track_status') }} as t  -- silver periods
join {{ ref('stg_session_index') }} as i using (season, round, session)  -- add session_key
