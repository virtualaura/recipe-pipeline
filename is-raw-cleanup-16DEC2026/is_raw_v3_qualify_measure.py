"""is_raw by qualification (PO 16 Dec: "presence of raw items - like the master RAW.csv ... cooked chicken on a huge
bed of lettuce counts as is_raw = true ... qualify rather than disqualify"). Read-only on state/phase5.db.

Per English Stage 7 recipe:
  title_word   recipe name holds ceviche / tartare / crudo / carpaccio / poke / sashimi / gazpacho / crudites / slaw
  salad_title  recipe name holds "salad"
  cups_always  cup-equivalent of produce that is rarely cooked (lettuce, salad greens, arugula, watercress, cucumber,
               radish, sprouts, avocado, endive, radicchio, jicama), on lines with no cooked-form word
  cups_other   cup-equivalent of other VEGGIES/FRUIT on lines with no cooked-form word (not alliums, not produce that
               is always cooked, not dried / juice / puree / sauce / canned), counted only when the method has no
               cooking verb (is_raw basis is not "method: ...") or the line has a raw-cut word (shredded, julienned,
               spiralized, ribbons) or the title holds salad / slaw
  cups_total   cup-equivalent of all lines; share = (cups_always + cups_other) / cups_total
Cup-equivalents are rough volume weights: cup 1, tbsp 1/16, tsp 1/48, g/150, oz/5, lb 3, kg 6.7, ml/240, whole count 1.
Writes review-v3/qualify-signals.csv (per recipe) and review-v3/qualify-thresholds.csv (counts).
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v3_qualify_measure.py
"""
import collections, csv, json, re, sqlite3, sys
from fractions import Fraction
from pathlib import Path
H = Path(__file__).resolve().parent; OUT = H / "review-v3"; OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(H))
from is_raw_v2_review_units import COOKED_FORM

TITLE = re.compile(r"(?i)\b(ceviche|tartare|tartar|crudo|carpaccio|pok[eé]|sashimi|gazpacho|crudit[eé]s?|slaw|coleslaw)\b")
SALAD = re.compile(r"(?i)\bsalads?\b")
ALWAYS = re.compile(r"(?i)\b(lettuce|romaine|iceberg|arugula|rocket|watercress|cress|mesclun|spring mix|mixed greens|"
                    r"salad greens|salad leaves|baby greens|greens mix|cucumbers?|radish(es)?|(?<!brussels )sprouts|microgreens|"
                    r"avocados?|endive|radicchio|frisee|frisée|jicama|daikon)\b")
SKIP = re.compile(r"(?i)\b(onions?|shallots?|garlic|leeks?|scallions?|potato(es)?|sweet potato|yams?|eggplants?|aubergines?|"
                  r"squash|pumpkin|zucchini|courgettes?|mushrooms?|plantains?|cassava|okra|artichokes?|brussels|beets?|"
                  r"dried|juice|puree|purée|paste|sauce|canned|tinned|jam|jelly|preserves|frozen (?:spinach|peas|corn|"
                  r"broccoli|vegetables)|chips|powder|extract|zest|peel)\b")
RAWCUT = re.compile(r"(?i)\b(shredded|julienned?|spiralized|ribbons|matchsticks|thinly sliced|shaved)\b")
UNIT = {"cup": 1, "tbsp": 1 / 16, "tsp": 1 / 48, "g": 1 / 150, "oz": 1 / 5, "lb": 3, "kg": 6.7, "ml": 1 / 240,
        "l": 4.2, "head": 4, "bunch": 3, "handful": 1, "piece": 1, "can": 1.75, "package": 2, "slice": 0.1,
        "stalk": 0.5, "clove": 1 / 48, "pinch": 0, "sprig": 0, "stick": 0.5}
FR = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8"}


def qty(l):
    q = l.get("quantity_min") if l.get("quantity_min") not in (None, "") else l.get("quantity")
    if q in (None, ""):
        return None
    s = str(q)
    for a, b in FR.items():
        s = s.replace(a, " " + b)
    try:
        return float(sum(Fraction(x) for x in s.split()))
    except Exception:
        try:
            return float(re.findall(r"\d+(?:\.\d+)?", s)[0])
        except Exception:
            return None


def cups(l):
    q = qty(l)
    if q is None:
        return 0.0
    u = l.get("unit_standard") or ""
    return q * (UNIT.get(u, 0) if u else 1)


def main():
    con = sqlite3.connect(f"file:{H.parent / 'state/phase5.db'}?mode=ro", uri=True)
    rows = []
    q = ("select r.id, r.recipe_name, r.ingredients, json_extract(p.template_fields,'$.is_raw.basis') "
         "from recipes r join recipe_processing p on p.recipe_id=r.id where r.language='en' and r.lines_total is not null")
    for n, (rid, name, ing, basis) in enumerate(con.execute(q), 1):
        name = name or ""
        cooked_method = bool(basis) and str(basis).startswith("method:")
        title, salad = bool(TITLE.search(name)), bool(SALAD.search(name) or re.search(r"(?i)slaw", name))
        ca = co = tot = 0.0
        for l in json.loads(ing or "[]"):
            c = cups(l); tot += c
            raw = l.get("raw") or ""
            if COOKED_FORM.search(raw) or l.get("optional") or re.search(r"(?i)garnish", raw):
                continue
            for f in (l.get("foods") or [l]):
                fd = f"{f.get('food') or ''} {f.get('master_food') or ''}"
                cls = {x.split(":")[0] for x in (f.get("classification"), f.get("classification_2")) if x}
                if ALWAYS.search(fd):
                    ca += c; break
                if cls & {"VEGGIES", "FRUIT"} and not SKIP.search(fd) and \
                        (not cooked_method or RAWCUT.search(raw) or salad or title):
                    co += c; break
        rows.append([rid, name[:80], int(title), int(salad), int(cooked_method), round(ca, 2), round(co, 2),
                     round(tot, 2), round((ca + co) / tot, 3) if tot else 0])
        if n % 100000 == 0:
            print(f"{n} recipes", flush=True)
    with open(OUT / "qualify-signals.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "recipe_name", "title_word", "salad_title", "cooking_verb", "cups_always", "cups_other",
                    "cups_total", "raw_share"])
        w.writerows(rows)
    c = collections.Counter()
    for r in rows:
        t, s, cm, ca, co, tot, sh = r[2], r[3], r[4], r[5], r[6], r[7], r[8]
        c["english recipes"] += 1
        c["A title raw-dish word"] += t
        c["B always-raw produce >= 1 cup"] += ca >= 1
        c["C raw produce (always+other) >= 1 cup"] += ca + co >= 1
        c["C2 raw produce >= 2 cups"] += ca + co >= 2
        for th in (0.25, 0.4, 0.5):
            c[f"D raw share >= {th} and raw produce >= 1 cup"] += sh >= th and ca + co >= 1
        c["QUALIFIES: A or (C and share >= 0.25)"] += t or (ca + co >= 1 and sh >= 0.25)
        c["  of which method has a cooking verb"] += (t or (ca + co >= 1 and sh >= 0.25)) and cm
    with open(OUT / "qualify-thresholds.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "recipes"]); w.writerows(c.items())
    for k, v in c.items():
        print(k, v)


if __name__ == "__main__":
    sys.exit(main())
