"""phrase_scan_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of phrase_scan_v14.py; imports point at the v15 copies.
v14 copy of phase5/phrase_scan_v3.py (fix round 12 Dec; CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2, 4.3). index from the masters.
Nothing assigns into this module: values it held from writer v13 setup patches are read here from the helper files
and the masters. Changes are marked `v14`.

B46: longest-phrase-first scan of an ingredient line against the PO's approved phrases (copied 20-OCT from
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


def fold(w):  # ‼️ REMOVE IN v1 (#687): cuts plural endings; the masters hold both forms (PO 28 Dec)
    """Singular form, for matching only."""
    if len(w) > 3 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es") and w[-3] in "sxzh":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def norm(term):  # ‼️ REMOVE IN v1 (#687): cuts plural endings; the masters hold both forms (PO 28 Dec)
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
    """v14: (terms by word count {norm key: term}, longest, drop words) from the masters, as writer v6 use_masters
    set it (writer v5 master_index of the master foods; drop words = one-word NON-INGREDIENT.csv foods, writer v5
    non_ingredient_words). Not read from recipes.db."""
    from phase5 import masters_io_v15 as MIO
    foods = frozenset(MIO.writer_foods())
    drop = set()
    for r in MIO.writer_capture_map().values():
        w = " ".join(str(r.get("food") or "").split()).lower()
        if r.get("file") == "NON-INGREDIENT.csv" and w and " " not in w:
            drop |= {w, fold(w)}
    drop = frozenset(drop - NOT_DROPPED)
    terms = {t for t in foods if any(lab == "res" for lab in labels(tokenise(t), drop))}
    by_len = defaultdict(dict)
    for t in sorted(terms, key=lambda t: (len(t.split()), len(t)), reverse=True):
        key = norm(t)
        n = len(key.split())
        if n and (key not in by_len[n] or t == key):
            by_len[n][key] = t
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
