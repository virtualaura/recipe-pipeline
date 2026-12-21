"""rule_score_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of rule_score_v14.py; imports point at the v15 copies.
v14 copy of phase5/rule_score_v4.py (fix round 12 Dec; CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2, 4.3). UNITS = the UNITS.csv pattern (v13: the code list, bound at import).
Nothing assigns into this module: values it held from writer v13 setup patches are read here from the helper files
and the masters. Changes are marked `v14`.

B56 food reading for the amount reader, copy of the parts of phase5/rule_score.py that `ingredient_lines_v3.py` used
(`foods_on_line`, `TRADEMARK`, `brand_whole_food`), so the writer chain imports no v1 or v2 module
(CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 1).

Changes against rule_score.py:
  - imports `phrase_scan_v3`, `lines_v3` and `word_sets_v4` instead of `phrase_scan`, `lines`, `holdout_match`,
    `ingredient_lines`, `food_counts`, `loader`, `line_rules`;
  - the shared-ending block of `foods_on_line` ("3 green or 1 snake bean") is dropped with `written` and `food_counts`:
    it refused a pair only when a food was written alone 5 or more times, and the writer reads food counts as empty
    since v5 (§4.3 step 6), so the block never ran;
  - the report code (`main`, `loader_foods`, `one_food`) is not copied.
Test: phase5/test_ingredient_lines_v4.py compares this module with rule_score.py on real lines.
"""
import re
from functools import lru_cache

from phase5 import phrase_scan_v15 as phrase_scan                       # v14
from phase5.lines_v15 import QTY, UNITS, split as split_line            # v14: UNITS.csv pattern, lines_v4 split
from phase5.word_sets_v15 import COUNT_WORDS, OK_WORDS, STOP_DOT, UNIT

PREP = phrase_scan.PREP

BRACKET = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")         # "(hing)", "(or arrowroot)": alternatives, translations
NOT_TERM = set()  # #619 check run (14 Dec): emptied, 0 effect in rebuild; revert to restore                                          # approved, not foods ("6 paper cups", "to season")
# Bare generics that need a known word before them.
GENERIC = set()  # #619 (PO 14 Dec): removed; it only cost writer amounts (14 lines regain one, 0 lose)

AND_FOODS = ("half and half",)   # specific foods with "and" in them (PO 21-OCT: "half and half is a specific food");

# Prep / state "and" phrases are noise, not food separators (PO 21-OCT: rinsed and drained, tops and bulb).
AND_NOISE = re.compile(
    r"\b(?:rinsed\s+and\s+drained|drained\s+and\s+rinsed|tops?\s+and\s+bulbs?|bulbs?\s+and\s+tops?|"
    r"freshly\s+ground|washed\s+and\s+dried|peeled\s+and\s+deveined|stemmed\s+and\s+seeded|"
    r"seeded\s+and\s+diced|trimmed\s+and\s+sliced)\b",
    re.I)
# "4 and 1/2 cups" is a quantity, not food-and (PO 21-OCT).
QTY_AND = re.compile(r"(\d+)\s+and\s+(\d)", re.I)
AND_OR = re.compile(r"\band/or\b", re.I)          # mayonnaise and/or mustard → OR (PO 21-OCT)
SALT_PEPPER = re.compile(r"\bsalts?\b", re.I)
PEPPER_WORD = re.compile(r"\bpeppers?\b", re.I)
# "or other stock option (page 9)" — alternative prose, not a food (PO 21-OCT).
OR_OTHER = re.compile(r",?\s+or\s+other\b.*$", re.I)
MIXED_WITH = re.compile(r"\bmixed\s+with\b|\bwith\b|\bfor\b", re.I)  # "Dough for … pie" → dough (PO 22-OCT)

# Brand / product lines — whole phrase is the ingredient; app deals later (PO 21–22 OCT).
PRODUCT_HINT = re.compile(
    r"\b(?:mix|sauce|seasoning|blend|rub|paste|purée|puree|marinade|dressing|stock|broth|"
    r"dinner|sachet|envelope|box|grill|protein|edition|barista)\b",
    re.I,
)
TRADEMARK = re.compile(r"[®™]")
STOP_CAPS = {"a", "an", "the", "of", "and", "or", "with", "for", "to", "in", "on", "optional", "by"}


def brand_whole_food(line: str) -> str | None:
    """Any brand/product line (Caps, ®/™, or product hint) → whole food string as written."""
    sx = split_line(line)
    phrase = ""
    if sx:
        phrase = (sx.get("phrase") or "").strip()
        if not phrase and sx.get("phrases"):
            phrase = " ".join(sx["phrases"]).strip()
    if not phrase:
        phrase = re.sub(rf"^\s*(?:{QTY}\s*(?:{UNITS})?\.?\s*)+", "", line, flags=re.I).strip(" -–—,.")
    words = [w for w in phrase.split() if w.strip(".,;:")]
    if len(words) < 2:
        return None
    caps = [w for w in words if w[:1].isupper() and w.lower().strip(".,'") not in STOP_CAPS]
    if TRADEMARK.search(line) or TRADEMARK.search(phrase):
        return phrase
    if len(caps) >= 2:                                    # PO 22-OCT: any brand With Caps
        return phrase
    # Single Cap brand + digits/units ("Bacardi 8", "Oatly") — still a brand line.
    if len(caps) == 1 and len(caps[0]) >= 5 and len(words) <= 4:
        return phrase
    if PRODUCT_HINT.search(phrase) and any(c.isupper() for c in phrase):
        return phrase
    return None


