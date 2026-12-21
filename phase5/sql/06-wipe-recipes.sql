-- Deletes every row of public.recipes and public.recipe_processing: CURSOR-SUPABASE-PUSH-v2-18DEC2026.md Step 4.
-- Run by the PO after the wipe go. Not reversible once committed. One transaction.
-- Stops without deleting if `cascade` would reach any table other than public.recipe_processing.
begin;

do $$
declare others text;
begin
  with recursive linked(t) as (
    select conrelid from pg_constraint where contype = 'f' and confrelid = 'public.recipes'::regclass
    union
    select c.conrelid from pg_constraint c join linked l on c.confrelid = l.t where c.contype = 'f'
  )
  select string_agg(t::regclass::text, ', ') into others from linked
   where t not in ('public.recipes'::regclass, 'public.recipe_processing'::regclass);
  if others is not null then
    raise exception 'nothing deleted: cascade would also empty %', others;
  end if;
end $$;

truncate table public.recipes cascade;

commit;

-- Check (read-only): both 0.
select (select count(*) from public.recipes) as recipes, (select count(*) from public.recipe_processing) as recipe_processing;
