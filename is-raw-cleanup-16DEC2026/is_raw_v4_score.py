"""is_raw v4, step 5: score every in-scope recipe. Read-only on the v4 jsonl files and the reader verdicts.

Per recipe:
  title    reader code of the recipe name (masters/helper-files/IS-RAW-TITLE-CODES.csv): R qualifies on its own; N and Q do not.
  produce  every line whose first produce food (VEGGIES / FRUIT / HERBS) has code (masters/helper-files/IS-RAW-FOOD-CODES.csv;
           X = excluded by the PO, e.g. avocado) R (or D, kept apart) on a fresh
           line (no FORM word, no cooked-form word, not optional, not garnish), weighed in cup-equivalents
           (UNIT; a whole count uses the reader's item size; head = item size when >= 1, else 0.25).
  status   from the method (is_raw_v4_heat.produce_status): cooked / raw / weak / absent. When the method heats
           nothing at all, every produce is raw. When it heats something, raw needs a serving / salad clause, a
           raw-by-nature food (RAW_NATURE) or a salad-type title (SALAD_TITLE); a produce named and never cooked
           without one of those is weak. A produce named with a cooking word in the title (TITLE_COOK) is cooked.
  cups     raw_cups (R, raw), weak_cups (R, weak), absent_cups (R, absent from a method that heats),
           d_cups (D, raw / weak / absent), total cups.
Result by variant (review-v4/score-variants.csv); the base rule: title R, or raw_cups >= 1 and raw_cups/total >= 0.25.
Writes reports/is-raw-review-16DEC2026/v4-score.csv (per recipe, too big for git) and review-v4/score-variants.csv. Prints progress.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v4_score.py
"""
import collections, csv, glob, json, re, sys, time
from fractions import Fraction
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parent
OUT = H / "review-v4"
BIG = ROOT / "reports/is-raw-review-16DEC2026"
sys.path.insert(0, str(H))
from is_raw_v2_review_units import COOKED_FORM
from is_raw_v4_food_units import FORM, form_of, PRODUCE
from is_raw_v4_heat import has_heat, produce_status, word_re
from is_raw_v4_title_units import RAW_TITLE
from is_raw_v4_words import HELPER, alt, cup_weights, words

UNIT, NOQTY = cup_weights()  # masters/helper-files/IS-RAW-CUP-WEIGHTS.csv
EGG_CLASS, HEAD_UNIT = words("EGG_CLASS"), words("HEAD_UNIT")
FR = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8"}
TITLE_COOK = re.compile(r"(?i)\b(" + alt("TITLE_COOK") + r")\b")
NOT_OTHER = words("NOT_OTHER")
# Produce that is eaten raw by nature: in a method that heats something, it counts as raw when named and not cooked,
# without a serving clause. Other produce needs a serving / salad clause or a salad-type title (SALAD_TITLE).
RAW_NATURE = re.compile(r"(?i)\b(" + alt("RAW_NATURE") + r")\b")
SALAD_TITLE = re.compile(r"(?i)\b(" + alt("SALAD_TITLE") + r")\b")
GARNISH = re.compile("(?i)" + alt("GARNISH"))


GENERIC = words("GENERIC")


def title_word(w):
    """A produce word in a recipe title; a hyphen may follow ("Tomato-Chipotle")."""
    stem = re.sub(r"(ies|es|s)$", "", w.lower())
    return re.compile(r"(?i)(?<![\w])" + re.escape(stem) + r"\w{0,3}(?![\w])")


def title_heads(food, r, master):
    """Every non-generic word (4+ letters) of the printed and master food: "romaine" in "small romaine lettuce"."""
    return {w for w in f"{food} {master}".lower().split() if len(w) > 3 and w not in GENERIC}


def qty(q):
    if q in (None, ""):
        return None
    s = str(q)
    for a, b in FR.items():
        s = s.replace(a, " " + b)
    try:
        return float(sum(Fraction(x) for x in s.split()))
    except Exception:
        m = re.findall(r"\d+(?:\.\d+)?", s)
        return float(m[0]) if m else None


