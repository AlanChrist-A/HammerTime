-- WHAT: the silver "stints" table, as dbt sees it. Gold models use ref('stg_stints') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('stints') }}  -- every column of every session's file
