"""is_raw full review, step 2 (16 Dec 2026). Read-only. Code-exact passes over every in-scope recipe, so that reading is
spent only on what code cannot decide.

Inputs: reports/is-raw-review-16DEC2026/recipes-for-review.jsonl (step 1), state/phase5.db (Stage 7 lines).
Outputs (is-raw-cleanup-16DEC2026/review/):
  method-gate.csv          per recipe: method_state (method / boilerplate / no-instruction / empty / error),
                           check1_now (COOK_WORD on the re-read method), extra_heat (heat words not in COOK_WORD)
  foods-to-decide.csv      distinct food (lowercase) with master_food, classes, recipes, one printed example line
  lines-cooked-word.csv    distinct printed lines holding a cooked-form word, with recipes
  units-summary.csv        counts

    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v2_review_units.py
"""
import collections, csv, json, re, sqlite3, sys
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from is_raw_v4_words import alt  # masters/helper-files/IS-RAW-WORDS.csv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from phase4.extract_all import COOK_WORD          # check 1's word list, unchanged

OUT = HERE / "review"
JSONL = ROOT / "reports/is-raw-review-16DEC2026/recipes-for-review.jsonl"
# Site text measured on 16 Dec as the most repeated method openings that hold no recipe step.
BOILERPLATE = re.compile(r"(?i)thermomix tm7 \. book a free demo|scan the barcode, log the meal|click here for full "
                         r"directions|gift of health is a non-profit|print recipe share on social|perfect blend scale|"
                         r"save tonight\. plan the rest of your week|florida.s natural orange|daily value \(dv\) tells you|"
                         r"must be logged in to post|theme: airi by athemes|email address will not be published|"
                         r"view this post on instagram|taxes? included|no directions were included|lorem ipsum")
INSTRUCTION = re.compile(r"(?i)(?<![\w-])(mix|combine|blend|whisk|stir|add|place|pour|toss|chop|slice|dice|mince|"
                         r"serve|refrigerate|chill|freeze|spread|top|layer|arrange|fold|beat|mash|puree|purée|shake|"
                         r"muddle|squeeze|drizzle|garnish|marinate|soak|pulse|process|grate|peel|cut|season|dress|"
                         r"put|fill|roll|press|store|let|leave|set|transfer|scoop|sprinkle|coat|rub|cover|drain|rinse|"
                         r"wash|halve|juice|zest|crush|grind|pound|massage|assemble|enjoy|eat|drink|use)\w*")
EXTRA_HEAT = re.compile(r"(?i)(?<![\w-])(ovens?|warm(?:s|ed|ing)?|dehydrat\w*|char(?:s|red|ring)?|stove ?top|"
                        r"skillets?|saucepans?|hot water|boiling|griddle|barbecue|bbq|torch\w*|flamb\w*|"
                        r"thermomix|varoma|°[cf]|degrees)(?![\w-])")
COOKED_FORM = re.compile(r"(?i)(?<![\w-])(" + alt("COOKED_FORM") + r")(?![\w-])")


def tops(f):
    return [c for c in (f.get("classification"), f.get("classification_2"), f.get("classification_3")) if c]


def main():
    OUT.mkdir(exist_ok=True)
    summ = collections.Counter()
    with open(OUT / "method-gate.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["id", "method_state", "check1_now", "extra_heat", "method_chars"])
        for l in open(JSONL):
            r = json.loads(l); m = r["method_text"]
            if r["method_source"].startswith("error"):
                st = "error"
            elif not m.strip():
                st = "empty"
            elif BOILERPLATE.search(m) and len(BOILERPLATE.sub("", m).strip()) < 80:
                st = "boilerplate"
            elif not INSTRUCTION.search(m):
                st = "no-instruction"
            else:
                st = "method"
            c1 = " ".join(sorted({x.lower() for x in COOK_WORD.findall(m)}))
            ex = " ".join(sorted({x.lower() for x in EXTRA_HEAT.findall(m)}))
            summ["method_state " + st] += 1
            summ["check1_now finds a cooking word"] += bool(c1)
            summ["extra heat word (method_state method, check1_now empty)"] += bool(ex) and not c1 and st == "method"
            w.writerow([r["id"], st, c1, ex, len(m)])
    con = sqlite3.connect(f"file:{ROOT / 'state/phase5.db'}?mode=ro", uri=True)
    ids = {json.loads(l)["id"] for l in open(JSONL)}
    foods, lines = {}, collections.Counter()
    for rid, ing in con.execute("select id, ingredients from recipes where language='en' and is_raw is null "
                                "and lines_total is not null"):
        if rid not in ids:
            continue
        seen_f, seen_l = set(), set()
        for ln in json.loads(ing or "[]"):
            raw = (ln.get("raw") or "").strip()
            if COOKED_FORM.search(raw) and raw.lower() not in seen_l:
                seen_l.add(raw.lower()); lines[raw.lower()] += 1
            for f in (ln.get("foods") or [ln]):
                k = (f.get("food") or "").strip().lower()
                if not k:
                    continue
                e = foods.setdefault(k, {"master_food": f.get("master_food") or "", "classes": " | ".join(tops(f)),
                                         "recipes": 0, "example": raw})
                if k not in seen_f:
                    seen_f.add(k); e["recipes"] += 1
    with open(OUT / "foods-to-decide.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["food", "master_food", "classes", "recipes", "example_line"])
        for k, e in sorted(foods.items(), key=lambda x: -x[1]["recipes"]):
            w.writerow([k, e["master_food"], e["classes"], e["recipes"], e["example"][:160]])
    with open(OUT / "lines-cooked-word.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["printed_line", "recipes"])
        w.writerows(lines.most_common())
    summ["distinct foods"] = len(foods)
    summ["distinct printed lines with a cooked-form word"] = len(lines)
    with open(OUT / "units-summary.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "count"]); w.writerows(summ.items())
    for k, v in summ.items():
        print(k, v)


if __name__ == "__main__":
    sys.exit(main())
