-- WHAT: the silver "position" table, as dbt sees it. Gold models use ref('stg_position') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('position') }}  -- every column of every session's file
