-- WHAT: the silver "laps" table, as dbt sees it. Gold models use ref('stg_laps') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * exclude ("start", "end"), "start" as lap_start, "end" as lap_end  -- END is a reserved SQL word, so the times are renamed
from {{ silver('laps') }}  -- every session's laps
