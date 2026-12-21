"""Language of one recipe from its name, ingredient lines, and method.

Comments, navigation, and the rest of the page are not read. An English food from
`input/food-lists/ingredients-master.csv`, or an English unit, makes the recipe English.
A foreign recipe word or a non-Latin script makes it that language. fastText runs only
when neither signal is present. An empty label is for a person to read.

    venv/bin/python -m phase5.recipe_language              # every recipe, no database write
    venv/bin/python -m phase5.recipe_language --apply      # write the label onto each url table in WRITES
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
from collections import Counter
from datetime import datetime

from phase3.recipe_lang import text_language
from phase5.common import ROOT
from phase5.text_fold import fold

MASTER = ROOT / "input" / "food-lists" / "ingredients-master.csv"
PHASE5 = ROOT / "state" / "phase5.db"
PHASE4 = ROOT / "state" / "phase4.db"
JOIN = ROOT / 'state/legacy-join.db'
OUT = ROOT / "output"
# PO 5 Nov: verify.db recipe.language was curated by hand. This write does not touch it.
SOURCE = "label_for"
# path, table, column set beside language, add the language column when it is missing.
# discovery.db is a site language. phase4.page html_lang and ld_language come from the page.
# cc-templates.db has no language column; domain_run.py reads join.db.
WRITES = (
    (PHASE5, "recipes", None, False),
    (JOIN, "recipe", "language_source", False),
    (ROOT / "state" / "recipes.db", "recipe", "language_source", False),
    (ROOT / "state" / "pages.db", "pages", "language_source", False),
    (ROOT / "state" / "pages-new.db", "pages", "language_source", False),
    (PHASE4, "page_language", "decided_by", False),
    (ROOT / "state" / "crawl-new.db", "urls", None, True),
    (ROOT / "state" / "crawl.db", "urls", None, True),
)

BRACKET = re.compile(r"\([^)]*\)|\[[^\]]*\]|（[^）]*）")
UMLAUT = re.compile("[äöüÄÖÜß]")
OTHER_LETTERS = re.compile("[řěůňťďľĺŕłąęśźżőűãõýŘĚŮŇŤĎĽŁĄĘŚŹŻŐŰÃÕÝ]")
WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.U)
EL_TL = re.compile(r"\b(EL|TL)\b")

# English measure words. g, kg, and ml are shared with other languages and are not in this set.
ENGLISH_UNITS = {
    "cup", "cups", "oz", "ounce", "ounces", "tbsp", "tablespoon", "tablespoons", "tsp", "teaspoon",
    "teaspoons", "pound", "pounds", "lb", "lbs", "clove", "cloves", "can", "cans", "stick", "sticks",
    "pinch", "dash",
}
# Whole words that are not English recipe words. Short words that occur in English ("de", "pour", "con") are absent.
FOREIGN = {
    "und": "de", "mit": "de", "oder": "de", "für": "de", "fuer": "de", "reife": "de", "frische": "de",
    "frischer": "de", "kleine": "de", "gehackte": "de", "geriebene": "de", "getrocknete": "de",
    "etwas": "de", "salz": "de", "pfeffer": "de", "zwiebel": "de", "zwiebeln": "de", "knoblauch": "de",
    "mehl": "de", "zucker": "de", "eier": "de", "milch": "de", "öl": "de", "oel": "de", "prise": "de",
    "avec": "fr", "sans": "fr", "cuillère": "fr", "cuilleres": "fr", "pincée": "fr", "pincee": "fr",
    "sel": "fr", "poivre": "fr", "huile": "fr", "beurre": "fr", "farine": "fr", "sucre": "fr",
    "oignon": "fr", "oignons": "fr", "ail": "fr", "oeufs": "fr", "lait": "fr",
    "cucharada": "es", "cucharadas": "es", "cucharadita": "es", "taza": "es", "tazas": "es",
    "pizca": "es", "cebolla": "es", "ajo": "es", "aceite": "es", "azúcar": "es", "azucar": "es",
    "huevos": "es", "huevo": "es", "pimienta": "es", "mantequilla": "es",
    "cucchiaio": "it", "cucchiaino": "it", "pizzico": "it", "olio": "it", "aglio": "it",
    "cipolla": "it", "zucchero": "it", "uova": "it",
    "colher": "pt", "xícara": "pt", "xicara": "pt", "pitada": "pt", "cebola": "pt", "alho": "pt",
    "azeite": "pt", "açúcar": "pt", "ovos": "pt", "manteiga": "pt",
}
PHRASES = ("à soupe", "à café", "à thé", "de sal")
ISO = {"de": "de", "fr": "fr", "es": "es", "it": "it", "pt": "pt"}
SCRIPTS = (
    ("ja", re.compile("[\u3040-\u30ff]")),
    ("ko", re.compile("[\uac00-\ud7af\u1100-\u11ff]")),
    ("zh", re.compile("[\u4e00-\u9fff]")),
    ("ru", re.compile("[\u0400-\u04ff]")),
    ("el", re.compile("[\u0370-\u03ff]")),
    ("he", re.compile("[\u0590-\u05ff]")),
    ("ar", re.compile("[\u0600-\u06ff]")),
    ("hi", re.compile("[\u0900-\u097f]")),
    ("th", re.compile("[\u0e00-\u0e7f]")),
)

_TERMS: tuple[set[str], int] | None = None


def english_terms() -> tuple[set[str], int]:
    """Folded foods whose master row is `en` or `all`, and the longest phrase length."""
    global _TERMS
    if _TERMS is None:
        terms: set[str] = set()
        longest = 1
        with open(MASTER, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row["lang"] not in ("en", "all"):
                    continue
                folded = fold(row["term"])
                if not folded:
                    continue
                terms.add(folded)
                longest = max(longest, len(folded.split()))
        _TERMS = (terms, longest)
    return _TERMS


def _strip(text: str) -> str:
    return BRACKET.sub(" ", text or "")


def has_english_food(text: str, terms: set[str], longest: int) -> bool:
    words = fold(text).split()
    span = min(longest, len(words))
    for n in range(span, 0, -1):
        for i in range(len(words) - n + 1):
            if " ".join(words[i:i + n]) in terms:
                return True
    return False


def has_english_unit(text: str) -> bool:
    return any(word in ENGLISH_UNITS for word in fold(text).split())


def script_code(text: str) -> str | None:
    """The non-Latin script, when those letters are the body of the text rather than a few characters."""
    counts = {code: len(rx.findall(text)) for code, rx in SCRIPTS}
    foreign = sum(counts.values())
    latin = len(re.findall(r"[A-Za-z]", text))
    if foreign >= 8 and foreign >= latin:
        return max(counts, key=counts.get)
    return None


def foreign_word(text: str) -> str | None:
    """A two-letter code from a non-English recipe word. An umlaut alone is not one."""
    if EL_TL.search(text):
        return "de"
    low = text.lower()
    for phrase in PHRASES:
        if phrase in low:
            return "fr" if phrase.startswith("à") else "es"
    for word in WORD.findall(low):
        if word in FOREIGN:
            return FOREIGN[word]
    if OTHER_LETTERS.search(text):
        guessed = text_language(_strip(text)) or ""
        return guessed if guessed and guessed != "en" else ""
    return None


# Read by hand from output/language-for-review-20261105-131859.csv. The lines were read.
REVIEWED = {
    "https://adorit.online/en/recipes/sauteed-aubergine-200-g-thermomix-tm7": "en",
    "https://foodguide.top/recipe/batata-empollada-mk9mk": "en",
    "https://soilborn.org/recipe/storing-microgreens/": "en",
    "https://rickscooking.com/recipes/cauliflower-hummus/": "en",
    "https://www.urbanharvest.ca/recipes/show/3888/": "en",
    "https://andrewingredients.co.uk/recipes/cristaline": "en",
    "https://rclfoods.com/recipe/honey-soy-and-ginger-dunked-nuggets/": "en",
    "https://rclfoods.com/recipe/three-cheese-and-caramalised-onion-burger/": "en",
    "https://howtocookmeat.com/recipes/grilled-bratwurst/": "en",
    "https://foodguide.top/recipe/como-preparar-bife-eha8p": "en",
    "https://www.urbanharvest.ca/recipes/show/3885/": "en",
    "https://fromapot.com/recipe/pumpkinpuree/si/": "sl",
    "https://fromapot.com/recipe/suhepomarance/si/": "sl",
    "https://sheko.com/blogs/rezepte/kinder-country-yoghurt-bites": "de",
    "https://gartensmutje.de/ti-punch/": "de",
    "https://gartensmutje.de/white-russian/": "de",
    "https://www.freudeamkochen.at/apfel-ingwer-apfel-ingwer-kurkuma-shot/": "de",
    "https://www.freudeamkochen.at/holunderblueten-himbeer-bananen-shake-vegan/": "de",
    "https://www.freudeamkochen.at/kriecherl-mirabellen-likoer-rezept-vegan/": "de",
    "https://www.freudeamkochen.at/kuvings-whole-slow-juicer/": "de",
    "https://www.coolkochen.com/recipe/gemischter-fisch-aus-dem-ofen/": "de",
    "https://www.coolkochen.com/recipe/lachstartar-auf-spargelmousse/": "de",
    "https://www.coolkochen.com/recipe/rote-beete-mit-bueffelmozzarella/": "de",
    "https://www.coolkochen.com/recipe/wirsingstrudel/": "de",
    "https://www.vegeta.com/se/recept/klassisk-vinagrett/": "sv",
    "https://vegeta.com/se/recept/klassisk-vinagrett/": "sv",
    "https://vegeta.com/se/recept/kryddig-kalkonwrap/": "sv",
    "https://www.snofrisk.com/se/recipes/citrontarte-med-snofrisk": "sv",
    "https://www.snofrisk.com/se/recipes/coleslaw-med-snofrisk": "sv",
    "https://www.snofrisk.com/se/recipes/croquettes": "sv",
    "https://www.snofrisk.com/se/recipes/filopajer-med-kolakram": "sv",
    "https://www.snofrisk.com/se/recipes/friterade-pankopanerade-pimento-med-snofrisk-fyllning": "sv",
    "https://www.snofrisk.com/se/recipes/karamelliserade-plattar-med-snofrisk-och-vanilj": "sv",
    "https://www.snofrisk.com/se/recipes/kunglig-snofrisk-parfait": "sv",
    "https://www.snofrisk.com/se/recipes/rabiff-med-snofrisk-kram": "sv",
    "https://www.snofrisk.com/se/recipes/smulpaj-med-apple-och-snofrisk-med-honung": "sv",
    "https://www.snofrisk.com/se/recipes/snofrisk-cheesecake": "sv",
    "https://www.snofrisk.com/se/recipes/snofrisk-dippsaser": "sv",
    "https://www.snofrisk.com/se/recipes/snofrisk-pannacotta-med-farska-bar": "sv",
    "https://www.snofrisk.com/se/recipes/snofrisk-sallad-med-hasselnotter-och-brysselkal": "sv",
    "https://www.snofrisk.com/se/recipes/svamprisotto-med-snofrisk": "sv",
    "https://www.snofrisk.com/se/recipes/ugnsbakad-betsallad-med-hasselnotter-och-snofrisk": "sv",
    "https://www.snofrisk.com/se/recipes/paj-med-rodlok-och-snofrisk": "sv",
    "https://www.snofrisk.com/se/recipes/smorgasar-med-ost-och-pesto": "sv",
    "https://www.heinz.com/fi-FI/reseptit/aamiaisomeletti": "fi",
    "https://www.heinz.com/fi-FI/reseptit/banaanimuffinit": "fi",
    "https://g.janecraft.net/fi/recipes/baking-with-lemongrass/": "fi",
    "https://g.janecraft.net/fi/recipes/unusual-jam-recipes-part-1/": "fi",
    "https://g.janecraft.net/fi/recipes/unusual-jam-recipes-part-2/": "fi",
    "https://g.janecraft.net/fi/recipes/unusual-jam-recipes-part-3/": "fi",
    "https://g.janecraft.net/cs/recipes/unusual-jam-recipes-part-3/": "cs",
    "https://g.janecraft.net/hu/recipes/unusual-jam-recipes-part-1/": "hu",
    "https://g.janecraft.net/hu/recipes/unusual-jam-recipes-part-3/": "hu",
    "https://g.janecraft.net/pl/recipes/unusual-jam-recipes-part-3/": "pl",
    "https://www.karlijnskitchen.com/nl/salade-met-aardbei-en-parmaham/": "nl",
}


# PO 5 Nov: this site publishes English only. A foreign food name on a line does not change it.
ENGLISH_DOMAINS = {"epicurious.com"}


def _host(url: str) -> str:
    rest = (url or "").split("://", 1)[-1].split("/", 1)[0].lower()
    return rest[4:] if rest.startswith("www.") else rest


def label_for(url: str, name: str | None, lines: list[str], method: str | None) -> tuple[str, str]:
    """The hand labels for the 13:18 review file, otherwise `classify`."""
    if _host(url) in ENGLISH_DOMAINS:
        return "en", "english domain"
    if url in REVIEWED:
        return REVIEWED[url], "reviewed"
    return classify(name, lines, method)


def classify(name: str | None, lines: list[str], method: str | None) -> tuple[str, str]:
    """(language, reason). An empty language means the row is listed for a person."""
    line_parts = [_strip(part) for part in lines if part and part.strip()]
    parts = [_strip(part) for part in [name or "", *line_parts, method or ""] if part and part.strip()]
    if not any(part.strip() for part in parts):
        return "", "no recipe text"
    terms, longest = english_terms()
    method_text = _strip(method or "")
    body = [*line_parts, method_text] if method_text.strip() else line_parts
    foreign_lines = []
    english_lines = 0
    odd_letters = False
    for part in body:
        foreign = foreign_word(part)
        if foreign:
            foreign_lines.append(foreign)
        elif foreign == "":
            odd_letters = True
        elif has_english_food(part, terms, longest) or has_english_unit(part):
            english_lines += 1
    if foreign_lines and english_lines < len(foreign_lines):
        return foreign_lines[0], "foreign word"
    if english_lines:
        return "en", "english food or unit"
    script = script_code("\n".join(line_parts)) or script_code("\n".join(parts))
    if script:
        return script, "script"
    if odd_letters or UMLAUT.search("\n".join(line_parts)):
        return "", "non-english letters"
    guessed = text_language("\n".join(parts)) or ""
    if guessed:
        return guessed, "fasttext"
    return "", "uncertain"


def ingredient_lines(raw_json: str | None) -> list[str]:
    try:
        lines = json.loads(raw_json) if raw_json else []
    except ValueError:
        return []
    if not isinstance(lines, list):
        return []
    return [ln.get("raw") or "" for ln in lines if isinstance(ln, dict)]


def write_language(path, table: str, labelled, source_column: str | None, add_language: bool) -> int:
    """Set `language` on rows whose url is in `labelled`. Returns the number of rows changed."""
    if not path.exists():
        print("missing", path, flush=True)
        return 0
    con = sqlite3.connect(path)
    try:
        cols = [row[1] for row in con.execute(f'PRAGMA table_info("{table}")')]
        if "url" not in cols:
            print("no url column", path, table, flush=True)
            return 0
        if "language" not in cols:
            if not add_language:
                print("no language column", path, table, flush=True)
                return 0
            con.execute(f'ALTER TABLE "{table}" ADD COLUMN language TEXT')
        con.execute("CREATE TEMP TABLE lang_write (url TEXT PRIMARY KEY, language TEXT)")
        con.executemany("INSERT OR REPLACE INTO lang_write (url, language) VALUES (?, ?)", labelled)
        sets = "language = w.language"
        if source_column and source_column in cols:
            sets += f", {source_column} = '{SOURCE}'"
        cur = con.execute(
            f'UPDATE "{table}" SET {sets} FROM lang_write AS w '
            f'WHERE "{table}".url = w.url AND IFNULL("{table}".language, \'\') != w.language'
        )
        changed = cur.rowcount
        con.commit()
        return changed
    finally:
        con.close()


def apply_labels(labelled) -> dict:
    """Write one label per url. Does not open verify.db."""
    written = {}
    for path, table, source_column, add_language in WRITES:
        changed = write_language(path, table, labelled, source_column, add_language)
        written[f"{path.name} {table}"] = changed
        print("written", path.name, table, changed, flush=True)
    print("verify.db not written", flush=True)
    return written


def scan(apply: bool) -> Counter:
    """Read every recipe. `--apply` writes the label onto each table in `WRITES`."""
    phase5 = sqlite3.connect(PHASE5)
    counts: Counter = Counter()
    labelled = []
    uncertain = []
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    seen = 0
    try:
        phase5.execute("ATTACH DATABASE ? AS phase4", (str(PHASE4),))
        rows = phase5.execute(
            "SELECT r.url, r.domain, r.language, r.recipe_name, r.ingredients, "
            "(SELECT p.ld_instructions FROM phase4.page p WHERE p.url = r.url "
            "ORDER BY p.store = 'rgd' LIMIT 1) "
            "FROM recipes r"
        )
        for url, domain, stored, name, raw, method in rows:
            seen += 1
            label, reason = label_for(url, name, ingredient_lines(raw), method)
            counts[label or "uncertain"] += 1
            counts["reason " + reason] += 1
            if not label:
                uncertain.append((url, domain, stored or "", reason, (name or "")[:80]))
            else:
                labelled.append((url, label))
                if label != (stored or ""):
                    counts["changed"] += 1
            if seen % 50000 == 0:
                print(seen, flush=True)
    finally:
        phase5.close()
    OUT.mkdir(parents=True, exist_ok=True)
    review = OUT / f"language-for-review-{stamp}.csv"
    with review.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["url", "domain", "stored_language", "reason", "name"])
        w.writerows(uncertain)
    print("recipes", seen, dict(counts), "review", review, flush=True)
    if apply:
        apply_labels(labelled)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the labels into the local databases")
    args = parser.parse_args()
    scan(args.apply)


if __name__ == "__main__":
    main()
