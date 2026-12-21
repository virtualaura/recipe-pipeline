"""ingredient_lines_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of ingredient_lines_v14.py; imports point at the v15 copies.
v14 copy of phase5/ingredient_lines_v4.py (fix round 12 Dec; CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2, 4.3). Imports the v14 copies; KEEP_IN_FOOD from QUALIFIERS.csv; UNITS / PLUS_MID / UNIT_WORD from the UNITS.csv pattern. COUNT_UNIT stays in code. NOT_FOOD is empty (PO 12 Dec: drop NOT_FOOD from the v14 amount reader).
Nothing assigns into this module: values it held from writer v13 setup patches are read here from the helper files
and the masters. Changes are marked `v14`.

Loader v3 copy of phase5/ingredient_lines_v3.py (§4.3 step 1 of CURSOR-STRING-CONSOLIDATION-06DEC2026.md): the same
reading, with no import of a v1 or v2 module. Changes against ingredient_lines_v3.py (7 Dec):
  - `foods_on_line`, `TRADEMARK`, `brand_whole_food` come from `phase5/rule_score_v4.py` (was `phase5.rule_score`);
  - `distance` comes from `phase5/word_sets_v4.py` (was `phase5.word_classes`);
  - `COUNT_WORDS` comes from `phase5/word_sets_v4.py` (same words);
  - food counts (was `phase5.food_counts.counts`, state/phase5.db) are empty: `scan_list` and `_b7_reading` use `{}` when
    no `counts` argument is given. The writer has read them as empty since v5 (§4.3 step 6). The conditions in
    `two_foods` and `many_foods` that test a count stay as written and read 0; they go in a later step.
No other line differs. Test: phase5/test_ingredient_lines_v4.py.

Loader v2 copy of phase5/ingredient_lines.py (PO 22 Nov: loader changes as v2 only). Changes: #546 (one_food_reading and the
brand path fall back to the line pattern for the amount, not on sum lines: amount_of, line_amount); #541 (sums ->
`amounts`; ranges with the unit printed twice: amount_shape, extract).

One ingredient line -> one `recipes.ingredients` object (shape: phase5/ingredients-shape-proposal-17OCT2026.md).

Goal (P5-R69 / P5-Def-25): one `extract` answers “what is the food in this string.” Pipeline:

1. B7 specialized paths (`many_foods` / `parse` / or-lists) when they produce a valid food.
2. Else B46 `scan_fallback` — only when B7 never emitted a reading.
3. Else B56 `foods_on_line` (`one_food_reading`) — including after a refused B7 reading.

A refused B7 reading never blocks B56 (P5-Def-25). A line none of them can read keeps `raw`, `group` and
`optional`; other keys stay null. Gate: plus-amounts, mini-recipes in brackets, examples (“such as”) stay in
prep (PO 17-OCT).

Scored by `phase5/ingredient_eval.py` and `phase5/ingredient_sample.py`.
"""
import re

from phase5.foodname_v15 import base
import html

from phase5.lines_v15 import (
    JUNK, OPTIONAL, QTY, SYMBOLS, UNITS, app_foods, approved_foods, known_as, lookup_clean, parse, reorder,
    split, std_unit, strip_brand,
)
from phase5.rule_score_v15 import TRADEMARK, brand_whole_food, foods_on_line
from phase5.word_sets_v15 import COUNT_WORDS, distance

# optional headings; copied from phase4/extract_all.py 20-OCT (P5-R62)
SERVE = re.compile(r'(?!x)x')  # #619 check run (14 Dec): emptied, 0 effect in rebuild; revert to restore

KEYS = {"q": "quantity", "u": "unit", "u_std": "unit_standard", "aq": "alt_quantity", "au": "alt_unit",
        "au_std": "alt_unit_standard", "aq2": "alt2_quantity", "au2": "alt2_unit", "au2_std": "alt2_unit_standard",
        "prep": "prep", "phrase": "phrase", "phrases": "phrases", "word": "word",
        "food": "food", "foods": "foods", "relation": "food_relation"}
AMOUNT_KEYS = ("q", "u", "u_std", "aq", "au", "au_std", "aq2", "au2", "au2_std")
EXAMPLE = re.compile(r"(?:[\s,(]+(?:such as|e\.g\.,?|eg,?|for example,?|for instance,?)|\s*[,(]\s*like|\s+like)\s+", re.I)
PLUS = re.compile(r"(?:\bplus|\+)\s*(?:\d|[½⅓⅔¼¾⅛]|one|two|three|a\s)", re.I)
EACH = re.compile(r"\beach\s*:", re.I)                      # "1 teaspoon each: salt, paprika, cumin"
LABEL = re.compile(r"^\s*(?P<label>optional[a-z ]*|garnish(?:es)?|toppings?|to serve|for serving)\s*:\s*(?P<rest>.+)$", re.I)
# "Zest of 1 lemon", "Juice and finely grated zest of 2 limes": the fruit is the food, the part goes to prep
PART = re.compile(r"^\s*(?P<part>(?:(?:finely\s+)?grated\s+)?(?:zest|juice|rind|peel)(?:\s+(?:and|&)\s+(?:(?:finely\s+)?"
                  r"grated\s+)?(?:zest|juice|rind|peel))?)\s+(?:(?:of|from)\s+(?:fresh\s+)?(?P<bare>[a-z]+(?:\s+[a-z]+)?)\s*$|"
                  r"(?:of\s+|from\s+)?(?P<rest>(?:\d|[½⅓⅔¼¾⅛]|one|two|three|half|a\s|an\s).+))$", re.I)
