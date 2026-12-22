"""Trace the lines of named recipes through the recipe steps (load, capture, leftover, line JSON) in a work folder.

    venv/bin/python tools/trace_lines.py URLS.txt WORK NAME
The steps of pipeline.records.one_part run in WORK, with a copy of input/masters (the capture writes into its masters
folder), so nothing of v0 is changed. Writes docs/results/trace-NAME.csv: per line the capture record (state, food,
master food, reason) and the leftover record, as the steps wrote them.
"""
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import records as rec

urls, work, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
if work.exists():
    shutil.rmtree(work)
part = work / "part-0"
part.mkdir(parents=True)
subprocess.run(["cp", "-cR", str(rec.MASTERS), str(work / "masters")], check=True)
rec.MASTERS = work / "masters"
shutil.copy(urls, part / "urls.txt")
rec.one_part(part, rec.MASTERS / "not-main/UNCLEAR.csv")

KEEP = ("state", "phrase", "food", "master_food", "classification", "no_food_reason", "reason", "pile", "rule",
        "candidates", "tie", "optional")


def records(folder):
    out = {}
    for f in folder.rglob("lines.jsonl"):
        for line in open(f, encoding="utf-8"):
            d = json.loads(line)
            out.setdefault(d.get("raw") or d.get("line") or "", []).append((f.parent.name, d))
    return out


cap, left = records(part / "capture"), records(part / "leftover")
db = rec.ro(part / "load/recipes.db")
rows = []
for url, ing in db.execute("SELECT url, ingredients FROM recipes"):
    for pos, ln in enumerate(json.loads(ing or "[]")):
        raw = ln.get("raw")
        for step, src in (("capture", cap), ("leftover", left)):
            for run, d in src.get(raw, [("", {})]):
                rows.append((url, pos, raw, step, run, *(json.dumps(d.get(k), ensure_ascii=False) if isinstance(d.get(k), (list, dict))
                                                         else d.get(k) for k in KEEP),
                             json.dumps({k: v for k, v in d.items() if k not in KEEP and k != "raw"}, ensure_ascii=False)[:2000]))
final = rec.ro(part / "load/recipes.db")
with open(ROOT / f"docs/results/trace-{name}.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("address", "line position", "printed line", "step", "step folder", *KEEP, "other keys"))
    w.writerows(rows)
    w.writerow(())
    w.writerow(("final line JSON after the steps",))
    for url, ing in final.execute("SELECT url, ingredients FROM recipes"):
        for pos, ln in enumerate(json.loads(ing or "[]")):
            w.writerow((url, pos, ln.get("raw"), "final", "", ln.get("line_state"), ln.get("phrase"), ln.get("food"),
                        ln.get("master_food"), ln.get("classification"), ln.get("no_food_reason")))
print(f"{len(rows)} rows -> docs/results/trace-{name}.csv")
