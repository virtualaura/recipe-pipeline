"""B56: the phase3 rule scored against the loader's own readings. Read-only on `state/phase5.db` and `state/recipes.db`.

phase3 rule (B53 `phase5/holdout_match.py` "ok"): longest approved phrase first, no B50 compounds; the line is read when
a food matched and every word left over is a quantity, unit, count, preparation, state, size or qualifier word.

1. Lines the loader reads (B7 `extract`, food stored in `state/phase5.db`): does the phase3 rule find the same food?
   same: the phrase sets are equal; close: one covers the other ("dried basil" / "basil"); different: anything else.
2. Recipes held back today that would pass if the phase3 rule read their unread lines: with any number of foods on
   a line, and with exactly one food per line.

Writes `reports/phase5/rule-score-<date>.json` and `rule-score-different-<date>.csv` (every "different" line).

    venv/bin/python -m phase5.rule_score
"""
import csv
import datetime
import json
import re
import sqlite3
from collections import Counter
from functools import lru_cache

from phase5 import line_rules, phrase_scan
from phase5.common import ROOT
from phase5.holdout_match import OK_WORDS, STOP_DOT, UNIT
from phase5.ingredient_lines import COUNT_WORDS
from phase5.food_counts import counts as food_counts
from phase5.lines import QTY, UNITS, split as split_line
from phase5.loader import OUT
from phase5.phrase_scan import PREP


BRACKET = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")         # "(hing)", "(or arrowroot)": alternatives, translations
NOT_TERM = {"florets", "carton", "round", "sprig", "rib", "pkg", "pkt",    # approved, but count / unit words
            "paper", "season"}                                          # approved, not foods ("6 paper cups", "to season")
# Bare generics that need a known word before them. paste/mix/blend/rub/seasoning removed (PO 21-OCT
# empty-segment: pandan paste, seasoning, hush puppy mix, puree blends are foods — list or read, don't refuse).
GENERIC = {"seed", "puree", "purée", "powder", "flake"}
# vegan/plant/vegetarian are part of the food name — never refuse the line for those words (PO 21-OCT).
# An amount as the page prints it ("0.00 tsp tsp Salt", "1 cup 1 cup onion") does not block the food (PO 21-OCT:
# "why are amounts blockers? ... this may be what the html has and voila we deal with it").

AND_FOODS = ("half and half",)   # specific foods with "and" in them (PO 21-OCT: "half and half is a specific food");
#                                 a general rule for approved "and" terms is backlog item 11, not built until tested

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


def one_food(line):
    """The single-food case of B56 `foods_on_line`, or None. Multi-food / or-lists use `foods_on_line` directly
    via `ingredient_lines.one_food_reading` (P5-Def-25)."""
    r = foods_on_line(line)
    return r[0][0] if r and len(r[0]) == 1 else None


PART = re.compile(r"\b(?:zest|juice|peel|rind)\b", re.I)    # "zest and juice of 1 lemon": B7 `gate` reads these


SEGMENT = re.compile(r"\s*(?:[,;]|(?<!-)\band\b(?!-)|(?<!-)\bor\b(?!-)|&|\bplus\b|\+)\s*", re.I)


PREPOSITION = re.compile(r"\b(?:with|in|of|for|into|on|to)\b", re.I)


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


def written(cnt, food):
    """Times a food is written alone in the corpus (`phase5/food_counts.py`), singular and plural together."""
    one = phrase_scan.norm(food)
    return sum(n for k in {food, one, one + "s", one + "es"} if (n := cnt.get(k)))


def foods_on_line(line):
    """([approved foods], relation) or None (P5-R69: what is the food in this string).

    Cuts at commas / and / or / & / plus after protecting quantity-and, and/or→or, and prep-and noise
    (PO 21-OCT). Salt+pepper → salt, pepper. Shared endings on or-lists as before (P5-R27 / P5-R65).
    """
    # Include B50 `compounds-added.txt` (P5-R67): "vegetable powder" is the food, not "vegetable" + junk.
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
    cnt = food_counts()
    for k in range(len(found) - 1):                        # shared ending, "or" case (P5-R27): "3 green or 1 snake bean"
        later = [j for j in range(k + 1, len(found)) if len(found[j][2].split()) > 1]   # = green bean or snake bean;
        if not later:                                      # "peanut, canola or virgin olive oil" = peanut oil, ...
            continue
        a, (b, _, bp) = found[k][0], found[later[0]]
        words = bp.lower().split()
        for t in range(1, len(words)):                     # longest ending first: "orange, red, or yellow bell peppers"
            end = " ".join(words[t:])
            whole = f"{a} {end}"
            if a.endswith(end) or bp.lower().startswith(a) or written(cnt, whole) < max(5, 0.05 * written(cnt, a)):
                continue                                   # "honey or maple syrup": "honey syrup" 0.4% of "honey"
            if not is_or:                                   # "Tomato and horseradish sauce": one sauce or two
                return None
            found[k] = (whole, True, whole)
            found[later[0]] = (bp.lower(), True, bp)
            break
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


def loader_foods(e):
    return [f["food"] for f in e["foods"] if f.get("food")] if e.get("foods") else [e["food"]] if e.get("food") else []


def main():
    idx = phrase_scan.index(compounds=True)             # approved lists + B50 compounds-added (P5-R67 / P5-R69)
    norm = phrase_scan.norm
    db = sqlite3.connect(f"file:{OUT}?mode=ro", uri=True)
    memo, res, diff = {}, Counter(), Counter()
    for rid, dom, ing, unread in db.execute(
            "SELECT r.id, r.domain, r.ingredients, coalesce(json_extract(p.template_fields, '$.ingredients.unread'), 0) "
            "FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id"):
        held, any_ok, one_ok = unread > 0, True, True
        for e in json.loads(ing):
            k = (dom, e["raw"])
            if k not in memo:
                hits, left, two = scan(STOP_DOT.sub("", line_rules.apply(dom, e["raw"])[0]), *idx)
                ok = bool(hits) and not two and not [w for w in left if not UNIT.match(w) and w not in OK_WORDS]
                memo[k] = hits if ok else None
                if hits and len(hits) == 1 and memo[k] is not None and one_food(line_rules.apply(dom, e["raw"])[0]) is None:
                    memo[k] = hits * 2                   # refused by the `one_food` guards: not a one-food reading
            hits, mine = memo[k], loader_foods(e)
            if mine:
                if not held:
                    a, b = {norm(x.lower()) for x in mine}, {norm(x) for x in hits or []}
                    g = ("phase3 reads nothing" if not b else "same" if a == b else
                         "close" if all(any(y in x or x in y for x in a) for y in b) and
                         all(any(y in x or x in y for y in b) for x in a) else "different")
                    res[f"lines the loader reads: phase3 {g}"] += 1
                    if g == "different":
                        diff[(e["raw"], " | ".join(mine), " | ".join(hits))] += 1
            else:
                any_ok &= hits is not None
                one_ok &= hits is not None and len(hits) == 1
        if held:
            res["held-back recipes"] += 1
            res["held back, released by phase3 (one food between separators)"] += any_ok
            res["held back, released by phase3 (one food per line)"] += one_ok
    date = datetime.date.today().strftime("%d%b%Y").upper()
    out = ROOT / "reports/phase5"
    with open(out / f"rule-score-different-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["line", "loader_food", "phase3_foods", "times", "check"])
        for (raw, a, b), n in diff.most_common():
            w.writerow([raw, a, b, n, ""])
    (out / f"rule-score-{date}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
