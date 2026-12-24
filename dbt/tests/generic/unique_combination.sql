-- WHAT: a reusable test. It passes when no two rows share the same values in all the given columns (a "composite key").
-- dbt runs this query; any row it returns is a failure.
{% test unique_combination(model, columns) %}
select {{ columns | join(', ') }}, count(*) as copies  -- the key and how many times it appears
from {{ model }}  -- the table being tested
group by {{ columns | join(', ') }}  -- one group per key
having count(*) > 1  -- keep only keys that appear more than once = failures
{% endtest %}  {# End of the test. #}
