-- WHAT: the silver "session_index" table, as dbt sees it. Gold models use ref('stg_session_index') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('session_index', parts=none) }}  -- every column of every session's file
