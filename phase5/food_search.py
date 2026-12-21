"""Find the food values on an ingredient line: clean, split on or / and, longest approved string first (PO 02-NOV).

Read-only trial. `extract` is unchanged and no database is written.

    venv/bin/python -m phase5.food_search
"""
from __future__ import annotations

import csv
import difflib
import json
import random
import re
import sqlite3
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

from phase5.common import ROOT

RECIPES_DB = ROOT / "state" / "recipes.db"
PHASE5_DB = ROOT / "state" / "phase5.db"
PHASE4_DB = ROOT / "state" / "phase4.db"
CENSUS = ROOT / "output" / "ingredient-recipe-counts.csv"
ADDED = ROOT / "input" / "food-lists" / "food-add-02NOV2026.txt"
IGNORE_WORDS = ROOT / "input" / "food-lists" / "ignore-words.txt"
REVIEW = ROOT / "input" / "food-lists" / "food-list-review-02NOV2026.csv"
CANDIDATES = ROOT / "input" / "food-lists" / "food-candidates-review-03NOV2026.csv"
EXCEPTIONS = ROOT / "input" / "food-lists" / "food-exceptions-02NOV2026.csv"
NON_FOODS = ROOT / "input" / "food-lists" / "non-foods.txt"
KINDS_REVIEW = ROOT / "input" / "food-lists" / "food-kinds-review-03NOV2026.csv"
NO_MATCH_REVIEW = ROOT / "input" / "food-lists" / "food-no-match-review-03NOV2026.csv"
AS_WRITTEN = ROOT / "input" / "food-lists" / "food-as-written-03NOV2026.txt"
PHRASE_DECISIONS = ROOT / "input" / "food-lists" / "food-phrase-decisions-03NOV2026.csv"
OUT_DIR = ROOT / "output"

# compound-expand rows kept only with these prefixes and this many census recipes (PO 02-NOV: smoked is food,
# dried arguably). The count is a trial setting, not a PO ruling.
KEEP_PREFIX = ("dried ", "smoked ")
KEEP_PREFIX_MIN_RECIPES = 20
MAX_WORDS = 6
# Typed by hand in `expand_recipe_compounds`; the rest of that grid is generated.
HAND_TYPED = {"grapeseed oil", "coconut oil", "dried coconut flakes", "dried cuttlefish", "dried scallop",
              "vegan mozzarella", "vegan cheese", "soy sauce", "ají chile", "ají chiles"}
UNIT_WORDS = {"sprinkle", "teaspoon", "teaspoons", "tablespoon", "tablespoons", "tsp", "tsps", "tbsp", "tbsps", "tblsp", "tblsps",
              "cup", "cups", "can", "cans", "jar", "jars", "pack", "package", "packages", "packet", "box", "bag", "bunch",
              "pint", "pints", "quart", "quarts", "carton", "cartons", "square", "squares", "tub", "tubs", "sachet", "sachets", "squeeze", "shot", "shots", "tspns", "liter", "liters", "litre", "litres", "g", "gr", "gram", "grams", "kg", "ml", "cl", "l", "oz", "ounce", "ounces", "lb", "lbs", "pound", "pounds",
              "lg", "med", "sm", "clove", "cloves", "sprig", "sprigs", "stalk", "stalks", "stick", "sticks", "head", "heads",
              "slice", "slices", "bulb", "bulbs", "of", "inch", "inches", "pkg", "pkgs", "tbs", "pt", "bund", "purpose", "unit", "pinch", "dash", "x", "t", "c", "pc", "pcs", "piece", "pieces", "each", "brand", "cms",
              # MEASUREMENTS-TO-ADD-18NOV2026 (PO 18 Nov)
              "el", "tl", "päckchen", "packchen", "p",
              "taza", "tazas", "cucharada", "cucharadas", "cucharadita", "cucharaditas", "rebanada", "rebanadas",
              "cucchiaio", "cucchiai", "cucchiaii", "cucchiaino", "cucchiaini",
              "botte", "bottes", "pouchette", "pouchettes"}
FIRST_PREP = {"freshly", "coarsely", "finely", "thinly", "cold", "warm", "toasted", "roasted", "cooked", "thawed",
              "packed", "cracked", "crumbled", "drained", "extra", "additional", "your", "some", "good"}
NOT_EQUIPMENT = {"knife", "pipe", "pan", "skewer", "skewers", "toothpick", "toothpicks"}
NAME_WORDS = {"fat", "leaves", "stems", "balls", "cubes", "strips", "patties", "rings", "chunks", "florets"}
NOT_ALONE = {"brown", "crust", "skewer", "skewers", "temperature", "bones", "pastry",   # flow doc §3 and §4
             "base", "paste", "puree", "purée", "zest", "shells", "pieces", "spread", "spray", "extract",
             "roast", "breasts", "breast", "roll", "layer", "wheels", "bits", "curls", "hearts", "heart", "peel",
             "ribs", "fat-free", "flowers", "bar", "bars", "ribbons", "shavings", "essence", "liquor", "juices", "crumbs"}
PREP_END = re.compile(r"(?:ed|ly)$")
PREP_WORDS = {"beaten", "ground", "cut", "sliced", "chopped", "ripe", "fresh", "softened", "optional", "taste", "whole",
              "sifted", "melted", "minced", "diced", "peeled", "grated", "thin", "thick", "note", "notes", "see", "about",
              "room", "temperature", "large", "small", "medium", "hot", "cold", "warm", "divided", "more", "extra", "or",
              "torn", "full", "fat", "eg", "halves", "chunks", "rings", "branches", "cubes", "leaves", "florets", "strips",
              "stems", "balls", "only", "count", "on", "the", "vine", "wedges", "wedge", "tips", "pairs", "patties"}
NOT_PREP = {"red", "bread", "seed", "flaxseed", "linseed", "rapeseed", "shred", "fred", "family"}
TRAILING = {"half", "block", "choice", "soft", "organic", "wheel", "wheels"}
NO_SHARED_ENDING = {"butter", "honey", "sugar", "salt"}   # "butter or olive oil" is not "butter oil"
# A bare word of this kind after an unknown word is not that food: "Paneer Cheese" is not "cheese". Goes to review.
GENERIC_HEAD = {"cheese", "flour", "oil", "milk", "sauce", "syrup", "pasta", "bread", "juice", "pesto", "greens", "vinegar",
                "cream", "fruit", "rice", "steak", "seasoning", "mix", "spice", "spices", "dressing", "powder", "soup", "chips", "steaks", "sugar"}