REPEAT = re.compile(r"^(\w+)\s+\1\b", re.I)   # "lime Lime juice"
SYMBOL = re.compile(r"[^\w\s\-'’&%™®.]")      # '" ginger', 'GAY LEA - Butter Sticks – Salted'
OF_AMOUNT = re.compile(r"\bof\s+(?:one|two|three|a|an|half|\d|[½⅓⅔¼¾⅛])\b", re.I)   # "juice of one orange"
# a digit inside a food is a wrong value, except sizes and grades written into the food name
FOOD_DIGIT = re.compile(r"\d")
FOOD_DIGIT_OK = re.compile(r"\b\d+(?:\.\d+)?%|\b\d+[-\s]?inch\b|\b\d+-spice\b|\b\d+-minute\b|\b\d+-grain\b", re.I)
FOOD_PREP_END = re.compile(r'(?!x)x')  # #619 check run (14 Dec): emptied, 0 effect in rebuild; revert to restore
# "2 orange, red, or yellow bell peppers": a one-word head followed by a comma list with or / and
COMMA_LIST = re.compile(r"^[^,(]*?\b\w+\s*,\s*\w+(?:\s+\w+)?\s*,?\s+(?:or|and)\s+(?P<tail>[^,(]+)", re.I)
LEADING_AMOUNT = re.compile(r"^\s*(?:\d|[½⅓⅔¼¾⅛]|(?:a|an|one|two|three|four|five|six|half)\s)", re.I)
BRACKET_AMOUNT = re.compile(r"\([^)]*\d")  # diagnostics / older reports; gate no longer refuses on this (PO 21-OCT)
ARTICLE_RE = re.compile(r"^(?:a|an|the)\s+", re.I)
# "plus" amounts (nytimes.com, P5-Def-23). Before the food: "½ cup plus 2 tablespoons yogurt", "⅓ cup, plus 1
# tablespoon, sugar". After the food: "6 tablespoons olive oil, plus a little for coating".
PLUS_MID = re.compile(rf"^(?P<amount>\s*{QTY}\s*(?:{UNITS})\.?\s*,?\s*(?:plus|\+)\s*{QTY}\s*(?:{UNITS})\.?)\s*,?\s+"
                      r"(?:\([^()]*\)\s*)?(?P<food>[A-Za-z].*)$", re.I)   # "1 cup plus 2 tablespoons (packed) sugar"
from phase5 import helper_lists as _HLC  # noqa: E402


def _connector_word(kind):
    """v14 (spec 4.4.1, fix round 12 Dec): the one plain CONNECTORS.csv word of `kind`, as a regex fragment."""
    rows = _HLC.connector_texts(kinds=frozenset({kind})).get(kind, ())
    if len(rows) != 1 or rows[0][1]:
        raise ValueError('CONNECTORS.csv: need one plain kind=%s row, found %r' % (kind, rows))
    return re.escape(rows[0][0].lower())


_PLUS, _AND, _OR = _connector_word('plus'), _connector_word('and'), _connector_word('or')
PLUS_TAIL = re.compile(r"^(?P<head>.*?[A-Za-z].*?)\s*,?\s+(?:%s|\+)\s+(?P<tail>.+)$" % _PLUS, re.I)   # v14: CONNECTORS plus
PLUS_EXTRA = re.compile(r"\s(?:plus|\+)\s+(?:extra|more|a little|a bit|some|additional)\b", re.I)
PLUS_AMOUNT = re.compile(r"^\s*(?:\d|[½⅓⅔¼¾⅛]|one\b|two\b|three\b|half\b)", re.I)   # "plus 2 tablespoons"


def gate(text: str) -> tuple[str | None, str | None]:
    """(text to parse, text kept for prep) or (None, None) when the line is not parsed."""
    pm2 = PLUS_MID.match(text)
    if pm2 and not PLUS.search(pm2.group("food")):   # "2 tablespoons plus 2 teaspoons butter": no single quantity,
        return pm2.group("food"), pm2.group("amount").strip(" ,")   # so the food alone is read, the amount kept
    pt = PLUS_TAIL.match(text) if (PLUS.search(text) or PLUS_EXTRA.search(text)) else None
    if pt and not PLUS.search(text) and re.search(rf"{QTY}\s*(?:{UNITS})\.?\s*$", pt.group("tail"), re.I):
        pt = None                              # "Parmesan, grated, plus extra for serving 50 g": amount at the end
    if pt and not PLUS.search(pt.group("head")):   # "6 tablespoons olive oil, plus a little for coating"
        head, kept = gate(pt.group("head"))
        if head is None:
            return None, None
        tail = "plus " + pt.group("tail").strip()
        if PLUS_AMOUNT.match(pt.group("tail")):   # a second amount: the first is not the total
            sx = split(pt.group("tail"))
            if sx and sx["phrase"] and not re.match(r"(?:for|to)\b", sx["phrase"], re.I):
                # PO 21-OCT: "eggs plus 1 egg yolk" — two foods; rewrite as and-list (do not refuse).
                rewritten = re.sub(r"\s*(?:\+|plus)\s+", " and ", text, count=1, flags=re.I)
                return gate(rewritten) if rewritten != text else (text, None)
            tail = "\x00" + tail
        return head, ", ".join(x for x in (kept, tail) if x)
    if EACH.search(text):
        # "1 teaspoon each: salt, paprika" → treat the list after each: as and-foods
        m_each = re.match(r"^(?P<head>.*?)\beach\s*:\s*(?P<rest>.+)$", text, re.I)
        if m_each and m_each.group("rest"):
            rewritten = m_each.group("head") + " " + re.sub(r"\s*,\s*", " and ", m_each.group("rest"))
            return gate(rewritten) if rewritten != text else (text, None)
        return None, None
    if PLUS.search(text):
        # Remaining plus forms: rewrite as and so B56 can find the foods (P5-R69).
        rewritten = re.sub(r"\s*(?:\+|plus)\s+", " and ", text, flags=re.I)
        return gate(rewritten) if rewritten != text else (text, None)
    lb = LABEL.match(text)
    if lb:
        text = lb.group("rest")
        if not LEADING_AMOUNT.match(text) and re.search(r",.*\b(?:and|or)\b|,.*,", text):
            return None, None                   # "To serve: spinach leaves, burger buns, red onion and tomatoes"
    # Optional leading "The" on zest/juice lines (PO 21-OCT holdout: "The juice of 1 lemon").
    text_part = re.sub(r"^\s*the\s+", "", text, count=1, flags=re.I)
    pm = PART.match(text_part)
    if pm:                                      # "Zest of 1 lemon", "juice of lemon"
        head, kept = gate(pm.group("rest") or pm.group("bare"))
        return head, ", ".join(x for x in (pm.group("part"), kept) if x)
    if text.rstrip().endswith(":") and not LEADING_AMOUNT.match(text):     # a heading: "Topping:", "White Sauce:"
        return None, None
    # PO 21-OCT: amount brackets are furniture; alternative brackets are ignored when finding the food —
    # never refuse the whole line because a digit sits in parentheses.
    m = EXAMPLE.search(text)
    if m:
        return text[:m.start()].rstrip(" ,("), text[m.start():].strip(" ,")
    return text, None


PURPOSE = re.compile(r"\s+(for\s+(?:the\s+)?[a-z]+(?:\s+[a-z]+)?)$", re.I)     # "oil for cooking"
UNIT_WORD = re.compile(rf"^(?:{UNITS})\b", re.I)


