-- SUPERSEDED, DO NOT RUN: use phase5/sql/05-line-counts-v2.sql (PO 18 Dec). Hosted valued_at is already text, so the
-- "add column if not exists valued_at timestamptz" below would change nothing.
-- Line counts on public.recipes (PO 26 Nov 2026; JSON spec ingredient-cleanup/CC-INGREDIENT-JSON-STRUCTURE-13NOV2026.md §4).
-- Keeps lines_total / lines_approved / lines_unknown / lines_reject and valued_at; drops accepted_share and has_rejected
-- if a table has them (phase5/sql/03-create-new-tables.sql defines neither). Written by Stage 7
-- (phase5/ingredient_json_write.py), carried by phase5/export.py. NOT RUN: a Supabase change needs the PO's go.
begin;
alter table public.recipes
  add column if not exists lines_total integer check (lines_total >= 0),
  add column if not exists lines_approved integer check (lines_approved >= 0),
  add column if not exists lines_unknown integer check (lines_unknown >= 0),
  add column if not exists lines_reject integer check (lines_reject >= 0),
  add column if not exists valued_at timestamptz,
  drop column if exists accepted_share,
  drop column if exists has_rejected;
commit;