# "Oil (vegetable or canola)" names vegetable oil or canola oil, not oil and vegetable (PO 03-NOV)
NAMED_UNDER = {"oil", "mushrooms", "mushroom", "milk", "stock", "broth", "vinegar", "flour", "beans", "cheese", "sugar", "seeds", "nuts"}
STOCK_WORDS = {"stock", "broth"}
# Text after the food that is not part of a food name: "salt adjust to taste", "Olive oil drizzle" (PO 03-NOV)
AFTER_FOOD = {"adjust", "a", "few", "pinches", "ts", "kcal", "drizzle", "squeeze", "hand", "full", "shavings", "twist", "lot",
              "at", "least", "acts", "as", "to", "per", "your", "choice", "extra", "virgin", "size", "pcs", "butt", "long",
              "grain", "enough", "dustless", "usda", "kosher", "flat", "leaf", "quantity", "needed", "garnish", "serve",
              "serving", "little", "bit", "splash", "glug", "generous", "scant", "heaped", "level", "rounded", "liberal", "edition",
              "barista", "cube", "cubes", "stale", "neutral", "unseasoned", "i", "we", "used", "mass", "raw", "runny", "pure",
              "lean", "light", "lukewarm", "overripe", "julienne", "frozen", "low", "sodium", "seedless", "skin", "bone", "removed",
              "well", "very", "seeds", "ends", "balances", "essential", "any", "color", "colour", "also", "approx", "broken",
              "uni", "table", "tea", "spoon"}
# A line starting with one of these is an instruction, not an ingredient.
INSTRUCTION = {"instructions", "stir", "add", "mix", "combine", "serve", "place", "preheat", "heat", "put", "pour", "refrigerate",
               "bake", "cook", "remove", "top", "tips", "description", "note", "notes", "directions", "method", "garnish", "if", "make",
               "season", "please", "in", "feel", "serves", "step", "total", "prep", "time", "to", "about"}
NOT_FOOD_BEFORE = {"plastic", "wooden", "aluminum", "aluminium", "metal", "bamboo", "cling", "foil", "paper"}
LOOSE_NOT = {"whole wheat"}
GROUP_WORDS = {"dressing", "sauce", "marinade", "filling", "topping", "toppings", "garnish", "glaze", "frosting", "icing", "crust",
               "dough", "batter", "base", "salad", "rub", "syrup", "soup", "stock", "broth", "seasoning", "spices", "bread", "meat",
               "vegetables", "fish", "optional"}
# Website, data-source and label text on a line is not part of it (no-match review 03-NOV)
LINE_NOISE = re.compile(r"\bNotify Me\b|\bAdd To Cart\b|\bSee the article\b|\bFNDDS\b|\bCanadian Nutrient File\b|\bPDO\b|\bPGI\b|"
                        r"\bLabel Rouge\b|\bSingle\s*(?:\([^)]*\)\s*)?∙.*$|\d+\s*-?\s*Pack\s*(?:\([^)]*\)\s*)?∙.*$|\d+(?:\s*-\s*\d+)?\s*(?:°\s*[FC]?|degrees)\b", re.I)
LOOSE_MAX_WORDS = 12
LOOSE_MAX_START = 4
S_AND_P = re.compile(r"(?<![\w&])s\s*&\s*p(?![\w&])", re.I)
SPELLING_REJECTED_FILE = ROOT / "input" / "food-lists" / "food-spelling-rejected-03NOV2026.txt"
SPELLING_REJECTED = re.compile(r"\b(?:" + "|".join(ln.strip() for ln in open(SPELLING_REJECTED_FILE, encoding="utf-8")
                                                   if ln.strip() and not ln.startswith("#")) + r")\b", re.I)
SEVEN_SPICE = re.compile(r"\b7[\s-]spices?\b", re.I)
ZEST_AND_JUICE = re.compile(r"\b(lemons?|limes?|oranges?)\s+(?:zest\s+(?:and\s+|&\s*|\+\s*)?juice|juice\s+(?:and\s+|&\s*|\+\s*)?zest)\b", re.I)
LEADING = {"one", "two", "three", "four", "a", "an", "the", "some", "of", "about"}

STUCK_UNIT = re.compile(r"(\d)(tbsp|tsp|cups?|kg|ml|oz|lbs?|g)([a-z]{3,})|(\d\s+)(tbsp|tsp|ml)([a-z]{3,})", re.I)   # PO 04-NOV: `1tspthyme`, `30gfine sea salt`, `100 mlrice vinegar` are a parse fault; `80grams` is a unit
# Equipment made of a food word (PO 03-NOV: popsicles are food, popsicle sticks are not)
EQUIPMENT_LINE = re.compile(r"\b(?:popsicle|lollipop|cake pop)\s+sticks?\b|\b(?:muffin|cupcake|flan|tart|loaf)\s+(?:tins?|pans?|liners?|cases?)\b|\bjulep\s+cups?\b|\bdrink cups?\b", re.I)
URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
BRACKET = re.compile(r"\([^)]*\)|\[[^\]]*\]|\{[^}]*\}")
NOT_OR_BRACKET = re.compile(r"\d|[½¼¾⅓⅔⅛]|^(?:see|note|optional|about|approx|i|we|for|to|if|made|"
                            r"preferably|use|using|plus|at|from|with|without|recipe|contains?|in|not|no|ribs|seeds removed|zest|juice|"
                            r"packed|whole|red or|green)\b", re.I)
# Examples named after these are OR values (PO 03-NOV: "all as part of OR")
EXAMPLES = re.compile(r"^(?:such as|e\.?g\.?,?|eg|ex:?|ex\.|like)\s+", re.I)
EXAMPLES_ON_LINE = re.compile(r"(?:\bsuch as|\be\.g\.?,?|(?<=[\s,])(?<!you )(?<!would )like)\s+([^()]+)", re.I)
OFFERED = re.compile(r"^(?:or(?:\s+sub(?:stitute)?(?:\s+with)?)?|can(?:\s+also)?\s+use|could(?:\s+also)?\s+use|you\s+can(?:\s+also)?\s+use|"
                     r"sub(?:stitute)?\s+with|i\s+used|we\s+used)\s+", re.I)
LIST_TAIL = re.compile(r"[,\s]*(?:etc\.?|or other\b.*|or a mix\b.*|or similar\b.*)\s*$", re.I)
WITH = re.compile(r"\bw/\s*", re.I)
JOIN = re.compile(r"\b(?:or|and)\b|&", re.I)
# "Juice of 1/4 lemon", "Juice from one lemon" -> lemon juice; "1, -, Lemon, juice only" likewise
PART_OF = re.compile(r"\b(juice|zest)\s+(?:(?:of|from)\s+)?(?:[\d/⁄½¼¾⅓⅔.\s-]|one|two|three|half|a|an|small|medium|large)*"
                     r"([^\W\d_]+?)s?\b", re.I)
