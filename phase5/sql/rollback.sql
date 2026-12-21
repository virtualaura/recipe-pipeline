-- Undo steps 1-3 (C.6 rollback). Only before the app uses the new tables: drops the new, empty tables.
-- Run each part only if its step ran.

-- Undo 03: drop the new tables
drop table if exists public.recipe_processing, public.recipes;

-- Undo 02: functions back to recipes (run before undoing 01)
do $$
declare f record;
begin
  for f in
    select p.oid from pg_proc p
    where p.pronamespace = 'public'::regnamespace and p.prosrc like '%recipes_srp%'
  loop
    execute regexp_replace(pg_get_functiondef(f.oid), '(?<![\w-])(public\.)?recipes_srp(?![\w-])', '\1recipes', 'g');
  end loop;
end $$;

-- Undo 01: table and indexes back
alter table public.recipes_srp rename to recipes;
alter index public.recipes_srp_pkey rename to recipes_pkey;
alter index public.recipes_srp_normalized_null_idx rename to recipes_normalized_null_idx;
