"""draw_sample.py V15_PHASE5_DB SEED STORED NEW OUT : random addresses of the push list (pushable = 1): STORED that have a recipe in the
v15 database, NEW that have none. One address per line. Read-only."""
import csv, random, sqlite3, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
old, seed, k_old, k_new, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
push = sorted({r["url"] for r in csv.DictReader(open(R / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv")) if r["pushable"] == "1"})
have = {u for (u,) in sqlite3.connect(f"file:{old}?mode=ro", uri=True).execute("SELECT url FROM recipes")}
rnd = random.Random(seed)
a, b = [u for u in push if u in have], [u for u in push if u not in have]
pick = rnd.sample(a, k_old) + rnd.sample(b, k_new)
Path(out).write_text("\n".join(pick) + "\n")
print(len(pick), "addresses:", k_old, "with a v15 recipe of", len(a), "+", k_new, "without of", len(b), "seed", seed)
