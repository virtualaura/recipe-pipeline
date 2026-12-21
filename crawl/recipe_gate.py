"""B30 — capture-time recipe check.

`a6_fetch` used to stage every successful response, and `a7_upload` uploaded
whatever was staged, so recipe-ness was first judged at Phase 3 extract — after
the page had been fetched, compressed, stored, billed and given a `pages.db`
row. 493,732 stored pages route NOT RECIPE.

`is_recipe_html` answers the same question while the bytes are still in memory,
using the extractor's own tests so the two cannot disagree:

    1. JSON-LD `Recipe`            `phase3.s4_extract.jsonld_recipe`
    2. microdata `schema.org/Recipe`
    3. ingredient marker           `phase3.s2_food_match.has_ingredient_marker`
    4. same-host recipe links      `phase3.s4_extract.recipe_links`

Test 4 keeps listing pages. A listing carries no ingredients and fails 1-3, but
it holds the links the crawl follows to reach recipes; rejecting listings
starves the frontier.

The URL does not carry the answer — a recipe sits at `Recipe-Details.aspx?id=317`
with no words in the path at all — so nothing here reads the path.
"""

from __future__ import annotations

from lxml import html as lxml_html

from common.language_tiers import PRODUCTION_TIERS, tier_of
from phase3.recipe_lang import (
    PAGE_BODY_LANGUAGE_CONFIDENCE, _page_fasttext_prediction, classify_page_language,
    jsonld_recipe_text, page_body_chunks, page_body_text,
)
from phase3.s2_food_match import has_ingredient_marker
from phase3.s4_extract import jsonld_recipe, recipe_links

# Reasons are stored in `urls.last_error` on a reject and counted per domain in
# the dry-run report, so they are values, not prose.
KEEP_JSONLD = "recipe_jsonld"
KEEP_MICRODATA = "recipe_microdata"
KEEP_MARKER = "ingredient_marker"
KEEP_LINKS = "recipe_links"
DROP_NO_RECIPE = "no_recipe_content"
DROP_UNPARSEABLE = "unparseable_html"
DROP_LANGUAGE = "language_not_production"

MICRODATA_XPATH = (
    "//*[@itemtype]["
    "contains(translate(@itemtype,'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
    "'abcdefghijklmnopqrstuvwxyz'),'schema.org/recipe')]"
)


def is_recipe_html(html: str, url: str = "") -> tuple[bool, str]:
    """(keep, reason). Never raises: a gate fault must not end a fetch pass."""
    if not html or not html.strip():
        return False, DROP_UNPARSEABLE
    try:
        doc = lxml_html.fromstring(html)
    except Exception:
        return False, DROP_UNPARSEABLE

    try:
        if jsonld_recipe(doc):
            return True, KEEP_JSONLD
    except Exception:
        pass

    try:
        if doc.xpath(MICRODATA_XPATH):
            return True, KEEP_MICRODATA
    except Exception:
        pass

    try:
        if has_ingredient_marker(doc):
            return True, KEEP_MARKER
    except Exception:
        pass

    # Listings last: the first three tests are cheaper and settle recipe pages.
    try:
        if url and recipe_links(doc, url):
            return True, KEEP_LINKS
    except Exception:
        pass

    return False, DROP_NO_RECIPE


def resolve_gate_mode(*, no_gate=False, gate_dry_run=False, gate_enforce=False):
    """Default: enforce. `--no-gate` skips. `--gate-dry-run` counts and keeps.
    `--gate-enforce` is accepted and means the same as the default."""
    if no_gate:
        return False, False
    if gate_dry_run and not gate_enforce:
        return True, True
    return True, False


def page_language(html: str, url: str = "", predict=None) -> tuple[str | None, bool]:
    """(language, confident) for one page, by the extractor's own `classify_page_language`.

    `confident` is True only when the page's own text decided the language and a fastText
    sample of that text reached PAGE_BODY_LANGUAGE_CONFIDENCE. A language taken from the
    URL is never confident.
    """
    doc = lxml_html.fromstring(html)
    recipe_text = jsonld_recipe_text(jsonld_recipe(doc))
    body = page_body_text(doc)
    language, source = classify_page_language(url, recipe_text, body, predict)
    if source not in ("recipe_text", "page_text"):
        return language, False
    text = recipe_text if source == "recipe_text" else body
    detector = predict or _page_fasttext_prediction
    samples = [detector(chunk) for chunk in (page_body_chunks(text) or [text])]
    return language, any(label == language and probability >= PAGE_BODY_LANGUAGE_CONFIDENCE
                         for label, probability in samples)


def gate_verdict(html: str, url: str = "", predict=None) -> tuple[bool, str, str | None]:
    """(keep, reason, language). PO 4-NOV: capture the language of every readable page;
    a recipe page is kept in a tier 1 or tier 2 language (PRODUCTION_TIERS).

    A page is refused on language only when the language is confident. An undecided
    language, or a fault in the language check, keeps the page.
    """
    keep, reason = is_recipe_html(html, url)
    if reason == DROP_UNPARSEABLE:
        return keep, reason, None
    try:
        language, confident = page_language(html, url, predict)
    except Exception:
        return keep, reason, None
    if keep and confident and tier_of(language) not in PRODUCTION_TIERS:
        return False, DROP_LANGUAGE, language
    return keep, reason, language
