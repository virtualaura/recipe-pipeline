"""Raw flag of the recipes in one database: is the dish raw. Writes recipes.is_raw of that database.

    python -m recipes.raw_flag --db DB --work DIR [--methods JSONL] [--workers N]

Input: the English recipes with written lines. Method text: read again from the saved page (method_for): template method,
else JSON-LD, else page text. Values: true '1', false '0', null empty. The first that applies decides (step):
  1 false  a food of a SKIP_CLASS class (ALCOHOL, JUNK) on any line; the recipe is not scored
  2 true   raw-dish title (title code R, or the title head ends in salsa) or smoothie title
  3 null   dressing, dip, sauce ... (title head ends in NOT_DISH_TITLE), unless its raw produce is >= 1.5 cups and >= 50%
           of its cups (PO 18 Dec)
  4 false  cooked main: COOKED_MAIN_CLASS lines (pasta, grains, rice, beans, lentils, potatoes, meat, eggs, cheese,
           preserved fish) weigh >= 1 cup and >= the raw produce cups of step 5 (PO 17 Dec)
  5 true   raw produce >= 1.5 cups and >= 25% of the recipe's cups: tiers B + C + S of score_recipe
  6 false  everything else

A saved page file that cannot be read stops the run. A recipe without a row in phase4.db `page` has no method text; it is
printed. Lists, all in input/masters/helper-files/: IS-RAW-WORDS.csv, IS-RAW-FOOD-CODES.csv, IS-RAW-TITLE-CODES.csv,
IS-RAW-CUP-WEIGHTS.csv. Written into DIR: scope.jsonl (recipes to score), methods.jsonl (method texts), score.csv.
Tests: tests/test_recipes_raw_flag.py. Until 28 December 2026: pipeline/raw_flag.py with the files of
is-raw-cleanup-16DEC2026/ and is-raw-cleanup-24NOV2026/.
"""
import argparse
import collections
import csv
import functools
import gzip
import json
import re
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = str(ROOT) + "/input/masters/helper-files/"
VALUE = {"true": "1", "false": "0", "null": None}


# ---------- word lists ----------
# IS-RAW-WORDS.csv: list, word, pattern, language, note (PO 17 Dec: every word in master helper CSVs, not in scripts). File
# order is match order. `pattern` is the regex form of the word; this file keeps only regex syntax and joins a list with alt().
# IS-RAW-CUP-WEIGHTS.csv: unit, cups (fraction), cups_when_no_quantity.
@functools.lru_cache(None)
def _rows():
    with open(HELPER + "IS-RAW-WORDS.csv", encoding="utf-8", newline="") as fh:
        return tuple(csv.DictReader(fh))


def items(name):
    out = [r["pattern"] for r in _rows() if r["list"] == name]
    if not out:
        raise KeyError(f"IS-RAW-WORDS.csv has no list {name}")
    return out


def alt(name):
    return "|".join(items(name))


def words(name):
    return set(items(name))


def form_groups():
    """FORM kinds in file order: {kind: alternation}."""
    g = {}
    for r in _rows():
        if r["list"] == "FORM":
            g.setdefault(re.search(r"; kind (\w+)$", r["note"]).group(1), []).append(r["pattern"])
    return {k: "|".join(v) for k, v in g.items()}


