-- WHAT: the silver "session_result" table, as dbt sees it. Gold models use ref('stg_session_result') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('session_result') }}  -- every column of every session's file
