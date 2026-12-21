"""The PO's food decisions of 03-NOV applied after the food search. Read-only; used by phase5/food_cleanup.py.

Each food in output/food-master-view-20261103-073905-PO edits.csv with an `app food` cell follows that cell.
A cell that shortens the food always applies. A cell with alternatives or added words follows the words on the
line: nothing is added that the line does not say (PO 03-NOV: `1 cup parsley` stays `parsley`).
"""
from __future__ import annotations

import csv
import re
import unicodedata

from phase5.printed_pieces import printed_pieces
from phase5.plain_rulings import cheese_names, later_food, restore_printed_words, shared_or_words
from phase5.common import ROOT
from phase5.food_search import AS_WRITTEN, PHRASE_FOODS, core_phrase, fold, word_stem

PO_EDITS = ROOT / "output" / "food-master-view-20261103-073905-PO edits.csv"
PO_LATER = ROOT / "output" / "food-later-rows-to-decide-20261103-104402-POedits.csv"
PO_LINES = ROOT / "input" / "food-lists" / "food-po-lines-03NOV2026.csv"
# One decision per food from the full review of 03-NOV. KEEP, MAP, NOT_FOOD, NOT_ENGLISH; QUESTION is left as it is.
REVIEW = ROOT / "input" / "food-lists" / "food-master-review-03NOV2026.csv"
FINAL_REVIEW = ROOT / "input" / "food-lists" / "food-final-review-03NOV2026.csv"
PO_ANSWERS = ROOT / "input" / "food-lists" / "food-po-answers-03NOV2026.csv"
STRICT_REVIEW = ROOT / "input" / "food-lists" / "food-strict-review-03NOV2026.csv"
UNRESOLVED_REVIEW = ROOT / "input" / "food-lists" / "food-unresolved-review-03NOV2026.csv"
LINE_CORRECTIONS = ROOT / "input" / "food-lists" / "food-line-corrections-03NOV2026.csv"
LINE_DECISIONS = ROOT / "input" / "food-lists" / "food-line-decisions-04NOV2026.csv"
LINE_REVIEW = ROOT / "input" / "food-lists" / "food-line-review-05NOV2026.csv"
NOT_RECIPES = ROOT / "input" / "food-lists" / "not-recipes-05NOV2026.csv"
NOT_ENGLISH_FOODS = ROOT / "input" / "food-lists" / "food-not-english-05NOV2026.csv"
FOREIGN_RECIPES = ROOT / "input" / "food-lists" / "recipes-foreign-foods-05NOV2026.csv"
# Why a line's food was refused, for the recipe flag. NOT_FOOD lines just have no food.
# PO 03-NOV: we use what is in the recipe. A foreign word or a product name on a line is a food; only a whole page is not English.
REFUSED = {"SPELLING": "MISSPELLED"}
LINE_REASON = {"SPELLING": "MISSPELLED", "NOT_FOOD": ""}
# Verdicts of the unresolved-line review no longer in force; these lines go through the phrase decisions
SUPERSEDED_VERDICTS = {"UNCLEAR", "BRAND_ONLY", "NOT_ENGLISH"}
# PO 03-NOV: all lettuce varieties in full; same for onion. Earlier cells sent them to the main food.
VARIETY_MAIN = {"lettuce", "onion", "onions"}
NOT_A_VARIETY = {"lettuce wraps"}
NOT_A_FOOD = re.compile(r"not a food", re.I)
# PO 03-NOV messages, later than the cells in the files
OVERRIDE = {"pork loin": "pork", "lamb loin": "lamb", "venison loin": "venison", "cod loin": "cod",   # PO: loin is an ignored word
            "semisweet chocolate chips": "semisweet chocolate", "semi sweet chocolate chips": "semisweet chocolate",
            "semi sweet chocolate": "semisweet chocolate", "semisweet chocolate": "semisweet chocolate",
            "ro tel tomatoes": "tomatoes"}
