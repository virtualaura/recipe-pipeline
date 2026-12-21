"""Language of each recipe, then of each domain (PO 22 Nov 2026). Python, read-only on every database.

How a reader decides (PO 22 Nov), and the check that stands for each point:
  (a) measurements      units per language (lexicon.EN_UNITS, CASED_UNITS, FOREIGN_UNITS)       weight W_UNIT
  (b) foods             reviewed non-English food words (food_words.csv); weak: gruyere is eaten in Ohio  W_FOOD
                        English dictionary word (/usr/share/dict/words) that is in no foreign list   W_DICT
  (c) script            non-Latin letters are most of the line's letters -> that script's language   W_SCRIPT
  (d) whole string      function and preparation words per language (lexicon.EN_WORDS, FOREIGN_WORDS) W_WORD;
                        accents (lexicon.DIACRITICS) W_ACCENT; fastText (input/lid.176.bin) on the whole
                        ingredient text and on the method text
  (e) one language?     the line languages are counted per recipe; a recipe is one language only when
                        LINE_SHARE of its decided lines are that language

Line: the language with the highest score, when that score is at least LINE_MIN and at least LINE_RATIO times
the next language. Otherwise the line has no clear language (food words alone never reach LINE_MIN).

Step 1, screen (PO: "start with non EN words to already lower the workload"): a recipe with no line that scores
any non-English language, no non-Latin script, a stored language of `en` and fewer than half of its lines holding
an English word is English with basis `no non-English signal` (a line scores a non-English language when that
language outscores English on it). Nothing more is read for it.
Step 2, recipe: every other recipe is read in full -> verdict non-EN | en | mixed | undecided, with the basis.
Step 3, domain: a domain is flagged non-English only when every one of its recipes is non-EN (PO: 100%).
`dual: flag per recipe` = at least one non-EN and at least one English recipe. A domain with no English recipe but
some mixed or undecided ones is `non-EN, rest mixed or undecided: not 100%`.

Usage: venv/bin/python -I recipe-language/recipe_language_id.py OUT_DIR [--limit N]
Reads state/phase5.db recipes (name, ingredients, stored language) and state/phase4.db page.ld_instructions
(method text), both opened read-only. Writes OUT_DIR/recipes-non-en.csv, recipes-mixed.csv,
recipes-undecided.csv, recipes-en-stored-other.csv (read as English, stored as another language),
domains.csv, summary.csv.
"""
from __future__ import annotations

import collections
import csv
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lexicon as L  # noqa: E402

PHASE5 = os.path.join(ROOT, "state", "phase5.db")
PHASE4 = os.path.join(ROOT, "state", "phase4.db")
FT_MODEL = os.path.join(ROOT, "input", "lid.176.bin")
FOOD_WORDS = os.path.join(HERE, "food_words.csv")
EN_DICT = "/usr/share/dict/words"
OUT_OF_SCOPE = {"cookbooks.com", "tastelist.co.uk", "tastelist.com.au"}  # PO 13 Oct / 3 Nov

W_UNIT, W_WORD, W_FOOD, W_DICT, W_ACCENT, W_SCRIPT = 1.5, 1.0, 0.5, 0.25, 0.25, 3.0
LINE_MIN, LINE_RATIO = 1.0, 1.5
MIN_DECIDED = 0.3         # share of all lines that must have a clear language before line counts decide
LINE_SHARE = 0.7          # share of decided lines in one language for the recipe to be that language
FT_SCREEN = 0.5          # fastText probability on name + lines that sends a recipe to the full read
FT_AGREE = 0.6           # fastText probability that confirms the language the decided lines name
FT_STRONG = 0.8           # fastText probability taken as a clear reading of a whole text
METHOD_MIN = 60           # characters of method text before fastText reads it
TOKEN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
TAGS = re.compile(r"<[^>]+>")
BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")


