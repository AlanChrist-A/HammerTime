-- WHAT: one row per driver per season, with the team they drove for in their LAST session of that season.
-- NOTE: a driver who changed team mid-season appears here with the later team; fct_lap carries the team of each session.
with seen as (  -- every driver in every session, with the session's date
    select d.driver_number, d.name_acronym, d.full_name, d.team_name, d.team_colour,  -- who, and which team
           s.season, s.date_start  -- when
    from {{ ref('stg_drivers') }} as d  -- silver drivers (one row per car per session)
    join {{ ref('dim_session') }} as s on s.session_key = d.session_key  -- add the season and date
)
select season, driver_number, name_acronym, full_name, team_name, team_colour  -- the columns we keep
from seen  -- from the list above
qualify row_number() over (partition by season, driver_number order by date_start desc) = 1  -- keep each driver's latest session per season
