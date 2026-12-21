-- Step 2 of 3. Point the seven functions that name recipes at recipes_srp (C.6 step 1; P5-R57).
-- Run after 01. Reads each live function in Supabase, changes the table name, saves it. Nothing is copied from a file.
-- Only the table name changes: function names (populate_domains_from_recipes) and the job name
-- ('normalize-recipes') stay. Stops with an error, changing nothing, unless exactly 7 functions are found.
-- DONE

do $$
declare
  f record;
  n int := 0;
begin
  for f in
    select p.oid from pg_proc p
    where p.pronamespace = 'public'::regnamespace
      and p.proname in ('populate_domains_from_recipes', 'delete_duplicate_records', 'mark_duplicate_keepers',
                        'get_random_urls_for_domain', 'normalize_recipe_ingredients',
                        'normalize_recipe_ingredients_test')
  loop
    execute regexp_replace(pg_get_functiondef(f.oid), '(?<![\w-])(public\.)?recipes(?![\w-])', '\1recipes_srp', 'g');
    n := n + 1;
  end loop;
  if n <> 7 then
    raise exception 'expected 7 functions, found %', n;
  end if;
end $$;

-- Check: 7 rows, each with recipes_srp yes and bare recipes no
select p.proname,
       p.prosrc like '%recipes_srp%' as recipes_srp,
       p.prosrc ~ '(^|[^\w-])(public\.)?recipes([^\w-]|$)' as bare_recipes
from pg_proc p
where p.pronamespace = 'public'::regnamespace
  and p.proname in ('populate_domains_from_recipes', 'delete_duplicate_records', 'mark_duplicate_keepers',
                    'get_random_urls_for_domain', 'normalize_recipe_ingredients', 'normalize_recipe_ingredients_test');

-- see csv in supabase-queries