"""B46: longest-phrase-first scan of an ingredient line against the PO's approved phrases (copied 20-OCT from
`phase3/ingredient_dict.py` `match_all` and its helpers, P5-R62; PO 20-OCT go for step 1).

Terms: `recipes.db` `ingredients` and `recipe_ingredients`, approved rows (the PO's lists in `input/food-lists/`).
Non-food words: `recipes.db` `line_drops` (PO lists `line-drop-add-*.txt`), plus `STOP` and `PREP` from
`phase3/s2_food_match.py`. A line is scanned left to right; at each position the longest approved phrase wins.
Words that are neither a match nor a non-food word are left over.

Used by B7 `extract` as a fallback for a line it cannot read: one approved phrase and nothing left over gives the
food (`food` = the approved phrase, `word` = the line's food words as printed).
"""
import re
import sqlite3
from collections import defaultdict
from functools import lru_cache

from phase5.common import ROOT, recipes_db

INVISIBLE = re.compile("[​-‏⁠-⁤﻿­]")   # "1 tsp cinnamon⁠"
WORD = re.compile(r"[a-zà-ÿ][a-zà-ÿ'’-]*", re.I)
SEP = re.compile(r"[,;:•|]|\band\b|\bor\b|\bplus\b", re.I)   # a separator ends a span (two ingredients)
JOIN_SPLIT = re.compile(r"[-–—/]+")                          # hyphen and slash split words, keep the span
PAREN = re.compile(r"[()\[\]]")
PREP = re.compile(
    r"\b(raw|uncooked|fresh|cooked|roasted|grilled|fried|baked|boiled|steamed|"
    r"chopped|diced|sliced|minced|grated|shredded|crushed|melted|softened|"
    r"finely|coarsely|thinly|roughly|optional|to taste|divided|drained|rinsed|"
    r"peeled|seeded|trimmed|room temperature|large|medium|small)\b", re.I)
STOP = set("""a an the of and or to for with without in on at by from into plus
about approximately your our my their its it is are be as if then than more most
some any each per use using used well very just only also more extra""".split())
# Foods filed as non-food in `recipes.db` `line_drops` (found 20-OCT: "chicken", "breasts", "thighs" under `method`,
# "milk", "soy", "citrus"). Dropping them removes "chicken" from "chicken breast", so the phrase never matches. The
# Phase 5 copy does not drop them; `recipes.db` is unchanged. A deliberate difference from Phase 3.
NOT_DROPPED = {"chicken", "milk", "soy", "citrus", "breast", "breasts", "thigh", "thighs", "sugar", "sugars"}   # "sugars" (nutrition) also dropped "sugar"
TYPO = {"cheeses": "cheese", "pierogies": "pierogi"}   # plural forms only; a misspelling rejects the recipe (PO ruling)


def fold(w):
    """Singular form, for matching only."""
    if len(w) > 3 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es") and w[-3] in "sxzh":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def norm(term):
    """Hyphen and space are the same at match time (PO 24-AUG); comparison only."""
    term = term.replace("–", "-").replace("—", "-").replace("-", " ").replace("’", "'").replace("‘", "'")
    parts = []
    for w in term.split():
        if len(w) > 2 and w.endswith("'s"):
            w = w[:-2]
        parts.append(TYPO.get(w, fold(w)))
    return " ".join(parts)


def tokenise(line):
    """(token, breaks_a_span). `/` and parentheses do not break a span (PO 25-AUG)."""
    out, brk = [], False
    line = INVISIBLE.sub("", line).lower().replace("’", "'").replace("‘", "'")
    for piece in re.split(r"(\s+)", line):
        if not piece.strip():
            continue
        if SEP.fullmatch(piece.strip()):
            brk = True
            continue
        tail, trail = PAREN.sub(" ", piece.strip()), False
        while tail and SEP.match(tail[:1]):
            brk, tail = True, tail[1:]
        while tail and SEP.match(tail[-1:]):
            trail, tail = True, tail[:-1]
        tail = tail.rstrip(".!?*†‡")                  # "ground cumin.", "tsp.", "pumpkin pie spice*": not the word
        for part in (JOIN_SPLIT.split(tail) if tail else [tail]):
            part = part.strip()
            w = WORD.fullmatch(part) if part else None
            if w:
                out.append((w.group(), brk))
                brk = False
            elif part:
                brk = True
        if trail:
            brk = True
    return out


def labels(toks, drop):
    return ["drop" if (w in STOP or w in drop or fold(w) in drop or len(w) < 3 or PREP.fullmatch(w)) else "res"
            for w, _ in toks]


def runs(toks):
    run, groups = [], []
    for j, (_, brk) in enumerate(toks):
        if brk and run:
            groups.append(run)
            run = []
        run.append(j)
    if run:
        groups.append(run)
    return groups


@lru_cache(maxsize=2)
def index(compounds=True):
    """(terms by word count {norm key: approved term}, longest, drop words). Read-only on `recipes.db`. Without
    `compounds`: the approved lists only (B56 rule)."""
    con = sqlite3.connect(f"file:{recipes_db()}?mode=ro", uri=True)
    drop = set()
    for (ld,) in con.execute("SELECT line_drop FROM line_drops"):
        t = (ld or "").strip().lower()
        if t and " " not in t:
            drop |= {t, fold(t)}
    drop -= NOT_DROPPED
    terms = {p for (p,) in con.execute("SELECT ingredient FROM ingredients WHERE status = 'approved'")}
    terms |= {p for (p,) in con.execute("SELECT recipe_ingredient FROM recipe_ingredients WHERE status = 'approved'")}
    added = ROOT / "phase5/foods/compounds-added.txt"        # B50 compounds (P5-R67), approved by rule
    if compounds and added.exists():
        terms |= {l.strip() for l in added.read_text().splitlines() if l.strip() and not l.startswith("#")}
    terms = {t for t in terms if any(l == "res" for l in labels(tokenise(str(t)), drop))
             or re.fullmatch(r"(?:\w+\.?\s)?half\s*(?:and|&|-and-)\s*half(?:\s\w+)?", str(t), re.I)}   # "half" is on
    #                                                                       line_drops (site); "half and half" is a food (PO 21-OCT)
    by_len = defaultdict(dict)
    for t in sorted(terms, key=lambda t: (len(str(t).split()), len(str(t))), reverse=True):
        key = norm(str(t).lower())
        n = len(key.split())
        if n and (key not in by_len[n] or str(t).lower() == key):
            by_len[n][key] = str(t).lower()
    return dict(by_len), max(by_len, default=1), frozenset(drop)


def match_all(line):
    """(approved phrases found, longest first at each position; words left over)."""
    by_len, longest, drop = index()
    toks = tokenise(line)
    if not toks:
        return [], []
    lab = labels(toks, drop)
    matched, hits = set(), []
    for run in runs(toks):
        pos = 0
        while pos < len(run):
            hit_len, hit_name = 0, ""
            for ln in range(min(longest, len(run) - pos), 0, -1):
                name = by_len.get(ln, {}).get(norm(" ".join(toks[run[pos + k]][0] for k in range(ln))))
                if name:
                    hit_len, hit_name = ln, name
                    break
            if hit_len:
                hits.append(hit_name)
                matched.update(run[pos:pos + hit_len])
                pos += hit_len
            else:
                pos += 1
    return hits, [w for i, (w, _) in enumerate(toks) if i not in matched and lab[i] == "res"]