# Bare words with no food of their own unless the line says the longer food (PO 03-NOV)
NOT_WITHOUT_OPTION = {"muffin", "sushi", "candied", "margarita", "sausage casings", "manhattan", "bbq"}
FOLLOW_EXTRA = {"evoo": ["olive oil"]}    # "EVOO (extra-virgin olive oil)" is olive oil; a bare EVOO stays (PO 03-NOV)
REVIEWED_ROWS = 1530
NOTE = re.compile(r"\s*(?:-\s*)?(?:‼️|\bPO\b|\(PO|THIS IS|these are|NOT standalone|\(if |,\s*canned).*$", re.S)
TYPOS = {"that chiles": "thai chiles", "pook": "pork", "reeze-dried": "freeze-dried"}
MOVED = {"red chilli": "ricotta"}             # PO 03-NOV: the entry on `red chilli` was meant for the row above
LEFT_AS_LINE = {"icing sugar", "rye bread", "naan bread"}   # PO 03-NOV: "can maybe be"; naan bread has no single reading
RENAMED = {"drumsticks", "wings", "lager"}    # the cell does not repeat the line's word and still always applies
# PO 03-NOV: keep `fresh` for herbs and fruits when the line says it. The members are from this work, not a PO list,
# except ginger, mushrooms, spinach, chives and blueberries, which are from the PO's cells.
KEEP_FRESH = {
    "parsley", "cilantro", "basil", "thyme", "mint", "dill", "sage", "tarragon", "rosemary", "oregano", "marjoram",
    "coriander", "chives", "lemongrass", "chervil", "bay leaves", "curry leaves", "coriander leaves", "herbs", "ginger",
    "mushrooms", "spinach", "apples", "apricots", "bananas", "blackberries", "blueberries", "cantaloupe", "cherries",
    "cranberries", "figs", "fruit", "grapes", "lemons", "limes", "mango", "melon", "nectarines", "oranges", "papaya",
    "peaches", "pears", "pineapple", "plums", "pomegranate", "raspberries", "strawberries", "berries",
}
# PO 03-NOV: `frozen` is ignored except for fruit and vegetables. The members are from this work, not a PO list.
KEEP_FROZEN = (KEEP_FRESH - {"parsley", "cilantro", "basil", "thyme", "mint", "dill", "sage", "tarragon", "rosemary", "oregano", "marjoram",
                             "coriander", "chives", "lemongrass", "chervil", "bay leaves", "curry leaves", "coriander leaves", "herbs",
                             "ginger", "mushrooms"}) | {
    "peas", "corn", "broccoli", "cauliflower", "green beans", "carrots", "edamame", "okra", "brussels sprouts", "vegetables",
    "mixed vegetables", "lima beans", "butternut squash", "artichoke hearts", "kale", "banana", "mango", "avocado", "petits pois"}
MAIN_FOODS = {"tomato": "tomatoes", "tomatoes": "tomatoes", "potato": "potatoes", "potatoes": "potatoes"}
NOT_A_VARIANT = re.compile(r"\b(?:sweet|sun|dried|canned|tinned|crushed|diced|mashed|instant|rotel|ro|fire|oil|pureed|"
                           r"stuffed|cream|fried|tater)\b")
# PO 03-NOV: meats revert to the animal; a cut that does not name the animal stays. Chicken applies everywhere; the
# others only below the reviewed rows, because the PO's cells keep some of them (`pork loin`, `beef chuck`).
CUT = r"(?:breasts?|thighs?|legs?|wings?|drumsticks?|tenders?|tenderloins?|cutlets?|fillets?|filets?|mince|quarters?|" \
      r"chops?|shoulders?|shanks?|strips?|pieces)"
CHICKEN_CUT = re.compile(rf"^(?:boneless |skinless |bone in |skin on )*chicken {CUT}$")
OTHER_CUT = re.compile(rf"^(turkey|duck|lamb|pork|beef) {CUT}$")


def _words(text: str) -> set:
    return {w[:-1] if w.endswith("s") and not w.endswith("ss") else w for w in fold(text).split()}


