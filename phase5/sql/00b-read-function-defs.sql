-- Read-only. Full definitions of the functions whose body names recipes, and any scheduled jobs that call them.
-- Run in the Supabase SQL editor; changes nothing. Save the output as CSV in phase5/supabase-queries/.

-- 1. Function definitions (one row per function, the full CREATE FUNCTION text)
select p.proname, pg_get_functiondef(p.oid) as definition
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where n.nspname = 'public'
  and p.proname in ('populate_domains_from_recipes', 'delete_duplicate_records', 'mark_duplicate_keepers',
                    'get_random_urls_for_domain', 'normalize_recipe_ingredients', 'normalize_recipe_ingredients_test');
-- see csv in supabase-queries 

-- 2. Is pg_cron installed? (if no row, skip query 3)
select extname from pg_extension where extname = 'pg_cron';

-- 3. Scheduled jobs (only if query 2 returned a row)
select jobid, schedule, command, active from cron.job;
-- see csv in supabase-queries 