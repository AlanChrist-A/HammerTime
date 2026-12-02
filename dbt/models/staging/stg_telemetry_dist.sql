-- WHAT: the silver "telemetry_dist" table, as dbt sees it. Gold models use ref('stg_telemetry_dist') instead of reading files directly,
-- so a change to where silver lives is made in one place.
select * from {{ silver('telemetry_dist') }}  -- every column of every session's file