def purpose_off(p: dict, known: dict) -> dict:
    """A purpose phrase at the end of a food goes to prep when the rest is a known food: "oil for cooking"."""
    def cut(w):
        m = PURPOSE.search(w or "")
        return (w[:m.start()], m.group(1)) if m and known_as(w[:m.start()], known) else (w, None)
    moved = []
    if p.get("foods"):
        foods = []
        for f in p["foods"]:
            w, why = cut(f["word"])
            moved += [why] if why else []
            foods.append({**f, "word": w, "food": w})
        p = {**p, "foods": foods, "phrases": [f["word"] for f in foods]}
    elif p.get("word"):
        w, why = cut(p["word"])
        moved += [why] if why else []
        p = {**p, "word": w, "food": w, "phrase": w}
    if moved:
        p["prep"] = ", ".join(x for x in [p.get("prep"), *moved] if x)
    return p


from phase5.lines_v15 import restore_lead
from phase5.common import ROOT

# PO 12 Dec: drop NOT_FOOD from the v14 amount reader. The 13-word set stays in ingredient_lines_v3/v4 only.
NOT_FOOD = set()


def is_app(w: str, app: set) -> bool:
    return w.lower() in app or base(w.lower()) in app


def two_foods(a: str, b: str, rel: str, app: set, cnt: dict, approved: set) -> list[str] | None:
    """The two foods of "A or/and B", or None when the line cannot be read safely (PO 17-OCT: 100% correct).

    B of two or more words ("M C"): A takes the ending C when "A C" is an app food, or is written alone 5+ times
    and at least 2% as often as B ("corn or peanut oil"; "corn oil" 639, "peanut oil" 2,212). When "A C" is
    still plausible (approved list, or written alone 5+ times) and A is not an app food, or the line is an "or"
    line, the line is not written ("butter or olive oil"); so too when A is one word and B starts with an app food
    ("cranberry or raspberry gelatin"). Else A and B as written.
    B of one word that is not an app food: B takes A's leading words when that gives an app food or a food
    written alone 5+ times ("vanilla bean paste or extract" -> vanilla extract); else B must be written alone
    5+ times, or the line is not written."""
    bw, aw = b.split(), a.split()
    if b.lower().startswith(a.lower() + " ") or a.lower() == b.lower():   # "Sugar or sugar syrup"
        return [a, b] if a.lower() != b.lower() else None
    if "-" in a and len(bw) >= 2 and a.lower() in approved_foods():   # "half-and-half or heavy cream" (PO 02-NOV)
        return [a, b]
    if len(bw) >= 2:
        nb, plausible = cnt.get(b.lower(), 0), False
        for k in range(len(bw) - 1, 0, -1):
            cand = f"{a} {' '.join(bw[-k:])}"
            f = cnt.get(cand.lower(), 0)
            whole_a = len(aw) >= 2 and (is_app(a, app) or cnt.get(a.lower(), 0) >= 50)   # "vegetable oil or
            if is_app(cand, app) or (not whole_a and f >= 5 and f >= 0.02 * max(nb, 1)):  # nonstick spray"
                if rel == "and":                 # "tomato and horseradish sauce", "ginger & garlic paste" may be one
                    rare = f < 0.01 * max(cnt.get(a.lower(), 0), 1)          # product: not written. "salt and
                    return [a, b] if not is_app(cand, app) and is_app(a, app) and rare else None   # milled black
                return [cand, b]                 # pepper": "salt pepper" is under 1% of "salt", so salt stays whole
            plausible |= cand.lower() in approved or f >= 5
        if plausible and (not is_app(a, app) or rel == "or"):
            return None
        if len(aw) == 1 and is_app(bw[0], app):   # "cranberry or raspberry gelatin": raspberry modifies gelatin,
            return None                          # so cranberry may too; not decidable without a count
        return [a, b]
    if not is_app(b, app):
        for k in range(len(aw) - 1 or 1, 0, -1):          # one-word A: "lime and zest" -> lime zest
            cand = f"{' '.join(aw[:k])} {b}"
            if is_app(cand, app) or cnt.get(cand.lower(), 0) >= 5:
                return [a, cand]
        if cnt.get(b.lower(), 0) < 5:
            return None
    return [a, b]


LIST = re.compile(r"^(?P<items>[^,()]+(?:\s*,\s*[^,()]+)*?\s*,?\s+(?P<op>%s|%s)\s+[^,()]+?)(?:\s*,\s*(?P<post>.*))?$" % (_OR, _AND), re.I)   # v14: CONNECTORS or / and
ITEM_SEP = re.compile(r"\s*,\s*(?:(?:or|and)\s+)?|\s+(?:or|and)\s+", re.I)


def many_foods(head: str, known: dict, app: set, cnt: dict) -> dict | None:
    """Three or more foods in a list: "6 cups chicken stock, vegetable stock, or water" (nytimes.com, P5-Def-23).
    Read only when every item is a food on its own (an app food, or written alone 5+ times) and no one-word item
    could take the last item's ending ("peanut, canola or virgin olive oil" = peanut oil): else None."""
    sx = split(head)
    if not sx or not sx["phrase"] or sx["phrases"]:
        return None
    i = head.find(sx["phrase"])
    lm = LIST.match(head[i:]) if i >= 0 else None
    if not lm:
        return None
    items = [ARTICLE_RE.sub("", w).strip(" .") for w in ITEM_SEP.split(lm.group("items")) if w.strip()]
    if len(items) < 3 or any(w.lower() in NOT_FOOD or SYMBOL.search(w) or FOOD_DIGIT.search(w) for w in items):
        return None
    if not all(known_as(w, known) and (is_app(w, app) or cnt.get(w.lower(), 0) >= 5) for w in items):
        return None
    for j, w in enumerate(items):              # "chicken or beef stock": chicken takes "stock" from another item;
        for k, other in enumerate(items):      # "broth, chicken or vegetable": chicken takes "broth"
            if k == j:
                continue
            end = other.split()[-1]
            if (len(other.split()) > 1 or k < j) and (is_app(f"{w} {end}", app) or cnt.get(f"{w} {end}".lower(), 0) >= 5):
                return None
    if lm.group("op").lower() == "and" and sx["u"] and not re.match(r"each\b", sx["prep"] or "", re.I):
        return None                            # "1 clove garlic, chilli and herbs": the amount is the first food's
    list_text = {w.strip().lower() for w in re.split(r"\s*,\s*", lm.group("items"))}
    prep = [s for s in re.split(r"\s*,\s*", sx["prep"] or "") if s and s.strip().lower() not in list_text
            and not re.sub(r"^(?:or|and)\s+", "", s.strip(), flags=re.I).lower() in list_text]
    return {**sx, "phrase": lm.group("items"), "phrases": items, "foods": [{"word": w, "food": w} for w in items],
            "word": None, "food": None, "relation": "or" if lm.group("op").lower() == "or" else "and",
            "prep": ", ".join(prep) or None}


