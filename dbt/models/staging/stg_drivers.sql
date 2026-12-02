-- WHAT: the silver "drivers" table, as dbt sees it. Gold models use ref('stg_drivers') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('drivers') }}  -- every column of every session's file
