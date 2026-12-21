"""compare_push.py DB : every pushed row of the Postgres in SUPABASE_DB_URL against this recipe database, column by column.
Values are compared by meaning: JSON parsed, timestamps by instant, true/false against 1/0."""
import collections, datetime as dt, json, os, sqlite3, subprocess, sys
def q(sql): return subprocess.run(["psql", os.environ["SUPABASE_DB_URL"], "-qAtc", sql], capture_output=True, text=True, check=True).stdout.splitlines()
def norm(v):
    if isinstance(v, bool): return int(v)
    if isinstance(v, str):
        s = v.strip()
        if s in ("True", "False"): return int(s == "True")
        if s[:1] in "[{" and s:
            try: return json.loads(s)
            except ValueError: pass
        if len(s) > 15 and s[4:5] == "-" and s[13:14] == ":":
            try:
                t = dt.datetime.fromisoformat(s.replace(" ", "T"))
                return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()
            except ValueError: pass
        try: return float(s)
        except ValueError: return s
    return float(v) if isinstance(v, (int, float)) else v
c, n, ex = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True), collections.Counter(), {}
for table, key in (("recipes", "id"), ("recipe_processing", "recipe_id")):
    have = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
    limit = f" where {key} in (select {key} from {table} order by md5({key}::text) limit {int(sys.argv[2])})" if len(sys.argv) > 2 else ""
    for line in q(f"select row_to_json(t) from {table} t{limit}"):
        r = json.loads(line); use = [k for k in r if k in have]
        o = c.execute(f"SELECT {','.join(use)} FROM {table} WHERE {key} = ?", (r[key],)).fetchone()
        n[f"{table} rows"] += 1
        if not o: n[f"{table} not in the file"] += 1; continue
        for k, b in zip(use, o):
            if norm(r[k]) != norm(b): n[f"{table}.{k} differs"] += 1; ex.setdefault(f"{table}.{k}", (r[key], str(r[k])[:120], str(b)[:120]))
        for k in r:
            if k not in have: n[f"{table}.{k} not in the file"] += 1
print(json.dumps(n, indent=1)); [print(k, v) for k, v in ex.items()]