def _form(text: str) -> str:
    return " ".join(word_stem(w) for w in fold(text).split())


def _only_form(food: str, target: str) -> bool:
    """A model review moved a food to its other singular or plural form. PO 03-NOV: not wanted; the line's form is looked up."""
    return _form(food) == _form(target)


def _on_line(option: str, line: str) -> bool:
    """All the option's words are on the line; "semi-sweet" also matches "semisweet"."""
    return _words(option) <= _words(line) or fold(option).replace(" ", "") in " ".join(
        a + b for a, b in zip(fold(line).split(), fold(line).split()[1:] + [""])) or \
        all(w in _words(line) for w in fold(_join_prefix(option)).split())


def _join_prefix(option: str) -> str:
    """ "semi sweet chocolate" -> "semisweet chocolate". """
    words = fold(option).split()
    return " ".join(["".join(words[:2]), *words[2:]]) if len(words) > 2 else option


def load_rulings() -> dict:
    """food (folded) -> {always: food or None, follow_line: [foods], row: rank in the PO's file}."""
    rulings = {}
    with open(PO_EDITS, encoding="utf-8-sig", newline="") as fh:
        for row, line in enumerate(csv.reader(fh), 0):
            if not row:
                continue
            food, cell = fold(line[0]), NOTE.sub("", line[9] if len(line) > 9 else "").strip(" .")
            rulings.setdefault(food, {"always": None, "follow_line": [], "row": row})["row"] = row
            target = fold(MOVED.get(line[0], line[0]))
            if not cell or line[0] in LEFT_AS_LINE:
                continue
            for wrong, right in TYPOS.items():
                cell = cell.replace(wrong, right)
            options = [o.strip().lower() for o in re.split(r"\s*/\s*|\s+OR\s+", cell) if o.strip()]   # 5.9 item 10: no `fresh` strip (R51)
            entry = rulings.setdefault(target, {"always": None, "follow_line": [], "row": row})
            if len(options) == 1 and (_words(options[0]) <= _words(target) or line[0] in RENAMED):
                entry["always"] = options[0]
            else:
                entry["follow_line"] = options
    with open(PO_LATER, encoding="utf-8-sig", newline="") as fh:
        for line in csv.DictReader(fh):
            cell = line["food_after"].strip()
            if not cell or line["state"].startswith("applied"):
                continue
            entry = rulings.setdefault(fold(line["food"]), {"always": None, "follow_line": [], "row": REVIEWED_ROWS})
            if NOT_A_FOOD.search(cell):
                entry["always"] = ""
            elif _words(cell) <= _words(line["food"]):
                entry["always"] = cell.lower()
            else:
                entry["follow_line"] = [cell.lower()]
    if REVIEW.exists():
        with open(REVIEW, encoding="utf-8", newline="") as fh:
            for line in csv.DictReader(fh):
                key = fold(line["food"])
                if key in rulings and (rulings[key]["always"] is not None or rulings[key]["follow_line"]):
                    continue                                     # a PO cell stands
                entry = rulings.setdefault(key, {"always": None, "follow_line": [], "row": REVIEWED_ROWS})
                if line["decision"] == "MAP" and line["target"].strip() and not _only_form(line["food"], line["target"]):
                    entry["always"] = line["target"].strip().lower()
                elif line["decision"] == "NOT_FOOD":
                    entry["always"] = ""
    with open(PO_ANSWERS, encoding="utf-8", newline="") as fh:   # the newest PO word on a food
        for line in csv.DictReader(fh):
            entry = rulings.setdefault(fold(line["food"]), {"always": None, "follow_line": [], "row": REVIEWED_ROWS})
            entry["always"] = None if line["always"] == "(none)" else line["always"]
            entry["follow_line"] = [o for o in line["follow_line"].split(" | ") if o]
            entry["no_match_empty"] = entry["always"] is None and fold(line["food"]) in NOT_WITHOUT_OPTION
            entry["flag"] = line["flag"]
    if FINAL_REVIEW.exists():                                    # last pass over the whole list; PO decisions were protected when it was built
        with open(FINAL_REVIEW, encoding="utf-8", newline="") as fh:
            for line in csv.DictReader(fh):
                entry = rulings.setdefault(fold(line["food"]), {"always": None, "follow_line": [], "row": REVIEWED_ROWS})
                if line["verdict"] == "MAP" and line["target"] and not _only_form(line["food"], line["target"]):
                    entry.update(always=line["target"], follow_line=[])
                elif line["verdict"] == "REJECT":
                    entry.update(always="", follow_line=[])
    if STRICT_REVIEW.exists():                                   # strict pass of 03-NOV evening, only foods the PO has not ruled on
        with open(STRICT_REVIEW, encoding="utf-8", newline="") as fh:
            for line in csv.DictReader(fh):
                entry = rulings.setdefault(fold(line["food"]), {"always": None, "follow_line": [], "row": REVIEWED_ROWS})
                if line["verdict"] == "RENAME" and line["target"]:    # only when the line says the longer name
                    entry.update(always=None, follow_line=[line["target"].lower()])
                elif line["verdict"] == "MAP" and line["target"]:     # a retailer's name on a line that names a plain food
                    entry.update(always=line["target"], follow_line=[])
                elif line["verdict"] in ("NOT_FOOD", "SPELLING"):
                    entry.update(always="", follow_line=[], refused=REFUSED.get(line["verdict"], ""), strict=True)
    if AS_WRITTEN.exists():                                      # PO 03-NOV: we do not rewrite; a PO cell above row REVIEWED_ROWS was not moved to this list
        for ln in open(AS_WRITTEN, encoding="utf-8"):
            if ln.strip() and not ln.startswith("#") and fold(ln) in rulings:
                rulings[fold(ln)].update(always=None, follow_line=[])
    for key, entry in rulings.items():
        if entry.get("always") and fold(entry["always"]) in VARIETY_MAIN and key not in VARIETY_MAIN and key not in NOT_A_VARIETY:
            entry["always"] = None
    # 5.9 item 10 (R55): an `apple` ruling follows the printed number (`1 bramley apple` -> `apple`); the 03-NOV
    # rule "apples is the food for the varieties" is replaced (app_food).
    for key, food in OVERRIDE.items():
        rulings.setdefault(key, {"always": None, "follow_line": [], "row": REVIEWED_ROWS}).update(always=food, follow_line=[])
    for key, options in FOLLOW_EXTRA.items():
        rulings.setdefault(key, {"always": None, "follow_line": [], "row": REVIEWED_ROWS})["follow_line"] = options
    return rulings


