-- WHAT: the silver "intervals" table, as dbt sees it. Gold models use ref('stg_intervals') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('intervals') }}  -- every column of every session's file
