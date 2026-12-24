-- WHAT: the silver "race_event" table, as dbt sees it. Gold models use ref('stg_race_event') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('race_event') }}  -- every column of every session's file
