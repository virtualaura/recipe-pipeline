"""The sites with at least one cut-off amount, from docs/results/cut-amounts.csv (tools/cut_amounts.py). Read-only.
    venv/bin/python tools/cut_amounts_sites.py"""
import csv
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "docs/results"
C = "recipes with a cut amount"
rows = sorted((r for r in csv.DictReader(open(R / "cut-amounts.csv")) if r["site"] != "ALL" and int(r[C])), key=lambda r: -int(r[C]))
total, run = sum(int(r[C]) for r in rows), 0
with open(R / "cut-amounts-sites.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["site", "recipes with a cut amount", "of these ready to push", "recipes of the site", "lines with a cut amount",
                "share of all affected recipes, running total %", "example address", "example line as stored"])
    for r in rows:
        run += int(r[C])
        w.writerow([r["site"], r[C], r["of these ready to push"], r["recipes"], r["lines with a cut amount"], round(100 * run / total, 1),
                    r["example address"], r["example line"]])
print(len(rows), "sites,", total, "recipes")