@lru_cache(maxsize=4)
def and_terms(by_len):
    """`AND_FOODS` as one pattern, matched before "and" splits the line; "&" is read as "and"."""
    words = [r"[\s-]+".join(r"(?:and|&)" if w == "and" else re.escape(w) for w in k.split()) for k in AND_FOODS]
    return re.compile(r"\b(?:" + "|".join(words) + r")\b", re.I)


class Frozen(dict):
    """The index as a cache key (hashed by identity)."""
    __hash__ = object.__hash__

    def __init__(self, d):
        super().__init__()
        self.d = d

    def values(self):
        return self.d.values()


def touching(w):
    return w not in OK_WORDS and w not in phrase_scan.STOP and not PREP.fullmatch(w) and not UNIT.match(w)


COUNT_FOLD = {phrase_scan.norm(w) for w in COUNT_WORDS}


def scan(line, by_len, longest, drop):
    """(foods, leftover words, a span with two foods) - B46 `match_all` with four changes: bracket text left out;
    at a preparation / size word the phrase reaching further wins ("large egg yolk": "egg yolk", not "large egg");
    `NOT_TERM` entries never match; a non-food word (`line_drops`) touching a food is left over unless it is in
    `OK_WORDS` ("Mango Peeler", "plant based yoghurt"); `AND_FOODS` match across the "and" (`and_terms`); a
    count word that is also a food ("cloves") is the food only when no other food is on the line."""
    line = BRACKET.sub(" ", line)
    if (pat := and_terms(Frozen(by_len))):
        line = pat.sub(lambda m: re.sub(r"\s*&\s*", "-and-", re.sub(r"\s+", "-", m.group(0))), line)
    toks = phrase_scan.tokenise(line)
    lab = phrase_scan.labels(toks, drop)
    norm = phrase_scan.norm

    def at(run, pos):
        for ln in range(min(longest, len(run) - pos), 0, -1):
            key = norm(" ".join(toks[run[pos + k]][0] for k in range(ln)))
            if key not in NOT_TERM and (name := by_len.get(ln, {}).get(key)):
                return ln, name
        return 0, ""
    hits, matched, two = [], set(), False
    for run in phrase_scan.runs(toks):
        pos, n = 0, 0
        while pos < len(run):
            ln, name = at(run, pos)
            w = toks[run[pos]][0]
            if ln and pos + 1 < len(run) and (PREP.fullmatch(w) or w in OK_WORDS):
                ln2, name2 = at(run, pos + 1)
                if pos + 1 + ln2 > pos + ln:
                    pos, ln, name = pos + 1, ln2, name2
            if ln:
                hits.append(name)
                matched.update(run[pos:pos + ln])
                for j in (pos - 1, pos + ln):
                    if 0 <= j < len(run) and lab[run[j]] == "drop" and touching(toks[run[j]][0]):
                        lab[run[j]] = "res"
                pos, n = pos + ln, n + 1
            else:
                pos += 1
        two |= n > 1
    if len(hits) > 1 and any(phrase_scan.norm(h) in COUNT_FOLD for h in hits):   # "Garlic (minced) 4 Clove"
        hits = [h for h in hits if phrase_scan.norm(h) not in COUNT_FOLD]
        two = len(hits) > 1 and two
    return hits, [w for i, (w, _) in enumerate(toks) if i not in matched and lab[i] == "res"], two


PART = re.compile(r"\b(?:zest|juice|peel|rind)\b", re.I)    # "zest and juice of 1 lemon": B7 `gate` reads these


SEGMENT = re.compile(r"\s*(?:[,;]|(?<!-)\band\b(?!-)|(?<!-)\bor\b(?!-)|&|\bplus\b|\+)\s*", re.I)


