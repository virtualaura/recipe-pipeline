"""Recipe-content signals (B20) — does a page actually contain a food recipe?

The qualifier's structural signal admits `/recipes/` directories that are not
food recipes (code-recipe docs like add-to-calendar-pro). A real recipe page
carries an ingredient list. This module detects that directly:

- `ingredient` substring (localised) — the primary gate;
- an ingredient-measurement pattern ("200 g", "2 cups") — recorded alongside
  for the a-vs-b comparison (P-10), not gating.

Shared by the B20 pass, and later by B9 / load_batch via the column it sets.
"""

from __future__ import annotations

import gzip
import json
import pathlib
import re

# "ingredient list" in many scripts. Latin substrings cover several languages at
# once ("ingredient" matches es/it/pt ingrediente(s)/ingredienti). Non-Latin words
# and a few English synonyms are added because the plain "ingredient" check missed
# real CJK / other-script recipes (20-JUL sample: Japanese 材料 alone was 100+).
_INGREDIENT_TERMS = [
    r"ingredient",              # en; also es/it/pt ingrediente(s)/ingredienti
    r"ingr[ée]dient",           # fr ingrédient
    r"zutaten",                 # de
    r"ingredi[eë]nt",           # nl ingrediënt
    r"sk[lł]adnik",             # pl składnik
    r"ингредиент",              # ru
    r"ingrediens",              # sv/da/no
    r"aineso[st]|ainekset",     # fi
    r"malzeme",                 # tr
    r"συστατικ",                # el
    r"מרכיב",                    # he
    r"مكونات|مقادير",             # ar
    r"सामग्री",                    # hi
    r"材料|食材|配料|用料",         # ja / zh
    r"재료",                      # ko
    r"ส่วนผสม",                    # th
    r"nguy[êe]n li[êe]u",       # vi
    r"what you.?ll need|what you will need|you will need",  # en synonyms
]
_INGREDIENT = re.compile("|".join(_INGREDIENT_TERMS), re.IGNORECASE)

# A number followed by a cooking unit — an ingredient quantity.
_MEASUREMENT = re.compile(
    r"\b\d+([.,]\d+)?\s?"
    r"(g|kg|ml|l|cups?|tbsp|tsp|oz|lb|teaspoons?|tablespoons?|grams?|ounces?|pounds?)\b",
    re.IGNORECASE,
)


def page_has_ingredients(html: str) -> bool:
    return bool(_INGREDIENT.search(html or ""))


def page_has_measurements(html: str) -> bool:
    return bool(_MEASUREMENT.search(html or ""))


def scan_stored_html(path: str | pathlib.Path) -> tuple[int, int, int]:
    """Scan a domain's B15a jsonl.gz sample file. Returns
    (ingredient_pages, measurement_pages, total_pages)."""
    ing = meas = total = 0
    with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except (ValueError, TypeError):
                continue
            html = rec.get("html") or rec.get("content") or ""
            if not html:
                continue
            total += 1
            if page_has_ingredients(html):
                ing += 1
            if page_has_measurements(html):
                meas += 1
    return ing, meas, total