PART_AFTER = re.compile(r"\b([^\W\d_]+?)s?\s*,\s*(juice|zest)(?:\s+only)?\s*$", re.I)
OPENS_NOTE = re.compile(r"^\s*(?:i(?=\s+(?:\w+ed|use|like|love|have|buy|prefer|recommend|think|got|would|am|was|find|make|always|usually|just|also|don't|can)\b)|"
                        r"we|i've|we've|there are|there is|get creative|step \d|you can|you may|if you)\b", re.I)   # "I small onion" is a line, not a note
GROUND_AFTER = re.compile(r"^(.*\s)?([^\W\d_]+)\s*,?\s+(?:freshly\s+)?ground\s*$", re.I)
OR_BRACKET = re.compile(r"\(\s*or\s+([^()]*)\)", re.I)
# R52 (PO): the note cut no longer cuts at plus, in, recipe, no, just. The other trigger words stay until the reading
# plan v5 5.3 gives them (with/from/not … read; such as/like/e.g./use as OR) is built; removing them before regresses PO lines.
CLAUSE = re.compile(r"\s(?:as|by|with|without|not|do|don't|at|from|for|into|use|using|save|brings|adds|add|enhances|infuses|helps|gives|provides|creates|see|directions|such as|like|e\.g\.|if|(?<![\d½¼¾⅓⅔⅛]\s)to(?!\s\d))(?:\s.*)?$", re.I)
HALF_AND_HALF = re.compile(r"\bhalf\s*(?:and|&|n)\s*half\b", re.I)
OPEN_BRACKET = re.compile(r"[(\[{].*$")
SEGMENT = re.compile(r"\s+(?:and/or|or/and|or|and)\s+|\s*&\s*|\s\+\s|(?<=[^\d\s])\s*/\s*(?=[^\d\s])|\s+[–—-]\s+", re.I)
DASH = re.compile(r"\s+[–—-]\s+")
from phase5.text_fold import WORD, fold  # noqa: E402,F401  moved to phase5/text_fold.py (25 Nov)


BRANDS_FILE = ROOT / "input" / "food-lists" / "brands.txt"
_brands = [ln.strip().lower() for ln in open(BRANDS_FILE, encoding="utf-8") if ln.strip() and not ln.startswith("#")]
# "callebaut cocoa" must not take the food off "Callebaut cocoa powder" when `callebaut` is already a brand
_brands = [b for b in _brands if " ".join(b.split()[:-1]) not in _brands]
BRANDS_RE = re.compile(r"(?<![\w'’])(?:" + "|".join(re.escape(b).replace("'", "['’]")
                       for b in sorted(_brands, key=len, reverse=True)) + r")(?![\w'’])", re.I) if _brands else None


def clean(text: str) -> str:
    text = text.replace("™", " ").replace("®", " ").replace("℠", " ")   # NFKC would turn ™ into the letters TM
    text = URL.sub(" ", unicodedata.normalize("NFKC", text))
    text = re.sub(r"(\d\s*)grams?\s+flour", r"\1g flour", text, flags=re.I)   # "100 gram flour" is not gram flour
    text = "".join(c for c in text if unicodedata.category(c) not in ("So", "Cn", "Co", "Cs"))   # includes ® and ™
    text = LINE_NOISE.sub(" ", text)
    return BRANDS_RE.sub(" ", text) if BRANDS_RE else text


def _with_name_word(foods: list | None, text: str) -> list | None:
    """The phrase key drops these words; on a decided phrase they are part of the name: `Calf fat` is `calf fat`, `dragon leaves` is `dragon leaves` (PO 04-NOV)."""
    if not foods:
        return foods
    words = fold(text).split()
    out = []
    for food in foods:
        have = fold(food).split()
        after = next((words[i + len(have)] for i in range(len(words) - len(have)) if words[i:i + len(have)] == have), "")
        out.append(f"{food} {after}" if after in NAME_WORDS else food)
    return out


def split_stuck_unit(text: str, vocab: dict) -> str:
    """A unit stuck to the next word: only when that word is known and unit plus word is not a word: `3grapes`, `2cupcakes`, `8 grape` stay."""
    known = _known_words(vocab)

    def repl(m):
        num, unit, rest = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(4), m.group(5), m.group(6))
        whole = (unit + rest).lower()
        if whole in UNIT_WORDS or whole in known or rest.lower() not in known:
            return m.group(0)
        return f"{num}{unit} {rest}"
    return STUCK_UNIT.sub(repl, text)


_KNOWN: dict = {}


def _known_words(vocab: dict) -> set:
    if id(vocab) not in _KNOWN:
        words = {w for k in vocab for w in k.split()} | PREP_WORDS | FIRST_PREP
        words |= {"fine", "extra"}
        _KNOWN[id(vocab)] = words
    return _KNOWN[id(vocab)]


EQUIPMENT_WORDS = re.compile(r"\b(?:liners?|cases?|tins?|pans?|skillets?|pots?|bowls?|jars?|glass(?:es)?|paper|foil|bags?|cutters?|moulds?|molds?|sticks?|skewers?|toothpicks?|string|twine|"
                             r"plastic wrap|cling film|saran wrap|corks?|mill|maker|basin|containers?|stencils?|lids?|thermometer|blender|processor|mixer|oven|grill|rack|sheet pan|baking sheet|tray|dish|ramekins?|board|spatula|whisk|knife|voucher|glue|tissue|box|cheesecloth|wood chips|"
                             r"smoking chips|bottle top|straws?|picks?|candles?)\b", re.I)
FALLBACK_MAX_WORDS = 14
NOT_AN_INGREDIENT = {"ingredients", "header", "making", "start", "look", "even", "first", "second", "third", "try", "use", "optional", "recipe"}
HEADING_ENDS = {"layer", "layers", "filling", "fillings", "crust", "topping", "toppings", "frosting", "icing", "base", "mixture", "dough", "batter", "glaze", "marinade", "assembly", "garnish"}


def whole_line_food(text: str, vocab: dict) -> list:
    """Last step on a line with no food (P5-R69: what is the food in this string; other words never block). The longest known food anywhere on the line,
    unless the line is equipment or an instruction: `1 cup Milk hydrates the mix` gives `milk`, `Cupcake Liners` gives nothing."""
    plain = OPEN_BRACKET.sub(" ", BRACKET.sub(" ", clean(text)))
    if EQUIPMENT_WORDS.search(clean(text)) or OPENS_NOTE.match(text):
        return []
    words = fold(plain).split()
    if not words or words[0] in NOT_AN_INGREDIENT or words[0] in INSTRUCTION or len(words) > FALLBACK_MAX_WORDS:
        return []
    if not re.search(r"\d|[½¼¾⅓⅔⅛]", text) and words[-1] in HEADING_ENDS:   # `CHEESE FILLING`, `Chocolate Layer`
        return []
    known = _known_words(vocab) | _dictionary()
    food_words = _known_words(vocab)
    for n in range(min(MAX_WORDS, len(words)), 0, -1):
        for i in range(len(words) - n + 1):
            key = " ".join(words[i:i + n])
            if not vocab.get(key) or key in NOT_ALONE or key in NOT_FOOD or key in UNIT_WORDS or key in PREP_WORDS or key in IGNORED:
                continue
            before, after = words[i - 1] if i else "", words[i + n] if i + n < len(words) else ""
            if (before and before not in known) or (after and after not in known):   # a misspelling next to it: `Egg Nodles` is not `egg`
                continue
            if after and after in food_words and after not in PREP_WORDS and after not in AFTER_FOOD:   # a longer food: `hazelnut filling` is not `hazelnuts`
                continue
            return [vocab[key]]
    return []


