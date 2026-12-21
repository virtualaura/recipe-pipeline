"""B.4c — language of a recipe. Never copy html lang="en" (P3-Def-12).

Order (PO 25-AUG):
  A1. path folder  /es/ /fr/ /it/ /en_US/  as a whole segment
  A2. host TLD  .fr .es .de …  (not .com / .co.uk)
  A3. path words — English-only → en; other-only → that lang; shared/mixed → B
  B.  ingredient overlap with all-recipe-words (INGREDIENT_LANG_MIN_HITS;
      en counted the same as other languages)
  C.  und
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from common.config import ROOT

# Whole path segments only. `no-knead` is not Norwegian (B.4c).
PATH_LANGS = frozenset("""
    es fr it de nl pt sv pl da fi cs tr ru ja zh ko ar th hi el hu ro
    sk sl hr bg lt lv et id vi ca eu gl nb nn tk uk uz en
""".split())

# Host last label → language. Ambiguous (.ch .be) omitted. Not .com / .co.uk.
HOST_TLD_LANG = {
    "fr": "fr", "es": "es", "de": "de", "it": "it", "nl": "nl", "pl": "pl",
    "pt": "pt", "se": "sv", "dk": "da", "fi": "fi", "cz": "cs", "at": "de",
    "jp": "ja", "kr": "ko", "cn": "zh", "tw": "zh", "br": "pt", "mx": "es",
    "ar": "es", "cl": "es", "ru": "ru", "ua": "uk", "tr": "tr", "gr": "el",
    "hu": "hu", "ro": "ro", "th": "th", "vn": "vi", "id": "id", "no": "nb",
    "ec": "es",
}

# Path tokens that are English language indications (PO: not SLUG_SKIP).
EN_PATH_MARKERS = frozenset({"recipe", "recipes"})

# Path tokens that are other-language "recipe" words (list extended PO 29-SEP).
# "recept" is shared by nl, sv, cs, hu, hr; it is mapped to nl.
OTHER_PATH_MARKERS = {
    "receta": "es", "recetas": "es",
    "recette": "fr", "recettes": "fr",
    "rezept": "de", "rezepte": "de",
    "ricetta": "it", "ricette": "it",
    "receita": "pt", "receitas": "pt",
    "recept": "nl", "recepten": "nl", "recepty": "cs", "receptek": "hu", "recepti": "hr",
    "oppskrift": "nb", "oppskrifter": "nb", "opskrift": "da", "opskrifter": "da",
    "recepter": "sv", "resepti": "fi", "reseptit": "fi", "resepte": "ro",
    "reteta": "ro", "retete": "ro", "przepis": "pl", "przepisy": "pl",
    "tarif": "tr", "tarifi": "tr", "tarifler": "tr", "tarifleri": "tr",
    "receptes": "ca", "resep": "id", "resipi": "ms", "recepta": "ca",
}

# Dropped when tokenising paths. Not language signals.
# `recipe` / `recipes` are NOT here — they are EN_PATH_MARKERS.
PATH_SKIP = frozenset("""
    a an the of and or to for with without in on at by from into plus
    how hows what you your our my menu cook cooking together homemade
    easy best classic style delicious tasty quick simple perfect ultimate
    authentic index category tag page html php asp aspx blogs blog posts
    portfolio foodservice
""".split())

# Extra English path words (prep, colours, dish forms). Count as English
# only when the token is not also on another language list in all-recipe-words.
SLUG_ENGLISH = frozenset("""
    creme caramel puree saute sauted baked roasted grilled fried steamed
    boiled smoked pickled marinated stuffed glazed braised poached
    purple red green white black yellow brown golden
    soup salad cake bread sauce pie tart cookies cookie muffins muffin
    stew curry risotto pasta pizza taco tacos burger sandwich wrap
    breakfast lunch dinner dessert drink cocktail smoothie
    homemade
