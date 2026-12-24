-- WHAT: a macro (reusable SQL snippet). silver('laps') inside double curly braces becomes a read of every silver laps Parquet file.
-- hive_partitioning turns the folder names season=2024/round=16/session=R into columns season, round and session;
-- hive_types makes season and round whole numbers (otherwise "01" would stay text).
-- parts says how the table's folders are split: 'session' (most tables), 'season' (calendars) or none (session_index).
-- union_by_name = true lines files up by column name, so a file missing a column (all empty that session) still reads.
{% macro silver(table, parts='session') %}
read_parquet(  {# DuckDB's reader for Parquet files. #}
    '{{ var("silver") }}/{{ table }}/**/*.parquet',
    union_by_name = true,  {# Match columns by name. #}
{%- if parts == 'session' %}  {# Most tables: one folder per season, round and session. #}
    hive_partitioning = true, hive_types = {'season': INTEGER, 'round': INTEGER, 'session': VARCHAR}  {# Turn those folder names into columns. #}
{%- elif parts == 'season' %}  {# Calendars: one folder per season. #}
    hive_partitioning = true, hive_types = {'season': INTEGER}  {# Only the season becomes a column. #}
{%- else %}  {# Anything else. #}
    hive_partitioning = false  {# No columns from folder names. #}
{%- endif %}  {# End of the choice. #}
)
{% endmacro %}  {# End of the macro. #}