SCAN_UNIT = re.compile(r"^(?:x\s+\S+|dl|cl|pt|no|ea|pc)\b", re.I)   # units the parser does not know before the food


def uncovered(words: str, hit: str) -> list[str]:
    """Food words the approved phrase does not cover, other than preparation, filler, size and PO-approved words
    (P5-R64). "dried banana leaves" -> hit "dried banana" leaves "leaves": not read. Also a leading unknown unit."""
    from phase5.phrase_scan_v15 import PREP, STOP, norm, tokenise
    if SCAN_UNIT.match(words.strip()):
        return ["unit"]
    from phase5.phrase_scan_v15 import match_all as _scan
    have = set(norm(hit.lower()).split())
    last = hit.lower().split()[-1]

    def count_word(w):                       # a count word, unless "<food> <word>" is a food ("banana leaves")
        if w not in COUNT_WORDS:
            return False
        h, left = _scan(f"{last} {w}")
        return not (len(h) == 1 and not left and norm(h[0].lower()) == norm(f"{last} {w}"))
    return [w for w, _ in tokenise(words) if norm(w) not in have and w not in STOP and not PREP.fullmatch(w)
            and len(w) >= 3 and not count_word(w) and not _leftover_stays(w, words)]


LIST_SEP = re.compile(r"\s*,\s*(?:%s\s+)?|\s+%s\s+" % (_OR, _OR), re.I)                # v14: CONNECTORS or


def scan_list(head: str, sx: dict) -> tuple[dict, str | None]:
    """A list of alternatives (PO 20-OCT, P5-R65: "or" and comma-separated equivalents are all OR), read with B46.
    Read only when the list has an "or" and no "and" / "&" / "plus"; every item is one approved phrase covering all
    its food words; and no item could take another's ending ("soybean or mung bean sprouts" = soybean sprouts).
    Items after the list that hold no food ("toasted", "chopped") go to prep. Amount and unit apply to the list."""
    from phase5.phrase_scan_v15 import match_all, norm
    first = sx["phrases"][0] if sx.get("phrases") else sx.get("phrase") or ""
    i = head.lower().find(first.lower()) if first else -1
    if i < 0:
        return {}, None
    rest = re.split(r"\(", head[i:], maxsplit=1)[0]
    if re.search(r"\band\b|&|\bplus\b|\d", rest, re.I) or not re.search(r"\bor\b", rest, re.I):
        return {}, None
    parts = [x.strip(" .") for x in LIST_SEP.split(rest) if x.strip(" .")]
    items, words, tail = [], [], []
    for part in parts:
        hits, left = match_all(part)
        if tail or not hits:
            tail.append(part)
            continue
        if len(hits) != 1 or left or uncovered(part, hits[0]):
            return {}, None
        items.append(hits[0])
        words.append(part)
    if len(items) < 2 or any(w.lower() in NOT_FOOD or SYMBOL.search(w) for w in words):
        return {}, None
    cnt, app = {}, app_foods()                     # v4: food counts are empty (module docstring)
    for j, w in enumerate(words):                  # shared ending: "soybean or mung bean sprouts"
        for k, other in enumerate(words):
            if k != j and len(other.split()) > 1:
                cand = f"{w} {other.split()[-1]}"
                hit, left = match_all(cand)
                if (len(hit) == 1 and not left and norm(hit[0]) == norm(cand.lower())) or is_app(cand, app) \
                        or cnt.get(cand.lower(), 0) >= 5:
                    return {}, None
    prep = ", ".join(x for x in (", ".join(tail), sx.get("prep") if sx.get("phrases") else None) if x) or None
    return {**{k: sx.get(k) for k in AMOUNT_KEYS}, "prep": prep,
            "phrase": ", ".join(words), "phrases": words, "word": None, "food": None,
            "foods": [{"word": w, "food": h} for w, h in zip(words, items)], "relation": "or"}, "phrase_scan"


DESCRIPTOR = set("""boneless skinless bone-in skin-on cooked raw fresh unsweetened sweetened roasted toasted salted unsalted
dried frozen canned smoked plain firm ripe soft light dark lean ground whole large small medium thin thick fat juicy
creamy crunchy crispy chunky smooth hot mild spicy sweet dry wet warm cold chilled peeled pitted shelled seedless
organic natural low-fat lowfat nonfat fat-free reduced-fat low-sodium gluten-free dairy-free vegan""".split())


def join_descriptors(words: str, prep: str | None) -> tuple[str, str | None]:
    """When the part before the first comma holds only descriptive words ("boneless, skinless chicken thighs" ->
    "boneless"), the food continues after the comma: join it to the next part."""
    while prep and words and all(w.lower() in DESCRIPTOR for w in words.replace("-", "-").split()):
        nxt, _, rest = prep.partition(",")
        if not nxt.strip() or nxt.strip().startswith("("):
            break
        words, prep = f"{words} {nxt.strip()}", (rest.strip() or None)
    return words, prep


def count_ending(a: str, b: str) -> bool:
    """"Fresh basil and mint leaves": B ends in a count word and "A + word" is approved ("basil leaves") - the ending
    is shared, so the pair is not read as written."""
    from phase5.phrase_scan_v15 import PREP, match_all, norm
    last = b.split()[-1].lower() if b.split() else ""
    if last not in COUNT_WORDS:
        return False
    core = " ".join(w for w in a.split() if not PREP.fullmatch(w.lower())) or a
    hits, left = match_all(f"{core} {last}")
    return len(hits) == 1 and not left and norm(hits[0].lower()) == norm(f"{core} {last}".lower())


def or_alternatives(phrases: list[str]) -> list[dict] | None:
    """"A or B" the two-food check refused (P5-R65, PO 20-OCT): read when A and B each match exactly one approved phrase
    covering all their words, and A cannot take B's ending as an approved phrase ("corn or peanut oil" = corn oil)."""
    from phase5.phrase_scan_v15 import match_all, norm
    foods = []
    for w in phrases:
        hits, left = match_all(w)
        if len(hits) != 1 or left or uncovered(w, hits[0]):
            return None
        foods.append({"word": w, "food": hits[0]})
    from phase5.phrase_scan_v15 import PREP
    a, b = phrases
    at = [w for w in a.split() if not PREP.fullmatch(w.lower())] or a.split()
    a = " ".join(at)                               # "Fresh basil and mint leaves": check "basil leaves"
    if len(b.split()) > 1:
        cand = f"{a} {b.split()[-1]}"
        hits, left = match_all(cand)
        if len(hits) == 1 and not left and norm(hits[0].lower()) == norm(cand.lower()):
            return None
    return foods


