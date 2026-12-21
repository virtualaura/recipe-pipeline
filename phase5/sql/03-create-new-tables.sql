-- Step 3 of 3. Create the new recipes and recipe_processing tables, with the old table's security (C.6 steps 2-3).
-- Run after 01 and 02. Fails, changing nothing, if a table named recipes still exists.
-- DDL v4 (20-OCT-2026): v3 (phase5/recipes-v3-ddl-17OCT2026.sql) plus recipe_source text[], recipe_book text (P5-R56),
-- author_name text[] (phase5/cc-templates-field-changes-19OCT2026.md); security as read in step 0 (P5-R52, P5-R58).


create table public.recipes (
  id uuid primary key default gen_random_uuid(),
  url text not null unique,
  domain text not null,
  recipe_name text not null,
  ingredients jsonb not null check (jsonb_typeof(ingredients) = 'array' and jsonb_array_length(ingredients) > 0),
  image_url text,
  image_alt text,
  image_credit text,
  author_name text[],
  recipe_source text[],
  recipe_book text,
  source_name text,
  servings_text text,
  servings_min integer check (servings_min > 0),
  servings_max integer check (servings_max >= servings_min),
  prep_time integer,
  cook_time integer,
  additional_time integer,
  total_time integer,
  total_time_calculated integer,
  recipe_category text[],
  recipe_cuisine text[],
  meal_type text[],
  date_published date,
  is_raw boolean,
  language text not null check (language ~ '^[a-z]{2}$'),
  avoid_cepages jsonb,
  avoid_qrefs jsonb,
  global_avoid boolean default false,
  url_status text not null check (url_status in ('pending','live','redirected','dead')),
  url_http_code integer,
  url_validated_at timestamptz,
  redirect_to_url text,
  validation_status text not null default 'valid' check (validation_status in ('valid','pending')),
  validated_at timestamptz,
  date_added timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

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
