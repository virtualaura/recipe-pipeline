"""Write the Supabase SQL the PO runs once."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_write_supabase_address_sql():
    rows = []
    for name, action in (("overwrite-url.csv", "overwrite"), ("delete-old-url.csv", "delete")):
        for r in csv.DictReader((ROOT / "reports/phase4" / name).open()):
            rows.append((r["old_address"], r["real_address"], action))
    values = ",\n".join(
        "  ('%s', '%s', '%s')" % (old.replace("'", "''"), real.replace("'", "''"), action)
        for old, real, action in rows
    )
    sql = """-- Run once in the Supabase SQL editor.
-- 169 recipes: the old address is replaced by the real address.
-- 91 recipes: the old address is deleted. The real address is already a recipe.
-- Deleting a recipe also removes its ingredient row.

begin;

create temp table address_fix (
  old_address text primary key,
  real_address text not null,
  action text not null
);

insert into address_fix (old_address, real_address, action) values
%s;

update public.recipes r
set url = f.real_address,
    domain = regexp_replace(split_part(split_part(f.real_address, '://', 2), '/', 1), '^www\\.', ''),
    updated_at = now()
from address_fix f
where f.action = 'overwrite'
  and r.url = f.old_address;

update public.recipe_processing p
set url_origin = jsonb_set(
      coalesce(p.url_origin, '{}'::jsonb),
      '{stored_url}',
      to_jsonb(f.real_address),
      true)
from public.recipes r
join address_fix f on r.url = f.real_address
where p.recipe_id = r.id
  and f.action = 'overwrite'
  and p.url_origin->>'stored_url' = f.old_address;

delete from public.recipes r
using address_fix f
where f.action = 'delete'
  and r.url = f.old_address;

select f.action,
       count(*) as in_this_script,
       count(r.url) as still_on_old_address
from address_fix f
left join public.recipes r on r.url = f.old_address
group by f.action
order by f.action;

commit;
""" % values
    out = ROOT / "reports/phase4/supabase-address-fix.sql"
    out.write_text(sql)
    assert sql.count("'overwrite'") == 169
    assert sql.count("'delete'") == 91