def cups(line, item):
    q, u = qty(line["qty"]), line["unit"]
    if q is None:
        return NOQTY.get(u, 0)
    if not u:
        return q * item
    if u in HEAD_UNIT:
        return q * (item if item >= 1 else 0.25)
    return q * UNIT.get(u, 0)


def load_codes(pattern, key):
    """Food codes (master_food -> code, item) or title codes (lower-case recipe name -> code) from the master helper
    files IS-RAW-FOOD-CODES.csv / IS-RAW-TITLE-CODES.csv (PO 18 Dec: every is_raw list in master helper files).
    `pattern` is kept for the callers and not used."""
    f = HELPER + ("IS-RAW-FOOD-CODES.csv" if key == "food" else "IS-RAW-TITLE-CODES.csv")
    rows = csv.DictReader(open(f, encoding="utf-8"))
    if key == "food":
        return {r["master_food"]: r for r in rows}
    return {" ".join(r["recipe_name"].split()).lower(): r for r in rows}


def main():
    t = time.time()
    food = load_codes("FV-*.csv", "food")
    title = load_codes("TV-*.csv", "title")
    miss_f = sum(1 for v in food.values() if v is None); miss_t = sum(1 for v in title.values() if v is None)
    print(f"food codes {len(food) - miss_f}/{len(food)}, title codes {len(title) - miss_t}/{len(title)}", flush=True)
    methods = {}
    for s in open(BIG / "v4-methods.jsonl"):
        r = json.loads(s); methods[r["id"]] = r["method"]
    print(f"methods {len(methods)}", flush=True)
    rows = []
    for n, s in enumerate(open(BIG / "v4-scope.jsonl"), 1):
        r = json.loads(s)
        name = " ".join(r["name"].split())
        tc = (title.get(name.lower()) or {}).get("code", "") if RAW_TITLE.search(name) else ""
        meth = methods.get(r["id"])
        heat = has_heat(meth or "")
        tot, prod, prod_master = 0.0, [], {}
        for l in r["lines"]:
            pf = [f for f in l["foods"] if {c.split(":")[0] for c in f[2]} & PRODUCE]
            fc = food.get((pf[0][1].lower().strip() or pf[0][0].lower().strip())) if pf else None
            item = float(fc["item"]) if fc and fc.get("item") else 1.0
            if not pf and any(c.split(":")[0] in EGG_CLASS for f in l["foods"] for c in f[2]):
                item = 0.25
            c = cups(l, item); tot += c
            if not pf or not fc or COOKED_FORM.search(l["raw"]) or l["optional"] or GARNISH.search(l["raw"]) or \
                    form_of(l["raw"], pf[0][0], l["unit"]):
                continue
            if fc["code"] not in ("R", "D"):
                continue
            heads = {w for w in (pf[0][0].split()[-1:] + pf[0][1].split()[-1:]) if len(w) > 2}
            prod.append([pf[0][0], fc["code"], heads, c, any(k.startswith("HERBS") for k in pf[0][2])])
            prod_master[pf[0][0]] = pf[0][1]
        status = {}
        if meth and heat:
            ph = {h for p in prod for h in p[2]}
            oth = {w for l in r["lines"] for f in l["foods"] for w in (f[0].split()[-1:] + f[1].split()[-1:])
                   if len(w) > 2 and w.lower() not in NOT_OTHER} - ph
            status = produce_status(meth, sorted(ph), sorted(oth))
        b = {k: 0.0 for k in ("B", "C", "D", "S", "E", "absent", "dfood", "nomethod")}; ev = []
        bh = {k: 0.0 for k in b}  # herb cups per tier (HERBS class), so a rule can leave herbs out
        tcook = TITLE_COOK.search(name)
        salad_title = bool(SALAD_TITLE.search(name))
        for f, code, heads, c, herb in prod:
            nature = bool(RAW_NATURE.search(f))
            if tcook and any(title_word(h).search(name) for h in heads | title_heads(f, r, prod_master.get(f, ""))):
                st, e = "cooked", "cooking word and produce in title"
            elif not meth:
                st, e = "no-method", ""
            elif not heat:
                st, e = "raw", "method heats nothing"
            else:
                sts = [status.get(h, ("absent", "")) for h in heads]
                st, e = next((x for x in sts if x[0] == "cooked"), None) or next((x for x in sts if x[0] == "raw"), None) \
                    or next((x for x in sts if x[0] == "weak"), None) or ("absent", "")
            if st == "cooked":
                tier = "-"
            elif code == "D":
                tier = "dfood"
            elif st == "no-method":
                tier = "nomethod"
            elif st == "absent" and nature:
                tier = "C"  # lettuce-type produce a heated method never mentions is not cooked (PO 18 Dec)
            elif st == "absent":
                tier = "absent"
            elif not heat:
                tier = "B"
            elif nature:
                tier = "C"
            elif st == "raw":
                tier = "D"
            elif salad_title:
                tier = "S"
            else:
                tier = "E"
            if tier != "-":
                b[tier] += c
                if herb:
                    bh[tier] += c
            ev.append(f"{f}|{code}|{st}|{tier}|{round(c, 2)}|{e[:120]}")
        row = {"id": r["id"], "recipe_name": name[:90], "url": r["url"], "title_code": tc,
               "method": "none" if not meth else ("heat" if heat else "no heat"), "cups_total": round(tot, 2)}
        row.update({f"cups_{k}": round(v, 2) for k, v in b.items()})
        row.update({f"herb_{k}": round(v, 2) for k, v in bh.items()})
        row["tier"] = decide_tier(row)
        row["produce"] = " ## ".join(ev)
        rows.append(row)
        if n % 50000 == 0:
            print(f"score: {n}, {time.time() - t:.0f}s", flush=True)
    with open(BIG / "v4-score.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    var = collections.Counter()
    for x in rows:
        for mc in (0.5, 1, 2):
            for sh in (0.15, 0.25, 0.4):
                for ts in TIER_SETS:
                    var[(mc, sh, ts)] += qualifies(x, ts, mc, sh)
    with open(OUT / "score-variants.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["min_cups", "min_share", "tiers_counted", "recipes_is_raw_true"])
        for k in sorted(var):
            w.writerow([*k, var[k]])
    tiers = collections.Counter(x["tier"] for x in rows)
    with open(OUT / "score-tiers.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["deciding_tier_at_1_cup_25pct", "recipes"]); w.writerows(sorted(tiers.items()))
    print(dict(collections.Counter(x["method"] for x in rows)), dict(tiers), f"{time.time() - t:.0f}s")


# Tier sets offered to the PO: A title R; B method heats nothing; C raw-by-nature produce in a method that heats;
# D other produce in a serving / salad clause; S other produce named, salad-type title; E other produce named only;
# absent = produce not named in a method that heats; dfood = foods coded D (fresh, canned or frozen unknown).
ORDER = ["B", "C", "D", "S", "E", "absent", "dfood"]
TIER_SETS = tuple("+".join(["A"] + ORDER[:i]) for i in range(1, len(ORDER) + 1))


def qualifies(x, ts, mc=1, sh=0.25):
    keys = ts.split("+")
    if "A" in keys and x["title_code"] == "R":
        return True
    v = sum(x[f"cups_{k}"] for k in keys if k != "A")
    return v >= mc and v / (x["cups_total"] or 1e9) >= sh


def decide_tier(x):
    """The tier whose addition (in ORDER) first makes the recipe qualify at 1 cup / 25%; A for a title R."""
    if x["title_code"] == "R":
        return "A"
    for ts in TIER_SETS:
        if qualifies(x, ts):
            return ts.split("+")[-1]
    return "none"


if __name__ == "__main__":
    sys.exit(main())
