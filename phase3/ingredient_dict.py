"""Recipe-ingredient dictionary — seed, propose, review, apply. SSOT § B.4.

Three lists in `state/recipes.db` (PO 25-AUG):
  ingredients          app profile foods (`chicken`, `sugar`)
  recipe_ingredients   phrases that cover stored recipe lines
  line_drops           never food, never reviewed (measures, prep, site noise)
  recipe_ingredient_map  recipe_ingredient → ingredient (optional, PO-filled)

Legacy `ingredient_dictionary` kept read-only; migrate copies into the new tables.

Coverage and propose run against `recipe_ingredients` approved rows only.

  init      create recipes.db tables, seed the dictionary from the CSV as approved
  add       insert terms into the dictionary as approved (one term per line)
  propose   read stored recipes, write unmatched spans as `proposed`, refresh the
            review CSV
  apply     read the PO's marks from the review CSV, set status/decided_at/notes
  notes     read the PO's prose notes as corrections; --apply-notes to write
  coverage  how many stored ingredient lines the dictionary covers completely

Matching is **longest first**. Every dictionary term is indexed by word count; a
line is scanned left to right and the longest term that fits at each position is
consumed. One line therefore yields several terms — `1 tbsp bird's eye chilli,
2 tbsp olive oil` returns both. What no term covers, minus quantities, units and
prep words, is the residue.

A residue token touching a matched term is proposed **joined to it**, never on
its own: `red chilli flakes` proposes as one span, not as `red` + `flakes`.

Longest dictionary phrase wins. A shorter match is rejected when non-drop tokens
sit before it in the same run — `dried oregano` is not covered by `oregano` alone.

Review files are never overwritten. Each run writes
`reports/ingredient-review/ingredient-review-<DDMMYYYY-HHMM>.csv` and carries
forward the notes on undecided rows from the most recent previous file in that
directory. `apply` and `notes` read the same stem. Marked rows drop out; blank
rows keep their place and their notes; new terms append.

`decision` takes `ok` or `x`. Blank means undecided. The `ingredient` cell may be
edited — retype `eye` as `bird's eye chilli`, mark it `ok`, and the corrected
term is what enters the dictionary.

CLI:
  python -m phase3.ingredient_dict migrate
  python -m phase3.ingredient_dict propose
  python -m phase3.ingredient_dict coverage
  python -m phase3.ingredient_dict add --terms file.txt
  python -m phase3.ingredient_dict add --terms file.txt --ingredient
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sqlite3

import uuid
from collections import Counter, defaultdict
from datetime import date, datetime

from common.config import ROOT
from common.db import BUSY_TIMEOUT_MS
from common.report_paths import DEFAULT_REVIEW, INGREDIENT_REVIEW_DIR, ensure_parent
from phase3 import s2_food_match as s2      # one copy of the unit/prep/stop filters
from phase3.recipe_lang import (english_slug_words, load_all_recipe_words,
                                load_non_foods, resolve)

REVIEW_COLS = ["id", "ingredient", "lang", "count_appearances", "example_domains",
               "decision", "notes"]
OK, NO = "ok", "x"

SCHEMA = """
CREATE TABLE IF NOT EXISTS recipe (
  url               TEXT PRIMARY KEY,
  domain            TEXT NOT NULL,
  content_sha256    TEXT,
  recipe_name       TEXT NOT NULL,
  author_name       TEXT,
  source_name       TEXT,
  source_url        TEXT,
  image_url         TEXT,
  image_alt         TEXT,
  image_credit      TEXT,
  ingredients       TEXT NOT NULL,   -- JSON array, catchall
  language          TEXT NOT NULL,
  date_published    TEXT,
  servings          TEXT,
  prep_time         TEXT,
  cook_time         TEXT,
  total_time        TEXT,
  recipe_cuisine    TEXT,
  recipe_category   TEXT,
  validation_status TEXT DEFAULT 'pending',  -- not a ping flag; URL liveness is url_status
  validation_notes  TEXT,
  date_added        TEXT NOT NULL,
  parsed_at         TEXT,
  language_source   TEXT,
  vegan             INTEGER,
  vegan_source      TEXT
);
CREATE INDEX IF NOT EXISTS recipe_domain ON recipe(domain);