# v14: from QUALIFIERS.csv stays_in_food=yes (helper_lists.qualifiers), as writer v9/v11 apply_keep_in_food set them.
from phase5 import helper_lists as _HL  # noqa: E402
qualifier_table = _HL.qualifiers()
KEEP_IN_FOOD = set(qualifier_table.stays_tokens)
KEEP_IN_FOOD_PHRASES = frozenset(' '.join(p) for p in qualifier_table.stays_phrases)


def _leftover_stays(w: str, words: str) -> bool:
    if qualifier_table is not None:
        return qualifier_table.leftover_is_stays(w, words)
    return w in KEEP_IN_FOOD


def _before_stays_ok(before, stop, prep_fullmatch) -> bool:
    if qualifier_table is not None:
        return qualifier_table.before_ok(before, stop, prep_fullmatch)
    return all(w in KEEP_IN_FOOD or w in stop or prep_fullmatch(w) for w in before)


def _kept_stays(words: str, hit: str) -> list[str]:
    if qualifier_table is not None:
        return qualifier_table.kept_before_hit(words, hit)
    return [w for w in words.lower().split() if w in KEEP_IN_FOOD and w not in hit.lower().split()]


def count_compound(words: str) -> tuple[str | None, str | None]:
    """"<food> <count word>" that is itself an approved food ("banana leaves", "bay leaves"), with only preparation or
    product words before it. Returns (approved phrase, food: product words kept + phrase), or (None, None)."""
    from phase5.phrase_scan_v15 import PREP, STOP, match_all, norm
    toks = words.lower().split()
    for i in range(1, len(toks)):
        if toks[i] in COUNT_WORDS:
            cand = f"{toks[i - 1]} {toks[i]}"
            hits, left = match_all(cand)
            if len(hits) == 1 and not left and norm(hits[0]) == norm(cand):
                before = toks[:i - 1]
                if i == len(toks) - 1 and _before_stays_ok(before, STOP, PREP.fullmatch):
                    kept = _kept_stays(" ".join(before), hits[0])
                    return hits[0], " ".join(kept + [hits[0]])
    return None, None


def scan_fallback(text: str, head: str | None) -> tuple[dict, str | None]:
    """A line B6 / B7 cannot read: B46 longest-first scan against the PO's approved phrases (PO 20-OCT, step 1).
    The scan runs on the food words B6 `split` found ("fresh lime juice"), so units and prep cannot block it; on the
    whole line only when `split` found none. Read only with exactly one approved phrase, no word left over, and no
    digit inside the food words ("V-8 juice" is not juice). Lines with several foods wait for the and / or step.
    `food` = the approved phrase; `word` = the food words as printed; amount, unit, prep from `split`."""
    from phase5.phrase_scan_v15 import PREP, match_all
    if head and re.match(r"^\s*for\s+(?:the\s+)?\w", head, re.I) and not re.search(r"\d|[½⅓⅔¼¾⅛]", head):
        return {}, None                            # "For the Marinade": a heading
    sx = split(head) if head else None
    if sx and (sx.get("phrases") or re.search(r"\bor\b", re.sub(r"\([^()]*\)", " ", sx.get("prep") or ""), re.I)):
        return scan_list(head, sx)                 # "1 cup blueberries, raspberries or strawberries" (P5-R65)
    if sx:
        words, prep = sx.get("phrase") or "", sx.get("prep")
        words, prep = join_descriptors(words, prep)   # "boneless, skinless chicken thighs"
        if not words and prep and (bm := re.match(r"^\([^()\d]*\)\s*([^,(]+)(.*)$", prep)):   # "¼ cup (or more) jam"
            words = bm.group(1).strip()
            prep = ", ".join(x for x in (prep[:prep.index(")") + 1], bm.group(2).strip(" ,")) if x)
        outside = re.sub(r"\([^()]*\)", " ", prep or "")   # "(or 1/2 teaspoon dried)": an alternative in brackets
        if not words or re.search(r"\d", words) or re.search(r"\b(?:or|and)\b|&", outside, re.I):
            return {}, None                        # a list of foods ("wine, chicken or beef stock"): and / or step
        toks = words.split()                       # the food words without leading preparation / descriptive words:
        while len(toks) > 1 and PREP.fullmatch(toks[0].lower()):
            toks = toks[1:]                        # "fresh basil leaves" -> "basil leaves" (approved)
        hit = None
        for cand in dict.fromkeys((" ".join(toks), words)):      # stripped first, then as printed
            hits, left = match_all(cand)
            main = [h for h in hits if h.lower() not in COUNT_WORDS and not PREP.fullmatch(h.lower())]
            if len(main) == 1 and not left and not uncovered(cand, main[0]):    # "fresh thyme" + "sprig": count word
                hit = main[0]
                break
        food = None
        if not hit:                                # "dried banana leaves": "banana leaves" is a food (PO 20-OCT)
            hit, food = count_compound(words)
        if not hit:
            return {}, None
        hits = [hit]
        if not food:                               # ruling (2): product words stay in the food
            kept = _kept_stays(words, hits[0])
            food = " ".join(kept + [hits[0]]) if kept else None
        return {**{k: sx.get(k) for k in AMOUNT_KEYS}, "prep": prep,
                "phrase": words, "word": words, "food": food or hits[0]}, "phrase_scan"
    if not head or re.search(r"\d|[½⅓⅔¼¾⅛]|/", head):   # whole-line scan only without an amount to misread
        return {}, None
    hits, left = match_all(head)
    left = [w for w in left if not UNIT_WORD.match(w)]
    if len(hits) != 1 or left or uncovered(head, hits[0]):
        return {}, None
    return {"phrase": hits[0], "word": hits[0], "food": hits[0]}, "phrase_scan"   # amount not read (P5-R61)


