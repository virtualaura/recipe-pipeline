"""Which recipes may be pushed, by the push program's own test (phase5.push_supabase.ready), in the original and in this database.
    venv/bin/python tools/ready_compare.py ORIGINAL_PHASE5_DB TARGET OUT_FOLDER     (read-only; about 8 minutes)
Writes ready-to-push.csv (counts) and no-longer-ready.csv (recipes ready in the original but not here, with the reason)."""
import collections, csv, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phase5 import push_supabase as p

old, new = (sqlite3.connect(f"file:{f}?mode=ro", uri=True) for f in (sys.argv[1], ROOT / "state/phase5.db"))
(a, held_a), (b, held_b) = p.ready(old, sys.argv[2]), p.ready(new, sys.argv[2])
ids = lambda x: {r[0] if isinstance(r, (tuple, list)) else r for v in x.values() for r in v}
A, B, url = ids(a), ids(b), dict(old.execute("SELECT id, url FROM recipes"))
why, out = {h[1]: h[4] for h in held_b}, Path(sys.argv[3])
gone = sorted((url[i], why.get(url[i], "")) for i in A - B)
rows = [("ready in the original", len(A)), ("ready here", len(B)), ("ready in both", len(A & B)), ("no longer ready", len(gone)),
        *((f"no longer ready: {k}", n) for k, n in collections.Counter(w for _, w in gone).most_common()),
        ("newly ready, existing recipe", sum(i in url for i in B - A)), ("newly ready, new recipe", sum(i not in url for i in B - A)),
        *((f"held here: {k}", n) for k, n in collections.Counter(h[4] for h in held_b).most_common()),
        *((f"held in the original: {k}", n) for k, n in collections.Counter(h[4] for h in held_a).most_common())]
for name, head, data in (("ready-to-push.csv", ("measure", "value"), rows), ("no-longer-ready.csv", ("url", "reason"), gone)):
    with open(out / name, "w", newline="") as fh:
        csv.writer(fh).writerows([head, *data])
for r in rows:
    print(*r, sep=": ")
