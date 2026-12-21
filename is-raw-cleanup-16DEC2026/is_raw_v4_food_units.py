"""is_raw v4, step 2: food review units. Read-only on reports/is-raw-review-16DEC2026/v4-scope.jsonl.

A produce line is a food with a VEGGIES, FRUIT or HERBS class. Its form comes from printed words (FORM) and the unit
(can, jar): canned, frozen, dried, pickled, juice, puree/sauce/paste, jam, powder, zest/peel, candied, stock, chips.
A line with a cooked-form word (COOKED_FORM) is counted apart and never raw.
Units for readers: one per distinct produce master_food on fresh-form lines (no FORM word, no cooked-form word), with
its classes, recipe count, most common printed foods, one example line and one example whole-count line.
Writes review-v4/food-units.csv, review-v4/form-counts.csv and review-v4/units/FV-<n>.txt (<= 150 KB each).
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v4_food_units.py
"""
import collections, csv, json, re, sys
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from is_raw_v4_words import alt, form_groups, words  # masters/helper-files/IS-RAW-WORDS.csv

H = Path(__file__).resolve().parent
ROOT = H.parent
OUT = H / "review-v4"
sys.path.insert(0, str(H))
from is_raw_v2_review_units import COOKED_FORM

PRODUCE = words("PRODUCE")
FORM = re.compile("(?i)" + "|".join(r"\b(?P<%s>%s)\b" % kv for kv in form_groups().items()))


def form_of(raw, food, unit):
    m = [k for mm in FORM.finditer(f"{raw} {food}") for k, v in mm.groupdict().items() if v]
    if unit in ("can", "jar"):
        m.append("canned")
    return sorted(set(m))


def produce_foods(line):
    return [f for f in line["foods"] if {c.split(":")[0] for c in f[2]} & PRODUCE]


def main():
    OUT.mkdir(exist_ok=True); (OUT / "units").mkdir(exist_ok=True)
    rec = collections.Counter(); foods = collections.defaultdict(collections.Counter)
    ex, exw, cls = {}, {}, collections.defaultdict(collections.Counter)
    forms = collections.Counter()
    for s in open(ROOT / "reports/is-raw-review-16DEC2026/v4-scope.jsonl"):
        r = json.loads(s); seen = set()
        for l in r["lines"]:
            for f in produce_foods(l)[:1]:
                if COOKED_FORM.search(l["raw"]):
                    forms["cooked-form word"] += 1; continue
                fm = form_of(l["raw"], f[0], l["unit"])
                if fm:
                    forms["+".join(fm)] += 1; continue
                forms["fresh"] += 1
                k = f[1].lower().strip() or f[0].lower().strip()
                foods[k][f[0].lower()] += 1
                for c in f[2]:
                    cls[k][c] += 1
                ex.setdefault(k, l["raw"])
                if not l["unit"] and l["qty"] not in (None, ""):
                    exw.setdefault(k, l["raw"])
                if k not in seen:
                    seen.add(k); rec[k] += 1
    rows = []
    for i, (k, n) in enumerate(rec.most_common()):
        rows.append([f"V{i}", k, ";".join(c for c, _ in cls[k].most_common(2)), n,
                     ";".join(f for f, _ in foods[k].most_common(4)), ex[k][:90], exw.get(k, "")[:90]])
    with open(OUT / "food-units.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["uid", "master_food", "classes", "recipes", "printed_foods", "example_line",
                                        "example_whole_count_line"]); w.writerows(rows)
    with open(OUT / "form-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["form", "produce_lines"]); w.writerows(forms.most_common())
    part, size, chunks = [], 0, []
    for r in rows:
        t = "|".join(str(x).replace("|", "/").replace("\n", " ") for x in r) + "\n"
        if size + len(t) > 150_000 and part:
            chunks.append(part); part, size = [], 0
        part.append(t); size += len(t)
    chunks.append(part)
    for i, p in enumerate(chunks, 1):
        (OUT / "units" / f"FV-{i}.txt").write_text("".join(p))
    print(f"food units {len(rows)}; chunks {len(chunks)}")
    for k, v in forms.most_common(25):
        print(v, k)


if __name__ == "__main__":
    sys.exit(main())