_WORDS: set = set()


def _dictionary() -> set:
    if not _WORDS and Path("/usr/share/dict/words").exists():
        _WORDS.update(ln.strip().lower() for ln in open("/usr/share/dict/words", encoding="utf-8", errors="ignore"))
    return _WORDS


def _core(part: str) -> str:
    return " ".join(w for w in fold(part).split() if w not in UNIT_WORDS and w not in PREP_WORDS and w not in LEADING
                    and w not in IGNORED and not is_prep(w))


def _has_core(part: str) -> bool:
    return bool(_core(part)) and not fold(part).startswith(("to ", "for ", "or ", "as "))


def _is_food(part: str, heads: list[str], vocab: dict) -> bool:
    core = _core(part)
    return bool(core) and (core in vocab or any(f"{core} {h}" in vocab for h in heads))


def named_parts(text: str, vocab: dict) -> list[str]:
    """Bracket text that names foods (PO 03-NOV). An offered alternative is read: "(or sherry vinegar)", "(can also use
    chicken broth)". A list or `such as` counts only if every part is a food: "(Danish, Stilton, Gorgonzola or Roquefort)".
    A note or a measure does not count: "(grease well and keep aside)", "(about 10 olives)".
    """
    heads = [w for w in fold(BRACKET.sub(" ", text)).split() if w in NAMED_UNDER]
    parts = []
    for inner in BRACKET.findall(text):
        inner = inner.strip("()[]{} ")
        offered = OFFERED.match(inner)
        if offered:
            parts += SEGMENT.split(inner[offered.end():].replace(",", " or "))
            continue
        listed = LIST_TAIL.sub("", EXAMPLES.sub("", inner))
        if NOT_OR_BRACKET.search(listed):
            continue
        items = [p for p in SEGMENT.split(listed.replace(",", " or ")) if p and fold(p)]
        if items and all(_is_food(p, heads, vocab) for p in items):
            parts += items
    on_line = EXAMPLES_ON_LINE.search(BRACKET.sub(" ", text))
    if on_line:
        items = [p for p in SEGMENT.split(LIST_TAIL.sub("", on_line.group(1)).replace(",", " or ")) if p and fold(p)]
        if items and all(_is_food(p, heads, vocab) for p in items):
            parts += items
    return [p for p in parts if p and fold(p)]


def bracket_foods(text: str, vocab: dict) -> list[str]:
    found = []
    parts = named_parts(text, vocab)
    heads = [w for w in fold(BRACKET.sub(" ", text)).split() if w in NAMED_UNDER]
    ending = fold(parts[-1]).split()[-1] if parts and len(fold(parts[-1]).split()) > 1 else ""
    for part in parts:
        hit = (vocab.get(f"{_core(part)} {ending}") if ending and len(_core(part).split()) == 1 else None) \
            or next((vocab[f"{_core(part)} {h}"] for h in heads if f"{_core(part)} {h}" in vocab), None) or search_part(part, vocab)
        if hit and hit != "mix" and hit not in found:
            found.append(hit)
    return found


def named_under_head(found: list[str], parts: list[str], vocab: dict) -> list[str]:
    """`Oil (vegetable or canola)` gives vegetable oil, canola oil; `oil` and bare `vegetable` go."""
    head = next((f for f in found if fold(f) in NAMED_UNDER or (fold(f).startswith("mixed ") and fold(f).split()[-1] in NAMED_UNDER)), None)
    if not head:
        return found
    head_word = fold(head).split()[-1]
    named, used = [], set()
    for part in [*parts, *[f for f in found if f != head]]:
        hit = vocab.get(f"{fold(part)} {head_word}")
        if hit and not (len(fold(part).split()) > 1 and fold(part) in vocab):   # "haricots verts" is already a food
            used.add(fold(part))
            used.add(fold(vocab.get(fold(part), part)))
            if hit not in named:
                named.append(hit)
    return list(dict.fromkeys(named + [f for f in found if f != head and fold(f) not in used])) if named else found


