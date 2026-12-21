-- Line counts, valued_at and old columns on public.recipes: CURSOR-SUPABASE-PUSH-v2-18DEC2026.md Step 2 (PO 18 Dec, C1, C2).
-- Replaces phase5/sql/05-line-counts.sql. Run by the PO on Supabase after the schema go, before the wipe and the push.
-- One transaction: all of it or nothing. Safe to run twice. public.recipes_srp is not touched.
begin;

alter table public.recipes
  add column if not exists lines_total integer check (lines_total >= 0),
  add column if not exists lines_approved integer check (lines_approved >= 0),
  add column if not exists lines_unknown integer check (lines_unknown >= 0),
  add column if not exists lines_reject integer check (lines_reject >= 0);

alter table public.recipes
  alter column valued_at type timestamptz using valued_at::timestamptz;

drop index if exists recipes_accepted_share_idx;
drop index if exists recipes_has_rejected_idx;
alter table public.recipes
  drop column if exists accepted_share,
  drop column if exists has_rejected;

commit;

-- Check (read-only): 5 rows; lines_* integer, valued_at "timestamp with time zone"; no accepted_share or has_rejected.
select column_name, data_type, is_nullable from information_schema.columns
 where table_schema = 'public' and table_name = 'recipes'
   and column_name in ('lines_total', 'lines_approved', 'lines_unknown', 'lines_reject', 'valued_at',
                       'accepted_share', 'has_rejected')
 order by column_name;
