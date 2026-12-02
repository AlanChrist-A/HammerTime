-- WHAT: the silver "corners" table, as dbt sees it. Gold models use ref('stg_corners') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('corners') }}  -- every column of every session's file
