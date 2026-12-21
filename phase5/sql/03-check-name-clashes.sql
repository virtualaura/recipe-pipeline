-- Read-only. Which names that 03-create-new-tables.sql creates already exist in schema public. Changes nothing.
-- Expected: no rows. Each row returned is a clash that stops step 3.

select c.relname as name_taken, c.relkind as kind, coalesce(t.relname, c.relname) as on_table
from pg_class c
left join pg_index i on i.indexrelid = c.oid
left join pg_class t on t.oid = i.indrelid
where c.relnamespace = 'public'::regnamespace
  and c.relname in ('recipes', 'recipe_processing', 'recipes_pkey', 'recipes_url_key', 'recipes_domain_idx',
                    'recipes_date_added_idx', 'recipes_meal_type_idx', 'recipe_processing_pkey');
