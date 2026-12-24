-- WHAT: a reusable test. It passes when every value in the column is between min_value and max_value (either may be left out).
{% test accepted_range(model, column_name, min_value=none, max_value=none) %}
select {{ column_name }}  -- the value that broke the rule
from {{ model }}  -- the table being tested
where false  -- start with "no row fails", then add each limit below with "or"
{% if min_value is not none %} or {{ column_name }} < {{ min_value }} {% endif %}  -- too small
{% if max_value is not none %} or {{ column_name }} > {{ max_value }} {% endif %}  -- too large
{% endtest %}  {# End of the test. #}
