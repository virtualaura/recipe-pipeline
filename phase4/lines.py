"""Line memory and learned parser for ingredient lines, corpus-wide (PO 24-SEP).

Line memory   `state/phase4.db` table `line_memory`: one row per distinct
              normalised ingredient line, with how often it occurs and its
              parse once known. A repeated line is never sent to the model again.
Parser        a script grammar: amount, unit, second measure in brackets, food
              phrase, prep. It resolves a line only when the food phrase is a
              known phrase; otherwise the line is left for the model. Known
              phrases start from the approved `recipes.db` tables and grow with
              every phrase the model resolves (`phrase_memory`), which is the
              learned part.

Line pools (lines must come from the page, PO 24-SEP):
  jsonld   JSON-LD recipeIngredient lines, all stores
  crawl    crawl-store `rgd_ingredients` raw lines on pages without JSON-LD
           (messy: comment text is present; counted separately)
Serving-store stored lists are incomplete and lack quantities: not a pool.

  python -m phase4.lines measure                  # build line_memory, report hit rates
  python -m phase4.lines learn --top 20000 --model qwen/qwen3.6-35b-a3b
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sqlite3
import time
from collections import Counter

from phase4.foodname import base
from phase4.working_set import ROOT, cfg, recipes_db

DB = ROOT / "state" / "phase4.db"
# English precondition at page level: <html lang> en*, or none declared and the
# JSON-LD inLanguage absent or en*.
ENGLISH = ("(COALESCE(html_lang, '') LIKE 'en%' OR (html_lang IS NULL AND "
           "COALESCE(ld_language, '\"en') LIKE '\"en%'))")

FRAC = "½⅓⅔¼¾⅛⅜⅝⅞"
WORDNUM = (r"(?:a few|a couple of|a couple|few|several|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
           r"eleven|twelve|half a|half)")
NUM = rf"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?(?:\s*[{FRAC}])?|[{FRAC}]|{WORDNUM}(?=\s))"
QTY = rf"{NUM}(?:\s*(?:-|–|to)\s*{NUM})?"
UNITS = ("teaspoons?|tsps?|tablespoons?|tbsps?|tbs|cups?|c|ounces?|oz|pounds?|lbs?|"
         "grams?|g|kilograms?|kg|millilit(?:er|re)s?|ml\\s+di|ml|lit(?:er|re)s?|l\\s+di|l|"
         "pints?|quarts?|qts|qt|"
         "gallons?|pinch(?:es)?|dash(?:es)?|cloves?|cans?|tins?|jars?|packages?|pkgs?|"
         "packets?|sticks?|slices?|sprigs?|bunch(?:es)?|handfuls?|heads?|pieces?|"
         "fillets?|stalks?|leaves|leaf|knobs?|drops?|bottles?|boxes|box|bags?|sheets?|cubes?|"
         "tubes?|containers?|envelopes?|cartons?|loaf|loaves|ears?|"
         "fl\\.?\\s?oz|floz|fluid\\s+ounces?|pcs?|tbls|tblsp|tbl|tb|ltrs?|gr|ozs|"
         "punnets?|packs?|pkts?|sachets?|inch(?:es)?|cm|racks?|disks?|discs?|links?|ribs?|bulbs?|strips?|"
         "rashers?|drizzles?|splash(?:es)?|glugs?|dollops?|strands?|pats?|squeezes?|twists?|blocks?|t|c|tl")
LINE = re.compile(
    rf"^(?P<q>{QTY})?\s*"
    rf"(?:(?P<size>small|medium|large|big|heaping|heaped|level|fat|plump|scant|rounded|generous)\s+(?=(?:\(|(?:{UNITS})\b)))?"
    rf"(?:\((?P<aq0>{QTY})\s*(?P<au0>(?:{UNITS})\.?)\)\s*(?=(?:{UNITS})\b))?"
    rf"(?P<u>(?:{UNITS})\.?(?=\s|$|\(|,))?\s*"
    rf"(?:\((?P<aq>{QTY})\s*(?P<au>(?:{UNITS})\.?)\)\s*)?"
    r"(?P<rest>.*)$", re.I)

STD_UNIT = {"c": "cup", "cup": "cup", "cups": "cup", "t": "tsp", "tsp": "tsp", "tsps": "tsp",
            "teaspoon": "tsp", "teaspoons": "tsp", "tbsp": "tbsp", "tbsps": "tbsp", "tbs": "tbsp",
            "tablespoon": "tbsp", "tablespoons": "tbsp", "oz": "oz", "ounce": "oz", "ounces": "oz",
            "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb", "g": "g", "gram": "g",
            "grams": "g", "kg": "kg", "kilogram": "kg", "kilograms": "kg", "ml": "ml",
            "ml di": "ml", "l": "l", "l di": "l",
            "liter": "l", "litre": "l", "liters": "l", "litres": "l",
            "qt": "qt", "qts": "qt", "quart": "qt", "quarts": "qt",
            "sachet": "sachet", "sachets": "sachet", "tl": "tsp",
            "pkg": "package", "pkgs": "package", "package": "package", "packages": "package",
            "packet": "package", "packets": "package", "can": "can", "cans": "can", "tin": "can",
            "tins": "can"}


def std_unit(u: str | None) -> str | None:
    """Standard unit form for comparison and nutrition; the unit as written is kept too."""
    if not u:
        return None
    u = u.lower().rstrip(".")
    if u in STD_UNIT:
        return STD_UNIT[u]
    return u[:-1] if u.endswith("s") and len(u) > 3 else u
LEAD = re.compile(r"^(to taste|as needed|as required|(?:small|medium|large)[- ]sized|whole|refrigerated|large|small|medium|freshly|finely|roughly|chopped|minced|"
                  r"diced|sliced|grated|thinly|peeled|softened|melted|cold|warm|"
                  r"packed|heaping|level|generous|about|approximately|of|"
                  # added 17-OCT (phase5 ingredient tests): prep adverbs and verbs left in foods
                  # (not crushed / shredded / mashed: "crushed tomatoes", "shredded coconut" are products)
                  r"diagonally|coarsely|lightly|thickly|very|cubed|halved|quartered|julienned|drained|"
                  r"beaten|rinsed|lots of|plenty of|a little|little(?!\s+gems?\b)|a bit of|some|each|"
                  r"your choice of|choice of|tiny|as per taste|as per your taste|additional|squeezed|chilled|"
                  r"hot(?=\s+cooked\b)|"
                  r"extra(?![\s-]+(?:virgin|large|sharp|fine|firm|lean|strong|thick|dry|light|mature)))\b[\s,]*", re.I)
# Prep-list words that can also name a different product ("whole milk", "refrigerated biscuit
# dough"): put back when the joined phrase is an approved food. Size and prep words ("large eggs",
# "grated parmesan") are not put back.
RESTORE = {"whole", "refrigerated"}


JUNK = re.compile(r"^(?:[-•*▢]\s*|null\s+|none\s+)+", re.I)
SYMBOLS = re.compile(r"[☆★◎●◆◇○〇•▢♦※✓✔➤►]")
# Trailing words that are preparation or use, not part of the food (PO 25-SEP).
TRAIL = re.compile(r"[\s,]*\b(or to taste|to taste|as needed|as required|for garnish(?:ing)?|"
                   r"for serving|to serve|optional|for frying|for dusting|for greasing|"
                   r"for topping|of (?:your )?choice|(?:at )?room temperature)\s*$", re.I)
AFTER = re.compile(rf"^(?P<phrase>[^\d{FRAC}:\-–][^:\-–]*?)\s*(?::|\s[-–]\s)\s*(?P<amount>{QTY}.*)$")
TAIL_AMOUNT = re.compile(rf"^(?P<phrase>[^\d½⅓⅔¼¾⅛]+?)\s+(?P<amount>{QTY}\s*(?:{UNITS})\.?)\s*$", re.I)
# Preparation words after the food with no comma: "Onion peeled roughly chopped" (PO 25-SEP).
TRAIL_PREP = re.compile(r"\s+(peeled|chopped|diced|minced|sliced|grated|roughly|finely|thinly|"
                        r"coarsely|crushed|drained|rinsed|softened|melted|beaten|divided|halved|"
                        r"quartered|cubed|shredded|torn|trimmed|juiced|zested|seeded|pitted|"
                        r"bone-in|skin-on|boneless|skinless)$", re.I)


def clean(line: str) -> str:
    """The line as written, case kept: entities decoded, symbols and fraction slash fixed."""
    s = html.unescape(str(line)).replace("⁄", "/").replace("\u2011", "-")   # non-breaking hyphen
    return re.sub(r"\s+", " ", SYMBOLS.sub(" ", s)).strip()


def normalise(line: str) -> str:
    """Lookup and memory key only; never stored as the food."""
    return clean(line).lower()


def reorder(line: str) -> str:
    """'brown sugar: 1/4 cup' and 'pepper - a pinch' -> amount first."""
    line = JUNK.sub("", line)
    line = re.sub(rf"^({QTY}),\s*((?:{UNITS})\.?),\s*", r"\1 \2 ", line, flags=re.I)   # "450, g, turkey mince"
    m = AFTER.match(line) or TAIL_AMOUNT.match(line)
    if not m:
        return line
    amount, _, tail = m.group("amount").partition(",")      # "1/4 pound, shaved": prep stays after
    return f"{amount.strip()} {m.group('phrase')}" + (f", {tail.strip()}" if tail.strip() else "")


def load_phrases() -> dict[str, str]:
    """Known food phrase -> base food. Approved table rows plus learned phrases."""
    con = sqlite3.connect(f"file:{recipes_db()}?mode=ro", uri=True)
    known: dict[str, str] = {}
    for (p,) in con.execute("SELECT lower(ingredient) FROM ingredients WHERE status='approved'"):
        known[p] = p
    for (p,) in con.execute("SELECT lower(recipe_ingredient) FROM recipe_ingredients "
                            "WHERE status='approved'"):
        known.setdefault(p, p)
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS phrase_memory (phrase TEXT PRIMARY KEY, "
               "food TEXT, variety TEXT, is_food INTEGER, source TEXT, at TEXT)")
    for p, f in db.execute("SELECT phrase, food FROM phrase_memory WHERE is_food = 1"):
        known[p] = f
    return known


MULTI = re.compile(r"\s+(and|or|&|\+|plus)\s+", re.I)
# Container with its size before the food: "12-ounce can", "14 oz jar", "(no unit before it)".
CONTAINER = re.compile(rf"^(?:x\s*)?(?P<aq>{NUM})[-\s]?(?P<au>ounces?|oz\.?|grams?|g|ml|pounds?|lbs?|lit(?:er|re)s?|l)"
                       r"\s+(?P<u>cans?|jars?|packages?|bottles?|tins?|boxes|box|bags?|cartons?|containers?|tubs?|"
                       r"pouches|pouch|blocks?|logs?)\b\s*(?:of\s+)?(?P<rest>.*)$", re.I)
# A bracket inside the food, followed by more food words: "heavy (whipping) cream".
MID_PAREN = re.compile(r"^([^,(]*?\S)\s*\(([^()]*)\)\s*([A-Za-z][^()]*?(?:,.*|\(.*)?)$")
MARKER = re.compile(r"^(?:[A-Z]\)\s*|[A-Z]\.\s+|[A-Z]\s+[-–]\s+|\*+\s*|[.]\s*)+")
PURPOSE = re.compile(r"\s+((?:for|to)\s+(?:the\s+)?(?:deep[- ])?[a-z]+(?:\s+[a-z]+)?)$", re.I)   # "Oil to Deep Fry"
CUT_INTO = re.compile(r"\s+((?:cut|torn|broken|chopped|sliced)\s+(?:into|in)\b.*)$", re.I)
WITH_PART = re.compile(r"\s+(with\s+(?:their\s+|its\s+|the\s+)?(?:juices?|tops|seeds|skins?|liquid|stems?|leaves|"
                       r"bones?))\W*$", re.I)
PORTION = re.compile(r"^((?:pre-rolled\s+|tiny\s+|small\s+|large\s+|big\s+|good\s+|thin\s+|thick\s+)?(?:sides?|"
                     r"sheets?|shots?|dustings?|sprinkles?|cobs?|wedges?|fillets?|knobs?|sticks?|pinch(?:es)?|"
                     r"dash(?:es)?|slices?|thumb(?:[- ]sized)?(?:\s+piece)?|scoops?|gratings?|glass(?:es)?|wheels?|"
                     r"tubs?|grinds?|rounds?|heads?)(?:\s+of)?)\s+(?=\S)", re.I)
SIZE_PIECE = re.compile(r"^(?P<size>\d+(?:\.\d+)?[-\s]?(?:inch|in\.|cm))\s+(?P<unit>pieces?|knobs?|chunks?|lengths?)"
                        r"\s+(?:of\s+)?(?P<rest>.*)$", re.I)
ARTICLE = re.compile(r"^(?:a|an|the)\s+(?=\S)", re.I)


def split(line: str) -> dict | None:
    """Amount, unit, second measure, food phrase(s) and prep, from the line as written
    (case kept). A phrase naming two foods ("salt and pepper", "salt + coriander")
    returns `phrases` and `relation`; anything more complex returns None (model)."""
    m = LINE.match(reorder(clean(line)))
    if not m:
        return None
    rest = MARKER.sub("", m.group("rest").strip(" ,:.")).strip()   # "A) Sugar", "A - Honey", "*Beaten egg", "). minced"
    u0, aq0, au0, aside = None, None, None, []
    if not m.group("u"):                       # "12-ounce can coconut milk" (PO 17-OCT ingredient tests)
        cm = CONTAINER.match(rest)
        if cm:
            u0, aq0, au0, rest = cm.group("u"), cm.group("aq"), cm.group("au").rstrip("."), cm.group("rest")
    q0 = m.group("q")
    if not m.group("u") and (sz2 := SIZE_PIECE.match(rest)):   # "A 2-inch piece of ginger": quantity "2-inch"
        q0, u0, rest = sz2.group("size"), sz2.group("unit"), sz2.group("rest")
    if q0 and (m.group("u") or "").lower().startswith(("inch", "cm")):  # "1 inch piece of ginger", "5cm piece
        pc = re.match(r"^(pieces?|knobs?|chunks?|lengths?)\s+(?:of\s+)?(?P<rest>.*)$", rest, re.I)   # pandan"
        if pc:                                 # quantity "5cm", unit "piece", as the Gate 1 reference writes it
            sz = re.search(rf"{re.escape(q0)}\s*{re.escape(m.group('u'))}", clean(line))
            q0, u0, rest = (sz.group(0) if sz else f"{q0} {m.group('u')}"), pc.group(1), pc.group("rest")
    while (pm := MID_PAREN.match(rest)):       # "heavy (whipping) cream or Mexican crema"
        aside.append(pm.group(2).strip())
        rest = f"{pm.group(1)} {pm.group(3)}"
    head = rest.split(",")[0].split("(")[0]
    phrase = head.strip()
    prep = rest[len(head):].strip(" ,")
    while (tm := TRAIL.search(phrase)):        # "Seaweed Salt to taste to taste"
        prep = ", ".join(x for x in [tm.group(1), prep] if x)
        phrase = phrase[:tm.start()].strip(" ,")
    for rx in (CUT_INTO, WITH_PART, PURPOSE):  # "butter cut into small pieces", "tomatoes with juice", "oil for cooking"
        if (cm2 := rx.search(phrase)):
            prep = ", ".join(x for x in [cm2.group(1), prep] if x)
            phrase = phrase[:cm2.start()].strip(" ,")
    portion = None
    if (po := PORTION.match(phrase)):          # "side of salmon", "dusting of cocoa powder"
        if m.group("q") and not (m.group("u") or u0) and not po.group(1).lower().startswith("pre-"):
            portion = po.group(1)[:-3].strip()  # "8 cobs of corn": unit "cobs"
        else:
            prep = ", ".join(x for x in [po.group(1).strip(), prep] if x)
        phrase = phrase[po.end():].strip()
    trailing = []
    while (tp := TRAIL_PREP.search(phrase)):
        trailing.insert(0, tp.group(1))
        phrase = phrase[:tp.start()].strip(" ,")
    if trailing:
        prep = ", ".join(x for x in [" ".join(trailing), prep] if x)
    early = []
    phrase = phrase.lstrip("-– ")
    while (lm := LEAD.match(phrase)):          # leading prep before any two-food split
        early.append(lm.group(1))
        phrase = phrase[lm.end():].strip().lstrip("-– ")   # "freshly-grated", "70 g - Softened butter"
    early = [w for w in early if w.lower() != "of"]
    if early:
        prep = ", ".join(x for x in [" ".join(early), prep] if x)
    phrases, relation = None, None
    if re.search(r"/", phrase) or len(MULTI.split(phrase)) > 3:
        return None
    if MULTI.search(phrase):
        a, op, b = MULTI.split(phrase)
        phrases = []
        for part in (a.strip(), b.strip()):
            part = part.lstrip("-– ")
            while (lm := LEAD.match(part)):
                prep = ", ".join(x for x in [lm.group(1), prep] if x)
                part = part[lm.end():].strip().lstrip("-– ")
            if part.lower().startswith("ground "):
                prep = ", ".join(x for x in ["ground", prep] if x)
                part = part[7:].strip() if base(part[7:].lower()) in ("black pepper", "pepper", "white pepper") else part
            phrases.append(ARTICLE.sub("", part.lstrip("-–").strip()).strip(" .*!?†‡"))
        relation = "or" if op.lower() == "or" else "and"
    leads = []
    while True:
        lm = LEAD.match(phrase)
        if not lm:
            break
        leads.append(lm.group(1))
        phrase = phrase[lm.end():].strip().lstrip("-– ")
    phrase = ARTICLE.sub("", phrase.lstrip("-–").strip()).strip(" .*!?†‡")   # "¼ of an onion", "egg*", "powder."
    u = u0 if q0 != m.group("q") else (m.group("u") or "").rstrip(".") or u0
    u = u or portion
    leads = [w for w in leads if w.lower() != "of"]
    prep = re.sub(r"^of(?:,\s*|$)", "", prep or "").strip() or None
    aq = m.group("aq0") or m.group("aq") or aq0
    au = (m.group("au0") or m.group("au") or "").rstrip(".") or au0
    leads = ([m.group("size")] if m.group("size") else []) + leads
    return {"q": q0, "u": u, "u_std": std_unit(u), "aq": aq, "au": au,
            "au_std": std_unit(au), "phrase": phrase, "phrases": phrases, "relation": relation,
            "prep": ", ".join(x for x in [" ".join(leads), prep, ", ".join(aside)] if x) or None}


def known_as(phrase: str, known: dict[str, str]) -> str | None:
    """Lookup key for a phrase as written: exact, then singular/plural form.
    The key is internal; the stored food stays as written (PO 25-SEP)."""
    k = phrase.lower().strip()
    for cand in (k, base(k)):
        if cand in known:
            return cand
    return None


_APP_FOODS: set[str] | None = None


def app_foods() -> set[str]:
    """PO-approved app foods (`recipes.db` `ingredients`, status approved), lower case."""
    global _APP_FOODS
    if _APP_FOODS is None:
        con = sqlite3.connect(f"file:{recipes_db()}?mode=ro", uri=True)
        _APP_FOODS = {p for (p,) in con.execute(
            "SELECT lower(ingredient) FROM ingredients WHERE status='approved'")}
    return _APP_FOODS


_APPROVED: set[str] | None = None


def approved_foods() -> set[str]:
    """PO-approved food phrases: `recipes.db` `ingredients` and `recipe_ingredients`, status approved."""
    global _APPROVED
    if _APPROVED is None:
        con = sqlite3.connect(f"file:{recipes_db()}?mode=ro", uri=True)
        _APPROVED = app_foods() | {p for (p,) in con.execute(
            "SELECT lower(recipe_ingredient) FROM recipe_ingredients WHERE status='approved'")}
    return _APPROVED


def restore_lead(phrase: str, written: str, prep: str | None, ok: set[str]) -> tuple[str, str | None]:
    """A prep-list word stripped from the front ("whole", "large") goes back when the joined
    phrase is an approved food: "whole milk", "whole-wheat flour" (PO 17-OCT ingredient tests)."""
    m = re.search(rf"(\S+?)([\s-]+){re.escape(phrase)}\b", written, re.I)
    if not m or m.group(1).lower() not in RESTORE:
        return phrase, prep
    joined = f"{m.group(1)}{'-' if '-' in m.group(2) else ' '}{phrase}"
    if joined.lower() not in ok and base(joined.lower()) not in ok:
        return phrase, prep
    if prep:
        prep = re.sub(rf"(?:^|,\s*|\s){re.escape(m.group(1))}\b", "", prep, count=1, flags=re.I).strip(" ,") or None
    return joined, prep


def shared_ending(a: str, b: str, app: set[str]) -> str | None:
    """'chicken or vegetable stock': the first food takes the ending of the second when
    that gives an app food ('chicken stock'); the longest ending that does wins
    ('red or white wine vinegar' -> 'red wine vinegar'). 'salt and black pepper' stays
    salt + black pepper: 'salt pepper' is not an app food (PO 17-OCT)."""
    words = b.split()
    for k in range(len(words) - 1, 0, -1):
        cand = f"{a} {' '.join(words[-k:])}"
        if cand.lower() in app or base(cand.lower()) in app:
            return cand
    return None


OPTIONAL = re.compile(r"\boptional\b", re.I)


def take_optional(x: dict) -> dict:
    """A line that says "optional" ("(optional)", ", optional", "Optional:") gets `optional`
    True and loses the word from `prep`; the rest of `prep` stays ("for topping").
    A line under an optional heading is flagged by the caller (`extract_all.SERVE`)."""
    if not (x["prep"] and OPTIONAL.search(x["prep"])):
        return x
    prep = OPTIONAL.sub("", x["prep"])
    prep = re.sub(r"\(\s*[,;]?\s*|\s*[,;]?\s*\)", lambda m: "(" if "(" in m.group() else ")", prep)
    prep = re.sub(r"\(\s*\)", "", prep).replace("()", "")
    prep = re.sub(r"\s*[,;]\s*(?=[,;)]|$)|^\s*[,;:]\s*", "", prep).strip(" ,;:")
    if prep.startswith("(") and prep.endswith(")") and prep.count("(") == 1:
        prep = prep[1:-1].strip()
    return {**x, "prep": prep or None, "optional": True}


def parse(line: str, known: dict[str, str], app: set[str] | None = None) -> dict | None:
    """Script parse, or None when the line needs the model. `word` and `food` are the
    recipe's own words (prep and size removed, nothing else changed). A two-food line
    keeps `foods` in page order with `relation` and / or; the first `or` food is the
    recipe as written, the next ones its alternatives (PO 24-SEP, 17-OCT)."""
    x = split(line)
    if not x:
        return None
    x = take_optional(x)
    written = " ".join(clean(line).split())             # stored food must be the line's words
    unbracketed = " ".join(re.sub(r"\([^()]*\)", " ", written).split())   # "heavy (whipping) cream"
    if any(" ".join(p.split()) not in written and " ".join(p.split()) not in unbracketed
           for p in (x["phrases"] or [x["phrase"] or ""])):
        return None
    ok = approved_foods() if app is None else app
    if x["phrases"]:
        prep, parts = x["prep"], []
        for p in x["phrases"]:
            p, prep = restore_lead(p, unbracketed, prep, ok)
            parts.append(p)
        x = {**x, "phrases": parts, "prep": prep}
    elif x["phrase"]:
        ph, prep = restore_lead(x["phrase"], unbracketed, x["prep"], ok)
        x = {**x, "phrase": ph, "prep": prep}
    if x["phrases"]:
        a, b = x["phrases"]
        full = shared_ending(a, b, app_foods() if app is None else app)
        if full:
            x = {**x, "phrases": [full, b]}
        if all(known_as(p, known) for p in x["phrases"]):
            foods = [{"word": p, "food": p} for p in x["phrases"]]
            return {**x, "foods": foods, "word": None, "food": None}
        return None
    if x["phrase"] and known_as(x["phrase"], known):
        return {**x, "word": x["phrase"], "food": x["phrase"]}
    return None


# ---------- pools ----------

def pool_jsonld(db: sqlite3.Connection):
    for (ings,) in db.execute("SELECT ld_ingredients FROM page WHERE markup='jsonld' "
                              "AND ld_ingredients IS NOT NULL AND " + ENGLISH):
        for x in json.loads(ings):
            yield str(x)


def pool_crawl(db: sqlite3.Connection):
    j = sqlite3.connect(f"file:{cfg()['join_db']}?mode=ro", uri=True)
    urls = {u for (u,) in db.execute("SELECT url FROM page WHERE store='rgd' "
                                     "AND markup!='jsonld' AND " + ENGLISH)}
    for u, ings in j.execute("SELECT url, rgd_ingredients FROM recipe WHERE in_rgd=1 "
                             "AND rgd_ingredients IS NOT NULL"):
        if u in urls:
            try:
                for x in json.loads(ings):
                    if isinstance(x, dict) and x.get("raw"):
                        yield x["raw"]
            except json.JSONDecodeError:
                continue


def measure() -> dict:
    t0 = time.time()
    db = sqlite3.connect(DB)
    known = load_phrases()
    out = {"known_phrases": len(known)}
    db.execute("DROP TABLE IF EXISTS line_memory")    # rebuilt whole from the pools each run
    db.execute("CREATE TABLE line_memory (norm TEXT, pool TEXT, n INTEGER, parsed TEXT, "
               "source TEXT, PRIMARY KEY (norm, pool))")
    for pool, gen in (("jsonld", pool_jsonld), ("crawl", pool_crawl)):
        counts = Counter(normalise(x) for x in gen(db))
        counts.pop("", None)
        total, distinct = sum(counts.values()), len(counts)
        parsed_n = parsed_occ = 0
        rows = []
        for line, n in counts.items():
            p = parse(line, known)
            if p:
                parsed_n += 1
                parsed_occ += n
            rows.append((line, pool, n, json.dumps(p) if p else None, "parser" if p else None))
        db.executemany("INSERT INTO line_memory VALUES (?,?,?,?,?)", rows)
        db.commit()
        model_distinct = distinct - parsed_n
        out[pool] = {"total_lines": total, "distinct_lines": distinct,
                     "memory_saving": round(1 - distinct / total, 3) if total else None,
                     "parser_distinct": parsed_n, "parser_share_of_lines": round(parsed_occ / total, 3) if total else None,
                     "model_calls_needed_distinct": model_distinct,
                     "no_model_share_of_lines": round(1 - model_distinct / total, 3) if total else None}
        print(pool, json.dumps(out[pool]), flush=True)
    db.execute("CREATE INDEX IF NOT EXISTS line_memory_pool ON line_memory(pool)")
    db.commit()
    out["seconds"] = round(time.time() - t0)
    return out


LEARN_PROMPT = """You map food phrases from recipe ingredient lines to a base food and a variety.
Rules set by the product owner:
- food = the base food, the shortest name that still means the same food as bought in a store. all-purpose flour -> flour; elbow macaroni -> macaroni; walnut halves -> walnuts; granny smith apple -> apple.
- Cuts and products stay whole: heavy cream, ground pork, chicken breast, white wine, olive oil, whole milk, egg yolk, soy sauce.
- Distinct foods keep their own base: whole milk vs coconut milk; besan vs whole wheat flour; brown sugar vs sugar; dried fruit vs fresh.
- variety = the qualifier dropped from the base ("all-purpose", "granny smith", "halves"), else "".
- Brands are not foods: "better than bouillon beef base" -> beef bouillon.
- is_food = false for anything that is not an ingredient bought as food: units ("cup", "tbsp"), fragments ("boneless", ""), equipment ("baking tray"), instructions, and any phrase not in English. Then food = "".
Return one item per numbered phrase, same order, same count."""


def _learn_schema(n: int) -> dict:
    item = {"type": "object", "additionalProperties": False, "required": ["i", "food", "variety", "is_food"],
            "properties": {"i": {"type": "integer"}, "food": {"type": "string"},
                           "variety": {"type": "string"}, "is_food": {"type": "boolean"}}}
    return {"type": "object", "additionalProperties": False, "required": ["items"],
            "properties": {"items": {"type": "array", "items": item, "minItems": n, "maxItems": n}}}


def unknown_phrases(db: sqlite3.Connection, known: dict[str, str]) -> Counter:
    done = {p for (p,) in db.execute("SELECT phrase FROM phrase_memory")}
    c: Counter = Counter()
    for norm, n in db.execute("SELECT norm, n FROM line_memory WHERE pool='jsonld' AND parsed IS NULL"):
        x = split(norm)
        if not x or not x["phrase"]:
            continue
        p = base(x["phrase"])
        if p and p not in known and x["phrase"] not in known and p not in done:
            c[p] += n
    return c


def learn(top: int, model: str, batch: int = 50, pause: float = 15) -> dict:
    from phase4 import llm
    db = sqlite3.connect(DB)
    known = load_phrases()
    todo = [p for p, _ in unknown_phrases(db, known).most_common(top)]
    print(f"{len(todo)} phrases to learn", flush=True)
    t0, stored, not_food, errors = time.time(), 0, 0, 0
    for start in range(0, len(todo), batch):
        part = todo[start:start + batch]
        user = "\n".join(f"{i}. {p}" for i, p in enumerate(part, 1))
        r = llm.call(model, LEARN_PROMPT, user, _learn_schema(len(part)),
                     max_tokens=40 * len(part) + 200)
        time.sleep(pause)                 # heat: machine fan (PO 24-SEP)
        if not r.data:
            errors += 1
            print(f"batch {start // batch + 1}: {r.error}", flush=True)
            continue
        got = {x["i"]: x for x in r.data["items"]}
        rows = []
        for i, p in enumerate(part, 1):
            x = got.get(i)
            if not x:
                continue
            isf = bool(x["is_food"]) and bool(x["food"].strip())
            not_food += not isf
            rows.append((p, base(x["food"]) if isf else None, x["variety"].strip() or None,
                         int(isf), f"model:{model}:learn-v1", time.strftime("%Y-%m-%dT%H:%M:%S")))
        db.executemany("INSERT OR REPLACE INTO phrase_memory (phrase, food, variety, is_food, "
                       "source, at) VALUES (?,?,?,?,?,?)", rows)
        db.commit()
        stored += len(rows)
        if (start // batch) % 20 == 0:
            print(f"{start + len(part)}/{len(todo)} phrases, {time.time() - t0:.0f}s, "
                  f"last batch {r.seconds:.1f}s", flush=True)
    return {"phrases": len(todo), "stored": stored, "not_food": not_food,
            "failed_batches": errors, "seconds": round(time.time() - t0)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["measure", "learn"])
    ap.add_argument("--top", type=int, default=20000)
    ap.add_argument("--model", default="qwen/qwen3.6-35b-a3b")
    ap.add_argument("--pause", type=float, default=15)
    args = ap.parse_args(argv)
    out = measure() if args.cmd == "measure" else learn(args.top, args.model, pause=args.pause)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
