"""B48: decide the unread ingredient lines by the PO's standing rulings, and measure the result. Read-only.

Rulings applied (`MIRROR-BACKFILL-phase4-SSOT.md`, PO 25-SEP food-phrase rulings; 06-SEP "PO never sees a dirty
file. Residue is English unresolved words only"; P5-R63, P5-R64):
- (1) preparation, state and size words are never in the food           -> class PREP_STATE_SIZE: dropped from `food`
- (2) descriptors that change what is bought stay                       -> class CHANGES_PRODUCT: kept in `food`
- (P5-R63) count words are units ("sprigs is a measurement")            -> class COUNT: becomes the unit
- names: words that are part of a food's name ("whole-grain", "star")   -> class NAME: kept in `food`
- (7) unclear brand -> recipe flagged, never guessed; (8) misspelling -> recipe flagged; (9) other-language names kept;
  headings and site text are not ingredients.
A line is read when an approved phrase (B46) is found and every other food word is in one of the four classes.
What no ruling covers is English residue for the PO, each with a proposal.

Word classes are Claude Code's proposal from those rulings and the Phase 3 lists (`phase3/ingredient_dict.py`).

    venv/bin/python -m phase5.word_decisions
"""
import csv
import datetime
import json
import re
import sqlite3
from collections import Counter, defaultdict
from difflib import get_close_matches

from phase5 import line_rules
from phase5.common import ROOT
from phase5.ingredient_lines import gate, join_descriptors
from phase5.lines import BRAND_MARK, IGNORE, UNITS, split
from phase5.loader import OUT
from phase5.phrase_scan import PREP, STOP, fold, index, match_all, norm

PREP_STATE_SIZE = set("""fresh freshly thick thin thinly thick-cut crumbled mashed shelled squeezed sliced chopped diced
minced grated shredded crushed melted softened beaten whisked cubed halved quartered torn picked peeled pitted
seeded deseeded trimmed rinsed drained cooked uncooked prepared leftover packed loosely firmly lightly finely roughly
coarsely julienned sifted chilled cold warm hot room-temperature frozen-thawed thawed defrosted blanched steamed boiled
cooled reserved divided optional assorted regular extra good-quality high-quality good quality natural plain pure
small large medium mini jumbo big huge tiny little medium-sized large-sized small-sized bite-sized
store-bought homemade ready-made bought fine coarse
firm young crispy premium fat-free grain""".split()) | IGNORE   # PO 20-OCT: firm = state, young = value judgement,
# crispy = preparation, premium = marketing claim, fat-free = qualifier that passes, grain = "a stupid word to have"
CHANGES_PRODUCT = set("""dried frozen canned tinned bottled jarred smoked roasted toasted salted unsalted sweetened
unsweetened unrefined refined lean boneless skinless bone-in skin-on ground whole raw light dark creamy crunchy chunky
smooth instant quick-cooking low-fat lowfat nonfat skim reduced-fat full-fat low-sodium reduced-sodium
no-salt-added sugar-free gluten-free dairy-free vegan vegetarian organic pickled cured aged seedless toasted
spicy mild hot sweet sour strong extra-virgin virgin""".split())
COUNT = set("""leaves leaf sprigs sprig stalks stalk fillets fillet slices slice wedges wedge florets floret pieces piece
halves half cubes cube strips strip sticks stick heads head bulbs bulb pods pod ears ear cloves clove rashers rasher
links link knobs knob segments segment rounds round chunks chunk""".split())
NAME = set("""whole-grain wholegrain milk whole-milk star golden root blue thai italian mexican greek french english
japanese chinese indian korean spanish red green yellow black white brown pink purple orange baby mixed""".split())
SITE_TEXT = re.compile(r"^\s*(?:from the [\w ]+|to decorate|to serve|for decoration|for serving|create shopping list|"
                       r"available at .*|schedule|description|method|equipment|you will need|optional extras?)\s*:?\s*$", re.I)
