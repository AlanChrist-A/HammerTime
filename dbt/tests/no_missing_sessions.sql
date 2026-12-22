-- WHAT: the freshness check. It lists every Race, Qualifying and Sprint that finished more than 2 days ago but is not in our data.
-- WHY NOT "newest row is older than N days": Formula 1 stops for about 3 months every winter, so a plain age check would warn all winter.
-- The season calendar knows exactly which sessions should be here. It warns instead of failing: the data we do have is still correct.
{{ config(severity='warn') }}
select s.session_key, s.session_name, s.circuit_short_name, s.date_end  -- the missing session
from {{ ref('stg_sessions') }} as s  -- the season calendar
where s.session_name in ('Race', 'Qualifying', 'Sprint')  -- the sessions we keep (not practice)
  and not coalesce(s.is_cancelled, false)  -- cancelled ones never happened
  and s.date_end < now() - interval 2 days  -- time for OpenF1 to publish it
  and s.session_key not in (select session_key from {{ ref('dim_session') }})  -- but we do not have it
