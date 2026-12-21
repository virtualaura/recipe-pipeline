"""B6, Phase 5 copy of phase4/lines.py up to `parse` (20-OCT, P5-R62); the model-learning part is left out.

Line memory and learned parser for ingredient lines, corpus-wide (PO 24-SEP).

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

Phase 5 uses `split`, `parse`, `known_as`, `load_phrases` and the food lists; it reads `phrase_memory`, never writes it.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sqlite3
import time
import unicodedata
from collections import Counter

from phase5.foodname import base
from phase5.common import ROOT, cfg, recipes_db

DB = ROOT / "state" / "phase4.db"
# English precondition at page level: <html lang> en*, or none declared and the
# JSON-LD inLanguage absent or en*.
ENGLISH = ("(COALESCE(html_lang, '') LIKE 'en%' OR (html_lang IS NULL AND "
           "COALESCE(ld_language, '\"en') LIKE '\"en%'))")

from phase5.units import FRAC  # noqa: E402  moved to phase5/units.py (25 Nov)
WORDNUM = (r"(?:a few|a couple of|a couple|few|several|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
           r"eleven|twelve|half a|half)")
NUM = rf"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?(?:\s*[{FRAC}])?|[{FRAC}]|{WORDNUM}(?=\s))"
QTY = rf"{NUM}(?:\s*(?:-|–|to)\s*{NUM})?"
# Foreign spoon/pack words from MEASUREMENTS-TO-ADD-18NOV2026.txt (PO 18 Nov).
# EL/El stay case-sensitive ((?-i:…)) so Spanish article "el" is not a unit; tl is not.
UNITS = ("teaspoons?|tsps?|tablespoons?|tbsps?|tbs|cups?|c|ounces?|oz|pounds?|lbs?|"
         "grams?|g|kilograms?|kg|millilit(?:er|re)s?|ml\\s+di|ml|lit(?:er|re)s?|l\\s+di|l|"
         "pints?|quarts?|qts|qt|"
         "gallons?|pinch(?:es)?|dash(?:es)?|cloves?|cans?|tins?|jars?|packages?|pkgs?|"
         "packets?|sticks?|slices?|sprigs?|bunch(?:es)?|handfuls?|heads?|pieces?|"
         "fillets?|stalks?|leaves|leaf|knobs?|drops?|bottles?|boxes|box|bags?|sheets?|cubes?|"
         "tubes?|containers?|envelopes?|cartons?|loaf|loaves|ears?|"
         "fl\\.?\\s?oz|floz|fluid\\s+ounces?|pcs?|tbls|tblsp|tbl|tb|ltrs?|gr|ozs|"
         "punnets?|packs?|pkts?|sachets?|inch(?:es)?|cm|racks?|disks?|discs?|links?|ribs?|bulbs?|strips?|"
         "rashers?|drizzles?|splash(?:es)?|glugs?|dollops?|strands?|pats?|squeezes?|twists?|blocks?|t|c|"
         # EL/El stay case-sensitive (Spanish article "el"). tl/TL: Dutch/German spoon (PO 18 Nov).
         "p[aä]ckchen|(?-i:EL|El)|tl|(?-i:P)|"
         "cucharaditas?|cucharadas?|tazas?|rebanadas?|"
         "cucchiaii|cucchiaio|cucchiai|cucchiaino|cucchiaini|"
         "pouchettes?|bottes?")
ABOUT = r"(?:(?:about|approx\.?|approximately|around|roughly|~)\s*)?"
LINE = re.compile(
    rf"^(?P<q>{QTY})?\s*"
    rf"(?:(?P<size>small|medium|large|big|heaping|heaped|level|fat|plump|scant|rounded|generous)\s+(?=(?:\(|(?:{UNITS})\b)))?"
    rf"(?:\((?P<aq0>{QTY})\s*-?\s*(?P<au0>(?:{UNITS})\.?)\)\s*(?=(?:{UNITS})\b))?"
    rf"(?P<u>(?:{UNITS})\.?(?=\s|$|\(|,))?\s*"
    rf"(?:\({ABOUT}(?P<aq>{QTY})\s*(?P<au>(?:{UNITS})\.?)"
    rf"(?:\s*[;,/]\s*(?:or\s+)?{ABOUT}(?P<aq2>{QTY})\s*(?P<au2>(?:{UNITS})\.?))?\)\s*)?"   # "(12 Tbsp; 170g)"
    r"(?P<rest>.*)$", re.I)

from phase5.units import STD_UNIT, std_unit  # noqa: E402,F401  moved to phase5/units.py (25 Nov)

LEAD = re.compile(r"^(to taste|as needed|as required|(?:small|medium|large)[- ]sized?|whole|refrigerated|large|small|medium|freshly|finely|roughly|chopped|minced|"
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
    s = re.sub("[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]", "", s)       # invisible characters ("cinnamon\u2060")
    s = re.sub(r"(\d)\s+/\s+(\d)", r"\1/\2", s)      # "1 ⁄ 4 cup" (dishesrecipe.com, P5-Def-23) -> "1/4 cup"
    s = re.sub(r"(?<=[a-z])\((e?s)\)", r"\1", s, flags=re.I)   # "cup(s)", "egg(s)" -> "cups", "eggs" (20-OCT)
    s = re.sub(r"(?<![\d/])(\d+)-(\d+/\d+)", r"\1 \2", s)                    # "1-1/4", "(14-1/2 ounces" -> "1 1/4" (mixed number)
    s = re.sub(rf"^(\s*{QTY}\s*(?:{UNITS})\.?)\s*/\s*({QTY}\s*(?:{UNITS})\.?)(?=\s)", r"\1 (\2)", s, flags=re.I)  # "30g/1oz" (bbc)
    s = re.sub(r"\(([^()]*?\d[^()]*?)\s+each\)", r"(\1)", s, flags=re.I)      # "2 cans (14 1/2 ounces each)"
    s = re.sub("[\\[(][^\\])]*[\u0370-\u03FF\u0400-\u04FF\u0590-\u06FF\u0900-\u0DFF\u0E00-\u0E7F\u3040-\u30FF"
               "\u3400-\u9FFF\uAC00-\uD7AF][^\\])]*[\\])]", " ", s)   # "Garam Masala [गरम मसाला]": translation in brackets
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
    return f"{amount.strip()} {m.group('phrase').strip(' -–—')}" + (f", {tail.strip()}" if tail.strip() else "")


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
# Weight or size of the item, written before the food (nytimes.com, P5-Def-23): "1 4- to 5-pound chicken",
# "16-pound duck". It goes to prep; the food is the item ("chicken", "duck").
ITEM_UNIT = r"(?:pounds?|lbs?|ounces?|oz)"
ITEM_SIZE = re.compile(rf"^(?P<w>(?:{QTY})?\s*-\s*{ITEM_UNIT}|(?:{QTY})-{ITEM_UNIT})\.?\s+(?P<rest>.*)$", re.I)
SPAN = re.compile(r"(\d)\s*-\s*(?:to\s*-?\s*)(\d)|(\d)-\s+to\s+(\d)", re.I)   # "3-to-4", "4- to 5"


def split(line: str) -> dict | None:
    """Amount, unit, second measure, food phrase(s) and prep, from the line as written
    (case kept). A phrase naming two foods ("salt and pepper", "salt + coriander")
    returns `phrases` and `relation`; anything more complex returns None (model)."""
    text = SPAN.sub(lambda s: f"{s.group(1) or s.group(3)} to {s.group(2) or s.group(4)}", reorder(clean(line)))
    m = LINE.match(text)
    if not m:
        return None
    rest = MARKER.sub("", m.group("rest").strip(" ,:.")).strip()   # "A) Sugar", "A - Honey", "*Beaten egg", "). minced"
    if not m.group("u") and m.group("q") and m.group("rest").startswith("-"):   # "16-ounce can …", "16-pound duck"
        rest = m.group("q") + m.group("rest")
        m_q = None
    else:
        m_q = m.group("q")
    u0, aq0, au0, aside, size_w = None, None, None, [], None
    if not m.group("u"):                       # "12-ounce can coconut milk" (PO 17-OCT ingredient tests)
        cm = CONTAINER.match(rest)
        if cm:
            u0, aq0, au0, rest = cm.group("u"), cm.group("aq"), cm.group("au").rstrip("."), cm.group("rest")
        elif (iw := ITEM_SIZE.match(rest)):    # "4 to 5-pound chicken", "16-pound duck"
            size_w, rest = iw.group("w").strip(), iw.group("rest")
    q0 = m_q
    if m_q is None and m.group("q") and not size_w and not u0:   # "16-" not followed by a weight or container
        q0, rest = m.group("q"), MARKER.sub("", m.group("rest").strip(" ,:.")).strip()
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
    au2 = (m.group("au2") or "").rstrip(".") or None
    return {"q": q0, "u": u, "u_std": std_unit(u), "aq": aq, "au": au,
            "au_std": std_unit(au), "aq2": m.group("aq2"), "au2": au2, "au2_std": std_unit(au2), "phrase": phrase, "phrases": phrases, "relation": relation,
            "prep": ", ".join(x for x in [size_w, " ".join(leads), prep, ", ".join(aside)] if x) or None}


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


# Words ignored for the food lookup, before the food (PO 20-OCT). The food stays as printed in `word`; `food`
# gets what is left. Brands: words up to one marked ® / ™, and brands named by the PO.
BRAND_MARK = re.compile(r"^(?:[^\s®™]+\s+){0,4}?[^\s®™]*[®™]\s*", re.I)
BRANDS_FILE = ROOT / "input" / "food-lists" / "brands.txt"


def load_brands() -> tuple[str, ...]:
    """Brands from BRANDS_FILE, with straight and curly apostrophe forms. Longest first, so
    "crave brothers" is removed before "crave"."""
    names = set()
    for line in BRANDS_FILE.read_text(encoding="utf-8").splitlines():
        name = unicodedata.normalize("NFC", " ".join(line.split()).lower())
        if not name or name.startswith("#"):
            continue
        straight = name.replace("’", "'")
        names |= {straight, straight.replace("'", "’")}
    return tuple(sorted(names, key=lambda n: (-len(n), n)))


BRANDS = load_brands()
IGNORE_FILE = ROOT / "input" / "food-lists" / "ignore-words.txt"


def _list_file(path) -> list[str]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        term = " ".join(line.split()).lower()
        if term and not term.startswith("#"):
            out.append(term)
    return out


_ignore = _list_file(IGNORE_FILE)
IGNORE = {t for t in _ignore if " " not in t}
IGNORE_PHRASES = tuple(t for t in _ignore if " " in t)


def strip_brand(phrase: str) -> str:
    """The phrase without a leading brand: words up to a ® / ™, or a name in BRANDS."""
    rest = phrase.strip()
    for _ in range(3):
        m = BRAND_MARK.match(rest)
        low = rest.lower()
        b = next((b for b in BRANDS if low.startswith(b + " ")), None)
        if m:
            rest = rest[m.end():].strip()
        elif b:
            rest = rest[len(b):].strip()
        else:
            break
    return rest


def lookup_clean(phrase: str, known: dict[str, str]) -> str | None:
    """The approved food left after brands and ignored words before it are removed, or None."""
    rest = phrase.strip()
    for _ in range(6):
        low = rest.lower()
        m = BRAND_MARK.match(rest)
        b = next((b for b in BRANDS + IGNORE_PHRASES if low.startswith(b + " ")), None)
        w = low.split(" ", 1)
        if m:
            rest = rest[m.end():].strip()
        elif b:
            rest = rest[len(b):].strip()
        elif len(w) == 2 and w[0] in IGNORE and not (w[0] == "soft" and re.match(r"-?\s*shelled", w[1])):
            rest = rest.split(" ", 1)[1].strip()
        else:
            break
        if rest and known_as(rest, known):
            return rest
    return None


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
        cleaned = [p if known_as(p, known) else lookup_clean(p, known) for p in x["phrases"]]
        if all(cleaned):
            foods = [{"word": p, "food": c} for p, c in zip(x["phrases"], cleaned)]
            return {**x, "foods": foods, "word": None, "food": None}
        return None
    if x["phrase"] and known_as(x["phrase"], known):
        return {**x, "word": x["phrase"], "food": x["phrase"]}
    if x["phrase"] and (c := lookup_clean(x["phrase"], known)):     # "Magellan® Black Pepper" -> black pepper
        return {**x, "word": x["phrase"], "food": c}
    return None


# ---------- pools ----------
