-- Step 1 of 3. Rename the old table and its two recipes_* indexes (C.6 step 1; P5-R8).
-- Run in the Supabase SQL editor. Then 02, then 03. If 02 or 03 fails: rollback.sql.
-- Foreign keys (recipe_validation, recipes_triaged, recipe_substitution_matches), the view recipes_served,
-- row-level security and grants follow the rename by themselves.
-- DONE

alter table public.recipes rename to recipes_srp;
alter index public.recipes_pkey rename to recipes_srp_pkey;
alter index public.recipes_normalized_null_idx rename to recipes_srp_normalized_null_idx;

-- Check: one row, recipes_srp
select relname from pg_class where relname in ('recipes', 'recipes_srp') and relnamespace = 'public'::regnamespace;