class Lexicon:
    def __init__(self, food_words=FOOD_WORDS, en_dict=EN_DICT):
        self.units = collections.defaultdict(set)
        self.words = collections.defaultdict(set)
        for w in L.EN_UNITS:
            self.units[w].add("en")
        for w in L.EN_WORDS:
            self.words[w].add("en")
        for lang, text in L.FOREIGN_UNITS.items():
            for w in text.split():
                self.units[w].add(lang)
        for lang, text in L.FOREIGN_WORDS.items():
            for w in text.split():
                self.words[w].add(lang)
        self.food = collections.defaultdict(set)
        if food_words and os.path.exists(food_words):
            with open(food_words, encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    self.food[r["word"]].add(r["language"])
        self.en_dict = set()
        if en_dict and os.path.exists(en_dict):
            with open(en_dict, encoding="utf-8") as fh:
                self.en_dict = {w.strip().lower() for w in fh if w.strip()}


def script_of(text: str) -> str:
    """Script language when non-Latin letters are most of the letters (and at least 2)."""
    counts, latin = collections.Counter(), 0
    for ch in text:
        if not ch.isalpha():
            continue
        o = ord(ch)
        if o < 0x0250 or 0x1E00 <= o <= 0x1EFF:
            latin += 1
            continue
        for code, lo, hi in L.SCRIPTS:
            if lo <= o <= hi:
                counts[code] += 1
                break
    foreign = sum(counts.values())
    if foreign >= 2 and foreign >= latin:
        if counts["ja"]:                      # kana present: Japanese, even when Han letters outnumber it
            return "ja"
        return counts.most_common(1)[0][0]
    return ""


def _score_tokens(text, lex, scale, scores, ev):
    for m in L.ELISION.finditer(text):                        # d' l' qu' dell' ... before a word
        for lg in L.ELISION_LANGS:
            scores[lg] += W_WORD * scale
        ev.append((m.group(0).lower(), "word", L.ELISION_LANGS))
    for rx, langs in L.PATTERNS:                               # c. à s., c.c., c à table ...
        for m in rx.finditer(text):
            for lg in langs:
                scores[lg] += W_UNIT * scale
            ev.append((m.group(0).lower(), "unit", langs))
    text = L.ELISION.sub(" ", text)
    for rx, _ in L.PATTERNS:
        text = rx.sub(" ", text)
    for tok in TOKEN.findall(text):
        if tok in L.CASED_UNITS:
            for lg in L.CASED_UNITS[tok]:
                scores[lg] += W_UNIT * scale
            ev.append((tok, "unit", L.CASED_UNITS[tok]))
            continue
        t = tok.lower()
        if t in lex.units:
            langs, kind, w = lex.units[t], "unit", W_UNIT
        elif t in lex.words:
            langs, kind, w = lex.words[t], "word", W_WORD
        elif t in lex.food:
            langs, kind, w = lex.food[t], "food", W_FOOD
        elif len(t) > 2 and t in lex.en_dict:
            langs, kind, w = {"en"}, "dict", W_DICT
        else:
            continue
        for lg in langs:
            scores[lg] += w * scale
        ev.append((t, kind, tuple(sorted(langs))))


def line_evidence(text: str, lex: Lexicon):
    """(language or '', scores, evidence tokens). evidence = [(token, kind, languages)].
    Text inside brackets counts half: brackets often hold a second unit or a gloss ("(2 lb)", "(red chili powder)")."""
    scores, ev = collections.Counter(), []
    sc = script_of(text)
    if sc:
        scores[sc] += W_SCRIPT
        return sc, scores, [("script", "script", (sc,))]
    inside = " ".join(BRACKETS.findall(text))
    _score_tokens(BRACKETS.sub(" ", text), lex, 1.0, scores, ev)
    _score_tokens(inside, lex, 0.5, scores, ev)
    low = text.lower()
    for lg, chars in L.DIACRITICS.items():
        if any(c in low for c in chars):
            scores[lg] += W_ACCENT
    top = scores.most_common(2)
    if not top or top[0][1] < LINE_MIN:
        return "", scores, ev
    if len(top) > 1 and top[0][1] < LINE_RATIO * top[1][1]:
        return "", scores, ev
    return top[0][0], scores, ev


def has_non_en_signal(scores) -> bool:
    """A non-English language outscores English on the line (shared words such as `salt` tie and do not count)."""
    return any(lg != "en" and v >= W_FOOD and v > scores.get("en", 0) for lg, v in scores.items())


def clean_for_ft(text: str) -> str:
    text = TAGS.sub(" ", text or "")
    text = re.sub(r"[\d½¼¾⅓⅔⅛/().,;:*•\-–—\[\]]+", " ", text)
    return " ".join(text.split())


class FastText:
    def __init__(self, path=FT_MODEL):
        import fasttext
        fasttext.FastText.eprint = lambda *a, **k: None
        self.model = fasttext.load_model(path)

    def __call__(self, text: str):
        text = clean_for_ft(text)
        if len(text) < 3:
            return ("", 0.0)
        labels, probs = self.model.predict(text, k=1)
        return (labels[0].removeprefix("__label__"), round(float(probs[0]), 3)) if labels else ("", 0.0)


def screen(lines, stored, lex, name=None, ft=None):
    """Step 1. Per-line results, and whether the recipe needs reading in full. Read in full when: the stored
    language is not `en`; a line or the recipe name scores a non-English language above English; half the lines
    hold no English word; or fastText reads name + lines as another language (FT_SCREEN or more)."""
    per = [(ln,) + line_evidence(ln, lex) for ln in lines]
    signal = (stored or "en") != "en"
    no_en = 0
    for ln, lang, scores, ev in per:
        if lang and lang != "en" or has_non_en_signal(scores):
            signal = True
        if not scores.get("en"):
            no_en += 1
    if per and no_en * 2 >= len(per):
        signal = True
    if not signal and name:
        lang, scores, _ = line_evidence(name, lex)
        signal = bool(lang and lang != "en" or has_non_en_signal(scores))
    if not signal and ft is not None and per:
        lg, p = ft(" ".join([name or ""] + lines))
        signal = bool(lg and lg != "en" and p >= FT_SCREEN)
    return per, signal


def assess(name, lines, method, stored, lex, ft):
    """One recipe -> dict with verdict, language and the basis a reader can check."""
    lines = [ln for ln in (x.strip() for x in lines) if ln]
    per, signal = screen(lines, stored, lex, name, ft)
    res = {"verdict": "en", "language": "en", "basis": "no non-English signal", "lines": len(lines),
           "line_languages": "", "ft_ingredients": "", "ft_method": "", "evidence": "", "examples": []}
    if not lines:
        res.update(verdict="undecided", language="", basis="no ingredient lines")
        return res
    if not signal:
        return res
    counts = collections.Counter(lang or "?" for _, lang, _, _ in per)
    decided = sum(v for k, v in counts.items() if k != "?")
    n_en = counts.get("en", 0)
    non_en = collections.Counter({k: v for k, v in counts.items() if k not in ("en", "?")})
    top, n_top = (non_en.most_common(1)[0] if non_en else ("", 0))
    n_non = sum(non_en.values())
    res["line_languages"] = " ".join("%s %d" % kv for kv in counts.most_common())
    ing = ft(" ".join([name or ""] + lines))
    meth = ft(method) if method and len(clean_for_ft(method)) >= METHOD_MIN else ("", 0.0)
    res["ft_ingredients"] = "%s %.2f" % ing if ing[0] else ""
    res["ft_method"] = "%s %.2f" % meth if meth[0] else "no method text"
    tok = collections.Counter()
    for _, lang, _, ev in per:
        if lang and lang != "en":
            for t, kind, langs in ev:
                if lang in langs:
                    tok["%s (%s)" % (t, kind)] += 1
    res["evidence"] = ", ".join(t for t, _ in tok.most_common(8))
    meth_en = meth[0] == "en" and meth[1] >= FT_STRONG
    meth_non = meth[0] not in ("", "en") and meth[1] >= FT_STRONG
    ing_en = ing[0] == "en" and ing[1] >= FT_STRONG
    summary = "%d lines: %s" % (len(lines), res["line_languages"])

    def ex(want):
        return [ln for ln, lang, _, _ in per if lang == want][:3]

    enough = decided >= 2 and decided >= MIN_DECIDED * len(lines)
    if not enough and decided and len(lines) <= 2:
        enough = True
    if enough and n_non / decided >= LINE_SHARE and (n_non >= 2 or (len(lines) <= 2 and n_non >= 1)):
        if meth_en:
            res.update(verdict="mixed", language="en+" + top,
                       basis="%s; ingredient lines %s, method text English (%s)" % (summary, top, res["ft_method"]))
            res["examples"] = ex(top)[:2] + ex("en")[:1]
        elif ing_en and not meth_non:
            res.update(verdict="undecided", language=top,
                       basis="%s; lines read %s but fastText reads the ingredient text as English" % (summary, top))
            res["examples"] = ex(top)
        else:
            lang = top
            # Cyrillic / Arabic / Han script: fastText names the language inside the script (uk, bg, fa, ur ...)
            for cand in (meth, ing):
                if top in ("ru", "ar", "zh", "hi") and cand[0] and cand[0] != "en" and cand[1] >= FT_STRONG:
                    lang = cand[0]
                    break
            res.update(verdict="non-EN", language=lang,
                       basis="%s; %s lines %d of %d decided, English %d; method %s; ingredient text %s" % (
                           summary, top, n_top, decided, n_en, res["ft_method"], res["ft_ingredients"]))
            res["examples"] = ex(top)
        return res
    if enough and n_en / decided >= LINE_SHARE:
        if meth_non:
            res.update(verdict="mixed", language="en+" + meth[0],
                       basis="%s; ingredient lines English, method text %s" % (summary, res["ft_method"]))
            res["examples"] = ex("en")[:3]
        else:
            res.update(verdict="en", language="en",
                       basis="%s; English lines %d of %d decided" % (summary, n_en, decided))
        return res
    if enough and n_en and n_non and min(n_en, n_non) >= 2:
        res.update(verdict="mixed", language="en+" + top,
                   basis="%s; English and %s lines in one recipe" % (summary, top))
        res["examples"] = ex(top)[:2] + ex("en")[:1]
        return res
    # too few decided lines: the decided lines all name one language and a whole text agrees
    for want, n_want, n_other in ((top, n_non, n_en), ("en", n_en, n_non)):
        if want and n_want and not n_other and len(non_en) <= 1 and any(
                c[0] == want and c[1] >= FT_AGREE for c in (ing, meth)):
            res.update(verdict="en" if want == "en" else "non-EN", language=want,
                       basis="%s; the decided lines are all %s and a whole text agrees (method %s, ingredient "
                             "text %s)" % (summary, want, res["ft_method"], res["ft_ingredients"]))
            res["examples"] = ex(want)
            return res
    # no English line, and a second reading names the language: the method text, or (no English word in the
    # recipe name either) fastText's top reading of the ingredient text matching every decided line
    if not n_en and meth_non and (not top or meth[0] == top or top in ("ru", "ar", "zh", "hi")):
        res.update(verdict="non-EN", language=meth[0],
                   basis="%s; no English line; method text %s" % (summary, res["ft_method"]))
        res["examples"] = ex(top) if top else [ln for ln, _, _, _ in per][:3]
        return res
    title_en = bool(name) and line_evidence(name, lex)[1].get("en", 0) > 0
    if not n_en and not title_en and top and len(non_en) == 1 and ing[0] == top:
        res.update(verdict="non-EN", language=top,
                   basis="%s; no English word in lines or recipe name; the decided lines are %s and fastText's top "
                         "reading of the ingredient text is %s" % (summary, top, res["ft_ingredients"]))
        res["examples"] = ex(top)
        return res
    # no decided line, or one non-English line in a longer recipe: the whole texts decide, else undecided
    if meth[0] and meth[1] >= 0.9:
        res.update(verdict="en" if meth[0] == "en" else "non-EN", language=meth[0],
                   basis="%s; no line language; method text %s" % (summary, res["ft_method"]))
    elif ing[0] and ing[1] >= 0.9 and len(lines) >= 3:
        res.update(verdict="en" if ing[0] == "en" else "non-EN", language=ing[0],
                   basis="%s; no line language; no method text; ingredient text %s" % (summary,
                                                                                      res["ft_ingredients"]))
    else:
        res.update(verdict="undecided", language="",
                   basis="%s; no clear language in lines, method %s, ingredient text %s" % (
                       summary, res["ft_method"], res["ft_ingredients"] or "-"))
    res["examples"] = [ln for ln, _, _, _ in per][:3]
    return res


def ingredient_lines(raw):
    try:
        lns = json.loads(raw or "[]")
    except ValueError:
        return []
    return [(ln.get("raw") or "") for ln in lns if isinstance(ln, dict)] if isinstance(lns, list) else []


def main(argv):
    out = argv[1]
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    os.makedirs(out, exist_ok=True)
    sys.path.insert(0, ROOT)
    from phase5.non_en_domains import DOMAIN_LANGUAGE
    lex, ft = Lexicon(), FastText()
    p5 = sqlite3.connect(f"file:{PHASE5}?mode=ro", uri=True)
    p4 = sqlite3.connect(f"file:{PHASE4}?mode=ro&immutable=1", uri=True)
    cols = ["url", "domain", "stored language", "verdict", "assessed language", "basis", "evidence words",
            "ft ingredient text", "ft method text", "recipe name", "example_line_1", "example_line_2",
            "example_line_3"]
    files = {v: open(os.path.join(out, "recipes-%s.csv" % k), "w", newline="", encoding="utf-8")
             for v, k in (("non-EN", "non-en"), ("mixed", "mixed"), ("undecided", "undecided"),
                          ("en-stored-other", "en-stored-other"))}
    writers = {v: csv.writer(f) for v, f in files.items()}
    for w in writers.values():
        w.writerow(cols)
    dom = collections.defaultdict(collections.Counter)
    dom_lang = collections.defaultdict(collections.Counter)
    stored_by = collections.defaultdict(collections.Counter)
    tally = collections.Counter()
    q = "select url, domain, recipe_name, ingredients, coalesce(language, '') from recipes"
    for i, (url, domain, name, raw, stored) in enumerate(p5.execute(q)):
        if limit and i >= limit:
            break
        if domain in OUT_OF_SCOPE:
            continue
        lines = ingredient_lines(raw)
        per, signal = screen([x.strip() for x in lines if x.strip()], stored, lex, name, ft)
        method = None
        if signal:
            row = p4.execute("select ld_instructions from page where url = ? and ld_instructions is not null "
                             "limit 1", (url,)).fetchone()
            method = row[0][:4000] if row and isinstance(row[0], str) else None
        r = assess(name, lines, method, stored, lex, ft)
        tally[r["verdict"]] += 1
        tally["basis: " + ("no non-English signal" if r["basis"] == "no non-English signal" else "read in full")] += 1
        dom[domain][r["verdict"]] += 1
        stored_by[domain][stored or "(none)"] += 1
        if r["verdict"] in ("non-EN", "mixed"):
            dom_lang[domain][r["language"]] += 1
        key = "en-stored-other" if r["verdict"] == "en" and stored not in ("en", "") else r["verdict"]
        if key == "en-stored-other" and not r["examples"]:
            r["examples"] = [x for x in lines if x.strip()][:3]
        if key in writers:
            e = (r["examples"] + ["", "", ""])[:3]
            writers[key].writerow([url, domain, stored, r["verdict"], r["language"], r["basis"],
                                            r["evidence"], r["ft_ingredients"], r["ft_method"], name or ""] + e)
        if i % 50000 == 0:
            print(i, dict(tally), flush=True)
    for f in files.values():
        f.close()
    with open(os.path.join(out, "domains.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["domain", "domain flag", "recipes", "non-EN", "en", "mixed", "undecided", "non-EN %",
                    "languages (non-EN and mixed recipes)", "recipes per stored language",
                    "already in DOMAIN_LANGUAGE"])
        rows = []
        for d, c in dom.items():
            if not (c["non-EN"] or c["mixed"]):
                continue
            n = sum(c.values())
            if c["non-EN"] == n:
                flag = "non-EN 100%: flag domain"
            elif c["en"] == 0 and c["non-EN"]:
                flag = "non-EN, rest mixed or undecided: not 100%"
            elif c["non-EN"]:
                flag = "dual: flag per recipe"
            else:
                flag = "English with mixed recipes"
            rows.append([d, flag, n, c["non-EN"], c["en"], c["mixed"], c["undecided"],
                         round(100 * c["non-EN"] / n, 1), " ".join("%s %d" % x for x in dom_lang[d].most_common()),
                         " ".join("%s %d" % x for x in stored_by[d].most_common()),
                         DOMAIN_LANGUAGE.get(d, "")])
        order = {"non-EN 100%: flag domain": 0, "non-EN, rest mixed or undecided: not 100%": 1, "dual: flag per recipe": 2,
                 "English with mixed recipes": 3}
        rows.sort(key=lambda r: (order[r[1]], -r[3], -r[5], r[0]))
        w.writerows(rows)
    with open(os.path.join(out, "summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["count", "value"])
        for k, v in sorted(tally.items()):
            w.writerow([k, v])
        flags = collections.Counter(r[1] for r in rows)
        for k, v in sorted(flags.items()):
            w.writerow(["domains: " + k, v])
    print(dict(tally), dict(flags), flush=True)


if __name__ == "__main__":
    main(sys.argv)