@functools.lru_cache(None)
def cup_weights():
    """(UNIT, NOQTY): cups per unit, and cups for a unit with no quantity."""
    unit, noqty = {}, {}
    with open(HELPER + "IS-RAW-CUP-WEIGHTS.csv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            c = float(Fraction(r["cups"]))
            unit[r["unit"]] = int(c) if c == int(c) and "/" not in r["cups"] and "." not in r["cups"] else c
            if r["cups_when_no_quantity"]:
                noqty[r["unit"]] = int(r["cups_when_no_quantity"])
    return unit, noqty


SKIP_CLASS = words("SKIP_CLASS")


def classes(f):
    return [x for x in (f.get("classification"), f.get("classification_2"), f.get("classification_3")) if x]


# ---------- does the method heat a given produce? ----------
# Status of a produce name (produce_status): cooked = named in a clause that heats it, put in a hot vessel, added while a pan
# is on the heat, or cooked by a later step for the whole mixture; raw = never cooked and at least once in a serving or salad
# clause; weak = named, never cooked, no such clause; absent = not named. Named both ways = cooked.
COOK_VERB = re.compile(r"(?i)(?<![\w-])(" + alt("COOK_VERB") + r")(?![\w-])")
UNTIL_COOKED = re.compile(r"(?i)\b(" + alt("UNTIL_LEAD") + r")\b.{0,40}\b(" + alt("UNTIL_RESULT") + r")\b|"
                          r"\b\d+\s*(?:-\s*\d+\s*)?" + alt("MINUTES") + r"\b")
HOT_VESSEL = re.compile(r"(?i)\b(?:" + alt("VESSEL_LEAD") + r")\s+(?:" + alt("VESSEL_ARTICLE") + r")?\s*(?:"
                        + alt("VESSEL_SIZE") + r"|-)*(?:" + alt("VESSEL") + r")\b")
RESET = re.compile(r"(?i)\b(" + alt("RESET") + r")\b")
OTHER_COOKING = re.compile(r"(?i)\b(" + alt("OTHER_COOKING") + r")\b")
NEW_CONTEXT = re.compile(r"(?i)^(?:" + alt("NEWCTX_LEAD") + ")?" + alt("NEWCTX_IN") + " (?:" + alt("NEWCTX_ARTICLE")
                         + r")\b")
RAW_LOCK = re.compile(r"(?i)\b(" + alt("RAW_LOCK") + r")\b")
# Seasoning pepper is not the produce pepper: removed from the method before produce names are matched.
SEASONING = re.compile(r"(?i)\b(" + alt("SEASONING") + r")\b")
# A cooked-form word, or a cooked dish word, just before the produce name: "roasted asparagus", "mashed cauliflower".
COOKED_BEFORE = r"(?i)\b(" + alt("COOKED_BEFORE") + r")\s+(?:\w+\s+)?"
ADD_IN = re.compile(r"(?i)\b(" + alt("ADD_IN") + r")\b")
_THEN, _AND_THEN = items("SPLIT_THEN")
SPLIT = re.compile(r"(?<=[.!?;:\n])\s+|\s(?=\d{1,2}[.)]\s)|,\s*" + _THEN + r"\b|\b" + _THEN + r"\b|\b" + _AND_THEN + r"\b")
SUB = re.compile(r"[,()]")


def word_re(w):  # ‼️ REMOVE IN v1 (#687): cuts plural endings; the masters hold both forms (PO 28 Dec)
    stem = re.sub(r"(ies|es|s)$", "", w.lower())
    return re.compile(r"(?i)(?<![\w-])" + re.escape(stem) + r"\w{0,3}(?![\w-])")


def has_heat(method):
    return bool(COOK_VERB.search(method) or HOT_VESSEL.search(method))


def clauses(method):
    """[(sentence index, clause text)] in order; seasoning pepper removed."""
    out = []
    method = SEASONING.sub("seasoning", method or "")
    for i, s in enumerate(x for x in SPLIT.split(method) if x and x.strip()):
        for c in SUB.split(s):
            if c.strip():
                out.append((i, " ".join(c.split())))
    return out


def produce_status(method, heads, others=()):
    """heads: produce name words to decide; others: name words of the recipe's other foods (meat, pasta, flour...).

    pending = produce named since the last change of context (a RESET clause, or a cooking clause that names a food).
    A cooking clause that names no food at all ("Bake 25 minutes", "Bring to a boil") or a clause that puts something in
    a heat vessel cooks every pending produce (mixture rule)."""
    cl = clauses(method)
    res = {h: ("absent", "") for h in heads}
    pats = {h: word_re(h) for h in heads}
    cpats = {h: re.compile(COOKED_BEFORE + word_re(h).pattern.replace("(?i)", "")) for h in heads}
    opats = [word_re(o) for o in others if o not in heads]
    hot, pending = False, []
    lock_si, sent_named = -1, []

    def cook(h, why, c):
        res[h] = ("cooked", f"{why}: {c[:150]}")

    for k, (si, c) in enumerate(cl):
        cooking = bool(COOK_VERB.search(c)) and not OTHER_COOKING.search(c)
        reset = bool(RESET.search(c))
        vessel = bool(HOT_VESSEL.search(c))
        named = [h for h in heads if pats[h].search(c)]
        other_named = any(p.search(c) for p in opats)
        start_ctx = bool(NEW_CONTEXT.match(c.strip()))
        if (reset and not cooking) or start_ctx:
            hot = hot and not reset
            pending = []
            if start_ctx and not cooking:
                vessel = False
        if not sent_named or sent_named[0] != si:
            sent_named = [si]
        lock = bool(RAW_LOCK.search(c)) and not cooking and not vessel
        if lock:
            lock_si = si
        elif lock_si == si and not cooking and not vessel:
            lock = True
        if cooking and not reset:
            for h in sent_named[1:]:
                if res[h][0] != "cooked":
                    cook(h, "cooking verb later in the same sentence", c)
        sent_named += named
        for h in named:
            if cooking or (UNTIL_COOKED.search(c) and not reset):
                cook(h, "cooking verb or cooked result in clause", c)
            elif cpats[h].search(c):
                cook(h, "cooked-form word before the name", c)
            elif vessel:
                cook(h, "put in a heat vessel", c)
            elif hot and not reset and ADD_IN.search(c):
                cook(h, "added while the pan is on the heat", c)
            elif lock:
                res[h] = ("raw", f"serving or salad clause: {c[:150]}")
            elif res[h][0] == "absent":
                res[h] = ("weak", c[:150])
            if res[h][0] != "cooked" and h not in pending:
                pending.append(h)
        if (cooking and not named and not other_named) or (vessel and not named):
            for h in pending:
                if res[h][0] != "cooked":
                    cook(h, "a later step cooks the mixture", c)
            pending = []
        elif cooking and other_named and not named:
            pending = []
        if cooking or (vessel and COOK_VERB.search(c)):
            hot = True
    return res


# ---------- weight and form of a line ----------
PRODUCE = words("PRODUCE")
FORM = re.compile("(?i)" + "|".join(r"\b(?P<%s>%s)\b" % kv for kv in form_groups().items()))
COOKED_FORM = re.compile(r"(?i)(?<![\w-])(" + alt("COOKED_FORM") + r")(?![\w-])")
UNIT, NOQTY = cup_weights()  # masters/helper-files/IS-RAW-CUP-WEIGHTS.csv
EGG_CLASS, HEAD_UNIT = words("EGG_CLASS"), words("HEAD_UNIT")
FR = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8"}


def form_of(raw, food, unit):
    m = [k for mm in FORM.finditer(f"{raw} {food}") for k, v in mm.groupdict().items() if v]
    if unit in ("can", "jar"):
        m.append("canned")
    return sorted(set(m))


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


# ---------- titles ----------
RAW_TITLE = re.compile(r"(?i)\b(" + alt("RAW_TITLE") + r")\b")
TITLE_COOK = re.compile(r"(?i)\b(" + alt("TITLE_COOK") + r")\b")
SALAD_TITLE = re.compile(r"(?i)\b(" + alt("SALAD_TITLE") + r")\b")
GENERIC = words("GENERIC")
NOT_DISH = re.compile(r"(?i)\b(" + alt("NOT_DISH_TITLE") + r")\W*$")
SMOOTHIE = re.compile(r"(?i)\b(" + alt("SMOOTHIE_TITLE") + r")\b")
RAW_END = re.compile(r"(?i)\b(" + alt("RAW_DISH_TITLE_END") + r")\W*$")
HEAD_CUT = re.compile(r"(?i)\s+(?:" + alt("TITLE_HEAD_CUT") + r")\s+|\s*[(\[:|]|\s+[-\u2013\u2014]\s+")
HEAD_TAIL = re.compile(r"(?i)(?:\s+(?:" + alt("TITLE_HEAD_TAIL") + r"))+\W*$")


def title_head(name):
    """The dish named by the title: text before ' with ' / ' for ' / a bracket / a colon / a spaced dash, with a
    trailing 'recipe' (and similar) dropped. NOT_DISH_TITLE, DRINK_TITLE and RAW_DISH_TITLE_END match its last word."""
    return HEAD_TAIL.sub("", HEAD_CUT.split(" ".join(name.split()))[0]).strip()


def title_word(w):  # ‼️ REMOVE IN v1 (#687): cuts plural endings; the masters hold both forms (PO 28 Dec)
    """A produce word in a recipe title; a hyphen may follow ("Tomato-Chipotle")."""
    stem = re.sub(r"(ies|es|s)$", "", w.lower())
    return re.compile(r"(?i)(?<![\w])" + re.escape(stem) + r"\w{0,3}(?![\w])")


def title_heads(food, r, master):
    """Every non-generic word (4+ letters) of the printed and master food: "romaine" in "small romaine lettuce"."""
    return {w for w in f"{food} {master}".lower().split() if len(w) > 3 and w not in GENERIC}


# ---------- score of one recipe ----------
NOT_OTHER = words("NOT_OTHER")
# Produce that is eaten raw by nature: in a method that heats something, it counts as raw when named and not cooked,
# without a serving clause. Other produce needs a serving / salad clause or a salad-type title (SALAD_TITLE).
RAW_NATURE = re.compile(r"(?i)\b(" + alt("RAW_NATURE") + r")\b")
GARNISH = re.compile("(?i)" + alt("GARNISH"))
ORDER = ["B", "C", "D", "S", "E", "absent", "dfood"]
TIER_SETS = tuple("+".join(["A"] + ORDER[:i]) for i in range(1, len(ORDER) + 1))


def load_codes(key):
    """Food codes (master_food -> code, item) or title codes (lower-case recipe name -> code) from the master helper
    files IS-RAW-FOOD-CODES.csv / IS-RAW-TITLE-CODES.csv (PO 18 Dec: every is_raw list in master helper files)."""
    f = HELPER + ("IS-RAW-FOOD-CODES.csv" if key == "food" else "IS-RAW-TITLE-CODES.csv")
    rows = csv.DictReader(open(f, encoding="utf-8"))
    if key == "food":
        return {r["master_food"]: r for r in rows}
    return {" ".join(r["recipe_name"].split()).lower(): r for r in rows}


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


def score_recipe(r, meth, food, title):
    """The score row of one recipe. `r`: a scope row; `meth`: its method text; `food`, `title`: load_codes.
    Every line whose first produce food has code R (or D, kept apart) counts when it is fresh: no FORM word, no cooked-form
    word, not optional, not garnish. Tiers: B the method heats nothing; C raw-by-nature produce in a method that heats, not
    cooked; D other produce in a serving / salad clause; S other produce named, salad-type title; E other produce named
    only; absent = not named in a method that heats; dfood = foods coded D; nomethod = no method text."""
    name = " ".join(r["name"].split())
    tc = (title.get(name.lower()) or {}).get("code", "") if RAW_TITLE.search(name) else ""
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
    return row


# ---------- the decision ----------
MAIN = tuple(items("COOKED_MAIN_CLASS"))
PRESERVED = re.compile(r"(?i)\b(" + alt("PRESERVED_FISH") + r")\b")
TIERS, MIN_CUPS, MIN_SHARE, NOT_DISH_SHARE = "B+C+S", 1.5, 0.25, 0.50


def first_classes(l):
    return [k for f in l["foods"][:1] for k in f[2]]


def main_cups(r):
    c = 0.0
    for l in r["lines"]:
        cl = first_classes(l)
        if not cl or l["optional"]:
            continue
        if cl[0].startswith(MAIN) or (cl[0].startswith("FISH&SEAFOOD") and PRESERVED.search(l["raw"])):
            c += cups(l, 0.5)
    return c


def step(r, x):
    name = " ".join(r["name"].split())
    if x["title_code"] == "R" or RAW_END.search(title_head(name)) or SMOOTHIE.search(name):
        return "2 true: raw-dish or smoothie title"
    raw = sum(x[f"cups_{t}"] for t in TIERS.split("+"))
    share = raw / (x["cups_total"] or 1e9)
    if NOT_DISH.search(title_head(name)) and not (raw >= MIN_CUPS and share >= NOT_DISH_SHARE):
        return "3 null: dressing, dip, sauce ..."
    mc = main_cups(r)
    if mc >= 1 and mc >= raw:
        return "4 false: cooked main"
    if raw >= MIN_CUPS and share >= MIN_SHARE:
        return "5 true: raw produce bulk"
    return "6 false: no raw produce bulk"


# ---------- method text of a saved page ----------
_P4 = None


def p4():
    global _P4
    if _P4 is None:
        _P4 = sqlite3.connect(f"file:{ROOT / 'state/phase4.db'}?immutable=1", uri=True)
        _P4.row_factory = sqlite3.Row
    return _P4


def method_of(page, rec, raw):
    """checks.run() method selection, unchanged."""
    import checks as ck
    rows = rec['fields']['ingredients']
    texts = [r['text'] for r in rows]
    lines = ck.page_text(raw)
    start = ck.end_check(texts, lines)[2] if texts else None
    if texts and all(r.get('source') == 'jsonld' for r in rows):
        start = None
    method, source = rec.get('method_text') or '', 'template'
    if not method:
        method, source = ck.ld_method(page), 'jsonld'
    if not method:
        method, source = (ck.text_method(lines, start), 'page_text') if start is not None else ('', 'none')
    return ck.NON_FOOD.sub(' ', method), source


def method_for(url, path, domain):
    if str(ROOT / "phase4/cc-templates") not in sys.path:
        sys.path[:0] = [str(ROOT / "phase4/cc-templates"), str(ROOT)]
    import apply as ap
    import domain_run as dr
    store = {"raw": "rgd", "verify": "srp", "new": "new"}.get((path or "").split("/")[0])
    r = p4().execute("SELECT * FROM page WHERE url=? AND store=?", (url, store)).fetchone() or \
        p4().execute("SELECT * FROM page WHERE domain IN (?,?) AND object_path=?", (domain, "www." + domain, path)).fetchone()
    if r is None:
        return "", "page row not found"
    page = dict(r)
    page.update(path=str((ROOT / "mirror" / page["object_path"]).resolve()), split="full", stored={}, stored_rows=[],
                html_sha256=None)
    page["ingredient_evidence"] = [{"stored_n": 0}]
    rec = ap.apply(page, json.load(open(dr.template_for(domain))))
    raw = gzip.open(page["path"]).read().decode("utf-8", "replace")
    return method_of(page, rec, raw)


def methods(items):
    out = []
    for rid, url, path, dom in items:
        try:
            m, src = method_for(url, path, dom)
        except Exception as e:
            m, src = "", f"error: {type(e).__name__}"
        out.append({"id": rid, "src": src, "method": m})
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--db", required=True)
    a.add_argument("--work", required=True, type=Path)
    a.add_argument("--methods", help="jsonl of {id, src, method} read earlier; ids in it are not read again")
    a.add_argument("--workers", type=int, default=2)
    a = a.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(a.db)
    value, todo = {}, []
    with open(a.work / "scope.jsonl", "w") as fh:
        for rid, name, url, dom, ing, path in con.execute(
                "SELECT r.id, r.recipe_name, r.url, r.domain, r.ingredients, json_extract(p.page, '$.object_path') "
                "FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id "
                "WHERE r.language = 'en' AND r.lines_total IS NOT NULL"):
            lines = json.loads(ing or "[]")
            foods = [l.get("foods") or [l] for l in lines]
            if {c.split(":")[0] for fs in foods for f in fs for c in classes(f)} & SKIP_CLASS:
                value[rid] = "0"
                continue
            fh.write(json.dumps({"id": rid, "name": name or "", "url": url, "domain": dom, "path": path, "cook_basis": "", "lines": [
                {"raw": l.get("raw") or "", "foods": [[f.get("food") or "", f.get("master_food") or "", classes(f)] for f in fs],
                 "unit": l.get("unit_standard") or "", "optional": bool(l.get("optional")),
                 "qty": l.get("quantity_min") if l.get("quantity_min") not in (None, "") else l.get("quantity")}
                for l, fs in zip(lines, foods)]}) + "\n")
            todo.append((rid, url, path, dom))
    known = {}
    if a.methods:
        want = {t[0] for t in todo}
        for s in open(a.methods):
            r = json.loads(s)
            if r["id"] in want:
                known[r["id"]] = r
    rest = sorted((t for t in todo if t[0] not in known), key=lambda t: t[3])
    if rest:
        with ProcessPoolExecutor(a.workers) as pool:
            for got in pool.map(methods, [rest[i:i + 100] for i in range(0, len(rest), 100)]):
                known.update({r["id"]: r for r in got})
    no_row = [r["id"] for r in known.values() if r["src"] == "page row not found"]
    if no_row:                               # as v15: read as no method text, but named
        print(f"raw flag: {len(no_row)} recipes without a row in phase4.db page, no method text: {' '.join(no_row[:20])}")
    unread = [r for r in known.values() if r["id"] not in no_row and ("FileNotFound" in r["src"] or "not found" in r["src"])]
    if unread:                               # an unread page would silently become "not raw"
        sys.exit(f"raw flag: {len(unread)} saved pages could not be read, first {unread[0]['id']} ({unread[0]['src']})")
    with open(a.work / "methods.jsonl", "w") as fh:
        for r in known.values():
            fh.write(json.dumps(r) + "\n")
    if todo:
        food, title, w = load_codes("food"), load_codes("title"), None
        with open(a.work / "score.csv", "w", newline="") as out:
            for s in open(a.work / "scope.jsonl"):
                r = json.loads(s)
                row = score_recipe(r, known.get(r["id"], {}).get("method"), food, title)
                if w is None:
                    w = csv.DictWriter(out, fieldnames=list(row))
                    w.writeheader()
                w.writerow(row)
                value[r["id"]] = VALUE[step(r, row).split(" ")[1].rstrip(":")]
    con.executemany("UPDATE recipes SET is_raw = ? WHERE id = ?", [(v, i) for i, v in value.items()])
    con.commit()
    err = collections.Counter(r["src"] for r in known.values() if r["src"].startswith("error"))
    src = collections.Counter("no method text" if not r["method"].strip() else "method text" for r in known.values())
    print(f"raw flag: {len(value)} recipes, {dict(collections.Counter(value.values()))}; {dict(src)}; reader errors read as no method {dict(err)}")


if __name__ == "__main__":
    main()
