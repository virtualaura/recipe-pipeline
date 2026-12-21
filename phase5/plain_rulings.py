"""One table of the PO rulings that act on single lines of the plain pile (plan v6 step 6, step 0).

Read by phase5/line_values.py (step 0) and, for the heading words, phase5/plain_release_list.py. Python, no LLM.

Own-food phrases: a line under an accepted food that prints one of these keeps its own food. The PO approved these
foods, so the line is accepted with its own food (PO 10 Nov); the naming step writes that food on the line. Sources, each only for its own capture:
  - R86, R87, R91 (named below);
  - R88: the `RELEASE - own food` rows of plain-check-10NOV2026/top3000/release-suggestions.csv (read from the file,
    so the PO-passed file stays the single source);
  - R89: the own foods named for `salad`, `chili`, `biscuits`, `seasoning`.
Line rules:
  - R84: `whole milk` -> `milk` only when nothing comes before `whole milk` in the food words;
  - R89: under `cloves`, `X cloves of Y` is a measure, not the spice;
  - R89: a bare `Seasoning`, `Salad`, `Chili`, `Biscuits` line with no measurement is a heading candidate.
"""
import csv
import re
import unicodedata

from phase5.common import ROOT

SUGGESTIONS = ROOT / "ingredient-cleanup" / "plain-check-10NOV2026" / "top3000" / "release-suggestions.csv"

NAMED_OWN = {
    "tomatoes": ["cherry tomatoes"],                         # R86
    "parsley": ["fresh parsley"],                            # R86
    "cinnamon": ["cinnamon stick", "cinnamon sticks"],       # R86
    "chicken thighs": ["skin-on chicken thighs", "skin on chicken thighs"],                # R87: skin-on kept where printed
    "flour": ["all-purpose flour", "all purpose flour"],     # R91
    "coconut": ["sweetened coconut"],                        # R91
    "salad": ["mixed salad", "salad leaves"],                # R89
    "chili": ["chili with beans", "jalapeño chili", "jalapeno chili"],  # R89
    "biscuits": ["buttermilk biscuits", "wheat biscuits"],   # R89
    "seasoning": ["maggi seasoning"],                        # R89
    "meat": ["ground meat"],                                 # R89
}
# Plan v7 5.9 item 10 (R102): names later PO rulings keep, overriding the 3-5 November entries the naming step reads
# (meat cuts mapped to the animal, `ground` dropped, `heavy whipping cream` -> `heavy cream`, `parmesan cheese` ->
# `parmesan`, `sea salt` -> `salt`). Base food -> printed phrases, longest printed first; the line keeps the phrase.
LATER_OWN = {
    "chicken": ["chicken breasts", "chicken breast", "chicken thighs", "chicken thigh", "chicken tenders",
                "chicken tender", "chicken drumsticks", "chicken drumstick", "ground chicken"],   # R53; R101
    "turkey": ["turkey breasts", "turkey breast", "ground turkey"],                            # R53; R101
    "pork": ["pork chops", "pork chop", "pork shoulder"],                                       # R53
    "beef": ["ground beef"],                                                                    # R101
    "heavy cream": ["heavy whipping cream"],            # PO 11-NOV: not the same food (5.9 facts)
    "parmesan": ["parmesan cheese"],                    # PO 11-NOV (5.9 facts; final-names-09NOV2026.csv row overridden)
    # `sea salt` removed: PO 11-NOV diff marks (R104): `sea salt` -> `salt`
    "chuck": ["boneless chuck"],                        # PO 11-NOV, ranks 3,001-6,000 band mark on rank 4066
}
LATER_RULING = {**{p: "R53" for p in LATER_OWN["chicken"][:8] + LATER_OWN["turkey"][:2] + LATER_OWN["pork"]},
                "ground chicken": "R101", "ground turkey": "R101", "ground beef": "R101",
                "heavy whipping cream": "PO 11-NOV", "parmesan cheese": "PO 11-NOV",
                "boneless chuck": "PO 11-NOV band mark", "fresh apples": "R98", "fresh apple": "R98",
                "bramley apples": "PO 11-NOV band mark", "bramley apple": "PO 11-NOV band mark", "artichoke heart": "R99",
                "flat leaf parsley": "R104", "flat-leaf parsley": "R104"}
for _base, _phrases in LATER_OWN.items():
    NAMED_OWN.setdefault(_base, [])
    NAMED_OWN[_base] = list(dict.fromkeys(NAMED_OWN[_base] + _phrases))
# Renames by later PO rulings: printed food -> stored food.
LATER_RENAME = {
    "fresh apples": "apples", "fresh apple": "apple",   # R98: `fresh` dropped for apples only
    "bramley apples": "apples", "bramley apple": "apple",   # PO 11-NOV band mark on rank 3847; number as printed (R55)
    "artichoke heart": "artichoke hearts",              # R99
    "flat leaf parsley": "parsley", "flat-leaf parsley": "parsley",   # R104 (PO diff marks 11-NOV; `italian parsley` OK)
}


