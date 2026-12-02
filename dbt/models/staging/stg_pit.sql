-- WHAT: the silver "pit" table, as dbt sees it. Gold models use ref('stg_pit') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('pit') }}  -- every column of every session's file