""".split())

ALL_RECIPE_WORDS = ROOT / "all-recipe-words.csv"
NON_FOODS_PATH = ROOT / "input" / "food-lists" / "non-foods.txt"
# Tags never stored as a language bucket. `en` is stored and scored (PO 25-AUG).
SKIP_LANG_TAGS = frozenset({"und", "engli", "english", "au"})
SKIP_POOL_LANG = frozenset(SKIP_LANG_TAGS)  # en is NOT skipped
INGREDIENT_LANG_MIN_HITS = 5
SLUG_EN_MIN_COUNT = 2

# Glue words that must not score as language evidence (even if in the CSV).
SCORE_SKIP = frozenset("""
    a an the of and or to for with without in on at by from into plus
    how what you your our my
""".split())

_NON_FOODS: set[str] | None = None
_ALL_RECIPE_WORDS: dict[str, set[str]] | None = None
_WORD_LANGS: dict[str, set[str]] | None = None
_PAGE_FASTTEXT_MODEL = None

PAGE_BODY_LANGUAGE_CONFIDENCE = 0.95
NON_LATIN_LANGUAGE_CONFIDENCE = 0.70
PAGE_LANGUAGE_CHUNK_WORDS = 30
PAGE_LANGUAGE_CHUNKS = 3
PAGE_BODY_REMOVE_XPATH = (
    "//script|//style|//noscript|//template|//svg|//nav|//header|"
    "//footer|//form|//aside"
)
STRONG_DOMAIN_LANGUAGE_SOURCES = frozenset({
    "agreement", "body_over_html", "body_text",
    "sample_agreement", "sample_body_over_html", "sample_body_text",
})


def fold(w: str) -> str:
    if len(w) > 3 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es") and w[-3] in "sxzh":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def page_body_text(doc) -> str:
    """Visible main/article/body text without common navigation and form chrome."""
    from lxml import html as lxml_html

    tree = lxml_html.fromstring(lxml_html.tostring(doc))
    for node in tree.xpath(PAGE_BODY_REMOVE_XPATH):
        node.drop_tree()
    preferred = tree.xpath("//main")
    if not preferred:
        preferred = tree.xpath("//article")
    bodies = tree.xpath("//body")
    nodes = preferred or bodies or [tree]
    return " ".join(
        " ".join(node.text_content().split())
        for node in nodes
        if node.text_content().strip()
    )


def page_body_chunks(text: str) -> list[str]:
    """Three independent body samples, or one sample for a shorter page."""
    words = text.split()
    needed = PAGE_LANGUAGE_CHUNKS * PAGE_LANGUAGE_CHUNK_WORDS
    if len(words) < PAGE_LANGUAGE_CHUNK_WORDS:
        return []
    if len(words) < needed:
        return [text]
    width = len(words) // PAGE_LANGUAGE_CHUNKS
    return [
        " ".join(words[0:width]),
        " ".join(words[width:width * 2]),
        " ".join(words[width * 2:]),
    ]


def _page_fasttext_prediction(text: str) -> tuple[str, float]:
    global _PAGE_FASTTEXT_MODEL
    if _PAGE_FASTTEXT_MODEL is None:
        import fasttext

        _PAGE_FASTTEXT_MODEL = fasttext.load_model(
            str(ROOT / "input" / "lid.176.bin"))
    labels, probabilities = _PAGE_FASTTEXT_MODEL.predict(
        text.replace("\n", " "), k=1)
    if not labels:
        return "", 0.0
    return (
        labels[0].removeprefix("__label__"),
        float(probabilities[0]),
    )


def page_language_predictions(doc, predict=None) -> tuple[str, list[tuple[str, float]]]:
    """Clean page text and fastText predictions made before ingredient extraction."""
    text = page_body_text(doc)
    detector = predict or _page_fasttext_prediction
    return text, [detector(chunk) for chunk in page_body_chunks(text)]


def body_language_consensus(predictions, confidence=PAGE_BODY_LANGUAGE_CONFIDENCE
                            ) -> str | None:
    accepted = [
        language for language, probability in predictions
        if language and probability >= confidence
    ]
    scores = Counter(accepted)
    winners = [
        language for language, count in scores.items()
        if count >= 2
    ]
    return winners[0] if len(winners) == 1 else None


def non_latin_dominates(text: str) -> bool:
    letters = [character for character in text if character.isalpha()]
    if not letters:
        return False
    non_latin = sum(
        not ("a" <= character.lower() <= "z")
        for character in letters
    )
    return non_latin >= 20 and non_latin / len(letters) >= 0.5


def revise_page_language(current_language, current_source, url, body_text,
                         predictions, domain_context=None) -> tuple[str, str]:
    """Retain current B.4c unless page evidence identifies non-English."""
    folder = path_folder_lang(url)
    if folder:
        return folder, "path_folder"
    consensus = body_language_consensus(predictions)
    if current_language == "und" and consensus == "en":
        return "en", "page_body_consensus"
    if current_language == "en" and consensus and consensus != "en":
        return consensus, "page_body_consensus"
    if current_language == "en" and non_latin_dominates(body_text):
        confident = [
            (language, probability)
            for language, probability in predictions
            if language not in {"", "en", "und"}
            and probability >= NON_LATIN_LANGUAGE_CONFIDENCE
        ]
        if confident:
            return max(confident, key=lambda item: item[1])[0], "page_body_non_latin"
        domain_language, domain_source = domain_context or ("", "")
        if (domain_language not in {"", "en", "und"}
                and domain_source in STRONG_DOMAIN_LANGUAGE_SOURCES):
            return domain_language, "domain_body_non_latin"
    return current_language, current_source


TEXT_LANGUAGE_MIN_WORDS = 5


def text_language(text: str, predict=None) -> str | None:
    """fastText language of a text: the majority label over up to three samples
    (`page_body_chunks`), or the one label of a text under 30 words. None when there is
    no majority or fewer than TEXT_LANGUAGE_MIN_WORDS words."""
    words = text.split()
    if len(words) < TEXT_LANGUAGE_MIN_WORDS:
        return None
    predict = predict or _page_fasttext_prediction
    chunks = page_body_chunks(text) or [text]
    labels = [predict(chunk)[0] for chunk in chunks]
    top, n = Counter(labels).most_common(1)[0]
    return top if top and n * 2 > len(labels) else None


def jsonld_recipe_text(recipe: dict | None) -> str:
    """Name, ingredients and instruction text of a JSON-LD Recipe node, as one string."""
    def flat(v):
        if isinstance(v, str):
            return [v]
        if isinstance(v, list):
            return [x for y in v for x in flat(y)]
        if isinstance(v, dict):
            return flat(v.get("text")) + flat(v.get("itemListElement")) or flat(v.get("name"))
        return []
    r = recipe or {}
    return " ".join(" ".join(flat(r.get("name")) + flat(r.get("recipeIngredient"))
                             + flat(r.get("recipeInstructions"))).split())


def classify_page_language(url: str, recipe_text: str = "", body_text: str = "",
                           predict=None) -> tuple[str, str]:
    """(language, source) for one page (PO 29-SEP): the page's own text decides.
    Recipe text (JSON-LD name, ingredients, instructions) is read first, the visible page
    text second; the URL rule (`resolve`) applies only when neither gives a language."""
    for text, source in ((recipe_text, "recipe_text"), (body_text, "page_text")):
        lang = text_language(text or "", predict)
        if lang:
            return lang, source
    return resolve(url)


def load_non_foods(path: Path | None = None) -> set[str]:
    global _NON_FOODS
    p = path or NON_FOODS_PATH
    if _NON_FOODS is not None and path is None:
        return _NON_FOODS
    out: set[str] = set()
    if p.exists():
        for raw in p.read_text(encoding="utf-8").splitlines():
            line = raw.split("#", 1)[0].strip().lower()
            if line:
                out.add(line)
                out.add(line.replace("-", " "))
    if path is None:
        _NON_FOODS = out
    return out


def load_all_recipe_words(path: Path | None = None, non_foods: set[str] | None = None
                          ) -> dict[str, set[str]]:
    """Words from all-recipe-words.csv, grouped by language, minus the non-food list."""
    global _ALL_RECIPE_WORDS, _WORD_LANGS
    p = path or ALL_RECIPE_WORDS
    if _ALL_RECIPE_WORDS is not None and path is None:
        return _ALL_RECIPE_WORDS
    nf = non_foods if non_foods is not None else load_non_foods()
    by_lang: dict[str, set[str]] = defaultdict(set)
    word_langs: dict[str, set[str]] = defaultdict(set)
    if p.exists():
        with p.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                word = " ".join((r.get("word") or "").strip().lower().split())
                if not word or word in nf or len(word) < 3:
                    continue
                langs = [x for x in (r.get("langs") or "").split("|")
                         if x and x not in SKIP_LANG_TAGS]
                for lg in langs:
                    by_lang[lg].add(word)
                    word_langs[word].add(lg)
    if path is None:
        _ALL_RECIPE_WORDS = dict(by_lang)
        _WORD_LANGS = dict(word_langs)
    return dict(by_lang)


def word_langs_map(words_by_lang: dict[str, set[str]] | None = None
                   ) -> dict[str, set[str]]:
    """word → set of language codes that list it."""
    global _WORD_LANGS
    if words_by_lang is None and _WORD_LANGS is not None:
        return _WORD_LANGS
    by_lang = words_by_lang if words_by_lang is not None else load_all_recipe_words()
    out: dict[str, set[str]] = defaultdict(set)
    for lg, terms in by_lang.items():
        for t in terms:
            out[t].add(lg)
    if words_by_lang is None:
        _WORD_LANGS = dict(out)
    return dict(out)


def food_tokens(terms) -> set[str]:
    toks: set[str] = set()
    for t in terms:
        for w in str(t).lower().replace("-", " ").split():
            if len(w) >= 3:
                toks.add(fold(w))
    return toks


def path_folder_lang(url: str) -> str | None:
    """A1. A whole folder `/es/` or `/pt-BR/` / `en_US`. Not a word that starts with those letters."""
    parts = [p for p in urlsplit(url).path.lower().split("/") if p]
    for seg in parts[:4]:
        base = seg.split(".")[0]
        if base in PATH_LANGS:
            return "zh" if base == "zh" else base
        if len(base) == 5 and base[2] in "-_":
            a, b = base[:2], base[3:]
            if a in PATH_LANGS and len(b) == 2 and b.isalpha():
                return a
            if b in PATH_LANGS and len(a) == 2 and a.isalpha():
                return b
    return None


def host_tld_lang(url: str) -> str | None:
    """A2. Last host label only. `.co.uk` → `uk` (not mapped). `.com` not mapped."""
    host = urlsplit(url).hostname or ""
    host = host.lower().rstrip(".")
    if not host or "." not in host:
        return None
    tld = host.rsplit(".", 1)[-1]
    return HOST_TLD_LANG.get(tld)


def path_tokens(url: str) -> list[str]:
    """Every path segment, split on hyphens/underscores. Not the domain."""
    parts = [p for p in urlsplit(url).path.lower().split("/") if p]
    out: list[str] = []
    for seg in parts:
        base = seg
        for ext in (".html", ".htm", ".php", ".aspx"):
            if base.endswith(ext):
                base = base[: -len(ext)]
        if re.fullmatch(r"[0-9a-f]{8,}", base) or re.fullmatch(r"\d+", base):
            continue
        for t in re.split(r"[-_]+", base):
            if t and re.fullmatch(r"[a-z]+", t):
                out.append(t)
    return out


def slug_tokens(url: str) -> list[str]:
    """Last path segment only. Used by harvest."""
    parts = [p for p in urlsplit(url).path.lower().split("/") if p]
    if not parts:
        return []
    slug = parts[-1]
    for ext in (".html", ".htm", ".php", ".aspx"):
        if slug.endswith(ext):
            slug = slug[: -len(ext)]
    if re.fullmatch(r"[0-9a-f]{8,}", slug) or re.fullmatch(r"\d+", slug):
        return []
    return [t for t in re.split(r"[-_]+", slug) if t]


def english_slug_words(words_by_lang: dict[str, set[str]] | None = None) -> set[str]:
    """English words from all-recipe-words. Not the food dictionary."""
    by_lang = words_by_lang if words_by_lang is not None else load_all_recipe_words()
    out: set[str] = set()
    for w in by_lang.get("en", ()):
        out.add(w)
        out.add(fold(w))
    return out


def _langs_for_token(tok: str, wmap: dict[str, set[str]]) -> set[str]:
    """Language tags for a path token. Empty if unknown."""
    if tok in EN_PATH_MARKERS or fold(tok) in EN_PATH_MARKERS:
        return {"en"}
    if tok in OTHER_PATH_MARKERS:
        return {OTHER_PATH_MARKERS[tok]}
    ft = fold(tok)
    langs: set[str] = set()
    for key in (tok, ft):
        langs |= wmap.get(key, set())
    if not langs and (tok in SLUG_ENGLISH or ft in SLUG_ENGLISH):
        # SLUG_ENGLISH alone is English only when the CSV does not also tag it
        # as another language.
        return {"en"}
    return langs


def path_words_lang(url: str, words_by_lang: dict[str, set[str]] | None = None
                    ) -> str | None:
    """A3. English-only → en. Other-only → that lang. Shared or mixed → None (go to B)."""
    wmap = word_langs_map(words_by_lang)
    en_only = False
    other: Counter[str] = Counter()
    for t in path_tokens(url):
        if len(t) < 3 or t in PATH_SKIP:
            continue
        langs = _langs_for_token(t, wmap)
        if not langs:
            continue
        if langs == {"en"}:
            en_only = True
        elif "en" in langs and len(langs) > 1:
            continue  # shared — does not elect
        else:
            for lg in langs:
                if lg != "en":
                    other[lg] += 1
    if en_only and not other:
        return "en"
    if other and not en_only:
        best = max(other.values())
        winners = [lg for lg, n in other.items() if n == best]
        if len(winners) == 1:
            return winners[0]
    return None  # shared, mixed, or nothing → B / und


def slug_is_english(url: str, english_words: set[str] | None = None,
                    words_by_lang: dict[str, set[str]] | None = None) -> bool:
    """True when A3 settles English. english_words kept for call-site compatibility."""
    return path_words_lang(url, words_by_lang) == "en"


def _term_in_text(term: str, text: str) -> bool:
    """Whole-token match. `butter` does not hit `butternut`; `and` does not hit `land`."""
    if not term or term in SCORE_SKIP:
        return False
    pat = (r"(?<![a-z0-9])"
           + re.escape(term).replace(r"\ ", r"[\s\-]+")
           + r"(?![a-z0-9])")
    return re.search(pat, text) is not None


def ingredient_lang(lines, words_by_lang: dict[str, set[str]]) -> str | None:
    """B. Overlap with all-recipe-words. en counted. Needs INGREDIENT_LANG_MIN_HITS."""
    if not words_by_lang:
        return None
    text = " ".join(lines or []).lower()
    if not text.strip():
        return None
    scores: dict[str, int] = {}
    for lg, terms in words_by_lang.items():
        if lg in SKIP_POOL_LANG:
            continue
        n = sum(1 for t in terms if _term_in_text(t, text))
        if n:
            scores[lg] = n
    if not scores:
        return None
    best = max(scores.values())
    if best < INGREDIENT_LANG_MIN_HITS:
        return None
    winners = [lg for lg, n in scores.items() if n == best]
    if len(winners) != 1:
        return None
    return winners[0]


def resolve(url: str, ingredient_lines=None, english_words=None,
            words_by_lang=None) -> tuple[str, str]:
    """(language, language_source).

    source: path_folder | host_tld | path_words | ingredients | und
    """
    by_lang = words_by_lang if words_by_lang is not None else {}
    folder = path_folder_lang(url)
    if folder:
        return folder, "path_folder"
    tld = host_tld_lang(url)
    if tld:
        return tld, "host_tld"
    hit = path_words_lang(url, by_lang if by_lang else None)
    if hit:
        return hit, "path_words"
    hit = ingredient_lang(ingredient_lines or [], by_lang)
    if hit:
        return hit, "ingredients"
    return "und", "und"


def slug_en_candidates(url: str) -> list[str]:
    """Path tokens eligible for the English word list. Empty if a non-English folder."""
    folder = path_folder_lang(url)
    if folder and folder != "en":
        return []
    if host_tld_lang(url):
        return []
    out = []
    for t in path_tokens(url):
        if len(t) < 3 or t in PATH_SKIP or t in EN_PATH_MARKERS:
            continue
        if t in OTHER_PATH_MARKERS:
            continue
        if not re.fullmatch(r"[a-z]+", t):
            continue
        out.append(t)
    return out


def count_slug_en_words(urls, min_count: int = SLUG_EN_MIN_COUNT) -> dict[str, int]:
    """Path tokens from 2+ URLs with no non-English folder/TLD. Hapaxes stay out."""
    counts: Counter[str] = Counter()
    for url in urls:
        counts.update(slug_en_candidates(url))
    return {w: n for w, n in counts.items() if n >= min_count}


def merge_en_words(words: dict[str, int], path: Path | None = None) -> dict:
    """Write `en` onto all-recipe-words for harvested path tokens."""
    global _ALL_RECIPE_WORDS, _WORD_LANGS
    p = path or ALL_RECIPE_WORDS
    fieldnames = ["word", "langs", "n_langs", "source", "max_count", "n_files",
                  "decisions"]
    by_word: dict[str, dict] = {}
    rows: list[dict] = []
    if p.exists():
        with p.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames:
                fieldnames = list(reader.fieldnames)
            for r in reader:
                w = " ".join((r.get("word") or "").strip().lower().split())
                if not w:
                    continue
                by_word[w] = r
                rows.append(r)
    added = tagged = 0
    for w, n in sorted(words.items()):
        if w in by_word:
            r = by_word[w]
            langs = [x for x in (r.get("langs") or "").split("|") if x]
            if "en" in langs:
                continue
            langs.append("en")
            r["langs"] = "|".join(langs)
            r["n_langs"] = str(len(langs))
            src = r.get("source") or ""
            if "slug" not in src:
                r["source"] = f"{src}+slug" if src else "slug"
            tagged += 1
        else:
            r = {k: "" for k in fieldnames}
            r["word"] = w
            r["langs"] = "en"
            r["n_langs"] = "1"
            r["source"] = "slug"
            r["max_count"] = str(n)
            r["n_files"] = "0"
            by_word[w] = r
            rows.append(r)
            added += 1
    with p.open("w", encoding="utf-8", newline="") as fh:
        wri = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        wri.writeheader()
        wri.writerows(rows)
    _ALL_RECIPE_WORDS = None
    _WORD_LANGS = None
    return {"added": added, "tagged_en": tagged, "kept_as_en": len(words)}


def harvest_slug_en_from_db(db_path, csv_path: Path | None = None,
                            min_count: int = SLUG_EN_MIN_COUNT) -> dict:
    import sqlite3
    conn = sqlite3.connect(db_path)
    urls = [r[0] for r in conn.execute("SELECT url FROM recipe")]
    conn.close()
    words = count_slug_en_words(urls, min_count)
    result = merge_en_words(words, csv_path)
    result["urls"] = len(urls)
    print(f"harvest slug en: {result}", flush=True)
    return result


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["harvest"])
    ap.add_argument("--db", default=str(ROOT / "state" / "recipes.db"))
    args = ap.parse_args()
    if args.command == "harvest":
        harvest_slug_en_from_db(args.db)


if __name__ == "__main__":
    main()