def load_po_lines() -> dict:
    """Exact line -> (foods, relation) from the PO's cells in the no-match file."""
    with open(PO_LINES, encoding="utf-8", newline="") as fh:
        return {r["line"]: ([f for f in r["foods"].split(" | ") if f], r["relation"] or None) for r in csv.DictReader(fh)}


def _by_family(food: str, key: str, row: int) -> str:
    if CHICKEN_CUT.match(key):
        return "chicken"
    if row <= REVIEWED_ROWS:
        return food
    last = key.split()[-1]
    if last in MAIN_FOODS and len(key.split()) > 1 and not NOT_A_VARIANT.search(key):
        return MAIN_FOODS[last]
    cut = OTHER_CUT.match(key)
    return cut.group(1) if cut else food


def _with_fresh(food: str, line_words: str) -> str:
    if fold(food) not in KEEP_FRESH:
        return food
    stem = re.escape(fold(food).rstrip("s"))
    said = re.search(rf"\bfresh(?! or )(?: \w+){{0,3}}? {stem}\w*\b|\b{stem}\w* fresh\b", line_words)
    return f"fresh {food}" if said else food


def _with_frozen(food: str, line_words: str) -> str:
    if fold(food) not in KEEP_FROZEN:
        return food
    stem = re.escape(fold(food).rstrip("s"))
    said = re.search(rf"(?<!or )\bfrozen(?! or )(?: \w+){{0,2}}? {stem}\w*\b|\b{stem}\w* frozen\b", line_words)
    return f"frozen {food}" if said else food


