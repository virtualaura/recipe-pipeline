"""Raw flag in v0 against the stored flag of the old phase5.db (the approved values written on 18 December), all English recipes. Read-only.
    venv/bin/python tools/raw_flag_compare.py OLD_PHASE5_DB"""
import collections, csv, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
NAME = {None: "empty", "": "empty", "0": "not raw", "1": "raw", 0: "not raw", 1: "raw"}
def flags(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    return {i: NAME[v] for i, v in c.execute("SELECT id, is_raw FROM recipes WHERE language = 'en'")}
old, new = flags(sys.argv[1]), flags(ROOT / "state/phase5.db")
k = collections.Counter((old.get(i, "no recipe before"), v) for i, v in new.items())
with open(ROOT / "docs/results/raw-flag-compared.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["stored before", "in v0", "recipes"])
    w.writerows([a, b, n] for (a, b), n in sorted(k.items(), key=lambda x: -x[1]))
print("before:", collections.Counter(old.values())); print(*k.items(), sep="\n")
