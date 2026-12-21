-- Step 3, adapted (PO 20-OCT): the PO created public.recipes by hand (id bigint identity, created_at, recipes_pkey).
-- This file turns that table into the v4 recipes of 03-create-new-tables.sql, then creates recipe_processing,
-- indexes, comments and security exactly as 03 does. Run instead of 03. The table must be empty. Run the whole file: the editor sends it as one request, which Postgres runs as one transaction.
-- Tested locally 20-OCT: columns, types, defaults, constraints, indexes, security identical to 03. Only the column
-- order differs (date_added is second), which matters only to a load that names no columns.
-- Check afterwards: phase5/sql/03-check-new-tables.sql


-- id: bigint identity -> uuid, as in v4 (recipe_processing.recipe_id is uuid)
alter table public.recipes alter column id drop identity;
alter table public.recipes alter column id drop default;
alter table public.recipes alter column id type uuid using gen_random_uuid();
alter table public.recipes alter column id set default gen_random_uuid();

-- created_at -> date_added (v4: timestamptz not null default now())
alter table public.recipes rename column created_at to date_added;

-- the other v4 columns, in v4 order
alter table public.recipes
  add column url text not null unique,
  add column domain text not null,
  add column recipe_name text not null,
  add column ingredients jsonb not null check (jsonb_typeof(ingredients) = 'array' and jsonb_array_length(ingredients) > 0),
  add column image_url text,
  add column image_alt text,
  add column image_credit text,
  add column author_name text[],
  add column recipe_source text[],
  add column recipe_book text,
  add column source_name text,
  add column servings_text text,
  add column servings_min integer check (servings_min > 0),
  add column servings_max integer check (servings_max >= servings_min),
  add column prep_time integer,
  add column cook_time integer,
  add column additional_time integer,
  add column total_time integer,
  add column total_time_calculated integer,
  add column recipe_category text[],
  add column recipe_cuisine text[],
  add column meal_type text[],
  add column date_published date,
  add column is_raw boolean,
  add column language text not null check (language ~ '^[a-z]{2}$'),
  add column avoid_cepages jsonb,
  add column avoid_qrefs jsonb,
  add column global_avoid boolean default false,
  add column url_status text not null check (url_status in ('pending','live','redirected','dead')),
  add column url_http_code integer,
  add column url_validated_at timestamptz,
  add column redirect_to_url text,
  add column validation_status text not null default 'valid' check (validation_status in ('valid','pending')),
  add column validated_at timestamptz,
  add column updated_at timestamptz not null default now();

create index recipes_domain_idx on public.recipes (domain);
create index recipes_date_added_idx on public.recipes (date_added);
create index recipes_meal_type_idx on public.recipes using gin (meal_type);

create table public.recipe_processing (
  recipe_id uuid primary key references recipes(id) on delete cascade,
  cat_level text,
  content_sha256 text,
  validation_notes text,
  processed_at timestamptz not null default now(),
  template_run jsonb,
  template_fields jsonb,
  template_checks jsonb,
  page jsonb,
  url_check jsonb,
  url_origin jsonb
);

comment on table public.recipes is 'Recipes for the app. Column reference: recipe-global-database repo, phase5/html/recipes-schema-v3-17OCT2026.html';
comment on table public.recipe_processing is 'How each recipes value was reached. JSON keys and writer scripts: recipe-global-database repo, phase5/recipe-processing-proposal-17OCT2026.md';

-- Security as on the old public.recipes (C.6 step 0, PO 20-OCT): row-level security on, no policies, same grants.
alter table public.recipes enable row level security;
alter table public.recipe_processing enable row level security;
grant select, insert, update, delete, truncate, references, trigger on public.recipes, public.recipe_processing
  to postgres, anon, authenticated, service_role;
grant select on public.recipes, public.recipe_processing to verify_reader;
