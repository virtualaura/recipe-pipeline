"""Cause of the differences a full check found: the code of recipe-global-database (committed state, only folder paths changed)
and the code here run on the same recipes; equal results mean the difference is the age of the stored row, not this code.
    venv/bin/python tools/old_code_check.py OLD_CODE_DIR DIFFERENCES.csv WORK_DIR [--parts 4] [--all]
The raw flag is not run here (it was compared on its own). Nothing is merged."""
import argparse, collections, csv, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import compare_records as cr
from pipeline import records as rec

AGE = {"line only in A, no food", "lines_total", "lines_approved", "lines_heading"}   # lines the October loader left out
a = argparse.ArgumentParser(); a.add_argument("old", type=Path); a.add_argument("csv"); a.add_argument("work", type=Path)
a.add_argument("--parts", type=int, default=4)
a.add_argument("--all", action="store_true", help="every recipe in the file, also the lines the October loader left out and other languages")
a = a.parse_args()
csv.field_size_limit(sys.maxsize)
urls = sorted({r[0] for r in csv.reader(open(a.csv, newline="")) if a.all or (r[1] == "en" and r[2] not in AGE)})
groups, work = rec.groups(set(urls)), a.work.resolve()
print(len(urls), "recipes with a changed line or column,", sum(map(len, groups)), "pages", flush=True)
real = rec.step


def run(side):
    def step(name, cmd, part, cwd=rec.ROOT):
        if name == "raw":
            return 0
        if side == "old":
            cwd = a.old / Path(cwd).relative_to(ROOT)
        return real(name, cmd, part, cwd)
    rec.step = step
    parts = [work / side / f"p{i}" for i in range(a.parts)]
    for i, p in enumerate(parts):
        shutil.rmtree(p, ignore_errors=True); p.mkdir(parents=True)
        (p / "urls.txt").write_text("\n".join(u for g in groups[i::a.parts] for u in g) + "\n")
    with ThreadPoolExecutor(a.parts) as pool:
        list(pool.map(lambda p: rec.one_part(p, rec.MASTERS / "not-main/UNCLEAR.csv"), parts))
    print(side, "done", flush=True)
    return parts


old, new = run("old"), run("new")
n, rows = collections.Counter(), []
for o, w in zip(old, new):
    c, r = cr.one((str(w / "load/recipes.db"), [str(o / "load/recipes.db")], set()))
    n += c; rows += r
for k, v in sorted(n.items()):
    print(k, v)
with open(work / "old-new-differences.csv", "w", newline="") as fh:
    csv.writer(fh).writerows(rows)
