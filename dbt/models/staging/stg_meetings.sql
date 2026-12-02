-- WHAT: the silver season calendar "meetings" (one file per season). The hive "season" column duplicates "year", so it is dropped.
select * exclude (season) from {{ silver('meetings', parts='season') }}  -- exclude = every column except these
