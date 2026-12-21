"""compare_push.py DB [--out OUT.csv] [--parts 7] : every pushed row of the Postgres in SUPABASE_DB_URL against this recipe database, column
by column. Values are compared by meaning: JSON parsed, timestamps by instant, true/false against 1/0."""
import argparse, base64, collections, csv, datetime as dt, json, os, sqlite3, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phase5.push_supabase import STRIP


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
        try: return s if s.lower() == "nan" else float(s)      # Nan is also a bread
        except ValueError: return s
    return float(v) if isinstance(v, (int, float)) else v


def part(job):
    db, digit = job
    c, n, ex = sqlite3.connect(f"file:{db}?mode=ro", uri=True), collections.Counter(), collections.defaultdict(list)
    for table, key in (("recipes", "id"), ("recipe_processing", "recipe_id")):
        have = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
        sql = f"copy (select replace(encode(convert_to(row_to_json(t)::text, 'UTF8'), 'base64'), E'\\n', '') from {table} t where left({key}::text, 1) = '{digit}') to stdout"
        p = subprocess.Popen(["psql", os.environ["SUPABASE_DB_URL"], "-qc", sql], stdout=subprocess.PIPE)
        for line in p.stdout:
            r = json.loads(base64.b64decode(line)); use = [k for k in r if k in have]
            o = c.execute(f"SELECT {','.join(use)} FROM {table} WHERE {key} = ?", (r[key],)).fetchone()
            n[f"{table} rows"] += 1
            if not o:
                n[f"{table} not in the file"] += 1
                continue
            for k, b in zip(use, o):
                if norm(r[k]) != norm(b):
                    why = "non-Latin letters removed" if isinstance(b, str) and STRIP.search(b) else "OTHER"
                    n[f"{table}.{k} differs, {why}"] += 1
                    if len(ex[k, why]) < 5:
                        ex[k, why].append((r[key], str(r[k])[:120], str(b)[:120]))
            for k in r:
                if k not in have:
                    n[f"{table}.{k} not a column of the file"] += 1
        if p.wait():
            raise RuntimeError("psql failed")
    return n, dict(ex)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("db"); a.add_argument("--out"); a.add_argument("--parts", type=int, default=7); a = a.parse_args()
    n, ex = collections.Counter(), collections.defaultdict(list)
    with ProcessPoolExecutor(a.parts) as pool:
        for m, e in pool.map(part, [(a.db, d) for d in "0123456789abcdef"]):
            n += m
            for k, v in e.items():
                ex[k] += v
            print(n["recipes rows"], "recipes compared", flush=True)
    for k, v in sorted(n.items()):
        print(k, v)
    for k, v in ex.items():
        print(k, *v[:4], sep="\n    ")
    if a.out:
        with open(a.out, "w", newline="") as fh:
            csv.writer(fh).writerows([("measure", "rows"), *sorted(n.items())])
