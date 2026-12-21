-- Read-only. Objects in Supabase that depend on public.recipes, before its rename to recipes_srp
-- (SSOT C.6 step 0, plus foreign keys and function bodies). Run in the Supabase SQL editor; changes nothing.
-- Paste the output back to the Phase 5 chat; it is saved under phase5/ and listed in SSOT C.6.

-- 1. Indexes
select indexname, indexdef from pg_indexes where schemaname = 'public' and tablename = 'recipes';
-- see csv in supabase-queries 

-- 2. Triggers
select tgname from pg_trigger where tgrelid = 'public.recipes'::regclass and not tgisinternal;
-- result: no rows returned

-- 3. Row-level security on or off
select relrowsecurity from pg_class where oid = 'public.recipes'::regclass;
-- result: true

-- 4. Policies
select policyname, cmd, roles, qual, with_check from pg_policies where schemaname = 'public' and tablename = 'recipes';
-- result: no rows returned

-- 5. Grants
select grantee, privilege_type from information_schema.role_table_grants
where table_schema = 'public' and table_name = 'recipes';
-- see csv in supabase-queries

-- 6. Foreign keys pointing at recipes
select conrelid::regclass as from_table, conname from pg_constraint where confrelid = 'public.recipes'::regclass;
-- see csv in supabase-queries

-- 7. Views and materialized views built on recipes
select distinct v.oid::regclass as view_name
from pg_depend d
join pg_rewrite r on r.oid = d.objid
join pg_class v on v.oid = r.ev_class
where d.refobjid = 'public.recipes'::regclass and v.oid <> 'public.recipes'::regclass;
--view_name: recipes_served

-- 8. Functions whose body names recipes
select n.nspname as schema, p.proname as function
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where p.prosrc ilike '%recipes%' and n.nspname not in ('pg_catalog', 'information_schema');
-- see csv in supabase-queries