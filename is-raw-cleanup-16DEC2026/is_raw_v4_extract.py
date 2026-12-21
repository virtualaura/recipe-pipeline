"""is_raw v4, step 1: extract every in-scope recipe. Read-only on state/phase5.db.

Scope: English Stage 7 recipes (language 'en', lines_total not NULL) holding no ALCOHOL or JUNK food in any
classification slot (PO 16 Dec: those recipes do not show in the main app, where is_raw matters).
Per recipe: id, name, url, domain, object_path, cooking-verb basis from check 1, and every ingredient line as
[raw, food, master_food, classes, unit_standard, quantity, optional]. One JSON object per line.
Writes reports/is-raw-review-16DEC2026/v4-scope.jsonl and is-raw-cleanup-16DEC2026/review-v4/scope-counts.csv.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v4_extract.py
"""
import csv, json, sqlite3, sys, time
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
from is_raw_v4_words import words  # masters/helper-files/IS-RAW-WORDS.csv
SKIP_CLASS = words("SKIP_CLASS")
ROOT = H.parent
OUT = H / "review-v4"
BIG = ROOT / "reports/is-raw-review-16DEC2026"


def classes(f):
    return [x for x in (f.get("classification"), f.get("classification_2"), f.get("classification_3")) if x]


def main():
    OUT.mkdir(exist_ok=True); BIG.mkdir(parents=True, exist_ok=True)
    t = time.time()
    con = sqlite3.connect(f"file:{ROOT / 'state/phase5.db'}?mode=ro", uri=True)
    q = ("select r.id, r.recipe_name, r.url, r.domain, r.ingredients, json_extract(p.page,'$.object_path'), "
         "json_extract(p.template_fields,'$.is_raw.basis') from recipes r join recipe_processing p on p.recipe_id=r.id "
         "where r.language='en' and r.lines_total is not null")
    n = aj = kept = 0
    with open(BIG / "v4-scope.jsonl", "w") as fh:
        for rid, name, url, dom, ing, path, basis in con.execute(q):
            n += 1
            lines = json.loads(ing or "[]")
            heads = {c.split(":")[0] for l in lines for f in (l.get("foods") or [l]) for c in classes(f)}
            if heads & SKIP_CLASS:
                aj += 1; continue
            out = []
            for l in lines:
                fs = l.get("foods") or [l]
                out.append({"raw": l.get("raw") or "", "foods": [[f.get("food") or "", f.get("master_food") or "",
                                                                  classes(f)] for f in fs],
                            "unit": l.get("unit_standard") or "",
                            "qty": l.get("quantity_min") if l.get("quantity_min") not in (None, "") else l.get("quantity"),
                            "optional": bool(l.get("optional"))})
            fh.write(json.dumps({"id": rid, "name": name or "", "url": url, "domain": dom, "path": path,
                                 "cook_basis": basis or "", "lines": out}) + "\n")
            kept += 1
            if n % 100000 == 0:
                print(f"extract: {n} read, {kept} in scope, {time.time() - t:.0f}s", flush=True)
    rows = [["english stage 7 recipes", n], ["hold an ALCOHOL or JUNK food (out of scope)", aj], ["in scope", kept]]
    with open(OUT / "scope-counts.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([["measure", "recipes"]] + rows)
    for r in rows:
        print(*r)


if __name__ == "__main__":
    sys.exit(main())
