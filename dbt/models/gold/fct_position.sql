-- WHAT: one row per change of race position (OpenF1 sends a row only when a car's position changes).
-- NOTE: the draft plan said "4 per second"; that needed x/y location data, which Phase 3 chose not to download.
select  -- Pick the columns below.
    session_key,  -- which session
    driver_number,  -- which car
    "date" as changed_at,  -- when the new position started (UTC)
    position  -- 1 = leading
from {{ ref('stg_position') }}  -- silver positions