def line_amount(head: str) -> dict:
    """v2 (#546): the amount, unit and bracket measures the line pattern `LINE` (phase5/lines.py) reads at the start of
    the line, in the AMOUNT_KEYS shape; empty when it reads none. `3 1/2 cups (about 1 pound) pecan or walnut halves`
    -> 3 1/2, cups, 1, pound."""
    from phase5.lines_v15 import LINE, UNITS
    none = {k: None for k in AMOUNT_KEYS}
    head = head or ""
    m = LINE.match(head)
    if not m or not m.group("q"):
        return none
    after_q = head[m.end("q"):]
    if re.match(r"\s*[&/]|\s*-\s*[A-Za-z]", after_q) or re.match(rf"\s*(?:{UNITS})\.?/", after_q, re.I):
        return none                                 # `1 & 1/4 cup`, `1//4 cup`, `⅓ cup/90 gms`: the amount is not whole
    if re.search(r"\d|[½⅓⅔¼¾⅛⅜⅝⅞]", m.group("rest") or ""):
        return none                                 # another amount later (one per food: #541; `1 stick 113 gr`)
    g = lambda n: (m.group(n) or "").strip() or None
    u, au, au2 = g("u"), g("aq") and g("au"), g("aq2") and g("au2")
    return {"q": g("q"), "u": u, "u_std": std_unit(u) if u else None, "aq": g("aq"), "au": au,
            "au_std": std_unit(au) if au else None, "aq2": g("aq2"), "au2": au2, "au2_std": std_unit(au2) if au2 else None}


def amount_of(head: str, sx: dict, full: str = "") -> dict:
    """v2 (#546): the amount from B6 `split` when it found one; else the line pattern's (line_amount), except on a sum
    line (`1 cup plus 2 tbsp`, PLUS): there the first part alone would be a wrong amount (T11q, v8 §6.2.1)."""
    amount = {k: sx.get(k) for k in AMOUNT_KEYS}
    if any(amount.values()) or PLUS.search(head or "") or PLUS.search(full or ""):   # full: the sum part may be cut off
        return amount
    return line_amount(head)


def one_food_reading(head: str, full: str = "") -> tuple[dict, str | None]:
    """A line no other path reads: approved foods, every other word a quantity, unit, count or preparation word
    (`phase5/rule_score_v4.py` `foods_on_line`). Amount and unit from B6 `split` when they found them, for the line
    (P5-O1); an amount printed oddly ("0.00 tsp tsp salt") does not block the food (PO 21-OCT)."""
    r = foods_on_line(head)
    if not r:
        return {}, None
    sx = split(head) or {}
    amount = amount_of(head, sx, full)              # v2 (#546)
    foods, rel = r
    if len(foods) == 1:
        return {**amount, "prep": sx.get("prep"), "phrase": foods[0], "word": foods[0], "food": foods[0]}, "one_food"
    return {**amount, "prep": sx.get("prep"), "phrase": ", ".join(foods), "phrases": foods, "word": None, "food": None,
            "foods": [{"word": f, "food": f} for f in foods], "relation": rel}, "one_food"


# Count units written after the food (PO 20-OCT, P5-R63: "sprigs is a measurement like cup or kg").
COUNT_UNIT = re.compile(r"\s+(sprigs?|cloves?|stalks?|sticks?|slices?|ribs?|bulbs?|heads?|bunch(?:es)?|fillets?|"
                        r"leaves|leaf|pods?|ears?|florets?|wedges?|knobs?|strips?|rashers?|cubes?)$", re.I)


def unit_after_food(p: dict, app: set) -> dict:
    """"2 thyme sprigs" -> unit "sprigs", food "thyme": only with a number and no unit, and only when what is left is
    an app food ("3 bay leaves" stays: "bay" is not an app food)."""
    if not p.get("q") or p.get("u") or p.get("foods") or not p.get("word"):
        return p
    m = COUNT_UNIT.search(p["word"])
    if not m or not is_app(p["word"][:m.start()].strip(), app):
        return p
    w = p["word"][:m.start()].strip()
    return {**p, "u": m.group(1), "u_std": std_unit(m.group(1)), "word": w, "food": w, "phrase": w}


def _bad_food_words(p: dict) -> bool:
    """True when a food word fails the hard rejects (not-a-food, digit junk, prep glued to the food, …)."""
    words = [f["word"] for f in p["foods"]] if p.get("foods") else [p.get("word") or ""]
    return any(w.lower() in NOT_FOOD or REPEAT.search(w) or UNIT_WORD.match(w) or ":" in w
               or FOOD_PREP_END.search(w) or OF_AMOUNT.search(w) or SYMBOL.search(w)
               or FOOD_DIGIT.search(FOOD_DIGIT_OK.sub("", w)) for w in words)


def _b7_reading(head: str | None, known: dict, app: set | None, counts: dict | None) -> dict:
    """B7 specialized paths: many-foods, parse, shared-ending or-lists.

    `app` is passed to `parse` as given (including None) — resolving to `app_foods()` before parse changes
    readings such as \"whole milk\" (corpus check 21-OCT).
    """
    if not head:
        return {}
    cnt = {} if counts is None else counts          # v4: food counts are empty (module docstring)
    app_res = app if app is not None else app_foods()
    many = many_foods(head, known, app_res, cnt)
    parse_head = head
    cl = COMMA_LIST.match(head)
    if not many and cl and known_as(cl.group("tail").strip(" .").split(" or ")[0], known):
        parse_head = None                     # "orange, red, or yellow bell peppers": list is the food (B56)
    p = many or (parse(parse_head, known, app) if parse_head else None) or {}
    if p and p.get("foods") and not many:
        sp = split(head)
        if sp and sp["phrases"]:
            sp["phrases"] = [restore_lead(w, " ".join(head.split()), None, approved_foods())[0]
                             for w in sp["phrases"]]
        pair = (two_foods(*sp["phrases"], sp["relation"], app_res, cnt, approved_foods())
                if sp and sp["phrases"] else None)
        if pair and all(known_as(w, known) for w in pair) and not count_ending(*pair):
            p = {**p, "phrases": pair, "foods": [{"word": w, "food": w} for w in pair]}
        elif sp and sp["phrases"] and sp["relation"] == "or" and (alt := or_alternatives(sp["phrases"])):
            p = {**p, "phrases": sp["phrases"], "foods": alt}
        elif (sp and sp["phrases"] and sp["relation"] == "and" and not sp.get("q") and not sp.get("u")
              and (both := or_alternatives(sp["phrases"]))):
            p = {**p, "phrases": sp["phrases"], "foods": both}
        else:
            p = {}
    return p


def _finish_reading(p: dict, known: dict, app: set | None) -> dict:
    """Purpose → unit-after-food → hard rejects. Empty dict when the food words fail."""
    if not p:
        return {}
    app_res = app if app is not None else app_foods()
    p = purpose_off(p, known)
    p = unit_after_food(p, app_res)
    return {} if _bad_food_words(p) else p


