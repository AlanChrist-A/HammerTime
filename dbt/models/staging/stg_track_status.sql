-- WHAT: silver track-status periods. "start" and "end" are renamed because END is a reserved SQL word.
select season, round, session, status, sector,  -- which session, and what kind of period
       "start" as period_start, "end" as period_end,  -- when it began and ended (double quotes let us use a reserved word as a name)
       called_in as called_in_at  -- when race control said the safety car or virtual safety car is about to end
from {{ silver('track_status') }}  -- every session's periods
