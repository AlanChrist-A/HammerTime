-- WHAT: one row per session x minute, averaged from the weather readings in that minute.
select  -- Pick the columns below.
    session_key,  -- which session
    date_trunc('minute', "date") as minute,  -- the minute (seconds cut off)
    avg(air_temperature) as air_temperature,  -- degrees C
    avg(track_temperature) as track_temperature,  -- degrees C
    avg(humidity) as humidity,  -- %
    avg(pressure) as pressure,  -- mbar
    max(rainfall) as rainfall,  -- 1 if it rained at any point in the minute
    avg(wind_speed) as wind_speed,  -- m/s
    avg(wind_direction) as wind_direction  -- degrees (a plain average; fine for a rough view)
from {{ ref('stg_weather') }}  -- silver weather
group by all  -- group by every column that is not an average: session_key and minute
