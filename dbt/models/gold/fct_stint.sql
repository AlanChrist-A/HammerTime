-- WHAT: one row per session x driver x tyre stint.
select  -- Pick the columns below.
    session_key, season, round, session,  -- which session
    driver_number, stint_number,  -- which car and stint (with session_key: the key)
    compound,  -- SOFT, MEDIUM, HARD, INTERMEDIATE, WET
    lap_start, lap_end,  -- first and last lap of the stint
    lap_end - lap_start + 1 as stint_laps,  -- how many laps it lasted
    tyre_age_at_start  -- laps already on the tyres when the stint began
from {{ ref('stg_stints') }}  -- silver stints
