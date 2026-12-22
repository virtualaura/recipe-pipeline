"""review_lists_compare.py WORK OTHER_ROOT NAME : the five review lists (masters/not-main TIES, TO-CLASSIFY, LEFTOVERS, UNCLEAR,
HEADINGS) written from the leftover output of a tools/code_compare.py run, once with the code in OTHER_ROOT (WORK/other) and once
with this repository (WORK/here). Each side writes into its own copy of input/masters inside WORK: the real masters are not written.
The provenance note of each row names the run folder; that folder name is read as equal on both sides.
Writes docs/results/NAME.csv: rows per list and side, and the rows found on one side only."""
import csv, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import records as rec
work, other, name = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
LISTS = ["TIES", "TO-CLASSIFY", "LEFTOVERS", "UNCLEAR", "HEADINGS"]
real, got = rec.step, {}
for side in ("other", "here"):
    m = work / f"{side}-masters"
    shutil.rmtree(m, ignore_errors=True)
    subprocess.run(["cp", "-cR", str(ROOT / "input/masters"), str(m)], check=True)      # APFS clone of the masters
    def step(n, cmd, part, cwd=rec.ROOT, side=side):
        return real(n, cmd, part, other / Path(cwd).relative_to(ROOT) if side == "other" else cwd)
    rec.step = step
    parts = sorted((work / side).glob("p*"))
    shutil.rmtree(work / side / "leftover-all", ignore_errors=True)
    rec.review_files(parts, masters=m)
    same = lambda v, side=side: v.replace(f"{work}/{side}/", "RUN/").replace(f"{side}/leftover-all", "RUN/leftover-all")   # the note names the run folder
    got[side] = {l: [tuple(map(same, r)) for r in csv.reader(open(m / "not-main" / f"{l}.csv", newline="", encoding="utf-8"))] for l in LISTS}
rows, diff = [], []
for l in LISTS:
    a, b = got["here"][l], got["other"][l]
    sa, sb = set(a), set(b)
    rows.append((l, len(a) - 1, len(b) - 1, len(sa - sb), len(sb - sa), "same order" if a == b else "other order or content"))
    diff += [(l, "only here (v0)", *r) for r in a if r not in sb] + [(l, "only in the other code", *r) for r in b if r not in sa]
with open(ROOT / f"docs/results/{name}.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["list", "rows here (v0)", "rows other code", "rows only here", "rows only other", "files"]); w.writerows(rows)
    w.writerow([]); w.writerow(["list", "side", "row"]); w.writerows(diff)
for r in rows: print(*r)