CREATE TABLE IF NOT EXISTS ingredient_dictionary (
  id                TEXT PRIMARY KEY,
  ingredient        TEXT NOT NULL,
  lang              TEXT NOT NULL,
  status            TEXT NOT NULL,
  count_appearances INTEGER,
  example_domains   TEXT,
  date_added        TEXT NOT NULL,
  decided_at        TEXT,
  notes             TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ingredient_dictionary_term
  ON ingredient_dictionary(ingredient, lang);

CREATE TABLE IF NOT EXISTS ingredients (
  id           TEXT PRIMARY KEY,
  ingredient   TEXT NOT NULL,
  lang         TEXT NOT NULL DEFAULT 'en',
  status       TEXT NOT NULL DEFAULT 'approved',
  date_added   TEXT NOT NULL,
  decided_at   TEXT,
  notes        TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ingredients_term ON ingredients(ingredient, lang);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
  id                 TEXT PRIMARY KEY,
  recipe_ingredient  TEXT NOT NULL,
  lang               TEXT NOT NULL DEFAULT 'en',
  status             TEXT NOT NULL,
  count_appearances  INTEGER,
  example_domains    TEXT,
  date_added         TEXT NOT NULL,
  decided_at         TEXT,
  notes              TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS recipe_ingredients_term
  ON recipe_ingredients(recipe_ingredient, lang);

CREATE TABLE IF NOT EXISTS line_drops (
  id         TEXT PRIMARY KEY,
  line_drop  TEXT NOT NULL,
  category   TEXT NOT NULL,
  date_added TEXT NOT NULL,
  notes      TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS line_drops_term ON line_drops(line_drop);

CREATE TABLE IF NOT EXISTS recipe_ingredient_map (
  recipe_ingredient  TEXT NOT NULL,
  ingredient         TEXT NOT NULL,
  lang               TEXT NOT NULL DEFAULT 'en',
  notes              TEXT,
  date_added         TEXT NOT NULL,
  PRIMARY KEY (recipe_ingredient, ingredient, lang)
);
"""

INGREDIENTS_MASTER = ROOT / "input" / "food-lists" / "ingredients-master.csv"
RECIPE_INGREDIENT_SEED = (
    ROOT / "input" / "food-lists" / "ingredients-external-25AUG2026.txt")
NON_FOODS_PATH = ROOT / "input" / "food-lists" / "non-foods.txt"

WORD = re.compile(r"[a-zà-ÿ][a-zà-ÿ'’-]*", re.I)
# A separator ends a span: what sits either side of it is two ingredients, not one.
# `/` and `()` are NOT separators (PO 25-AUG): `pudina/mint leaves` and
# `bay (leaves)` must still match approved compounds.
SEP = re.compile(r"[,;:•|]|\band\b|\bor\b|\bplus\b", re.I)
# Mid-token splits that keep one span (same as hyphen).
JOIN_SPLIT = re.compile(r"[-–—/]+")
PAREN = re.compile(r"[()\[\]]")
MAX_SPAN = 5          # a proposed term longer than this is a sentence, not a food
# Line furniture that survives the unit and prep filters: never part of a term.
NON_FOOD = set("""taste garnish garnishing serve serving servings topping toppings
needed required directions instructions method ingredients ingredient yield yields
note notes preparation prep total portion portions""".split())
# An instruction line caught by the heading lane starts with an imperative. A span
# opening with one of these is method text, not an ingredient (PO 19-AUG — this
# list is closed, it is not to be extended without a ruling).
STEP_VERB = set("add stir cook place cover set drain drop tap".split())
# Placeholder text from template sites: never a food, in any language.
LOREM = set("""lorem ipsum dolor sit amet consectetur adipiscing elit nunc porta
fringilla ullamcorper nulla erat efficitur rhoncus fusce orci purus vel vestibulum
donec sed quis eget nec vitae mauris tortor libero risus felis metus nibh augue
lectus tempus tempor cursus varius congue pretium ultrices convallis dictum posuere
lacinia molestie sagittis semper sodales suscipit tincidunt tristique venenatis
viverra volutpat aliquam blandit commodo condimentum dapibus egestas facilisis
feugiat fermentum finibus gravida hendrerit imperdiet interdum justo lacus laoreet
maximus mollis morbi nam netus nisi nisl odio ornare pellentesque pharetra placerat
platea potenti praesent proin pulvinar quam rutrum scelerisque sem sollicitudin
suspendisse turpis ultricies urna vehicula accumsan porttitor elementum
curabitur arcu sapien massa aliquet diam aenean ante bibendum cras duis etiam
habitasse himenaeos integer maecenas nullam phasellus quisque sociosqu vivamus
faucibus ligula lobortis magna malesuada neque nonummy primis sagittis senectus
tellus venenatis""".split())
# Page furniture, times and measures. A span made only of these is never a food.
SITE = set("""minutes minute hours hour seconds mins hrs serves yield yields print
save share comment comments rate rating review reviews recipe recipes course cuisine
calories nutrition author category tags tag home page next previous search subscribe
newsletter email website browser reply cancel required fields marked leave click here
read more posted filed under related also like copyright rights reserved privacy
policy terms contact about step steps tips tip equipment half quarter third whole cut
cuts choice scale size degrees fahrenheit celsius oven heat temperature time easy level
brand buy makes adjust depending blog society cooking left overnight fridge how sweet
you like tablets coating purefood accumsan porttitor""".split())
# Nutrition-panel labels scraped into ingredient lists — never a food alone.
NUTRITION = set("""protein proteins fat fats carb carbs carbohydrates calorie calories
fiber fibre dietary saturated trans nutritional nutrition gram grams sodium cholesterol
sugars vitamins minerals potassium calcium iron mg kcal kj per serving size""".split())
# Prefixes that form recipe-ingredients with a base ingredient (not line_drops).
CONDITION = set("""dried smoked frozen canned pickled sun-dried sundried roasted
crystalized crystallized candied salted unsalted sweet sour hot mild spicy""".split())
COMPOUND_PREFIX = CONDITION | {"clarified", "rolled", "firm", "lean", "vegan", "smoked",
                               "fresh", "raw", "ground", "boneless", "skinless"}
# Single-token spans — never valid recipe-ingredients on their own.
INCOMPLETE_FRAGMENT = {"balsamic", "grapeseed", "ancho", "beurre", "bianco"}
# Leading brand phrases — skipped in scan when a known food follows (PO 25-AUG).
BRAND_PREFIXES = (
    "maple hill", "kikkoman naturally brewed", "kikkoman", "knorr professional",
    "knorr concentrated", "knorr", "hellmann's classic", "hellmann's", "hellmanns",
    "dekuyper", "simple girl", "eggland's best", "egglands best", "neiman marcus",
    "sauer frau", "strong l'or", "l'or", "great lakes", "health purepaleo",
    "lawry's", "lawrys", "pkg lawry's", "snell house", "vera", "melam",
    "classic original", "farms organic", "espresso forza", "maille dijon originale",
)
# Packaging / form words — not foods; drop so `vegan mozzarella shreds` → mozzarella phrase.
PACKAGING = set("""shreds shred cubes cube thick thickness fillet fillets pieces piece
slices slice strips strip rings ring wedges wedge chunks chunk crumbles crumble""".split())
# Prep / brand / product words — stripped before match (PO 25-AUG). Not foods alone.
# COMPOUND_PREFIX is excluded — `dried oregano` must still propose when only `oregano` is known.
PREP_STRIP = set("""cleaned unopened squeezable classic original farms organic batches forza bianco
braising loops minced pitted decoration container envelope peeled preferably such see mould mold
cheek gel safe silica decoration""".split())
PREP_MODIFIERS = COMPOUND_PREFIX | PACKAGING | PREP_STRIP
# Instruction / review noise — never propose.
REVIEW_NOISE = set("""similar replace super greasing option cooled firmly remaining hand
fodmap preheat sprinkling least shelled warmed additional substituted reserve always
picked between shucked lengthwise short lactose blended pink glass simmer augusto
inch inches warm milk other citrus guayusa powder maple hill chicken breasts
kikkoman naturally brewed soy sauce same results find one prefer depending
gathering based free both moons but info want mode disabled julienned blanched
girona""".split())

# Populated from `line_drops` (or file fallback before migrate).
_DROP_WORDS: set[str] | None = None
_DROP_PHRASES: set[str] | None = None
_METHOD_OPENS: set[str] | None = None


def rgd_id() -> str:
    return "rgd-" + str(uuid.uuid4())


def connect(path):
    conn = sqlite3.connect(path, timeout=BUSY_TIMEOUT_MS / 1000)
    conn.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(recipe)")}
    if "language_source" not in cols:
        conn.execute("ALTER TABLE recipe ADD COLUMN language_source TEXT")
    if "vegan" not in cols:
        conn.execute("ALTER TABLE recipe ADD COLUMN vegan INTEGER")
    if "vegan_source" not in cols:
        conn.execute("ALTER TABLE recipe ADD COLUMN vegan_source TEXT")
    conn.commit()
    reset_drop_cache()
    return conn


def reset_drop_cache() -> None:
    global _DROP_WORDS, _DROP_PHRASES, _METHOD_OPENS
    _DROP_WORDS = _DROP_PHRASES = _METHOD_OPENS = None


TYPO = {
    "dessicated": "desiccated",
    "parsely": "parsley",
    "cheeses": "cheese",
    "pierogies": "pierogi",
}


def _line_drop_seed() -> list[tuple[str, str]]:
    """Built-in drops before DB seed. category: measure|prep|site|nutrition|lorem|method|furniture|stop|phrase."""
    out: list[tuple[str, str]] = []
    for w in NON_FOOD:
        out.append((w, "furniture"))
    for w in STEP_VERB:
        out.append((w, "method"))
    for w in LOREM:
        out.append((w, "lorem"))
    for w in SITE:
        out.append((w, "site"))
    for w in NUTRITION:
        out.append((w, "nutrition"))
    for w in s2.STOP:
        out.append((w, "stop"))
    if NON_FOODS_PATH.exists():
        for raw in NON_FOODS_PATH.read_text(encoding="utf-8").splitlines():
            t = " ".join(raw.split()).lower()
            if not t or t.startswith("#"):
                continue
            cat = "phrase" if " " in t else "prep"
            out.append((t, cat))
    for phrase in (
        "dietary fiber", "saturated fat", "trans fat", "nutritional facts",
        "nutrition information", "nutrition protine", "low fat",
        "other full fat dairy", "protein shakes", "calories fat", "gramsfat",
        "excess fat", "additional nutritional support", "fridge overnight",
        "how sweet you like",
    ):
        out.append((phrase, "nutrition"))
    for w in (
        "frying", "dice", "prefer", "removed", "bite", "strips", "sub", "side",
        "around", "non", "plant", "grain", "stem", "prepared", "all", "low",
        "block", "depending", "favorite", "drumsticks", "fine", "boiling",
        "torn", "over", "mixture", "seeds removed", "gathering", "based", "free",
        "both", "moons", "but", "info", "want", "mode", "disabled", "julienned",
        "blanched", "firm", "girona", "similar", "replace", "super", "greasing",
        "option", "cooled", "firmly", "remaining", "hand", "fodmap", "preheat",
        "sprinkling", "least", "shelled", "warmed", "additional", "substituted",
        "reserve", "always", "picked", "between", "shucked", "lengthwise", "short",
        "lactose", "blended", "pink", "glass", "simmer", "augusto", "inch",
        "inches", "thick", "thickness", "warm", "brush", "couple", "alternative",
        "choose", "volume", "drizzling", "heated", "defrosted", "omit", "above",
        "deboned", "butterflied", "julienne", "aroma", "cast", "dish", "thighs",
        "wok", "yarde", "white part",
    ):
        out.append((w, "method"))
    for w in PACKAGING:
        out.append((w, "prep"))
    for w in PREP_STRIP:
        out.append((w, "prep"))
    for w in REVIEW_NOISE:
        out.append((w, "method" if " " not in w else "phrase"))
    for p in BRAND_PREFIXES:
        out.append((p, "brand"))
    for phrase in (
        "inch cubes", "inches thick", "inch thick", "warm milk", "other citrus",
        "maple hill chicken breasts", "kikkoman naturally brewed soy sauce",
        "vegan mozzarella shreds",  # covered by vegan mozzarella + shreds drop
    ):
        out.append((phrase, "phrase"))
    return out


def load_drop_sets(conn=None) -> tuple[set[str], set[str], set[str]]:
    """(token drops, phrase drops, method-openers) for scan."""
    global _DROP_WORDS, _DROP_PHRASES, _METHOD_OPENS
    if _DROP_WORDS is not None:
        return _DROP_WORDS, _DROP_PHRASES, _METHOD_OPENS
    words: set[str] = set()
    phrases: set[str] = set()
    methods: set[str] = set(STEP_VERB)
    if conn is not None:
        try:
            for ld, cat in conn.execute(
                    "SELECT line_drop, category FROM line_drops"):
                t = ld.strip().lower()
                if not t:
                    continue
                if cat == "method":
                    methods.add(t)
                if " " in t:
                    phrases.add(t)
                    phrases.add(norm(t))
                else:
                    words.add(t)
                    words.add(fold(t))
        except sqlite3.OperationalError:
            pass
    if not words and not phrases:
        for t, cat in _line_drop_seed():
            if cat == "method":
                methods.add(t)
            if " " in t:
                phrases.add(t)
                phrases.add(norm(t))
            else:
                words.add(t)
                words.add(fold(t))
    _DROP_WORDS, _DROP_PHRASES, _METHOD_OPENS = words, phrases, methods
    return words, phrases, methods


def _insert_line_drop(conn, term: str, category: str, today: str) -> int:
    term = " ".join(term.split()).lower()
    if not term:
        return 0
    cur = conn.execute(
        "INSERT INTO line_drops(id, line_drop, category, date_added)"
        " VALUES (?,?,?,?) ON CONFLICT(line_drop) DO NOTHING",
        (rgd_id(), term, category, today))
    return cur.rowcount


def _insert_ingredient(conn, term: str, lang: str, today: str,
                       note: str = "") -> int:
    term = " ".join(term.split()).lower()
    if not term:
        return 0
    cur = conn.execute(
        "INSERT INTO ingredients(id, ingredient, lang, status, date_added,"
        " decided_at, notes) VALUES (?,?,?, 'approved', ?, ?, ?)"
        " ON CONFLICT(ingredient, lang) DO NOTHING",
        (rgd_id(), term, lang, today, today, note))
    return cur.rowcount


def _insert_recipe_ingredient(conn, term: str, lang: str, status: str, today: str,
                              note: str = "", appearances: int | None = None,
                              domains: str | None = None) -> int:
    term = " ".join(term.split()).lower()
    if not term:
        return 0
    cur = conn.execute(
        "INSERT INTO recipe_ingredients(id, recipe_ingredient, lang, status,"
        " count_appearances, example_domains, date_added, decided_at, notes)"
        " VALUES (?,?,?,?,?,?,?,?,?)"
        " ON CONFLICT(recipe_ingredient, lang) DO UPDATE SET"
        " status=CASE WHEN excluded.status='approved' THEN 'approved'"
        "              WHEN recipe_ingredients.status='approved' THEN 'approved'"
        "              ELSE excluded.status END,"
        " decided_at=COALESCE(recipe_ingredients.decided_at, excluded.decided_at),"
        " notes=COALESCE(excluded.notes, recipe_ingredients.notes)",
        (rgd_id(), term, lang, status, appearances, domains, today,
         today if status != "proposed" else None, note))
    return cur.rowcount


def seed_lists(conn, master_csv=None, recipe_seed=None) -> dict:
    """Seed ingredients, recipe_ingredients, line_drops (idempotent)."""
    today = date.today().isoformat()
    master_csv = master_csv or str(INGREDIENTS_MASTER)
    recipe_seed = recipe_seed or str(RECIPE_INGREDIENT_SEED)
    n_ing = n_ri = n_drop = 0

    for t, cat in _line_drop_seed():
        n_drop += _insert_line_drop(conn, t, cat, today)

    with open(master_csv, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            term = (r.get("term") or "").strip().lower()
            lang = (r.get("lang") or "en").strip()
            if not term:
                continue
            n_ing += _insert_ingredient(conn, term, lang, today, "ingredients-master")
            n_ri += _insert_recipe_ingredient(
                conn, term, lang, "approved", today, "ingredients-master")

    if pathlib.Path(recipe_seed).exists():
        for raw in pathlib.Path(recipe_seed).read_text(encoding="utf-8").splitlines():
            term = " ".join(raw.split()).lower()
            if not term or term.startswith("#"):
                continue
            n_ri += _insert_recipe_ingredient(
                conn, term, "en", "approved", today, "external seed")

    n_ri += expand_recipe_compounds(conn, today)

    conn.commit()
    result = {
        "ingredients": conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0],
        "recipe_ingredients": conn.execute(
            "SELECT COUNT(*) FROM recipe_ingredients").fetchone()[0],
        "line_drops": conn.execute("SELECT COUNT(*) FROM line_drops").fetchone()[0],
        "new_line_drops": n_drop,
    }
    print(f"seed_lists: {result}", flush=True)
    return result


def expand_recipe_compounds(conn, today: str) -> int:
    """Approve `{prefix} {ingredient}` for known prefixes × app ingredients."""
    n = 0
    ings = [r[0] for r in conn.execute(
        "SELECT ingredient FROM ingredients WHERE status='approved'")]
    for ing in ings:
        if " " in ing or len(ing) < 3:
            continue
        for pre in COMPOUND_PREFIX:
            n += _insert_recipe_ingredient(
                conn, f"{pre} {ing}", "en", "approved", today, "compound expand")
    for phrase in (
        "grapeseed oil", "coconut oil", "dried coconut flakes", "dried cuttlefish",
        "dried scallop", "vegan mozzarella", "vegan cheese", "soy sauce",
        "ají chile", "ají chiles",
    ):
        n += _insert_recipe_ingredient(
            conn, phrase, "en", "approved", today, "compound expand")
    return n


def sync_line_drops(conn, today: str) -> int:
    """Replace line_drops from the built-in seed (idempotent refresh)."""
    conn.execute("DELETE FROM line_drops")
    n = 0
    for t, cat in _line_drop_seed():
        n += _insert_line_drop(conn, t, cat, today)
    return n


def migrate(db_path) -> dict:
    """Create new tables, seed lists, copy legacy ingredient_dictionary rows."""
    conn = connect(db_path)
    today = date.today().isoformat()
    sync_line_drops(conn, today)
    seeded = seed_lists(conn)
    expand_recipe_compounds(conn, today)
    conn.commit()

    for term, lang, status, note in conn.execute(
            "SELECT ingredient, lang, status, COALESCE(notes,'')"
            " FROM ingredient_dictionary"):
        lang = (lang or "en").strip()
        term = term.strip().lower()
        if status == "approved":
            _insert_ingredient(conn, term, lang, today, "migrated dictionary")
            _insert_recipe_ingredient(
                conn, term, lang, "approved", today, "migrated dictionary")
        elif status == "rejected":
            _insert_recipe_ingredient(
                conn, term, lang, "rejected", today, note or "migrated rejected")

    conn.execute("DELETE FROM recipe_ingredients WHERE status='proposed'")
    conn.commit()
    reset_drop_cache()
    load_drop_sets(conn)
    counts = {
        "ingredients": conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0],
        "recipe_ingredients_approved": conn.execute(
            "SELECT COUNT(*) FROM recipe_ingredients WHERE status='approved'"
        ).fetchone()[0],
        "recipe_ingredients_rejected": conn.execute(
            "SELECT COUNT(*) FROM recipe_ingredients WHERE status='rejected'"
        ).fetchone()[0],
        "line_drops": conn.execute("SELECT COUNT(*) FROM line_drops").fetchone()[0],
    }
    conn.close()
    result = {**seeded, **counts}
    print(f"migrate: {result}", flush=True)
    return result


# ---- init ------------------------------------------------------------------

def init(db_path, csv_path) -> dict:
    conn = connect(db_path)
    today = date.today().isoformat()
    seeded = skipped = 0
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            term = (r.get("term") or "").strip().lower()
            lang = (r.get("lang") or "all").strip()
            if not term:
                continue
            cur = conn.execute(
                "INSERT INTO ingredient_dictionary(id, ingredient, lang, status,"
                " date_added, decided_at) VALUES (?,?,?, 'approved', ?, ?)"
                " ON CONFLICT(ingredient, lang) DO NOTHING",
                (rgd_id(), term, lang, today, today))
            seeded += cur.rowcount
            skipped += 1 - cur.rowcount
    seed_lists(conn, master_csv=csv_path)
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM ingredient_dictionary").fetchone()[0]
    conn.close()
    result = {"seeded": seeded, "already_present": skipped, "dictionary": n}
    print(f"init: {result}", flush=True)
    return result


# ---- propose ---------------------------------------------------------------

def approved_recipe_ingredients(conn) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT recipe_ingredient FROM recipe_ingredients WHERE status='approved'")}


def decided_recipe_ingredients(conn) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT recipe_ingredient FROM recipe_ingredients"
        " WHERE status IN ('approved','rejected')")}


# Legacy alias used by tests importing approved_terms path — remove after test update
def approved_terms(conn) -> set[str]:
    return approved_recipe_ingredients(conn)


def decided(conn) -> set[str]:
    return decided_recipe_ingredients(conn)


def fold(w: str) -> str:
    """Singular form, for matching only."""
    if len(w) > 3 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es") and w[-3] in "sxzh":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def norm(term: str) -> str:
    """Hyphen and space are the same at match time (PO 24-AUG). Comparison
    only — stored text is not rewritten."""
    term = term.replace("–", "-").replace("—", "-").replace("-", " ")
    term = term.replace("\u2019", "'").replace("\u2018", "'").replace("'", "'")
    parts = []
    for w in term.split():
        if w:
            if len(w) > 2 and w.endswith("'s"):
                w = w[:-2]
            parts.append(TYPO.get(w, fold(w)))
    return " ".join(parts)


def index_terms(terms) -> tuple[dict[int, set[str]], int]:
    """Dictionary terms grouped by word count, singular-folded, so the scan can
    try longest first and a plural matches its singular."""
    by_len: dict[int, set[str]] = defaultdict(set)
    for t in terms:
        folded = norm(t)
        n = len(folded.split())
        if n:
            by_len[n].add(folded)
    return by_len, max(by_len, default=1)


def index_named_terms(terms) -> tuple[dict[int, dict[str, str]], int]:
    """Normalised match key → stored term, grouped for longest-first matching."""
    by_len: dict[int, dict[str, str]] = defaultdict(dict)
    for term in sorted(set(terms), key=lambda t: (len(str(t).split()), len(str(t))),
                       reverse=True):
        key = norm(str(term).lower())
        n = len(key.split())
        if n:
            name = str(term).lower()
            if key not in by_len[n] or name == key:
                by_len[n][key] = name
    return by_len, max(by_len, default=1)


def match_all(line: str, by_len: dict[int, dict[str, str]], longest: int,
              drop_words: set[str] | None = None) -> tuple[list[str], list[str]]:
    """Every longest non-overlapping dictionary match plus unmatched residue.

    A stored string may contain a whole ingredient block. Matching therefore
    continues after every hit; residue is audit output and never invalidates a
    match.
    """
    toks = tokenise(line)
    if not toks:
        return [], []
    labels = _labels(toks, drop_words)
    matched: set[int] = set()
    hits: list[str] = []
    for run in _runs(toks):
        pos = 0
        while pos < len(run):
            hit_len = 0
            hit_name = ""
            for ln in range(min(longest, len(run) - pos), 0, -1):
                phrase = norm(" ".join(toks[run[pos + k]][0] for k in range(ln)))
                name = by_len.get(ln, {}).get(phrase)
                if name:
                    hit_len, hit_name = ln, name
                    break
            if hit_len:
                hits.append(hit_name)
                matched.update(run[pos:pos + hit_len])
                pos += hit_len
            else:
                pos += 1
    residue = [word for i, (word, _) in enumerate(toks)
               if i not in matched and labels[i] == "res"]
    return hits, residue


def matchable_terms(terms, drop_words: set[str] | None = None) -> set[str]:
    """Terms containing food residue, excluding units, stops and line drops."""
    return {str(term) for term in terms
            if any(label == "res"
                   for label in _labels(tokenise(str(term)), drop_words))}


def tokenise(line: str) -> list[tuple[str, bool]]:
    """(token, breaks_a_span). A separator is kept as a break marker, not a token.

    `/` and parentheses do not break a span (PO 25-AUG): `pudina/mint leaves`
    and `bay (leaves)` stay one run so approved compounds still match.
    """
    out: list[tuple[str, bool]] = []
    brk = False
    line = line.lower().replace("\u2019", "'").replace("\u2018", "'")
    for piece in re.split(r"(\s+)", line):
        if not piece.strip():
            continue
        if SEP.fullmatch(piece.strip()):
            brk = True
            continue
        tail = PAREN.sub(" ", piece.strip())  # keep words inside (…); no break
        trail = False
        while tail and SEP.match(tail[:1]):
            brk, tail = True, tail[1:]
        while tail and SEP.match(tail[-1:]):
            trail, tail = True, tail[:-1]
        # Hyphen and slash split into words but do not break the span.
        parts = JOIN_SPLIT.split(tail) if tail else [tail]
        for part in parts:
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


def _labels(toks: list[tuple[str, bool]],
             drop_words: set[str] | None = None) -> list[str]:
    words = drop_words
    if words is None:
        words, _, _ = load_drop_sets()
    out: list[str] = []
    for w, _ in toks:
        drop = (w in s2.STOP or w in words or fold(w) in words
                or len(w) < 3 or s2.PREP.fullmatch(w))
        out.append("drop" if drop else "res")
    return out


def _runs(toks: list[tuple[str, bool]]) -> list[list[int]]:
    """Index groups between separator breaks."""
    run: list[int] = []
    groups: list[list[int]] = []
    for j, (_, brk) in enumerate(toks):
        if brk and run:
            groups.append(run)
            run = []
        run.append(j)
    if run:
        groups.append(run)
    return groups


def _drop_leading_brand(toks, labels, run: list[int]) -> None:
    """Mark leading brand-prefix tokens as drop so residual food can match."""
    words = [toks[i][0] for i in run]
    for bp in sorted(BRAND_PREFIXES, key=len, reverse=True):
        bpw = bp.split()
        if len(words) >= len(bpw) and words[:len(bpw)] == list(bpw):
            for k in range(len(bpw)):
                labels[run[k]] = "drop"
            return


def _mark_prep_modifiers(toks, labels, run: list[int]) -> None:
    """Mark prep/brand/product tokens as drop before dictionary matching."""
    strip = PREP_STRIP | PACKAGING
    for i in run:
        w = toks[i][0]
        if w in strip or fold(w) in strip:
            labels[i] = "drop"


def _incomplete_prefix(span: str, approved_norm: set[str] | None) -> bool:
    """Span is a strict prefix of an approved phrase (e.g. bird's eye / bird's eye chili)."""
    if not approved_norm:
        return False
    parts = norm(span).split()
    if not parts:
        return False
    n = len(parts)
    for an in approved_norm:
        ap = an.split()
        if len(ap) > n and ap[:n] == parts:
            return True
    return False


def _orphan_fragment(span: str, approved_norm: set[str] | None) -> bool:
    """Single word that only appears inside a longer approved phrase (e.g. thighs / chicken thighs)."""
    if not approved_norm:
        return False
    parts = norm(span).split()
    if len(parts) != 1:
        return False
    w = parts[0]
    if w in approved_norm:
        return False
    for an in approved_norm:
        ap = an.split()
        if len(ap) > 1 and w in ap:
            return True
    return False


def _match_run(toks, labels, run: list[int], by_len: dict[int, set[str]],
               longest: int) -> list[bool]:
    n = len(run)
    matched = [False] * n
    pos = 0
    while pos < n:
        gi = run[pos]
        if labels[gi] == "drop":
            pos += 1
            continue
        hit = 0
        for ln in range(min(longest, n - pos), 0, -1):
            if any(toks[run[pos + k]][1] for k in range(1, ln)):
                continue
            phrase = norm(" ".join(toks[run[pos + k]][0] for k in range(ln)))
            if phrase in by_len.get(ln, ()):
                hit = ln
                break
        if hit:
            for k in range(hit):
                matched[pos + k] = True
            pos += hit
        else:
            pos += 1
    return matched


def _flush_span(toks, labels, idxs: list[int], out: list[str],
                drop_words: set[str], drop_phrases: set[str],
                method_opens: set[str],
                approved_norm: set[str] | None = None) -> None:
    if not idxs or not any(labels[k] == "res" for k in idxs) or len(idxs) > MAX_SPAN:
        return
    words = [toks[k][0] for k in idxs]
    if words[0] in method_opens:
        return
    if all(w in drop_words for w in words):
        return
    joined = " ".join(words)
    if joined in drop_phrases or norm(joined) in drop_phrases:
        return
    if joined.replace(" ", "-") in drop_phrases:
        return
    if len(words) == 1 and joined in INCOMPLETE_FRAGMENT:
        return
    if any(w in LOREM for w in words):
        return
    if len(words) == 1 and (joined in COMPOUND_PREFIX or joined in PREP_MODIFIERS):
        return
    if approved_norm is not None:
        if norm(joined) in approved_norm:
            return
        if _incomplete_prefix(joined, approved_norm):
            return
    # Brand + known food → not a new recipe-ingredient
    residual = joined
    for bp in sorted(BRAND_PREFIXES, key=len, reverse=True):
        if residual.startswith(bp + " ") or residual == bp:
            residual = residual[len(bp):].strip()
            break
    if residual != joined and approved_norm is not None:
        if not residual or norm(residual) in approved_norm:
            return
    if residual != joined:
        words = residual.split()
        joined = residual
        if not words or all(w in drop_words for w in words):
            return
    # Strip leading/trailing prep modifiers before proposing (not COMPOUND_PREFIX).
    strip = PREP_STRIP | PACKAGING
    while words and (words[0] in strip or words[0] in drop_words
                     or fold(words[0]) in drop_words):
        words = words[1:]
    while words and (words[-1] in strip or words[-1] in drop_words
                     or fold(words[-1]) in drop_words):
        words = words[:-1]
    if not words:
        return
    joined = " ".join(words)
    if approved_norm is not None:
        if norm(joined) in approved_norm:
            return
        if _incomplete_prefix(joined, approved_norm):
            return
    if len(words) == 1 and (joined in COMPOUND_PREFIX or joined in PREP_MODIFIERS
                            or joined in INCOMPLETE_FRAGMENT):
        return
    if _orphan_fragment(joined, approved_norm):
        return
    out.append(joined)


def scan(line: str, by_len: dict[int, set[str]], longest: int,
         drop_words: set[str] | None = None,
         drop_phrases: set[str] | None = None,
         method_opens: set[str] | None = None,
         approved_norm: set[str] | None = None) -> list[str]:
    """Leftover food spans on one ingredient line.

    Longest dictionary phrase wins at each position (greedy, left to right).
    Once a run contains an approved food phrase, adjacent modifiers are
    ignored: `root ginger` is covered by approved `ginger`. Only a run with no
    approved phrase is proposed for PO review (PO 25-AUG).
    """
    toks = tokenise(line)
    if not toks:
        return []
    if drop_words is None:
        drop_words, drop_phrases, method_opens = load_drop_sets()
    elif drop_phrases is None or method_opens is None:
        dw, dp, mo = load_drop_sets()
        drop_phrases = drop_phrases if drop_phrases is not None else dp
        method_opens = method_opens if method_opens is not None else mo
    if approved_norm is None:
        approved_norm = set()
        for phrases in by_len.values():
            approved_norm.update(phrases)
    labels = _labels(toks, drop_words)
    out: list[str] = []

    for run in _runs(toks):
        _drop_leading_brand(toks, labels, run)
        _mark_prep_modifiers(toks, labels, run)
        matched = _match_run(toks, labels, run, by_len, longest)

        # Slash/paren alias before a multi-word match (e.g. pudina/mint leaves).
        n = len(run)
        for local in range(n):
            if matched[local] or labels[run[local]] != "res":
                continue
            nxt = local + 1
            if nxt >= n or not matched[nxt]:
                continue
            end = nxt
            while end < n and matched[end]:
                end += 1
            if end - nxt >= 2:
                matched[local] = True

        # Known food in this run: modifiers do not create a new food phrase.
        if any(matched):
            continue

        pending: list[int] = []
        for local, gi in enumerate(run):
            if labels[gi] == "res" and not matched[local]:
                pending.append(gi)
            elif pending:
                _flush_span(toks, labels, pending, out,
                            drop_words, drop_phrases, method_opens, approved_norm)
                pending = []
        if pending:
            _flush_span(toks, labels, pending, out,
                        drop_words, drop_phrases, method_opens, approved_norm)

    return out


def load_terms_file(path) -> set[str]:
    """One food name per line. Comments start with #. Not the DB dictionary."""
    out: set[str] = set()
    for raw in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        term = " ".join(raw.split()).lower()
        if not term or term.startswith("#"):
            continue
        out.add(term)
    return out


def coverage(db_path, terms_path=None) -> dict:
    """How many stored ingredient lines contain an approved food match.

    Default term set: approved rows in recipes.db.
    With --terms FILE: that file only (does not read or write the dictionary).
    Residue is counted separately and never invalidates a match.
    """
    conn = connect(db_path)
    drop_words, _, _ = load_drop_sets(conn)
    if terms_path:
        terms = load_terms_file(terms_path)
        label = pathlib.Path(terms_path).name
    else:
        terms = approved_recipe_ingredients(conn)
        terms.update(r[0] for r in conn.execute(
            "SELECT ingredient FROM ingredients WHERE status='approved'"))
        label = "ingredients + recipe_ingredients approved"
    terms = matchable_terms(terms, drop_words)
    by_len, longest = index_named_terms(terms)
    rows = conn.execute(
        "SELECT url, domain, ingredients, language FROM recipe").fetchall()
    conn.close()
    lines = with_match = occurrences = 0
    residue_counts: Counter = Counter()
    for url, dom, blob, lang in rows:
        for line in _raws(blob):
            lines += 1
            hits, residue = match_all(line, by_len, longest, drop_words)
            if hits:
                with_match += 1
                occurrences += len(hits)
            residue_counts.update(residue)
    pct = 100.0 * with_match / max(lines, 1)
    result = {"terms_source": label, "terms": len(terms), "lines": lines,
              "with_match": with_match, "pct": round(pct, 1),
              "without_match": lines - with_match,
              "matched_occurrences": occurrences,
              "distinct_residue_words": len(residue_counts)}
    print(f"coverage [{label}]: {result['with_match']:,} of {result['lines']:,}"
          f" lines contain a match — {result['pct']}%;"
          f" occurrences={result['matched_occurrences']:,};"
          f" terms={result['terms']:,}; distinct residue words="
          f"{result['distinct_residue_words']:,}", flush=True)
    if terms_path and residue_counts:
        print("  top residue words:", flush=True)
        for span, n in residue_counts.most_common(25):
            print(f"    {n:4}  {span}", flush=True)
    return result


def propose_against_terms(db_path, terms_path, review_path) -> dict:
    """Like propose, but the term set is an external file — DB untouched."""
    terms = load_terms_file(terms_path)
    drop_words, drop_phrases, method_opens = load_drop_sets()
    by_len, longest = index_terms(terms)
    conn = connect(db_path)
    counts: Counter = Counter()
    domains: dict[str, set] = defaultdict(set)
    skipped_non_en = 0
    rows = conn.execute(
        "SELECT url, domain, ingredients, language FROM recipe").fetchall()
    conn.close()
    for url, dom, blob, lang in rows:
        lang = (lang or "und").split("-")[0].split("_")[0].lower()[:5] or "und"
        if lang not in ("en", "und"):
            skipped_non_en += 1
            continue
        for line in _raws(blob):
            for span in set(scan(line, by_len, longest,
                                drop_words, drop_phrases, method_opens)):
                counts[span] += 1
                domains[span].add(dom)

    base = pathlib.Path(review_path)
    stem = base_stem(base)
    path = base.with_name(
        f"{stem}-external-{datetime.now().strftime('%d%m%Y-%H%M')}{base.suffix}")
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REVIEW_COLS)
        w.writeheader()
        for span, n in counts.most_common():
            w.writerow({"id": "", "ingredient": span, "lang": "en",
                        "count_appearances": n,
                        "example_domains": json.dumps(sorted(domains[span])[:10]),
                        "decision": "", "notes": ""})
    result = {"terms_file": str(terms_path), "terms": len(terms),
              "recipes_read": len(rows), "skipped_non_en": skipped_non_en,
              "distinct_spans": len(counts), "review": path.name}
    print(f"propose-external: {result}", flush=True)
    return result


def _raws(blob) -> list[str]:
    try:
        items = json.loads(blob or "[]")
    except ValueError:
        return []
    out = []
    for it in items:
        text = it.get("raw") or it.get("phrase") or "" if isinstance(it, dict) else str(it)
        line = " ".join(text.split())
        if line:
            out.append(line)
    return out


def relabel_recipes(conn) -> dict:
    """Write B.4c language onto every stored recipe. Does not copy html lang."""
    words_by_lang = load_all_recipe_words()
    en_words = english_slug_words(words_by_lang)
    counts: Counter = Counter()
    rows = conn.execute("SELECT url, ingredients FROM recipe").fetchall()
    for url, blob in rows:
        lang, src = resolve(url, _raws(blob), en_words, words_by_lang)
        conn.execute("UPDATE recipe SET language=?, language_source=? WHERE url=?",
                     (lang, src, url))
        counts[src] += 1
        counts[f"lang:{lang}"] += 1
    conn.commit()
    print(f"  relabelled {len(rows):,} recipes — {dict(counts)}", flush=True)
    return dict(counts)


def propose(db_path, review_path) -> dict:
    conn = connect(db_path)
    load_drop_sets(conn)
    conn.execute("DELETE FROM recipe_ingredients WHERE status='proposed'")
    conn.commit()
    relabelled = relabel_recipes(conn)

    approved = approved_recipe_ingredients(conn)
    settled = decided_recipe_ingredients(conn)
    drop_words, drop_phrases, method_opens = load_drop_sets(conn)
    by_len, longest = index_terms(approved)
    approved_norm = {norm(t) for t in approved}
    today = date.today().isoformat()

    counts: Counter = Counter()
    domains: dict[tuple[str, str], set] = defaultdict(set)
    skipped_non_en = 0
    rows = conn.execute(
        "SELECT url, domain, ingredients, language FROM recipe").fetchall()
    for url, dom, blob, lang in rows:
        lang = (lang or "und").split("-")[0].split("_")[0].lower()[:5] or "und"
        if lang not in ("en", "und"):
            skipped_non_en += 1
            continue
        for line in _raws(blob):
            for span in set(scan(line, by_len, longest,
                                drop_words, drop_phrases, method_opens,
                                approved_norm)):
                if span in settled:
                    continue
                counts[(span, lang)] += 1
                domains[(span, lang)].add(dom)

    added = 0
    for (term, lang), n in counts.items():
        cur = conn.execute(
            "INSERT INTO recipe_ingredients(id, recipe_ingredient, lang, status,"
            " count_appearances, example_domains, date_added) VALUES (?,?,?,"
            " 'proposed', ?, ?, ?) ON CONFLICT(recipe_ingredient, lang) DO UPDATE SET"
            " count_appearances=excluded.count_appearances,"
            " example_domains=excluded.example_domains"
            " WHERE recipe_ingredients.status='proposed'",
            (rgd_id(), term, lang, n,
             json.dumps(sorted(domains[(term, lang)])[:10]), today))
        added += cur.rowcount
    conn.commit()
    n_prop = refresh_review(conn, review_path)
    conn.close()
    result = {"recipes_read": len(rows), "skipped_non_en": skipped_non_en,
              "terms_touched": added, "in_review_file": n_prop,
              **{f"src_{k}": v for k, v in relabelled.items() if not str(k).startswith("lang:")}}
    print(f"propose: {result}", flush=True)
    return result


STAMP = re.compile(r"-\d{8}-\d{4}$")


def base_stem(path) -> str:
    """`ingredient-review-19082026-1241` -> `ingredient-review`. Only a trailing
    timestamp is stripped, never a hyphen inside the name itself."""
    return STAMP.sub("", pathlib.Path(path).stem)


def newest_review(review_path) -> pathlib.Path | None:
    """The most recent review file, so a run reads the PO's latest marks even
    though every write lands under its own timestamp."""
    path = pathlib.Path(review_path)
    stem = base_stem(path)
    found = sorted(path.parent.glob(f"{stem}-*{path.suffix}"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    if path.exists():
        found.append(path)
        found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found[0] if found else None


def refresh_review(conn, review_path) -> int:
    """Write the review CSV under this run's timestamp.

    Only live `proposed` rows are written. Notes on the same term carry forward.
    Prior garbage that is no longer proposed does not reappear (PO 25-AUG).
    """
    src = newest_review(review_path)
    base = pathlib.Path(review_path)
    stem = base_stem(base)
    path = ensure_parent(
        base.with_name(f"{stem}-{datetime.now().strftime('%d%m%Y-%H%M')}{base.suffix}"))
    kept: dict[str, dict] = {}
    if src and src.exists():
        with src.open(newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                key = (r.get("ingredient") or "").strip().lower()
                if key and not (r.get("decision") or "").strip():
                    kept[key] = r

    live = conn.execute(
        "SELECT id, recipe_ingredient, lang, count_appearances, example_domains"
        " FROM recipe_ingredients WHERE status='proposed'"
        " ORDER BY count_appearances DESC").fetchall()

    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REVIEW_COLS)
        w.writeheader()
        for i, ing, lang, cnt, doms in live:
            old = kept.get(ing, {})
            w.writerow({"id": i, "ingredient": ing, "lang": lang,
                        "count_appearances": cnt or 0, "example_domains": doms or "[]",
                        "decision": "", "notes": old.get("notes", "")})
    print(f"  review written -> {path.name}"
          + (f" (notes from {src.name})" if src else ""), flush=True)
    return len(live)


# ---- notes -----------------------------------------------------------------

# The PO writes corrections as prose: `Ingredient is "olive oil"`, `Use "chives"
# "ginger" "soy sauce"`, `OK but language is it`. Quoted terms are the correction.
NOTE_TERM = re.compile(r'[“"“]([^”"”]{2,60})[”"”]')
NOTE_LANG = re.compile(r"language is ([a-z]{2})\b", re.I)


def note_corrections(review_path, conn) -> tuple[list, list, list]:
    """Read the PO's notes and return (approve, reject, unclear).

    A note naming quoted terms means: those terms are the ingredient, the row's
    own span is not. A note naming a language re-langs the row. A note with
    neither is left for the PO — it is never guessed at.
    """
    path = resolve_review_path(review_path)
    approve: list[tuple[str, str, str]] = []      # (term, lang, why)
    reject: list[tuple[str, str]] = []            # (span, why)
    unclear: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    with path.open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            span = (r.get("ingredient") or "").strip().lower()
            note = (r.get("notes") or "").strip()
            if not span or not note:
                continue
            lang_hit = NOTE_LANG.search(note)
            if lang_hit:
                key = (span, lang_hit.group(1).lower())
                if key not in seen:
                    seen.add(key)
                    approve.append((span, lang_hit.group(1).lower(), note))
                continue
            terms = [" ".join(t.split()).lower() for t in NOTE_TERM.findall(note)]
            if not terms:
                unclear.append((span, note))
                continue
            for t in terms:
                if (t, "en") not in seen:
                    seen.add((t, "en"))
                    approve.append((t, "en", note))
            reject.append((span, note))
    return approve, reject, unclear


def show_notes(review_path, db_path) -> dict:
    """Print what the notes say, change nothing. The PO reads this before any write."""
    conn = connect(db_path)
    approve, reject, unclear = note_corrections(review_path, conn)
    status = {r[0]: r[1] for r in conn.execute(
        "SELECT recipe_ingredient, status FROM recipe_ingredients")}
    conn.close()
    fresh = [(t, lg) for t, lg, _ in approve if status.get(t) != "approved"]
    print(f"\nfrom notes — {len(fresh)} terms to approve:")
    for t, lg in fresh:
        print(f"    {t}" + (f"   [{lg}]" if lg != "en" else ""))
    print(f"\n  {len(reject)} spans to reject (the corrected term stays approved):")
    for s, _ in reject[:8]:
        print(f"    {s}")
    if len(reject) > 8:
        print(f"    … and {len(reject) - 8} more")
    print(f"\n  {len(unclear)} notes name no replacement — left untouched:")
    for s, n in unclear:
        print(f"    {s:<24} {n}")
    print("\n  nothing written. re-run with --apply-notes to write.", flush=True)
    return {"to_approve": len(fresh), "to_reject": len(reject), "unclear": len(unclear)}


def apply_notes(review_path, db_path) -> dict:
    conn = connect(db_path)
    approve, reject, _ = note_corrections(review_path, conn)
    today = date.today().isoformat()
    for term, lang, why in approve:
        _insert_recipe_ingredient(
            conn, term, lang, "approved", today, f"PO note: {why}")
        if lang != "en":
            conn.execute(
                "UPDATE recipe_ingredients SET status='rejected', decided_at=?,"
                " notes=? WHERE recipe_ingredient=? AND lang='en'"
                " AND status='proposed'",
                (today, f"re-langed to '{lang}'", term))
    for span, why in reject:
        conn.execute(
            "UPDATE recipe_ingredients SET status='rejected', decided_at=?, notes=?"
            " WHERE recipe_ingredient=? AND status!='approved'",
            (today, f"PO note: {why}", span))
    conn.commit()
    counts = dict(conn.execute(
        "SELECT status, COUNT(*) FROM recipe_ingredients GROUP BY status"))
    conn.close()
    result = {"approved_from_notes": len(approve), "rejected_from_notes": len(reject),
              **{f"total_{k}": v for k, v in counts.items()}}
    print(f"apply-notes: {result}", flush=True)
    return result


# ---- apply -----------------------------------------------------------------

def resolve_review_path(review_path) -> pathlib.Path:
    """Use the given file if it exists; else the newest same-stem file in that dir."""
    path = pathlib.Path(review_path)
    if path.exists():
        return path
    newest = newest_review(review_path)
    if newest is None or not newest.exists():
        raise SystemExit(f"no review file at {path} — run `propose` first")
    return newest


def apply(db_path, review_path) -> dict:
    path = resolve_review_path(review_path)
    conn = connect(db_path)
    today = date.today().isoformat()

    ok = rej = bad = edited = 0
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            mark = (r.get("decision") or "").strip().lower()
            term = (r.get("ingredient") or "").strip().lower()
            if not term or not mark:
                continue
            if mark not in (OK, NO):
                bad += 1
                print(f"  ignored '{mark}' on {term} — use '{OK}' or '{NO}'", flush=True)
                continue
            status = "approved" if mark == OK else "rejected"
            note = (r.get("notes") or "").strip()
            row_id = (r.get("id") or "").strip()
            was = conn.execute(
                "SELECT recipe_ingredient FROM recipe_ingredients WHERE id=?",
                (row_id,)).fetchone()
            if was and was[0] != term:
                edited += 1
                conn.execute(
                    "UPDATE recipe_ingredients SET status='rejected', decided_at=?,"
                    " notes=? WHERE id=?",
                    (today, f"corrected to '{term}'", row_id))
                conn.execute(
                    "INSERT INTO recipe_ingredients(id, recipe_ingredient, lang,"
                    " status, count_appearances, example_domains, date_added,"
                    " decided_at, notes) VALUES (?,?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(recipe_ingredient, lang) DO UPDATE SET"
                    " status=excluded.status, decided_at=excluded.decided_at,"
                    " notes=excluded.notes",
                    (rgd_id(), term, (r.get("lang") or "en").strip(), status,
                     r.get("count_appearances") or 0, r.get("example_domains") or "[]",
                     today, today, note))
            else:
                conn.execute(
                    "UPDATE recipe_ingredients SET status=?, decided_at=?, notes=?"
                    " WHERE recipe_ingredient=?", (status, today, note, term))
            ok += mark == OK
            rej += mark == NO
    conn.commit()
    left = refresh_review(conn, review_path)      # decided rows drop out here
    counts = dict(conn.execute(
        "SELECT status, COUNT(*) FROM recipe_ingredients GROUP BY status"))
    conn.close()
    # keys prefixed, or the dictionary totals below would clobber this run's counts
    result = {"marked_ok": ok, "marked_x": rej, "ignored": bad, "cells_edited": edited,
              "still_to_review": left,
              **{f"total_{k}": v for k, v in counts.items()}}
    print(f"apply: {result}", flush=True)
    return result


def add(db_path, terms_path, note="", *, table="recipe_ingredients") -> dict:
    """Insert approved terms. Default: recipe_ingredients. --ingredient → ingredients."""
    conn = connect(db_path)
    today = date.today().isoformat()
    added = 0
    for raw in pathlib.Path(terms_path).read_text(encoding="utf-8").splitlines():
        term = " ".join(raw.split()).lower()
        if not term or term.startswith("#"):
            continue
        if table == "ingredients":
            added += _insert_ingredient(conn, term, "en", today, note)
        else:
            added += _insert_recipe_ingredient(
                conn, term, "en", "approved", today, note)
    conn.commit()
    if table == "ingredients":
        n = conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
    else:
        n = conn.execute(
            "SELECT COUNT(*) FROM recipe_ingredients WHERE status='approved'"
        ).fetchone()[0]
    conn.close()
    result = {"table": table, "added_or_promoted": added, "approved_total": n}
    print(f"add: {result}", flush=True)
    return result


NOISE_RE = re.compile(
    r"\b(pan|oven|disabled|mode|preheat|greasing|replace|similar|option|remaining|"
    r"inch|cubes|cut into|at least|if desired|to serve|for serving|optional)\b", re.I)
BULK_METHOD = set("""preheat greasing replace similar option remaining firmly cooled sprinkling
hand least shelled bit super warm inch disabled mode want info gathering both moons based
free fodmap guayusa julienned torn over mixture fine boiling depending favorite drumsticks
seeds removed bite strips sub side around non plant grain stem prepared all low block
frying dice prefer similar products cut into at least if desired to serve for serving
optional topping remaining ingredients greasing pan preheat oven click here read more
posted filed under related also like copyright privacy contact about step steps tips tip
equipment scale size degrees fahrenheit celsius oven heat temperature time easy level
brand buy makes adjust depending blog society cooking left overnight fridge tablets
coating accumsan porttitor elementum""".split())


def bulk_propose(db_path, review_path=None, out_dir=None) -> dict:
    """Classify review spans into bulk-add files for PO approval. Does not write DB."""
    review_path = review_path or str(DEFAULT_REVIEW)
    src = newest_review(review_path) or pathlib.Path(review_path)
    if not src.exists():
        raise SystemExit("no review file — run `propose` first")
    rows = list(csv.DictReader(src.open(newline="", encoding="utf-8-sig")))
    out_dir = pathlib.Path(out_dir or ROOT / "input" / "food-lists")
    out_dir.mkdir(parents=True, exist_ok=True)
    ext_norm = {norm(t) for t in load_terms_file(RECIPE_INGREDIENT_SEED)}

    conn = connect(db_path)
    ings = {r[0] for r in conn.execute(
        "SELECT ingredient FROM ingredients WHERE status='approved'")}
    ing_words = set()
    for i in ings:
        ing_words.update(i.split())
    ri = approved_recipe_ingredients(conn)
    ri_norm = {norm(t) for t in ri}
    dw, dp, mo = load_drop_sets(conn)

    line_drop_cands: list[tuple[str, int]] = []
    ri_add_cands: list[tuple[str, int, str]] = []
    po_review: list[tuple[str, int]] = []

    for r in rows:
        s = (r.get("ingredient") or "").strip().lower()
        if not s:
            continue
        n = norm(s)
        cnt = int(r.get("count_appearances") or 0)
        if n in ri_norm:
            continue
        words = s.split()
        if (s in BULK_METHOD or any(w in BULK_METHOD for w in words)
                or NOISE_RE.search(s)):
            line_drop_cands.append((s, cnt))
        elif n in ext_norm:
            ri_add_cands.append((s, cnt, "external"))
        elif len(words) >= 2 and any(w in ing_words for w in words):
            ri_add_cands.append((s, cnt, "compound"))
        elif len(words) == 1 and s in ings:
            ri_add_cands.append((s, cnt, "ingredient"))
        elif len(words) >= 2:
            ri_add_cands.append((s, cnt, "multiword"))
        else:
            po_review.append((s, cnt))

    add_terms = {s for s, _, _ in ri_add_cands}
    by_len, longest = index_terms(ri | add_terms)
    sim_drops = set(dw)
    for s, _ in line_drop_cands:
        sim_drops.add(s)
        sim_drops.add(norm(s))

    lines = covered = 0
    for (blob,) in conn.execute(
            "SELECT ingredients FROM recipe WHERE language IN ('en','und')"):
        for line in _raws(blob):
            lines += 1
            if not scan(line, by_len, longest, sim_drops, dp, mo):
                covered += 1
    sim_pct = round(100.0 * covered / max(lines, 1), 1)
    conn.close()

    stamp = datetime.now().strftime("%d%m%Y")
    ri_path = out_dir / f"proposed-recipe-ingredient-add-{stamp}.txt"
    drop_path = out_dir / f"proposed-line-drop-add-{stamp}.txt"
    po_path = out_dir / f"proposed-po-review-{stamp}.txt"
    report = ensure_parent(INGREDIENT_REVIEW_DIR / f"bulk-add-proposal-{stamp}.md")

    with ri_path.open("w", encoding="utf-8") as fh:
        fh.write("# Approve → add --terms this file (recipe_ingredients)\n")
        fh.write(f"# {len(ri_add_cands)} terms · est. coverage: {sim_pct}%\n\n")
        for s, _, _ in sorted(ri_add_cands, key=lambda x: -x[1]):
            fh.write(s + "\n")

    with drop_path.open("w", encoding="utf-8") as fh:
        fh.write("# Approve → apply-drops --terms this file\n\n")
        for s, _ in sorted(line_drop_cands, key=lambda x: -x[1]):
            fh.write(s + "\n")

    with po_path.open("w", encoding="utf-8") as fh:
        fh.write("# Ambiguous — PO ok vs x in review CSV\n\n")
        for s, c in sorted(po_review, key=lambda x: -x[1]):
            fh.write(f"# {c} appearances\n{s}\n\n")

    report.write_text(
        f"# Bulk add proposal — {stamp}\n\n"
        f"Source: `{src.name}` ({len(rows)} review rows)\n\n"
        f"| Batch | File | Count | After PO ok |\n|---|---|---:|---|\n"
        f"| recipe_ingredients | `{ri_path.name}` | {len(ri_add_cands)} | "
        f"`add --terms {ri_path.name}` |\n"
        f"| line_drops | `{drop_path.name}` | {len(line_drop_cands)} | "
        f"`apply-drops --terms {drop_path.name}` |\n"
        f"| ambiguous | `{po_path.name}` | {len(po_review)} | review CSV |\n\n"
        f"Est. coverage if recipe_ingredient batch approved: **{sim_pct}%** "
        f"({covered:,}/{lines:,} en/und lines).\n\n"
        f"Old ~90% used single-word app-ingredient matching. "
        f"`recipe_ingredients` phrase matching is the honest metric.\n",
        encoding="utf-8")

    result = {"review": src.name, "recipe_ingredient_adds": len(ri_add_cands),
              "line_drop_adds": len(line_drop_cands), "po_review": len(po_review),
              "est_coverage_pct": sim_pct, "report": str(report)}
    print(f"bulk-propose: {result}", flush=True)
    return result


def apply_drops(db_path, terms_path, note="") -> dict:
    conn = connect(db_path)
    today = date.today().isoformat()
    n = 0
    for raw in pathlib.Path(terms_path).read_text(encoding="utf-8").splitlines():
        term = " ".join(raw.split()).lower()
        if not term or term.startswith("#"):
            continue
        n += _insert_line_drop(conn, term, "method", today)
    conn.commit()
    reset_drop_cache()
    total = conn.execute("SELECT COUNT(*) FROM line_drops").fetchone()[0]
    conn.close()
    result = {"inserted": n, "line_drops_total": total}
    print(f"apply-drops: {result}", flush=True)
    return result


def reject(db_path, terms_path, note="") -> dict:
    """Mark recipe_ingredients rejected."""
    conn = connect(db_path)
    today = date.today().isoformat()
    n = 0
    for raw in pathlib.Path(terms_path).read_text(encoding="utf-8").splitlines():
        term = " ".join(raw.split()).lower()
        if not term or term.startswith("#"):
            continue
        n += _insert_recipe_ingredient(conn, term, "en", "rejected", today, note)
    conn.commit()
    conn.close()
    result = {"rejected_or_updated": n}
    print(f"reject: {result}", flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command",
                    choices=["init", "migrate", "add", "reject", "propose", "apply",
                             "notes", "coverage", "bulk-propose", "apply-drops"])
    ap.add_argument("--apply-notes", action="store_true",
                    help="notes: write the corrections instead of only printing them")
    ap.add_argument("--db", default=None)
    ap.add_argument("--csv", default=None)
    ap.add_argument("--review", default=None)
    ap.add_argument("--ingredient", action="store_true",
                    help="add: write to ingredients (app list) not recipe_ingredients")
    ap.add_argument("--terms", default=None,
                    help="add/reject: terms to write. coverage/propose: external file")
    ap.add_argument("--note", default="", help="add/reject: provenance note")
    args = ap.parse_args()
    db = args.db or str(ROOT / "state" / "recipes.db")
    seed = args.csv or str(INGREDIENTS_MASTER)
    review = args.review or str(DEFAULT_REVIEW)

    if args.command == "init":
        init(db, seed)
    elif args.command == "migrate":
        migrate(db)
    elif args.command == "add":
        if not args.terms:
            raise SystemExit("add needs --terms <file>")
        add(db, args.terms, args.note,
            table="ingredients" if args.ingredient else "recipe_ingredients")
    elif args.command == "reject":
        if not args.terms:
            raise SystemExit("reject needs --terms <file>")
        reject(db, args.terms, args.note)
    elif args.command == "coverage":
        coverage(db, args.terms)
    elif args.command == "bulk-propose":
        bulk_propose(db, args.review)
    elif args.command == "apply-drops":
        if not args.terms:
            raise SystemExit("apply-drops needs --terms <file>")
        apply_drops(db, args.terms, args.note)
    elif args.command == "notes":
        (apply_notes if args.apply_notes else show_notes)(review, db)
    elif args.command == "propose":
        if args.terms:
            propose_against_terms(db, args.terms, review)
        else:
            propose(db, review)
    else:
        apply(db, review)


if __name__ == "__main__":
    main()