def app_food(food: str, line: str, rulings: dict) -> str:
    key = fold(food)
    if not key:
        return ""
    rule = rulings.get(key) or {"always": None, "follow_line": [], "row": REVIEWED_ROWS + 1}
    line_words = fold(line)
    out = food
    if rule["always"] == "":
        return ""
    if rule["always"]:
        out = rule["always"]
        for _ in range(4):                                # "kirby cucumbers" -> "cucumber" -> "cucumbers"
            follow = rulings.get(fold(out))
            if not follow or follow["always"] is None or fold(follow["always"]) == fold(out):
                break
            out = follow["always"]
        if not out:
            return ""
    elif rule["follow_line"]:
        on_line = [o for o in rule["follow_line"] if _on_line(o, line)]
        if not on_line and rule.get("no_match_empty"):
            return ""
        out = max(on_line, key=lambda o: len(fold(o))) if on_line else food
    if fold(out) in ("apple", "apples"):                 # R55: the printed number (5.9 item 10)
        out = "apples" if re.search(r"\bapples\b", line_words) else "apple"
    # plan v5 step 6, R53: no merge on naming; `_by_family` (cuts to the animal, tomato/potato merge) is not called.
    # The fresh/frozen lists stay until the step 2 food list holds `fresh basil` etc.; removing them now drops `fresh` (R51).
    return _with_frozen(_with_fresh(out, line_words), line_words)


def load_line_corrections() -> dict:
    """(start of a line, food given) -> the food the line says, or "" when it names none. From the reader audit of foods whose word is not on the line."""
    with open(LINE_CORRECTIONS, encoding="utf-8", newline="") as fh:
        return {(r["line_start"], r["wrong_food"]): r["food"] for r in csv.DictReader(fh)}


def load_line_decisions() -> dict:
    """Exact line -> foods, from reading every line with no food, 04-NOV (P5-R69). Empty when the line names no food."""
    if not LINE_DECISIONS.exists():
        return {}
    with open(LINE_DECISIONS, encoding="utf-8", newline="") as fh:
        return {r["line"]: [f.strip() for f in r["foods"].split(" | ") if f.strip()] for r in csv.DictReader(fh)}


def load_line_review() -> dict:
    """Exact line -> (verdict, printed words, foods), from reading every line that still had no food, 05-NOV (PO).
    FOOD and SPELLING carry foods; not_a_food, no_food_word, foreign and latin_name are the reason a line has none; PO is left for the PO."""
    if not LINE_REVIEW.exists():
        return {}
    with open(LINE_REVIEW, encoding="utf-8", newline="") as fh:
        return {r["line"]: (r["verdict"], [x.strip() for x in r["word"].split(";") if x.strip()], [x.strip() for x in r["food"].split(";") if x.strip()])
                for r in csv.DictReader(fh)}


def load_not_recipes() -> set:
    """URLs that are not recipes: illegal drugs and medicine, and rejected domains (PO 05-NOV)."""
    if not NOT_RECIPES.exists():
        return set()
    with open(NOT_RECIPES, encoding="utf-8", newline="") as fh:
        return {r["url"] for r in csv.DictReader(fh)}


def load_not_english_foods() -> set:
    """Foods that live in foreign recipes; they stay off the food list (PO 05-NOV). `dahi` on English recipes is not among them."""
    if not NOT_ENGLISH_FOODS.exists():
        return set()
    with open(NOT_ENGLISH_FOODS, encoding="utf-8", newline="") as fh:
        return {r["food"] for r in csv.DictReader(fh)}


def load_foreign_recipes() -> set:
    """Recipes labelled `en` whose foods are at least half not English. They leave the food flow; the label belongs to the language stream."""
    if not FOREIGN_RECIPES.exists():
        return set()
    with open(FOREIGN_RECIPES, encoding="utf-8", newline="") as fh:
        return {r["url"] for r in csv.DictReader(fh)}