def head_food(seg, idx):
    """(the food of one part of a line, clean) or None. The food is the last approved food in the part (the head
    noun: "reduced-fat smooth ricotta" = ricotta, "Medium Red Cheddar" = cheddar); every other word is ignored
    (P5-R69). A word after the food does not refuse. On "A mixed with B" / "A with B", prefer the food in A
    (PO 21-OCT: cornstarch, soup mix, dough, bouillon — not the trailing water/purpose). clean: nothing else."""
    hits, left, _ = scan(seg, *idx)
    # "2 tablespoons butter" / "1 can chickpeas": drop leading unit from the hit, keep the food.
    fixed = []
    for h in hits:
        parts = h.split()
        if UNIT.match(parts[0]):
            if len(parts) > 1:
                fixed.append(" ".join(parts[1:]))
            continue
        fixed.append(h)
    hits = fixed
    if not hits:
        return None
    food = hits[-1]
    mw = MIXED_WITH.search(seg)
    if mw and len(hits) > 1:
        before_hits, _, _ = scan(seg[:mw.start()], *idx)
        if before_hits:
            food = before_hits[-1]
    toks = [w for w, _ in phrase_scan.tokenise(BRACKET.sub(" ", seg))]
    key, n = phrase_scan.norm(food), len(phrase_scan.norm(food).split())
    every = {k for d in idx[0].values() for k in d}
    for i in range(len(toks) - n, -1, -1):
        if phrase_scan.norm(" ".join(toks[i:i + n])) == key:
            prev = toks[i - 1] if i else None             # "kalonji seeds", "Banana Puree": the food is the word before
            if key in GENERIC and prev and touching(prev) and phrase_scan.norm(prev) not in every:
                return None
            start = i                                      # the printed noun phrase ending in the food: "snake bean"
            while start > 0 and touching(toks[start - 1]) and toks[start - 1] not in COUNT_WORDS:
                start -= 1
            phrase = " ".join(toks[start:i + n])
            break
    else:
        phrase = food
    return food, len(hits) == 1 and not [w for w in left if not UNIT.match(w) and w not in OK_WORDS], phrase


def foods_on_line(line):
    """([approved foods], relation) or None (P5-R69: what is the food in this string).

    Cuts at commas / and / or / & / plus after protecting quantity-and, and/or→or, and prep-and noise
    (PO 21-OCT). Salt+pepper → salt, pepper.
    """
    idx = phrase_scan.index(compounds=True)
    plain = BRACKET.sub(" ", STOP_DOT.sub("", line))
    plain = OR_OTHER.sub("", plain)                          # ", or other stock option (page 9)"
    plain = AND_NOISE.sub(" ", plain)                        # rinsed and drained / tops and bulb
    plain = QTY_AND.sub(r"\1-and-\2", plain)                 # 4 and 1/2 cups
    plain = AND_OR.sub(" or ", plain)                        # and/or → OR
    plain = and_terms(Frozen(idx[0])).sub(lambda m: re.sub(r"\s*&\s*|\s+", "-and-" if "&" in m.group(0) else "-",
                                                           m.group(0)), plain)
    # PO 21-OCT: any string with salt and pepper → those two foods; ignore the rest.
    if SALT_PEPPER.search(plain) and PEPPER_WORD.search(plain):
        return ["salt", "pepper"], "and"
    # Brand With Caps → whole ingredient string (before short hits like "mix" steal the line).
    whole = brand_whole_food(line)
    if whole:
        return [whole], None
    found = [r for seg in SEGMENT.split(plain) if seg.strip() and (r := head_food(seg, idx))]
    is_or = bool(re.search(r"\bor\b", plain, re.I))
    # "cream of chicken, potato, or mushroom soup": share the last noun with earlier foods (PO overnight).
    SHARE_TAIL = {"soup", "stock", "broth", "oil", "sauce", "juice", "peppers", "pepper", "milk", "cream"}
    if is_or and len(found) >= 2 and len(found[-1][2].split()) > 1:
        end = found[-1][2].lower().split()[-1]
        if end in SHARE_TAIL:
            rebuilt = []
            for i, (a, c, p) in enumerate(found):
                if i < len(found) - 1 and not a.lower().endswith(end):
                    rebuilt.append((f"{a} {end}", True, f"{a} {end}"))
                else:
                    rebuilt.append((a, c, p))
            found = rebuilt
    hits = []
    for food, clean, _ in found:
        if not hits or clean:
            hits.append(food)
    if not hits:
        return None
    if len(hits) == 1:
        return hits, None
    has_and = bool(re.search(r"(?<!-)\band\b(?!-)|(?<!-)-and-(?!-)|&|\bplus\b|\+", plain, re.I))
    has_or = bool(re.search(r"\bor\b", plain, re.I))
    if has_and and has_or:
        return None                                        # true mixed and+or (not and/or — already normalised)
    rel = "and" if has_and else ("or" if has_or else "or")
    parts = [h for h in hits if PART.fullmatch(h)]
    if parts:                                              # "1 lemon, zest and juice" = lemon zest and lemon juice
        fruit = [h for h in hits if not PART.fullmatch(h)]   # (PO 24-SEP: "lemon zest plus juice" is `and`)
        if len(fruit) != 1 or hits[0] != fruit[0]:
            return None
        foods = [f"{fruit[0]} {x}" for x in parts]
        return foods, ("and" if len(foods) > 1 else None)
    if any(UNIT.match(h.split()[0]) for h in hits):          # "can cream of chicken, potato or mushroom soup"
        return None
    return hits, rel