# E-commerce chrome glued onto ingredient text (atbbq.com etc., PO 21-OCT empty-segment sample).
CART_CHROME = re.compile(
    r"\bAdd(?:ed)? To (?:Cart|Bag)\b|\bView Bag\b|\bContinue Shopping\b|\bCart Error\b|"
    r"\bUpdate the quantity\b.*$|\bSome items became unavailable\b.*$|"
    r"\bSingle\s*\([^)]*\)\s*∙\s*\$[\d.]+(?:\s*\d+-Pack\s*\([^)]*\)\s*∙\s*\$[\d.]+)*|"
    r"∙\s*\$[\d.]+|\b\d+(?:\.\d+)?\s*(?:oz|lbs?|g)\.?\s*∙\s*\$[\d.]+|"
    r"\b\d+\s*lbs?\.?\s*∙\s*\$[\d.]+",
    re.I,
)
DELISTED = re.compile(r"\bdelisted\b", re.I)


def _likely_typo_phrase(phrase: str) -> bool:
    """True for a single-token near-miss of an approved food (PO 22-OCT: ladyfiners).

    Only when the phrase is one word (after strip), length ≥6, edit distance ≤1 from an
    approved food, and not a trademark/brand extension (broccolini). Multi-word lines
    ("Baking paper", "Serves 4") are never spelling rejects.
    """
    from phase5 import phrase_scan_v15 as phrase_scan
    if not phrase or TRADEMARK.search(phrase):
        return False
    toks = re.findall(r"[A-Za-z][A-Za-z']+", phrase)
    if len(toks) != 1:
        return False
    t = phrase_scan.norm(toks[0])
    if len(t) < 6:
        return False
    idx = phrase_scan.index(compounds=True)
    vocab = {w for d in idx[0].values() for k in d for w in k.split() if len(w) >= 4}
    if t in vocab or phrase_scan.fold(t) in vocab:
        return False
    by_len = {}
    for w in vocab:
        by_len.setdefault(len(w), []).append(w)
    near = (by_len.get(len(t) - 1, []) + by_len.get(len(t) + 1, [])
            + by_len.get(len(t) - 2, []) + by_len.get(len(t) + 2, []))
    if any(t.startswith(v) or v.startswith(t) for v in near):
        return False
    # Same 3-letter prefix (ladyfiners→ladyfingers); blocks Bacardi/Casserole false hits.
    return any(
        distance(t, v, 1) <= 1 and v[:3] == t[:3]
        for L in range(len(t) - 1, len(t) + 2)
        for v in by_len.get(L, [])
    )


def _furniture(text: str) -> str:
    """Strip list markers, decode HTML entities, drop cart chrome (PO 21-OCT furniture).

    Amount brackets stay in the string for B7; B56 already ignores bracket text when finding
    the food. Stripping `(475 ml)` before B7 wrongly unlocks bare multi-food parses.
    """
    t = html.unescape(str(text))
    t = JUNK.sub("", t)
    t = SYMBOLS.sub(" ", t)
    t = CART_CHROME.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


HALF_AND_HALF = re.compile(r"\bhalf\s*(?:and|&|n['’]?)\s*half\b", re.I)


def _extract_core(text: str, group: str | None, known: dict, app: set | None = None, counts: dict | None = None,
            brand_check: bool = True) -> dict:
    """P5-R69 / P5-Def-25: B7 if valid; else scan_fallback (only if B7 never emitted); else B56.

    A refused B7 reading (`parsed` then cleared) must not block B56. `scan_fallback` stays only for lines
    B7 never tried a reading on — putting B56 before scan regresses phrase_scan foods (corpus 21-OCT).
    """
    printed = text
    text = reorder(_furniture(text))              # "1, tbsp, Parsley" → amount first (PO overnight)
    text = HALF_AND_HALF.sub("half-and-half", text)
    head, kept = gate(text)
    via = None
    p = {}
    # PO 22-OCT: any brand/product line (Caps / ®) is the food as written — before other readers.
    if head and brand_check:
        whole = brand_whole_food(HALF_AND_HALF.sub("half-and-half", printed)) or brand_whole_food(head)
        if whole:
            sx = split(head) or {}
            amount = amount_of(head, sx, text)          # v2 (#546)
            # PO 02-NOV: "Roland® Olive Oil" -> olive oil. The words after the brand go through the
            # readers below ("Flavor Bombs® Cherry Tomatoes On-the-Vine" -> cherry tomatoes).
            stripped = lookup_clean(whole, known)
            rest = strip_brand(whole)
            if not stripped and rest and rest != whole and whole in text:
                again = extract(text.replace(whole, rest, 1), group, known, app, counts, brand_check=False)
                if again.get("food") or again.get("foods"):
                    again["raw"] = printed
                    again["_via"] = "brand_strip_" + (again.get("_via") or "read")
                    return again
            food = stripped or whole
            p = {**amount, "prep": sx.get("prep"), "phrase": whole, "word": whole, "food": food}
            via = "brand_strip" if stripped else "brand_whole"

    if not p:
        b7 = _b7_reading(head, known, app, counts) if head else {}
        parsed = bool(b7)                         # a B7 reading existed; if refused below, skip scan_fallback
        p = _finish_reading(b7, known, app)
    else:
        parsed = True

    if not p and head and not parsed:             # B46 — only when B7 never produced a reading
        p, via = scan_fallback(text, head)
        w = (p.get("word") or "").strip(" -–—")   # "Salt – to taste"
        if p and (w.lower() in NOT_FOOD or REPEAT.search(w) or UNIT_WORD.match(w) or ":" in w or "/" in w
                  or FOOD_PREP_END.search(w) or SYMBOL.search(w)
                  or FOOD_DIGIT.search(FOOD_DIGIT_OK.sub("", w))):
            p, via = {}, None
        elif p:
            p = {**p, "word": w, "phrase": w}     # keep scan `food`; no purpose_off here (pre-unify contract)

    if not p and head:                            # B56 — including after a refused B7 reading
        p, via = one_food_reading(head, text)           # leave as returned (pre-unify: no purpose_off / unit_after_food)

    # Last resort (PO overnight): letter-bearing phrase after amount — but never promote a likely typo
    # (PO 22-OCT: ladyfiners rejects the recipe and must not enter the PO backlog as "pending").
    if not p and head:
        from phase5.line_heading_v15 import is_heading as _is_heading
        if _is_heading(printed) or _is_heading(head):
            p, via = {}, None
        else:
            sx = split(head) or {}
            phrase = (sx.get("phrase") or "").strip(" -–—,.")
            # "2 cloves": the unit is the only word and is a food (PO 02-NOV).
            if not phrase and not sx.get("phrases") and sx.get("u") and known_as(sx["u"], known):
                p = {"q": sx.get("q"), "phrase": sx["u"], "word": sx["u"], "food": sx["u"]}
                via = "unit_is_food"
            # Food only inside brackets: "20g (… knob of ginger, sliced)" — still find the food.
            if not phrase:
                bracket_bits = re.findall(r"\(([^)]+)\)", head)
                for bit in bracket_bits:
                    found = foods_on_line(bit)
                    if not found:
                        continue
                    foods, _rel = found
                    if foods:
                        amount = {k: sx.get(k) for k in AMOUNT_KEYS} if sx else {}
                        food = foods[0]
                        p = {**amount, "phrase": food, "word": food, "food": food}
                        via = "bracket_food"
                        break
            if not p and phrase and re.search(r"[A-Za-z]", phrase) and phrase.lower() not in NOT_FOOD:
                if _likely_typo_phrase(phrase):
                    p, via = {}, "spelling_reject"
                else:
                    amount = {k: sx.get(k) for k in AMOUNT_KEYS}
                    p = {**amount, "prep": sx.get("prep"), "phrase": phrase, "word": phrase, "food": phrase}
                    via = "raw_phrase"

    out = {"raw": printed, "group": group,
           "optional": bool(p.get("optional") or OPTIONAL.search(text) or (group and SERVE.search(group))
                            or (LABEL.match(text) and SERVE.search(LABEL.match(text).group("label"))))}
    out.update({new: p.get(old) for old, new in KEYS.items()})
    if p and kept and "\x00" in kept:          # "1 cup sugar plus 2 tablespoons": amount to prep, quantity null
        amount = " ".join(x for x in (out["quantity"], out["unit"]) if x)
        for k in (KEYS[a] for a in AMOUNT_KEYS):
            out[k] = None
        kept = ", ".join(x for x in (amount, kept.replace("\x00", "")) if x)
    elif kept:
        kept = kept.replace("\x00", "")
    if p and kept:
        out["prep"] = ", ".join(x for x in (out["prep"], kept) if x)
    if via:
        out["_via"] = via                     # popped by the loader; not part of the shape
    return out


