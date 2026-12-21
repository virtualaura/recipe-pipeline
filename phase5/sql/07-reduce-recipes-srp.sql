-- Keeps the public.recipes_srp rows that a linked table needs (4,997 for recipes_triaged) and deletes the rest, to free
-- space before the push: CURSOR-SUPABASE-PUSH-v2-18DEC2026.md Step 4b (PO 18 Dec). Run by the PO.
-- Not reversible on Supabase; the full copy is state/recipes-srp-archive/ (checked against Supabase first).
-- Stops without deleting if the row counts are not those of that copy, or if a linked table or the view would change.
-- recipes_triaged, the view recipes_served, the functions and public.recipes are not touched.
set statement_timeout = 0;
begin;
lock table public.recipes_srp, public.recipes_triaged in share row exclusive mode;

do $$
declare total bigint; need bigint; triaged bigint; served bigint; others text;
begin
  select count(*) into total from public.recipes_srp;
  select count(*) into triaged from public.recipes_triaged;
  select count(*) into served from public.recipes_served;
  if total <> 1166264 or triaged <> 4997 then
    raise exception 'nothing deleted: expected 1166264 recipes_srp and 4997 recipes_triaged rows, found % and %', total, triaged;
  end if;
  select string_agg(conrelid::regclass::text, ', ') into others from pg_constraint
   where contype = 'f' and confrelid = 'public.recipes_srp'::regclass
     and conrelid not in ('public.recipes_triaged'::regclass, 'public.recipe_validation'::regclass,
                          'public.recipe_substitution_matches'::regclass);
  if others is not null then
    raise exception 'nothing deleted: another table is linked: %', others;
  end if;

  create temp table keep_ids on commit drop as
    select recipe_id as id from public.recipes_triaged
    union select recipe_id from public.recipe_validation
    union select recipe_id from public.recipe_substitution_matches;
  delete from keep_ids where id is null;
  create unique index on keep_ids (id);
  select count(*) into need from keep_ids;

  delete from public.recipes_srp r where not exists (select 1 from keep_ids k where k.id = r.id);

  if (select count(*) from public.recipes_srp) <> need
     or (select count(*) from public.recipes_triaged) <> triaged
     or (select count(*) from public.recipes_served) <> served then
    raise exception 'nothing deleted: the rows left are not the rows expected';
  end if;
end $$;

commit;

-- Gives the space back to the database; a delete alone does not. Locks recipes_srp while it runs.
vacuum (full, analyze) public.recipes_srp;

-- Check (read-only): 4997, 4997, 1708, and the new sizes.
select (select count(*) from public.recipes_srp) as recipes_srp, (select count(*) from public.recipes_triaged) as recipes_triaged,
       (select count(*) from public.recipes_served) as recipes_served,
       pg_size_pretty(pg_total_relation_size('public.recipes_srp')) as recipes_srp_size,
       pg_size_pretty(pg_database_size(current_database())) as database_size;