def _word_list() -> tuple[set, set]:
    """Plan v5 step 5 (R40, R51): explicit keep / drop words, ingredient-cleanup/word-list-keep-drop.csv."""
    keep, drop = set(), set()
    path = ROOT / "ingredient-cleanup" / "word-list-keep-drop.csv"
    if path.exists():
        with open(path, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                (keep if row["action"] == "keep" else drop).add(row["word"].lower())
    return keep, drop


KEEP_WORDS, DROP_WORDS = _word_list()
# R51 keep words are not taken out of PREP_WORDS: the longest lookup tries the full printed name first (`fresh basil`, `calf fat`
# through `_with_name_word`); the word is dropped only when the full name is not an approved food (plan v5 5.3).


def is_prep(word: str) -> bool:
    """A preparation word: the -ed/-ly ending or the explicit drop list (R40). The keep list does not exempt a word here:
    `crushed` is kept in `crushed tomatoes` because `longest` matches the full approved name first; after a food
    (`garlic crushed`) the full name is not approved, so the word is removed (plan v5 5.3)."""
    return (bool(PREP_END.search(word)) or word in DROP_WORDS) and word not in NOT_PREP


def trailing_ok(word: str) -> bool:
    return word in UNIT_WORDS or word in PREP_WORDS or word in NOT_FOOD or word in IGNORED or word in TRAILING \
        or is_prep(word)


def longest(segment: str, vocab: dict) -> str | None:
    """The longest approved string in the segment; the earliest one on a tie.

    A word after a match that is not a unit or prep word means the line names something longer than the match
    ("monk fruit sweetener" is not "fruit"), so that match is passed over. So is a generic word such as `cheese`
    straight after an unknown word.
    """
    words = fold(segment).split()
    for n in range(min(MAX_WORDS, len(words)), 0, -1):
        for i in range(len(words) - n + 1):
            key = " ".join(words[i:i + n])
            hit = vocab.get(key)
            if not hit or not all(trailing_ok(w) for w in words[i + n:]):
                continue
            before = words[i - 1] if i else ""
            if before in NOT_FOOD_BEFORE:
                continue
            if key in GENERIC_HEAD and before and not trailing_ok(before) and before not in LEADING \
                    and before not in IGNORED:
                continue
            return hit
    return None


def loose_longest(segment: str, vocab: dict) -> str | None:
    """Second pass for a line with no food: the food is near the start and the words after it are not a longer name."""
    words = fold(segment).split()
    if len(words) > LOOSE_MAX_WORDS or (words and words[0] in INSTRUCTION):
        return None
    for n in range(min(MAX_WORDS, len(words)), 0, -1):
        for i in range(min(LOOSE_MAX_START, len(words) - n + 1)):
            key = " ".join(words[i:i + n])
            hit = vocab.get(key)
            after = words[i + n] if i + n < len(words) else ""
            before = words[i - 1] if i else ""
            if not hit or key in LOOSE_NOT or before in NOT_FOOD_BEFORE:
                continue
            if key in GENERIC_HEAD and before and not trailing_ok(before) and before not in LEADING:
                continue
            if after and after not in AFTER_FOOD and not trailing_ok(after):
                continue
            return hit
    # A brand or unknown words in front: the line ends in a food. "SPAR Flour" is not reached: a generic word needs its kind.
    for n in range(min(MAX_WORDS, len(words)), 0, -1):
        key = " ".join(words[-n:])
        if key in vocab and vocab[key] and key not in GENERIC_HEAD and key not in LOOSE_NOT and len(words) > n \
                and words[-n - 1] not in NOT_FOOD_BEFORE:
            return vocab[key]
    return None


def search_part(part: str, vocab: dict) -> str | None:
    """The part up to a clause word, then the whole part ("1 cup plus 2 tablespoons sugar")."""
    return longest(CLAUSE.sub("", part), vocab) or longest(part, vocab)


def core_phrase(line: str) -> str:
    """The line's words without units, prep and fillers; the key of the no-match review."""
    text = OPEN_BRACKET.sub(" ", BRACKET.sub(" ", clean(line)))           # "400 g (1¾ cups) Cream cheese" names its food after the bracket
    for piece in [*CLAUSE.sub("", text).split(","), *text.split(",")]:   # "90, g, Wholewheat Pasta"; "1 cup plus extra for topping sugar"
        core = " ".join(w for w in fold(piece).split() if w not in UNIT_WORDS and w not in PREP_WORDS and w not in LEADING
                        and w not in IGNORED and w not in NOT_FOOD and not is_prep(w))
        if core:
            return core
    return ""


def _amp_slash_lines() -> dict:
    """Plan v5 step 4: & and / lines read one by one (ingredient-cleanup/amp-slash-decisions-lines-*.csv, newest)."""
    found = sorted((ROOT / "ingredient-cleanup").glob("amp-slash-decisions-lines-*.csv"))[-1:]
    found += sorted((ROOT / "ingredient-cleanup").glob("amp-slash-nomatch-lines-*.csv"))   # no-match lines read one by one (step 1)
    found += sorted((ROOT / "ingredient-cleanup").glob("amp-slash-r62-*.csv"))       # R62: the other & / lines, read one by one
    found += sorted((ROOT / "ingredient-cleanup").glob("amp-slash-r60-*.csv"))       # R60: a named blend or mix is one food
    found += sorted((ROOT / "ingredient-cleanup").glob("po-line-decisions-*.csv"))   # PO decisions on single lines (R63), read last so they win
    out = {}
    for path in found:
        with open(path, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                foods = [f.strip() for f in (row["foods"] or "").split("|") if f.strip()]
                rel = {"AND": "and", "OR": "or"}.get(row["verdict"]) if len(foods) > 1 else None
                out[row["printed_line"].strip()] = (foods, rel)
    return out


AMP_SLASH_LINES = _amp_slash_lines()


def foods_on_line(text: str, vocab: dict) -> tuple[list[str], str | None]:
    """Returns (foods, relation). No approved string on the line returns ([], None)."""
    decided = AMP_SLASH_LINES.get(text.strip())
    if decided is not None:                           # plan v5 step 4: a line read one by one keeps its decided foods
        return list(decided[0]), decided[1]
    # "we got our peaches from the Peach Truck" (PO 02-NOV); "butter, plus a bit for the tart pan" still has its food
    if OPENS_NOTE.match(text) or EQUIPMENT_LINE.search(re.split(r"\b(?:for|to|plus)\b|,", text)[0]):
        return [], None
    if SPELLING_REJECTED.search(text):                    # PO 03-NOV: not corrected, not read past
        return [], None
    text = split_stuck_unit(text, vocab)
    text = SEVEN_SPICE.sub("seven spice", text)
    cleaned = ZEST_AND_JUICE.sub(lambda m: f"{m.group(1)} zest and {m.group(1)} juice", S_AND_P.sub("salt and pepper", clean(text)))
    in_brackets = bracket_foods(cleaned, vocab)
    line = HALF_AND_HALF.sub("half-and-half", OPEN_BRACKET.sub(" ", BRACKET.sub(" ", cleaned)))
    line = WITH.sub("with ", line)
    line = re.sub(r"\sfor\s.*$", "", line, flags=re.I) if fold(re.sub(r"\sfor\s.*$", "", line, flags=re.I)) else line
    # plan v5 5.3 "cut only when no known food follows for" is NOT applied: it breaks `Flour for biscuits …` and
    # `Olive oil for greasing the muffin tin` (PO test lines). PO question in ingredient-cleanup/RESUME.md.
    after = GROUND_AFTER.match(line)                      # "cinnamon ground", "Nutmeg Freshly Ground"
    if after and fold("ground " + after.group(2)) in vocab:
        line = f"{after.group(1) or ''}ground {after.group(2)}"
    line = PART_OF.sub(lambda m: m.group(0) if m.group(2).lower() in UNIT_WORDS or m.group(2).lower() in PREP_WORDS
                     or len(m.group(2)) < 3 or m.group(2).lower() in ("and", "or", "with", "without", "not", "for", "in", "no")
                     or fold(f"{m.group(2)} {m.group(1)}") not in vocab else f"{m.group(2)} {m.group(1)}", line)   # "juice freshly squeezed" names no fruit
    line = PART_AFTER.sub(lambda m: f"{m.group(1)} {m.group(2)}", line)
    whole = fold(CLAUSE.sub("", line))
    if whole in vocab and not in_brackets:                # "half and half" is one food
        return [vocab[whole]], None
    if ":" in line:                                       # "Monterey Jack Cheese: Cheese is a crucial element"
        left, right = line.split(":", 1)
        heading_only = fold(left) in GROUP_WORDS or (fold(left).split() or [""])[-1] in GROUP_WORDS
        right_food = any(longest(p, vocab) for p in SEGMENT.split(right) if p and fold(p))
        line = right if heading_only and right_food else \
            left if any(longest(p, vocab) for p in SEGMENT.split(left) if p and fold(p)) else right
    pieces = line.split(",")
    if len(pieces) >= 2:
        first, second = _core(pieces[0]), _core(pieces[1])
        last_of_first = first.split()[-1] if first else ""
        reversed_name = vocab.get(f"{second} {last_of_first}") if last_of_first in ("oil", "vinegar", "flour") and second else None   # "Oil, Olive"
        if reversed_name:
            line = reversed_name
            pieces = [line]
        elif fold(pieces[0]).split()[-1:] in (["clove"], ["cloves"]) and "garlic" in fold(pieces[1]):   # "1 clove, garlic crushed"
            line = "garlic"
            pieces = [line]
    joins = [i for i, p in enumerate(pieces) if JOIN.search(p)]
    last = joins[0] if joins else 0                       # "red, yellow, or orange pepper, cut into strips"
    ends_prep = bool(fold(pieces[last])) and is_prep(fold(pieces[last]).split()[-1])   # "ribs and stems removed"
    if last and not ends_prep and all(len(fold(p).split()) <= 4 for p in pieces[1:last]) \
            :                                                    # plan v5 5.3: no 6-word list limit
        word = " or " if re.search(r"\bor\b", pieces[last], re.I) else " and "
        lines = [word.join(pieces[:last + 1])]
    else:
        lines = [c for c in line.split(",") if fold(c)]   # "onion, chopped"; "250, g, Ricotta Cheese"
    found: list[str] = []
    for position, candidate in enumerate(lines):
        parts = [p for p in SEGMENT.split(candidate) if p and fold(p) and not re.match(r"\s*(?:do not|don't|not)\b", p, re.I)]
        ending = fold(parts[-1]).split() if parts else []
        tails = [" ".join(ending[-k:]) for k in (2, 1) if len(ending) >= k]   # "bell pepper", then "pepper"
        for i, part in enumerate(parts):
            words = fold(part)
            # "green and Kalamata olives": an earlier part takes the last word of the last part
            core = [w for w in words.split() if w not in UNIT_WORDS and w not in PREP_WORDS and not is_prep(w)
                    and (w == "of" or w not in LEADING)]
            core = " ".join(core)
            near = len(core.split()) == 1 or core not in vocab    # "low-sodium vegetable or chicken broth"
            shared = None
            if i and len(parts) > 1 and is_prep(words.split()[-1]):   # "ribs and stems removed"
                continue
            if near and i < len(parts) - 1 and core.split()[-1:] != [] and core.split()[-1] not in NO_SHARED_ENDING \
                    and "ground" not in words.split():   # "ground beef or Italian sausage" (PO 03-NOV)
                shared = next((vocab[f"{c} {t}"] for c in (core, *core.split()[-1:]) for t in tails
                               if f"{c} {t}" in vocab and f"{c} {t}" != " ".join(ending) and f"{c} {t}" not in NOT_JOINED), None)   # "Sugar or sugar syrup"
            hit = shared or search_part(part, vocab)
            if i and found and (core in NAMED_UNDER or core == "cream") and len(fold(found[-1]).split()) > 1:   # "chicken stock or broth"
                hit = vocab.get(" ".join([*fold(found[-1]).split()[:-1], core])) or hit
            if hit and hit not in found:
                found.append(hit)
        if found:
            # "Sour cream, shredded cheddar cheese, tortilla strips": three or more pieces, each one a food, are a list
            rest = [p for p in lines[position + 1:] if _has_core(p)]
            two_word = len(rest) == 1 and len(_core(rest[0]).split()) > 1
            if (len(rest) >= 2 or two_word) and all(_is_food(p, [], vocab) for p in rest):
                for piece in rest:
                    hit = search_part(piece, vocab)
                    if hit and hit not in found:
                        found.append(hit)
            break
    # "vegetable oil (or canola)" takes the ending of the food before the bracket
    tail = fold(found[0]).split()[-1] if found and len(fold(found[0]).split()) > 1 else ""
    if tail in NAMED_UNDER:
        for part in named_parts(cleaned, vocab):
            hit = vocab.get(f"{fold(part)} {tail}")
            if hit and hit not in in_brackets:
                in_brackets = [*in_brackets, hit]
    extra = [f for f in in_brackets if f not in found]
    found += extra
    named = named_under_head(found, named_parts(cleaned, vocab), vocab)
    extra = extra or named != found
    found = named
    if not found:
        brand = BRANDS_RE.search(unicodedata.normalize("NFKC", text)) if BRANDS_RE else None
        if brand and not core_phrase(text):               # PO 03-NOV: a product name alone on the line is the food
            return [brand.group(0).lower()], None
        core = core_phrase(text)
        reviewed = _with_name_word(NO_MATCH_FOODS.get(core), text)
        if reviewed and len(core.split()) > 1:            # a decision on this phrase
            return reviewed, ("or" if len(reviewed) > 1 else None)
        if reviewed is not None and core in PO_PHRASES:   # the PO's own word, including "no food"
            return reviewed, ("or" if len(reviewed) > 1 else None)
        found = [h for h in (loose_longest(p, vocab) for p in SEGMENT.split(line) if p and fold(p)) if h]
        found = list(dict.fromkeys(found))
        if not found and reviewed:                        # one word: "Juice from 2 large oranges" still reads the longer food first
            return reviewed, ("or" if len(reviewed) > 1 else None)
        if not found and core not in FLAG_PHRASES:
            found = whole_line_food(text, vocab)
    if not found:
        return [], None
    if len(found) == 1:
        return found, None
    if extra:
        return found, "or"
    if re.search(r"\bor\b|(?<=[^\d\s])\s*/\s*(?=[^\d\s])", line, re.I):
        return found, "or"
    if re.search(r"\band\b|&", line, re.I):
        return found, "and"
    return found, "or" if DASH.search(line) else "and"


IGNORED = {ln.strip().lower() for ln in open(IGNORE_WORDS, encoding="utf-8") if ln.strip() and not ln.startswith("#")}
NOT_FOOD = {ln.strip().lower() for ln in open(NON_FOODS, encoding="utf-8") if ln.strip() and not ln.startswith("#")}
NOT_JOINED = {fold(ln) for ln in open(ROOT / "input" / "food-lists" / "food-not-joined-03NOV2026.txt", encoding="utf-8") if ln.strip() and not ln.startswith("#")}


# phrase -> foods from the review of no-match lines; empty when the phrase is not a food, is misspelled or is not English.
# QUESTION phrases are not here. They wait for the PO.
_LATIN_NAME = re.compile(r"\b(?:citrus|malus|ananas|mytilus|boletus|apium|oncorhynchus|solanum|persea|eruca|loligo) [a-z]+")
NO_MATCH_FOODS = {}
if NO_MATCH_REVIEW.exists():
    with open(NO_MATCH_REVIEW, encoding="utf-8", newline="") as _fh:
        for _r in csv.DictReader(_fh):
            if _r["decision"] in ("FOOD", "NOT_FOOD", "MISSPELLED") or (_r["decision"] == "REJECT_BLOCK" and _LATIN_NAME.search(_r["phrase"])):
                NO_MATCH_FOODS[_r["phrase"]] = [f.strip() for f in _r["food"].split("|") if f.strip()]
# Phrases that flag the whole recipe for the PO instead of a question (PO 03-NOV)
FLAG_PHRASES = {}
if NO_MATCH_REVIEW.exists():
    with open(NO_MATCH_REVIEW, encoding="utf-8", newline="") as _fh:
        for _r in csv.DictReader(_fh):
            if _r["decision"] == "MISSPELLED" or (_r["decision"] == "REJECT_BLOCK" and _LATIN_NAME.search(_r["phrase"])):
                FLAG_PHRASES[_r["phrase"]] = _r["decision"]
PHRASE_FOODS = {}
PO_PHRASES = set()
# Decision on every phrase left with no food (PO 03-NOV: OK, not a food, spelling or not English, every one). Applied last.
if PHRASE_DECISIONS.exists():
    with open(PHRASE_DECISIONS, encoding="utf-8", newline="") as _fh:
        for _r in csv.DictReader(_fh):
            NO_MATCH_FOODS[_r["phrase"]] = [f.strip() for f in _r["food"].split("|") if f.strip()] if _r["decision"] == "FOOD" else []
            PHRASE_FOODS[_r["phrase"]] = NO_MATCH_FOODS[_r["phrase"]]
            if _r["source"] == "PO":
                PO_PHRASES.add(_r["phrase"])
            FLAG_PHRASES.pop(_r["phrase"], None)
            if _r["decision"] in ("SPELLING", "SPACE"):       # SPACE: letters right, space wrong; open point for the PO
                FLAG_PHRASES[_r["phrase"]] = "MISSPELLED"
            elif _r["decision"] == "NOT_EN":
                FLAG_PHRASES[_r["phrase"]] = "NOT_ENGLISH"


def word_stem(word: str) -> str:
    """dates -> date, tomatoes -> tomato, berries -> berry, peaches -> peach."""
    for ending, to in (("ies", "y"), ("oes", "o"), ("ches", "ch"), ("shes", "sh"), ("sses", "ss"), ("xes", "x")):
        if word.endswith(ending):
            return word[:-len(ending)] + to
    return word[:-1] if word.endswith("s") and not word.endswith("ss") else word


def same_stems(food: str, phrase: str) -> bool:
    """Every word of the food is on the phrase, whatever its singular or plural form."""
    words = {word_stem(w) for w in fold(phrase).split()}
    return all(word_stem(w) in words for w in fold(food).split())


def same_words(food: str, target: str) -> bool:
    """Every word of the target is on the food, allowing spelling and plural: no new word comes in."""
    if fold(food).replace(" ", "") == fold(target).replace(" ", ""):   # "flax seeds", "flaxseeds"
        return True
    have = fold(food).split()
    return all(difflib.get_close_matches(w, have, n=1, cutoff=0.75) for w in fold(target).split())


def load_vocab() -> tuple[dict, set]:
    """(folded string -> stored food, folded master foods). Master = `ingredients` approved rows."""
    con = sqlite3.connect(f"file:{RECIPES_DB}?mode=ro", uri=True)
    master = {}
    for (food,) in con.execute("SELECT ingredient FROM ingredients WHERE status='approved' AND lang IN ('en','all')"):
        master.setdefault(fold(food), food.lower())
    census = Counter()
    with open(CENSUS, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            census[fold(row["food"])] += int(row["recipe_count"])
    skip = {ln.strip().lower() for ln in open(IGNORE_WORDS, encoding="utf-8")
            if ln.strip() and not ln.startswith("#")} | {"fresh", "ground", "frozen", "canned", "boneless",
                                                         "skinless", "lean", "raw", "vegan", "creamy"}
    DROPS = {r[0].lower() for r in con.execute("SELECT line_drop FROM line_drops")}
    starts, ends = Counter(), Counter()
    for key, n in census.items():
        w = key.split()
        if len(w) > 1:
            ends[w[-1]] += n
            for x in w[:-1]:
                starts[x] += n
    vocab = dict(master)
    for phrase, notes in con.execute("SELECT recipe_ingredient, notes FROM recipe_ingredients "
                                     "WHERE status='approved' AND lang IN ('en','all')"):
        key = fold(phrase)
        words = key.split()
        if key in vocab or re.search(r"\d|&|[:.;]", phrase):
            continue
        if re.search(r"reject|never a food|cursor", notes or "", re.I):
            continue
        if len(words) == 1:
            # one word: a food only if it ends more census recipes than it starts ("scallion" yes, "red" no)
            if key not in NOT_ALONE and key not in NOT_FOOD and key not in DROPS and notes != "compound expand" \
                    and ends[key] >= starts[key] and key not in UNIT_WORDS and key not in PREP_WORDS:
                vocab[key] = phrase.lower()
            continue
        if words[0] in FIRST_PREP or words[0] in UNIT_WORDS or words[-1] in PREP_WORDS or is_prep(words[-1]) or words[-1] in UNIT_WORDS:
            continue
        if len(set(words)) < len(words) or "and" in words:
            continue
        if notes == "compound expand":
            if phrase.lower() in HAND_TYPED:
                vocab[key] = phrase.lower()
            elif phrase.lower().startswith(KEEP_PREFIX) and census[key] >= KEEP_PREFIX_MIN_RECIPES:
                vocab[key] = phrase.lower()
            continue
        if words[0] not in skip:
            vocab[key] = phrase.lower()
    for key in [k for k in vocab if k not in master and k.split()[-1] in NOT_EQUIPMENT]:
        del vocab[key]
    if ADDED.exists():
        for ln in open(ADDED, encoding="utf-8"):
            if ln.strip() and not ln.startswith("#"):
                vocab.setdefault(fold(ln), ln.strip().lower())
    forms = sqlite3.connect(f"file:{PHASE4_DB}?mode=ro", uri=True)
    for one, many in forms.execute("SELECT singular, plural FROM food_forms WHERE status='pair'"):
        a, b = fold(one), fold(many)
        if a in vocab and b not in vocab and b not in UNIT_WORDS:
            vocab[b] = many.lower()
        elif b in vocab and a not in vocab and a not in UNIT_WORDS:
            vocab[a] = one.lower()
    with open(REVIEW, encoding="utf-8", newline="") as fh:            # checker's classes; proposal for PO review
        for row in csv.DictReader(fh):
            key = fold(row["food"])
            if row["class"] in ("NOT_FOOD", "NOT_ENGLISH", "UNCLEAR"):
                vocab.pop(key, None)
            elif row["class"] in ("VARIANT", "BRAND") and row["maps_to"]:
                if not same_words(row["food"], row["maps_to"]):       # a different name is not a variant (PO 03-NOV)
                    continue
                if same_stems(row["maps_to"], row["food"]) and same_stems(row["food"], row["maps_to"]):
                    continue                                          # PO 03-NOV, R55: no singular/plural merge (`pie crusts` stays `pie crusts`)
                vocab[key] = row["maps_to"].lower()
                vocab.setdefault(fold(row["maps_to"]), row["maps_to"].lower())
    with open(CANDIDATES, encoding="utf-8", newline="") as fh:        # unmatched phrases judged foods; for PO review
        for row in csv.DictReader(fh):
            food = (row["food"] or "").strip().lower()
            if row["class"] not in ("FOOD", "FOOD_IN_PHRASE") or not food or not same_words(row["phrase"], food):
                continue
            key = fold(food)
            forms = (key + "s", key + "es", key[:-1] if key.endswith("s") else "", key[:-2] if key.endswith("es") else "")
            if any(f and f in vocab for f in forms):              # "pecan" is the master's "pecans"
                continue
            if key not in NOT_ALONE and key not in NOT_FOOD and key not in UNIT_WORDS:
                vocab.setdefault(key, food)
    if KINDS_REVIEW.exists():                                         # longer names seen on lines; model-reviewed
        with open(KINDS_REVIEW, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row["decision"] in ("ADD", "OTHER") and row["food"].strip():
                    food = row["food"].strip().lower()
                    vocab.setdefault(fold(food), food)
                    if same_stems(food, row["phrase"]):               # nothing the line does not say (PO 03-NOV): not "based sweetener" to "monk fruit sweetener"
                        vocab[fold(row["phrase"])] = food
                elif row["decision"] == "NOT_FOOD":
                    vocab[fold(row["phrase"])] = ""
    with open(EXCEPTIONS, encoding="utf-8", newline="") as fh:        # one decision per food, applied last
        for row in csv.DictReader(fh):
            key = fold(row["form"])
            if re.search(r"\d", row["form"]):                 # fold drops digits: "7 spice" must not take over `spice`
                key = "seven spice" if row["form"].startswith("7 ") else key
            if row["food"]:
                vocab[key] = row["food"]
            else:
                vocab.pop(key, None)
    if AS_WRITTEN.exists():                                           # PO 03-NOV: we do not rewrite
        for ln in open(AS_WRITTEN, encoding="utf-8"):
            if ln.strip() and not ln.startswith("#"):
                vocab[fold(ln)] = ln.strip()
    for key in [k for k, food in vocab.items() if food and re.search(r"\d", food) and fold(food) == k]:  # fold drops digits
        del vocab[key]
    # Step 00 names decided one by one (ingredient-cleanup/step00-names-decisions-09NOV2026.csv): kept as printed, typo
    # corrected (R36) or already in the master view. They are foods the reader must find (`pecan`, `chive`).
    step00 = ROOT / "ingredient-cleanup" / "step00-names-decisions-09NOV2026.csv"
    if step00.exists():
        with open(step00, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row["decision"].startswith(("kept", "typo", "already")):
                    name = " ".join((row["food_added"] or row["name_as_printed"]).lower().split())
                    key = fold(row["name_as_printed"])
                    if name and key and not re.search(r"\d", name) and key not in vocab:
                        vocab[key] = name
    # The plural loop that pointed an invented plural or singular key at the other form is removed (R44, R55; plan v5
    # step 00). A printed form that is not on the list (`1 cup pecan`) gets no food here; it goes on the list of names
    # to add (ingredient-cleanup/step00-names-to-add-*.csv).
    return vocab, set(master)


def main() -> None:
    from phase5 import line_rules
    from phase5.loader import is_heading

    vocab, master = load_vocab()
    master_vocab = {k: k for k in master}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    counts, unmatched, cache = Counter(), Counter(), {}
    example, total, empty, recipes, recipes_empty = {}, 0, 0, 0, 0
    sample, random_state = [], random.Random(2)
    con = sqlite3.connect(f"file:{PHASE5_DB}?mode=ro", uri=True)
    for url, domain, raw_json in con.execute("SELECT url, domain, ingredients FROM recipes"):
        try:
            lines = json.loads(raw_json) if raw_json else []
        except ValueError:
            continue
        if not isinstance(lines, list):
            continue
        recipes += 1
        foods, any_empty = set(), False
        for ln in lines:
            printed = (ln.get("raw") or "") if isinstance(ln, dict) else ""
            if not printed or is_heading(printed):
                continue
            text, _ = line_rules.apply(domain, printed)
            if text not in cache:
                cache[text] = foods_on_line(text, vocab)
            found, relation = cache[text]
            total += 1
            if not found:
                empty += 1
                any_empty = True
                unmatched[printed] += 1
                example.setdefault(printed, url)
            foods.update(found)
            if random_state.random() < 0.00005:
                sample.append((printed, " | ".join(found), relation or "", domain, url))
        counts.update(foods)
        recipes_empty += any_empty
    OUT_DIR.mkdir(exist_ok=True)
    with open(OUT_DIR / f"ingredient-recipe-counts-food-search-{stamp}.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["food", "recipe_count", "on_master", "closest_master"])
        for food, n in counts.most_common():
            on = fold(food) in master
            w.writerow([food, n, "yes" if on else "MISSING", "" if on else longest(food, master_vocab) or ""])
    with open(OUT_DIR / f"food-search-unmatched-{stamp}.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "lines", "example_url"])
        for line, n in unmatched.most_common():
            w.writerow([line, n, example[line]])
    with open(OUT_DIR / f"food-search-sample-{stamp}.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "foods", "relation", "domain", "url"])
        w.writerows(sample)
    candidates, cand_example = Counter(), {}
    for line, n in unmatched.items():
        text = CLAUSE.sub("", OPEN_BRACKET.sub(" ", clean(line))).split(",")[0]
        core = [w for w in fold(text).split() if w not in UNIT_WORDS and w not in PREP_WORDS and w not in LEADING
                and w not in IGNORED and not is_prep(w)]
        if 1 <= len(core) <= 4:
            candidates[" ".join(core)] += n
            cand_example.setdefault(" ".join(core), line)
    with open(OUT_DIR / f"food-search-candidates-{stamp}.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["phrase", "lines", "example_line"])
        for phrase, n in candidates.most_common():
            w.writerow([phrase, n, cand_example[phrase]])
    on = sum(n for f, n in counts.items() if fold(f) in master)
    print(f"vocab {len(vocab)} master {len(master)} recipes {recipes} recipes_with_empty_line {recipes_empty}")
    print(f"lines {total} empty {empty} distinct_foods {len(counts)} "
          f"on_master {sum(1 for f in counts if fold(f) in master)} share_on_master {on / max(sum(counts.values()), 1):.3f}")
    print("stamp", stamp)


if __name__ == "__main__":
    main()
