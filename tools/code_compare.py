"""code_compare.py OTHER_ROOT URLS WORK NAME [--parts 8] : the recipe steps of `pipeline records` (load, languages, capture,
leftover, line JSON; not the raw flag, which v15 has no program for) run on the same addresses once with the code in OTHER_ROOT and
once with this repository; every product column and ingredient-line key compared (tools/compare_records.py). Nothing is merged.
OTHER_ROOT: tools/v15_code_copy.py (v15 code), a fresh clone, or an older commit of this repository.
Writes docs/results/NAME-counts.csv and docs/results/NAME-differences.csv. Part folders stay in WORK (leftover output for
tools/review_lists_compare.py)."""
import argparse, collections, csv, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import compare_records as cr
from pipeline import records as rec
a = argparse.ArgumentParser(); a.add_argument("other", type=Path); a.add_argument("urls"); a.add_argument("work", type=Path); a.add_argument("name")
a.add_argument("--parts", type=int, default=8)
a = a.parse_args()
urls = [u for u in open(a.urls).read().split("\n") if u.strip()]
groups, work, real = rec.groups(set(urls)), a.work.resolve(), rec.step
print(len(urls), "addresses,", len(groups), "groups", flush=True)

def run(side):
    def step(name, cmd, part, cwd=rec.ROOT):
        if name == "raw":
            return 0
        if side == "other":
            cwd = a.other.resolve() / Path(cwd).relative_to(ROOT)
        return real(name, cmd, part, cwd)
    rec.step = step
    parts = [work / side / f"p{i}" for i in range(a.parts)]
    for i, p in enumerate(parts):
        shutil.rmtree(p, ignore_errors=True); p.mkdir(parents=True)
        (p / "urls.txt").write_text("\n".join(u for g in groups[i::a.parts] for u in g) + "\n")
    t = time.time()
    with ThreadPoolExecutor(a.parts) as pool:
        list(pool.map(lambda p: rec.one_part(p, rec.MASTERS / "not-main/UNCLEAR.csv"), parts))
    print(side, "done", round(time.time() - t), "s", flush=True)
    return parts

other, here = run("other"), run("here")
n, rows = collections.Counter(), []
for o, w in zip(other, here):
    c, r = cr.one((str(w / "load/recipes.db"), [str(o / "load/recipes.db")], set()))
    n += c; rows += r
n["addresses asked"] = len(urls)
cnt = lambda ps: sum(cr.ro(p / "load/recipes.db").execute("SELECT count(*) FROM recipes").fetchone()[0] for p in ps)
n["recipes made here (A)"], n["recipes made by the other code (B)"] = cnt(here), cnt(other)
with open(ROOT / f"docs/results/{a.name}-counts.csv", "w", newline="") as fh:
    csv.writer(fh).writerows([("measure (A = this repository, B = other code)", "value"), *sorted(n.items())])
with open(ROOT / f"docs/results/{a.name}-differences.csv", "w", newline="") as fh:
    csv.writer(fh).writerows([["url", "language", "what", "line", "A", "B"], *rows])
for k, v in sorted(n.items()): print(k, v, sep=": ", flush=True)
