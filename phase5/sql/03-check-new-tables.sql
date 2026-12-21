-- Read-only check after 03-create-new-tables.sql. Changes nothing.
-- Expected: recipes_srp, recipes, recipe_processing all filled in; rls true for all three.

select to_regclass('public.recipes_srp')       as recipes_srp,
       to_regclass('public.recipes')           as recipes,
       to_regclass('public.recipe_processing') as recipe_processing;

select c.relname, c.relrowsecurity as rls,
       (select count(*) from information_schema.columns k where k.table_schema = 'public' and k.table_name = c.relname) as columns
from pg_class c
where c.relnamespace = 'public'::regnamespace and c.relname in ('recipes_srp', 'recipes', 'recipe_processing')
order by 1;