# ---------- v2 (#541): sums and ranges with the unit printed twice ----------

def _units():
    from phase5.lines_v15 import QTY, UNITS
    return QTY, UNITS


def amount_shape(text: str):
    """#541. A printed amount the line-level keys cannot hold, read at the start of the line:
    - a sum: two or more `<qty> <unit>` joined by `plus` / `+` / `and` before the food (`1/4 cup plus 2 Tbsp. olive oil`,
      `½ c. + 1 T. + 1 tsp. butter`) -> ("sum", [{q, u, u_std}, ...]);
    - a range with the same unit printed twice (`1/3 cup to 1/2 cup agave`, `250g-300g of salmon`) ->
      ("range", "q1 to q2", u, u_std).
    Else None. A dash between two different units is a conversion (`250 g – 1½ cups`), not a range: None; a range in
    two units (`2 tablespoons to 1/4 cup`): None (no single unit holds it)."""
    QTY, UNITS = _units()
    one = rf"(?P<q>{QTY})\s*(?P<u>(?:{UNITS}))(?![A-Za-z])\.?"
    part = re.compile(rf"\s*{one}", re.I)
    text = (text or "").strip()
    m = part.match(text)
    if not m:
        return None
    parts, pos = [(m["q"], m["u"])], m.end()
    sep = re.compile(r"\s*(?:plus|\+|and)\s+", re.I)
    while True:
        s2 = sep.match(text, pos)
        if not s2:
            break
        m2 = part.match(text, s2.end())
        if not m2:
            break
        parts.append((m2["q"], m2["u"])); pos = m2.end()
    rest = text[pos:]
    # another amount with a unit OUTSIDE brackets: several foods (refused); inside brackets right after the sum: its
    # conversion (`1 cup plus 2 Tbsp. (225 g) granulated sugar`), kept as the alt measure (23 Nov, full-corpus count)
    later = re.search(rf"{QTY}\s*(?:{UNITS})(?![A-Za-z])", re.sub(r"\([^)]*\)", " ", rest), re.I)
    conv = re.match(rf"\s*\((?:[^)]*?;\s*)?(?:about\s+)?(?P<aq>{QTY})\s*(?P<au>(?:{UNITS}))(?![A-Za-z])\.?\s*\)", rest, re.I)
    after = rest[conv.end():] if conv else rest
    if len(parts) > 1 and re.match(r"\s+(?:of\s+)?[^\d\W]", after) and not later:
        return ("sum", [{"quantity": q.strip(), "unit": u, "unit_standard": std_unit(u)} for q, u in parts],
                (conv["aq"].strip(), conv["au"], std_unit(conv["au"])) if conv else None)
    r = re.match(rf"\s*(?:to|-|–|—)\s*{one}", text[m.end():], re.I)
    sa, sb = std_unit(r["u"]) if r else None, std_unit(m["u"]) if r else None
    same_unit = r and ((sa and sb and sa == sb) or (
        sa is None and sb is None
        and " ".join(str(r["u"]).lower().split()) == " ".join(str(m["u"]).lower().split())))
    if same_unit:
        rest = text[m.end() + r.end():]
        if re.match(r"\s+(?:of\s+)?[^\d\W]", rest) and not re.match(r"\s*(?:plus|\+|and)\b", rest, re.I):
            return ("range", "%s to %s" % (m["q"].strip(), r["q"].strip()), m["u"], std_unit(m["u"]))
    return None


AMOUNT_OUT = ("quantity", "unit", "unit_standard", "alt_quantity", "alt_unit", "alt_unit_standard", "alt2_quantity",
              "alt2_unit", "alt2_unit_standard")


def extract(text: str, group: str | None, known: dict, app: set | None = None, counts: dict | None = None,
            **kw) -> dict:
    """Loader v2 extract: v1 reading (_extract_core, with the #546 fallback), then #541: a sum gets `amounts` and no
    line amount; a range with the unit printed twice gets quantity `q1 to q2` and the unit. Every other line as v1,
    with `amounts` None."""
    e = _extract_core(text, group, known, app, counts, **kw)
    e.setdefault("amounts", None)
    shape = amount_shape(text)
    if shape and shape[0] == "sum":
        e.update({k: None for k in AMOUNT_OUT}, amounts=shape[1])
        if shape[2]:                                                    # the sum's conversion in brackets
            e.update(alt_quantity=shape[2][0], alt_unit=shape[2][1], alt_unit_standard=shape[2][2])
    elif shape and shape[0] == "range":                                 # same unit twice: replaces a partial v1 read
        e.update({k: None for k in AMOUNT_OUT}, quantity=shape[1], unit=shape[2], unit_standard=shape[3])
    return e
