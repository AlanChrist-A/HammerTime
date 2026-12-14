-- WHAT: one row per session x driver x lap x corner: minimum speed, braking point and full-throttle point.
-- Corners are found from the data (the slowest points of the field's typical lap), so they are numbered 1, 2, 3 ...
-- in track order and do not always match the official turn numbers.
select  -- Pick the columns below.
    i.session_key,  -- which session
    c.driver_number, c.lap_number, c.corner,  -- which car, lap and corner (the key, with session_key)
    c.corner_distance_m,  -- where the corner is, metres from the line
    c.min_speed_kmh,  -- slowest speed through it
    c.min_speed_offset_m,  -- where this lap's slowest point was, relative to the corner (negative = earlier)
    c.brake_start_m,  -- where braking started, relative to the corner (negative = before). Empty = no braking
    c.full_throttle_m  -- where full throttle came back, relative to the corner. Empty = not within 400 m
from {{ ref('stg_corners') }} as c  -- silver corners
join {{ ref('stg_session_index') }} as i using (season, round, session)  -- add session_key