def later_food(food: str, raw: str, taken: frozenset = frozenset()) -> str:
    """The food a later PO ruling gives this line (5.9 item 10), else `food` unchanged: a LATER_RENAME of the food,
    or the longest LATER_OWN phrase under it that the line prints and that is not already another food of the line
    (`taken`, folded)."""
    f = _fold(food)
    if f in LATER_RENAME:
        return LATER_RENAME[f]
    for p in sorted(LATER_OWN.get(f, []), key=len, reverse=True):
        if has_phrase(raw, p) and _fold(p) not in taken:
            return p
    return food


# R104 (PO diff marks 11-NOV, `run-diff-20261109-230652-20261111-162740/food-changes-PO-v1.csv`): on an OR line a word
# printed once belongs to every alternative. Plan v7 3.6 line 412 listed it as a defect ("the shared noun is not
# passed on"). Scope as the PO named it: ground meats, cheeses, fresh / frozen.
GROUND_MEATS = {"beef", "pork", "turkey", "chicken", "lamb", "sausage", "veal", "bison", "venison"}
CHEESES = {"parmesan", "pecorino", "pecorino romano", "romano", "asiago", "cheddar", "sharp cheddar", "white cheddar",
           "smoked cheddar", "gruyere", "swiss", "mozzarella", "provolone", "monterey jack", "jack", "pepper jack",
           "colby", "colby jack", "fontina", "gouda", "smoked gouda", "havarti", "muenster", "feta", "goat", "blue",
           "gorgonzola", "emmental", "emmentaler", "manchego", "cotija", "edam", "jarlsberg", "parmigiano reggiano",
           "grana padano", "mascarpone", "ricotta", "brie", "camembert", "halloumi"}
# PO 11-NOV (R104, R106, again on spot-check-validated-v2): "Gruyère cheese | sharp white cheddar --> Gruyère cheese |
# sharp white cheddar CHEESE". On a line that prints `cheese`, every food whose last word is a cheese name gets `cheese`.
CHEESE_WORDS = {"cheddar", "gruyere", "jack", "parmesan", "parmigiano", "reggiano", "parmigiano-reggiano", "mozzarella",
                "provolone", "swiss", "asiago", "romano", "pecorino", "gouda", "havarti", "fontina", "colby", "muenster",
                "emmental", "emmentaler", "manchego", "cotija", "gorgonzola", "jarlsberg", "comte", "appenzeller", "edam",
                "feta", "goat", "blue", "ricotta", "monterey"}


def cheese_names(foods: list, raw: str) -> list:
    """Each cheese name on a line that prints `cheese` ends in `cheese` (`sharp white cheddar` -> `sharp white cheddar
    cheese`). Names the readers keep alone (paneer, brie, mascarpone, queso fresco) are not in CHEESE_WORDS."""
    if not re.search(r"\bcheese\b", _fold(raw)):
        return foods
    out = []
    for f in foods:
        w = _fold(f).split()
        out.append(f"{f} cheese" if w and w[-1] in CHEESE_WORDS and w[-1] != "cheese" else f)
    return out


MEAT_MIX = "ground beef, pork, and veal mix"       # R104: PO "SEPARATE FOOD: ground beef, pork, and veal mix"
SEP = r"\s*(?:,|/|\bor\b|\band/or\b)\s*"


def shared_or_words(found: list, raw: str, relation) -> tuple:
    """R104: (foods, relation) with the once-printed word given to every alternative of an OR line."""
    t = _fold(raw)
    if re.search(r"\bground beef,? pork,? and veal mix\b", t):
        rest = [f for f in found if _fold(f) not in ("ground beef", "pork", "veal", "beef")]
        out = [MEAT_MIX] + rest
        return out, ("or" if len(out) > 1 else None)
    fs = [_fold(f) for f in found]
    if len(found) == 1 or not relation:                       # fresh / frozen of one food
        m = re.search(r"\b(fresh|frozen)\b[^;]{0,40}?(?:\bor\b|\band/or\b|/)[^;]{0,20}?\b(fresh|frozen)\b", t)
        base = re.sub(r"\s+", " ", re.sub(r"\b(fresh|frozen)\b", "", found[0] if found else "", flags=re.I)).strip()
        if len(found) == 1 and m and m.group(1) != m.group(2) and base \
                and not re.search(r"\b(canned|tinned|dried|dry)\b", base, re.I) \
                and not re.search(r"\bnot (fresh|frozen)\b", t):   # reader check 11 Nov: `canned corn`, `not frozen`
            return [f"fresh {base}", f"frozen {base}"], "or"
        return found, relation
    if relation != "or":
        return found, relation
    out = list(found)
    for i, f in enumerate(fs):                                # `ground beef or turkey` -> ground turkey
        if f in GROUND_MEATS and not re.search(rf"\bground {re.escape(f)}\b", t):
            for g in fs[:i]:
                if g.startswith("ground ") and re.search(rf"\b{re.escape(g)}\b(?:{SEP}(?:lean\s+)?\w+)*?{SEP}(?:lean\s+)?{re.escape(f)}\b", t):
                    out[i] = f"ground {found[i]}"; break
    for i, f in enumerate(fs):                                # `pecorino or parmesan cheese` -> pecorino cheese
        if f in CHEESES and re.search(rf"\b{re.escape(f)}\b.*\bcheese\b", t) and len(fs) > 1:
            out[i] = f"{found[i]} cheese"
    return list(dict.fromkeys(out)), relation