def load_unresolved() -> dict:
    """Exact line -> (verdict, food) from the review of lines flagged as unresolved."""
    if not UNRESOLVED_REVIEW.exists():
        return {}
    with open(UNRESOLVED_REVIEW, encoding="utf-8", newline="") as fh:
        return {r["line"]: (r["verdict"], r["food"].strip().lower()) for r in csv.DictReader(fh)}


def apply_rulings(found: list[str], line: str, rulings: dict) -> list[str]:
    out = []
    for food in found:
        new = app_food(food, line, rulings)
        if new and new not in out:
            out.append(new)
    if found and not out:                                 # "chocolate cake": the bare word `cake` is refused, the phrase has its own decision
        out = [f for f in PHRASE_FOODS.get(core_phrase(line), []) if not rulings.get(fold(f), {}).get("strict")]
    return out


from phase5.raw_clean import INVISIBLE, NUMERO, NUMERO_MARK, RAW_MARKS, clean_raw, needs_clean_raw  # noqa: E402,F401  moved (25 Nov)


# ---- One naming step (plan v5 step 6): phase5/food_cleanup.py and phase5/loader.py name every line with
# line_food_keys, so a reload gives the same foods as the cleanup run. Moved unchanged from phase5/food_cleanup.py.
import re

from phase5 import line_rules
from phase5.food_search import foods_on_line
from phase5.latin_script import NON_LATIN, is_latin, latin_text

PO_LINE_FOODS = load_po_lines()
UNRESOLVED = load_unresolved()
CORRECTIONS = load_line_corrections()
DECIDED_LINES = load_line_decisions()
REVIEWED_LINES = load_line_review()
NOT_RECIPE_URLS = load_not_recipes()
NOT_ENGLISH_FOOD_NAMES = load_not_english_foods()
FOREIGN_RECIPE_URLS = load_foreign_recipes()
OR_WORD = re.compile(r"\bor\b|/", re.I)


def reviewed_keys(line: dict, printed: str, rulings: dict) -> dict:
    """A line read on 05-NOV: `word` keeps the printed words, `food` the food, `no_food_reason` why a line has none."""
    verdict, words, foods = REVIEWED_LINES[printed]
    out = {**line, "word": None, "phrase": None, "phrases": None, "food": None, "foods": None, "food_relation": None, "no_food_reason": None}
    if needs_clean_raw(printed):
        out["raw_clean"] = clean_raw(printed)
    pairs = []
    for i, food in enumerate(foods):
        ruled = apply_rulings([food], printed, rulings)   # a PO decision on the food stands
        if ruled:
            pairs.append({"word": words[i] if len(words) == len(foods) else None, "food": ruled[0]})
    if len(pairs) > 1:                                    # 5.9 item 5: a piece with no reviewed word takes its printed text
        for p, w in zip(pairs, printed_pieces(printed, [p["food"] for p in pairs])):
            p["word"] = p["word"] or w
    elif pairs and not pairs[0]["word"]:
        pairs[0]["word"] = words[0] if words else pairs[0]["food"]
    if len(pairs) == 1:
        out.update(word=pairs[0]["word"], food=pairs[0]["food"])
    elif pairs:
        out.update(foods=pairs, food_relation="or" if OR_WORD.search(printed) else "and")
    elif verdict not in ("FOOD", "SPELLING", "PO"):
        out["no_food_reason"] = verdict
    elif verdict != "PO":
        out["no_food_reason"] = "not_a_food"              # a PO decision rejected the food
    return out


