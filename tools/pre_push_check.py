"""Check before the push (CURSOR-SUPABASE-PUSH-v2-18DEC2026.md Step 5). Changes nothing: state/phase5.db is opened
read-only and the Supabase session is set read-only. Connection as the push. Writes reports/phase5/pre-push-check.csv.
    venv/bin/python tools/pre_push_check.py
"""
import collections, csv, json, sqlite3, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "reports/phase5"
sys.path.insert(0, str(ROOT))
from phase5 import export, push_supabase as ps

csv.field_size_limit(sys.maxsize)
url, env = ps.connection("SUPABASE_DB_URL")
env["PGOPTIONS"] = "-c default_transaction_read_only=on"
rows = []


def say(check, value):
    rows.append([check, value]); print(f"{check}: {value}", flush=True)


def q(sql):
    r = subprocess.run(["psql", "-X", "-q", "-At", "-F", "\t", "-v", "ON_ERROR_STOP=1", url], input="set transaction_read_only=on;\n" + sql + ";",
                       capture_output=True, text=True, env=env)
    if r.returncode:
        sys.exit("psql failed: " + r.stderr.replace(url, "<url>"))
    return [x.split("\t") for x in r.stdout.splitlines()]


for t in ("recipes", "recipe_processing", "recipes_srp"):
    say(f"hosted rows {t}", q(f"select count(*) from public.{t}")[0][0])
for s in ("statement_timeout", "idle_in_transaction_session_timeout", "server_version"):
    say(s, q(f"show {s}")[0][0])
say("hosted database size", q("select pg_size_pretty(pg_database_size(current_database()))")[0][0])
for r in q("select relname, pg_size_pretty(pg_total_relation_size(relid)) from pg_catalog.pg_statio_user_tables where schemaname='public' order by pg_total_relation_size(relid) desc limit 8"):
    say("size " + r[0], r[1])
for r in q("select conrelid::regclass, conname, pg_get_constraintdef(oid) from pg_constraint where conrelid in ('public.recipes'::regclass,'public.recipe_processing'::regclass) order by 1,2"):
    say(f"constraint {r[0]}.{r[1]}", r[2])
say("triggers", [r for r in q("select tgrelid::regclass, tgname from pg_trigger where not tgisinternal and tgrelid in ('public.recipes'::regclass,'public.recipe_processing'::regclass)")])
for r in q("select tablename, indexname from pg_indexes where schemaname='public' and tablename in ('recipes','recipe_processing') order by 1,2"):
    say(f"index {r[0]}", r[1])

db = sqlite3.connect(f"file:{ps.OUT}?mode=ro", uri=True)
target = ps.target_of(url)
say("archived ledger target equals this connection", [t for (t,) in db.execute("select distinct target from pushed_archive_20261218")] == [target])
by, held = ps.ready(db, target)
say("ready to send", sum(map(len, by.values())))
for k, n in collections.Counter(h[4] for h in held).most_common():
    say(f"held: {k}", n)
ids = {v[0] for v in by.values() if v}
ids = {i[0] if isinstance(i, tuple) else i for i in list(ids)[:20]}
with tempfile.TemporaryDirectory() as tmp:
    export.main(Path(tmp), None, ids=ids)
    for t in ("recipes", "recipe_processing"):
        recs = [json.loads(r[1]) for r in list(csv.reader(open(Path(tmp) / f"{t}.stage.csv", newline="")))[1:]]
        say(f"{t}: sample rows exported", len(recs))
        hosted = {r[0]: r for r in q(f"select column_name, data_type, is_nullable, coalesce(column_default,'') from information_schema.columns where table_schema='public' and table_name='{t}'")}
        sent = set(recs[0]) | ({"date_added", "updated_at"} if t == "recipes" else {"processed_at"})
        say(f"{t}: columns sent", len(sent))
        say(f"{t}: sent but missing on Supabase (would be lost)", sorted(sent - set(hosted)))
        say(f"{t}: on Supabase, not sent (default applies)", [f"{c} {hosted[c][1]} default {hosted[c][3] or 'null'}" for c in sorted(set(hosted) - sent)])
        say(f"{t}: required, no default, not sent (would reject)", [c for c in hosted if c not in sent and hosted[c][2] == "NO" and not hosted[c][3]])
        body = json.dumps(recs).replace("'", "''")
        n = q(f"select count(*) from jsonb_populate_recordset(null::public.{t}, '{body}'::jsonb) x where x is not null or true")
        say(f"{t}: sample rows that convert to the hosted types", n[0][0])
csv.writer(open(HERE / "pre-push-check.csv", "w", newline="")).writerows([["check", "value"], *rows])