AMOUNT = re.compile(r"\d|[½⅓⅔¼¾⅛]")
# Non-English = letters of another script (Greek, Cyrillic, Hebrew, Arabic, Devanagari and other Indic, Thai, Korean,
# Japanese, Chinese). Foreign food words written in Latin letters (methi, haldi, doenjang) are English cooking.
OTHER_SCRIPT = re.compile("[\u0370-\u03FF\u0400-\u04FF\u0590-\u06FF\u0900-\u0DFF\u0E00-\u0E7F\u1100-\u11FF"
                          "\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF]")


def dictionary():
    words = {w.strip().lower() for w in open("/usr/share/dict/words")}
    return words | {fold(w) for w in words}


def main():
    db = sqlite3.connect(f"file:{OUT}?mode=ro", uri=True)
    dic = dictionary()
    approved_tokens = {t for v in index()[0].values() for k in v for t in k.split()}
    freq = Counter()
    for (ing,) in db.execute("SELECT ingredients FROM recipes"):
        for e in json.loads(ing):
            freq.update(re.findall(r"[a-zà-ÿ][a-zà-ÿ'’-]*", e["raw"].lower()))
    food_words = sorted(t for t in approved_tokens if len(t) >= 4)

    def english(w):
        if "-" in w and all(english(p) for p in w.split("-") if p):   # "pineapple-orange", "six-pack"
            return True
        return w in dic or fold(w) in dic or w in approved_tokens or fold(w) in approved_tokens or freq[w] >= 20
    classes = {w: "prep/state/size" for w in PREP_STATE_SIZE}
    classes.update({w: "changes what is bought" for w in CHANGES_PRODUCT})
    classes.update({w: "count (unit)" for w in COUNT})
    classes.update({w: "part of the name" for w in NAME})
    UNIT = re.compile(rf"^(?:{UNITS})\.?$", re.I)
    memo = {}

    def decide(dom, raw):
        if raw in memo:
            return memo[raw]
        res = ("no reading", None, ())
        t, _ = line_rules.apply(dom, raw)
        t = re.sub(r"[\[(][^\])]*" + OTHER_SCRIPT.pattern + r"[^\])]*[\])]", " ", t).strip()   # "Gram Flour (बेसन)"
        if not AMOUNT.search(t) and SITE_TEXT.match(t):
            res = ("heading or site text", None, ())
        elif OTHER_SCRIPT.search(t):
            res = ("non-English words (flagged)", None, ())
        else:
            head, _ = gate(t)
            sx = split(head) if head else None
            if sx and not sx.get("phrases") and sx.get("phrase"):
                words, _ = join_descriptors(sx["phrase"], sx.get("prep"))
                toks = re.findall(r"[a-zà-ÿ®™][a-zà-ÿ'’®™-]*", words.lower())
                if AMOUNT.search(words) or not toks or UNIT.match(toks[0]):
                    res = ("parser: amount or unit", None, ())
                else:
                    words = BRAND_MARK.sub("", words).strip() or words      # "Braveheart® Black Angus Beef Brisket"
                    hits, _ = match_all(words)
                    left = [w for w in toks if w not in STOP and not PREP.fullmatch(w) and len(w) >= 3
                            and not (hits and norm(w) in norm(" ".join(hits)).split())]
                    bad = [w for w in left if not english(w)]
                    if bad:                    # close to a known food word -> misspelling; else a capitalised
                        caps = {c.lower() for c in re.findall(r"\b[A-Z][\w'’]+", words)}   # word -> unclear brand
                        near = any(get_close_matches(b, food_words, n=1, cutoff=0.8) for b in bad)
                        res = ("rejected: misspelling or unclear brand" if near else "unknown word: brand or foreign food?", None,
                               tuple(bad))
                    elif len(hits) == 1:
                        open_words = tuple(w for w in left if w not in classes)
                        res = ("read by the rulings", hits[0], ()) if not open_words else ("open words", hits[0], open_words)
                    elif not hits:
                        res = ("food not on a list", " ".join(toks), ())
                    else:
                        res = ("several foods", None, ())
        memo[raw] = res
        return res

    lines, recipes = Counter(), Counter()
    ow_lines, ow_rec, ow_ctx = Counter(), Counter(), defaultdict(Counter)
    nf_lines, nf_rec, nf_ex = Counter(), Counter(), {}
    accepted_rec = 0
    flag_ex = defaultdict(list)
    for dom, ing in db.execute("SELECT r.domain, r.ingredients FROM recipes r JOIN recipe_processing p ON "
                               "p.recipe_id = r.id WHERE coalesce(json_extract(p.template_fields, "
                               "'$.ingredients.unread'), 0) > 0"):
        outs, opens, foods = [], set(), set()
        for e in json.loads(ing):
            if e["word"] is not None or e["foods"] is not None:
                continue
            k, hit, words = decide(dom, e["raw"])
            lines[k] += 1
            if ("flagged" in k or k.startswith(("unknown word", "rejected"))) and len(flag_ex[k]) < 6000:
                flag_ex[k].append((dom, e["raw"], words))
            outs.append(k)
            if k == "open words":
                opens |= set(words)
                for w in words:
                    ow_lines[w] += 1
                    ow_ctx[w][e["raw"]] += 1
            if k == "food not on a list":
                foods.add(hit)
                nf_lines[hit] += 1
                nf_ex.setdefault(hit, e["raw"])
        ok = {"heading or site text", "read by the rulings"}
        if all(o in ok for o in outs):
            recipes["would pass by the rulings"] += 1
        elif all(o in ok | {"open words"} for o in outs) and len(opens) == 1:
            ow_rec[next(iter(opens))] += 1
            recipes["one open word left"] += 1
        elif all(o in ok | {"food not on a list"} for o in outs) and len(foods) == 1:
            nf_rec[next(iter(foods))] += 1
            recipes["one unknown food left"] += 1
        elif any(o.startswith("rejected") for o in outs):
            recipes["rejected: misspelling or unclear brand"] += 1
        elif any("flagged" in o for o in outs):
            recipes["flagged: non-English text"] += 1
        elif any(o.startswith("unknown word") for o in outs):
            recipes["unknown word left (brand or foreign food?)"] += 1
        else:
            recipes["held back for other reasons"] += 1
    date = datetime.date.today().strftime("%d%b%Y").upper()
    out = ROOT / "reports/phase5"
    with open(out / f"open-words-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["word", "proposal", "decision", "recipes_released", "lines", "example_lines"])
        for word in sorted(ow_lines, key=lambda x: (-ow_rec[x], -ow_lines[x]))[:100]:
            w.writerow([word, "", "", ow_rec[word], ow_lines[word], " | ".join(r for r, _ in ow_ctx[word].most_common(3))])
    with open(out / f"unknown-foods-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["food_as_printed", "proposal", "decision", "recipes_released", "lines", "example_line"])
        for food in sorted(nf_lines, key=lambda x: (-nf_rec[x], -nf_lines[x]))[:100]:
            w.writerow([food, "", "", nf_rec[food], nf_lines[food], nf_ex[food]])
    with open(out / f"flagged-lines-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["flag", "domain", "line", "words_not_recognised"])
        for k, rows in flag_ex.items():
            seen = set()
            for dom, raw, words in rows:
                if raw not in seen:
                    seen.add(raw)
                    w.writerow([k, dom, raw, " ".join(words)])
    res = {"unread_lines": dict(lines), "held_back_recipes": dict(recipes),
           "open_words": len(ow_lines), "unknown_foods": len(nf_lines),
           "top_open_words_release": sum(sorted(ow_rec.values(), reverse=True)[:100]),
           "top_unknown_foods_release": sum(sorted(nf_rec.values(), reverse=True)[:100])}
    (out / f"word-decisions-{date}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