def line_food_keys(line: dict, domain: str, vocab: dict, rulings: dict, cache: dict) -> dict:
    """The line's food keys, with foods that live in foreign recipes taken off (PO 05-NOV)."""
    out = line_keys(line, domain, vocab, rulings, cache)
    if out.get("food") and out["food"].lower() in NOT_ENGLISH_FOOD_NAMES:
        out.update(word=None, phrase=None, food=None, no_food_reason="foreign")
    elif out.get("foods"):
        kept = [x for x in out["foods"] if x["food"].lower() not in NOT_ENGLISH_FOOD_NAMES]
        if not kept:
            out.update(foods=None, phrases=None, food_relation=None, no_food_reason="foreign")
        elif len(kept) == 1:
            out.update(word=kept[0]["word"], phrase=kept[0]["word"], food=kept[0]["food"], foods=None, phrases=None, food_relation=None)
        elif len(kept) < len(out["foods"]):
            out.update(foods=kept, phrases=[x["food"] for x in kept])
    return latin_foods(out, line.get("raw") or "")


def latin_foods(out: dict, printed: str) -> dict:
    """No food in non-Latin script reaches the master (PO 8-NOV), whatever its source (PO line, decision, search).
    A line left with no food because its words are in another script gets reason `not_latin_script`."""
    if out.get("food") and not is_latin(out["food"]):
        out.update(word=None, phrase=None, food=None)
    elif out.get("foods"):
        kept = [x for x in out["foods"] if is_latin(x["food"])]
        if not kept:
            out.update(foods=None, phrases=None, food_relation=None)
        elif len(kept) == 1:
            out.update(word=kept[0]["word"], phrase=kept[0]["word"], food=kept[0]["food"], foods=None, phrases=None, food_relation=None)
        elif len(kept) < len(out["foods"]):
            out.update(foods=kept, phrases=[x["food"] for x in kept])
    if not (out.get("food") or out.get("foods")) and not out.get("no_food_reason") and NON_LATIN.search(printed):
        out["no_food_reason"] = "not_latin_script"
    return out


def _name_decisions() -> dict:
    """Single-name decisions of the diff reading (R61 brand, cleaning): old name -> new name; '' = not a food.
    Rows whose decision is several foods are line decisions and are not renames."""
    from phase5.food_search import fold
    found = sorted((ROOT / "ingredient-cleanup").glob("master-view-diff-read-*.csv"))
    out = {}
    for path in found[-1:]:
        with open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                new = (r["new_food"] or "").strip()
                if "|" in new or fold(new) == fold(r["food"]):
                    continue
                out[fold(r["food"])] = "" if r["verdict"] == "NOT_FOOD" else new
    return out


NAME_DECISIONS = _name_decisions()


def _final_names() -> dict:
    """Final review (R66, item 17): food -> ([final foods], relation); [] = not a food. Newest file wins."""
    from phase5.food_search import fold
    found = sorted((ROOT / "ingredient-cleanup").glob("final-names-*.csv"))
    out = {}
    for path in found[-1:]:
        with open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                foods = [f.strip() for f in (r["final_food"] or "").split("|") if f.strip()]
                out[fold(r["food"])] = (foods, r["relation"] or None)
    return out


FINAL_NAMES = _final_names()


def _renamed(found: list[str]) -> list[str]:
    return _renamed_rel(found)[0]


def _renamed_rel(found: list[str]) -> tuple[list[str], str | None]:
    """Diff-reading renames, then the final review names. A name read as several foods gives their relation."""
    from phase5.food_search import fold
    out, rel = [], None
    for f in found:
        f = NAME_DECISIONS.get(fold(f), f)
        if not f:
            continue
        foods, r = FINAL_NAMES.get(fold(f), ([f], None))
        if r and len(foods) > 1:
            rel = r
        out += foods
    return list(dict.fromkeys(out)), rel