# R108 (CC sets the rule from the PO's rulings, 11-NOV): a word the PO keeps (R51 fresh, ground, skin-on, fat words;
# R80 colours of real foods; R107 smoked, part-skim) printed directly before a food goes back into the food. Found by
# the blind reading of the 133,192 changed lines (`lean ground beef` stored as `ground beef`, 4,259 lines).
KEEP_BEFORE = ("extra-lean", "extra lean", "lean", "ground", "fresh", "skin-on", "smoked", "sharp", "low-fat", "lowfat",
               "reduced-fat", "reduced fat", "part-skim", "fat-free", "nonfat", "green", "red", "yellow")


def restore_printed_words(found: list, raw: str) -> list:
    """Each food with the keep-words printed directly before it on the line (a chain, nearest first)."""
    t = _fold(raw).replace(",", " ")
    out = []
    for f in found:
        ff = _fold(f)
        m = re.search(r"(?<![\w-])" + re.escape(ff) + r"(?![\w-])", t)
        if not m:
            out.append(f); continue
        before, added = t[:m.start()].rstrip(), []
        while True:
            w = next((k for k in KEEP_BEFORE if before.endswith(k) and (len(before) == len(k) or not before[-len(k) - 1].isalnum())
                      and k not in ff.split() and k not in added
                      and not (k == "fresh" and ff in ("apple", "apples"))), None)      # R98: `fresh` dropped for apples
            if not w:
                break
            added.insert(0, w); before = before[:-len(w)].rstrip()
        out.append(" ".join(added + [f]) if added else f)
    return out


def named_own_food(food: str, raw: str) -> bool:
    """True when `food` is a PO-named own food (NAMED_OWN phrase or a LATER_RENAME target) printed on the line as the
    ruling words it: such a line is accepted, decided by the PO (5.9 item 10)."""
    f = _fold(food)
    if any(_fold(p) == f for ps in NAMED_OWN.values() for p in ps):
        return has_phrase(raw, f)
    return any(t == f and has_phrase(raw, src) for src, t in LATER_RENAME.items())


HEADING_FOODS = {"seasoning", "salad", "chili", "biscuits"}  # R89
CLOVES_MEASURE = re.compile(r"\bcloves?\s+of\b", re.I)       # R89


def own_food_phrases() -> dict:
    """base food -> own-food phrases (as written in the ruling), from the named rulings and the R88 rows of the
    suggestions file. Lines are matched in lower case."""
    out = {k: list(v) for k, v in NAMED_OWN.items()}
    with open(SUGGESTIONS, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["suggestion"] != "RELEASE - own food":
                continue
            for seg in r["ruling"].split(";"):
                if "own food" in seg:
                    out.setdefault(r["food"], []).extend(re.findall(r"`([^`]+)`", seg))   # capitals as written (R78)
    return out


def _fold(text: str) -> str:
    """Lower case, accents removed: `Purée` -> `puree`."""
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").lower()) if not unicodedata.combining(c))


def has_phrase(text: str, phrase: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(_fold(phrase)) + r"(?!\w)", _fold(text)))


def own_food_line(food: str, raw: str, word: str, own: dict) -> str:
    """The PO-approved own food this line prints under its accepted food, or '' when none. The line is accepted
    with that food (PO 10 Nov: approved foods are not left pending)."""
    f = (food or "").lower()
    for p in sorted(own.get(f, []), key=len, reverse=True):   # R57: the longest printed phrase first
        if has_phrase(raw, p):
            return p
    return ""


def unresolved_line(food: str, raw: str, word: str) -> str:
    """A line under an accepted food whose own food is not approved by any ruling, or '' when none."""
    f = (food or "").lower()
    if f == "milk":                                          # R84: prefixed whole milk is not changed to milk
        w = (word or "").lower().strip()
        if "whole milk" in w and w != "whole milk":
            return w
    if f == "cloves" and CLOVES_MEASURE.search(raw or ""):   # R89: a measure; the food Y is not checked
        return "cloves of"
    return ""
