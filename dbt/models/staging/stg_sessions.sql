-- WHAT: the silver season calendar "sessions" (one file per season). The hive "season" column duplicates "year", so it is dropped.
select * exclude (season) from {{ silver('sessions', parts='season') }}  -- exclude = every column except these