def _line_foods(printed: str, text: str, vocab: dict, rulings: dict, cache: dict) -> tuple:
    if text not in cache:
        verdict, reviewed = UNRESOLVED.get(printed, ("", ""))
        if printed in PO_LINE_FOODS:
            found, relation = PO_LINE_FOODS[printed]
        elif printed in DECIDED_LINES:
            found = apply_rulings(DECIDED_LINES[printed], text, rulings)
            relation = "or" if len(found) > 1 else None
        elif verdict and verdict not in SUPERSEDED_VERDICTS:
            found, relation = (apply_rulings([reviewed], text, rulings) if verdict == "FOOD" and reviewed else []), None   # a PO decision on the food stands
        else:
            # R109 (PO 11-NOV): food subcategories in brackets are ignored when the text outside names a food
                        # PO 11-NOV: "this can also apply to parsley (fresh or dried) and all similar. we need to KISS": every bracket
            # goes except one naming an alternative food (`(or …)`, `(Can also use more cheddar)`, R106)
            keep = lambda m: m.group(0) if re.match(r"\(\s*(or\b|can also\b|you can (?:also )?use\b|or use\b|alternatively\b)",
                                                    m.group(0), re.I) else " "
            outside = re.sub(r"\s+", " ", re.sub(r"\([^()]*\)", keep, text)).strip()
            found, relation = foods_on_line(outside, vocab) if outside != text else ([], None)
            if found:
                text = outside
            else:
                found, relation = foods_on_line(text, vocab)
            found = apply_rulings(found, text, rulings)
            found = apply_rulings(list(dict.fromkeys(f for f in (CORRECTIONS.get((printed[:110], x), x) for x in found) if f)), text, rulings)
        one = len(found) == 1
        found, name_rel = _renamed_rel(found)             # diff reading (R61) and final review (R66) names, until step 2
        relation = name_rel if one and name_rel else relation
        # 5.9 item 10: later PO rulings win (R102); a food whose ruling phrase is already another food on the line is
        # kept (`chicken thighs … or wings`: `chicken` does not become a second `chicken thighs`; run diff 11 Nov)
        have = frozenset(fold(f) for f in found)
        found = list(dict.fromkeys(later_food(f, text, have - {fold(f)}) for f in found))
        found, relation = shared_or_words(found, text, relation if len(found) > 1 else None)   # R104
        found = list(dict.fromkeys(restore_printed_words(found, printed)))   # R108: keep-words printed before a food
        found = list(dict.fromkeys(cheese_names(found, printed)))           # PO: cheese names on a cheese line
        cache[text] = (found, relation if len(found) > 1 else None)
    return cache[text]


def line_keys(line: dict, domain: str, vocab: dict, rulings: dict, cache: dict) -> dict:
    from phase5.loader import is_heading                  # here, not at the top: phase5/loader.py imports this module
    printed = line.get("raw") or ""
    if printed in REVIEWED_LINES:
        out = reviewed_keys(line, printed, rulings)
        # a 05-NOV review food in non-Latin script ('Cream قشطة', 'hеаvу сrеаm') is read again below (PO 8-NOV)
        if all(is_latin(f) for f in [x["food"] for x in out.get("foods") or []] + ([out["food"]] if out.get("food") else [])):
            return out
    if is_heading(printed):                               # a heading or equipment line names no food
        return {**line, "word": None, "phrase": None, "phrases": None, "food": None, "foods": None,
                "food_relation": None, "no_food_reason": "not_a_food"}
    text, _ = line_rules.apply(domain, printed)
    found, relation = _line_foods(printed, text, vocab, rulings, cache)
    # PO 8-NOV, no non-Latin entries: a line with non-Latin script whose reading gives no food or a non-Latin food is
    # read again with look-alike letters folded and the non-Latin script removed. A Latin food read as written stays.
    if NON_LATIN.search(text) and not (found and all(is_latin(f) for f in found)):
        found, relation = _line_foods(printed, latin_text(text), vocab, rulings, cache)
    out = dict(line)
    if needs_clean_raw(printed):                          # `raw` stays; the shopping list reads raw_clean when present
        out["raw_clean"] = clean_raw(printed)
    if len(found) == 1:
        out.update(word=found[0], phrase=found[0], phrases=None, food=found[0], foods=None, food_relation=None)
    elif found:
        out.update(word=None, phrase=None, phrases=found, food=None, food_relation=relation,   # 5.9 item 5: word = printed piece
                   foods=[{"word": w, "food": f} for w, f in zip(printed_pieces(printed, found), found)])
    else:
        out.update(word=None, phrase=None, phrases=None, food=None, foods=None, food_relation=None)
    return out
