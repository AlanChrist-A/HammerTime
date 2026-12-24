-- WHAT: one row per blue flag, black and white flag, or restart after a red flag, from race control's messages.
-- USED BY: the race replay.
select  -- Pick the columns below.
    i.session_key,  -- which session
    e.kind,  -- BLUE, BLACK AND WHITE or RESTART
    e.driver_number,  -- the car it was shown to; empty for a restart
    e.happened_at,  -- when the flag was shown, or when the cars left the pits to restart (UTC)
    e.ends_at,  -- restart only: when the standing or rolling start began (UTC)
    e.detail  -- the reason for a black and white flag, or the kind of restart (standing or rolling)
from {{ ref('stg_race_event') }} as e  -- silver events
join {{ ref('stg_session_index') }} as i using (season, round, session)  -- add session_key
