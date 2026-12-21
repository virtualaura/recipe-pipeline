"""S4 — extract a full recipe row per page, across all 19 P3-9 fields.

Carrier priority per field, from `reports/s2/s2-field-carriers.md`: JSON-LD Recipe,
then microdata, then meta, then class, then prose. The first carrier that yields
a value wins, and which one it was is recorded — a field filled from prose is
weaker evidence than one from JSON-LD.

Ingredients keep their raw line unchanged. `phrase`, `quantity` and `unit` are
**copied out**, never split off, so one query surface stays whole (D.4a, PO
18-AUG).

Two outputs: a CSV for the spreadsheet, and a Markdown card per recipe for reading.

CLI:
  python -m phase3.s4_extract --limit 200
"""

from __future__ import annotations

import argparse
import csv
import gzip
import html as htmllib
import json
import pathlib
import random
import re
from collections import Counter, defaultdict
from datetime import date, datetime
import sqlite3
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

LISTING_LINK_MIN = 5        # recipe-shaped links that make a no-ingredient page a listing
VALIDATION_LIVE = "live"  # URL was alive when HTML was captured; not extract-done

from lxml import html as lxml_html

from common.config import ROOT
from common.db import BUSY_TIMEOUT_MS
from common.report_paths import DEFAULT_REVIEW, S4, ensure_parent
from phase3.ingredient_dict import index_named_terms, match_all, matchable_terms
from phase3.s1_route_urls import RECIPE_TOKENS
from phase3.s2_food_match import (
    INGREDIENT_VALUE_PLACEHOLDER,
    has_ingredient_marker,
    ingredient_block,
    load_foods,
    placeholder_page,
)
from phase3.s2_phrases import phrase
from phase3.recipe_lang import (
    classify_page_language,
    english_slug_words,
    jsonld_recipe_text,
    page_body_text,
    ingredient_lang,
    load_all_recipe_words,
    page_language_predictions,
    resolve,
    revise_page_language,
)

# `image_srcset` dropped 18-AUG: Google, Meta and X all read one full-size image
# and resize it themselves. There is no thumbnail convention to extract.
FIELDS = ["recipe_name", "author_name", "site_name", "source", "image_url",
          "image_alt", "image_credit", "servings", "prep_time",
          "cook_time", "total_time", "recipe_cuisine", "recipe_category",
          "language", "date_published"]
# A heading qualifies when it *contains* the keyword, not only when it equals it:
# `Main Ingredients`, `Recipe Ingredients`, `Ingredients you need`, `Ingredients:`
# were all missed by an anchored match. Capped in length so a paragraph that
# happens to mention ingredients is not mistaken for a heading.
ING_HEAD = re.compile(
    r"^(?=.{0,100}$).*\b(ingredients?|ingr[ée]dients?|zutaten|ingredi[eë]nten|"
    r"ingredienti|ingredientes|ingredienser|what you need|what you.?ll need|"
    r"you will need|you.?ll need|shop it)\b.*$", re.I)
INGREDIENT_METADATA_LINE = re.compile(
    r"^\W*(?:number of )?servings?\W*$",
    re.I,
)
SHOP_HEAD = re.compile(r"^\W*shop it\W*$", re.I)
METHOD_INGREDIENT_HEADING = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\s*)?(?:step\s*\d+\s*:?\s*)?"
    r"(?:add|combine|mix|prepare|cook|use)\b.*\bingredients?\b",
    re.I,
)
SECTION_STOP = re.compile(
    r"^\W*(directions?|instructions?|steps?|step[- ]by[- ]step|method|preparation|"
    r"shop it|mise it|make it|equipment|"
    r"nutrition(?: facts)?|about|top tips?|special notes?|membership required|"
    r"more (?:recipes|goodness)|notes?)\b",
    re.I,
)
METHOD_LINE = re.compile(
    r"^\s*(preheat|add|stir|mix|combine|cook|bake|roast|fry|heat|place|put|pour|"
    r"drain|crush|wash|spoon|season|serve|garnish|whisk|blend|knead|cover|set|"
    r"remove|transfer)\b",
    re.I,
)
INGREDIENT_QUALIFIERS = frozenset({"vegan"})
QTY_UNIT = re.compile(
    r"^\s*((?:\d+|[¼½¾⅓⅔⅛⅜⅝⅞]+)(?:[.,]\d+)?"
    r"(?:[\s+&-]+\d+/\d+|[\s+&-]+[¼½¾⅓⅔⅛⅜⅝⅞]+|[\s./-]\d+)?)\s*"
    r"(cups?|tbsps?|tsps?|tablespoons?|teaspoons?|g|gr|kg|ml|cl|l|litres?|liters?|"
    r"oz|ounces?|lbs?|pounds?|grams?|pinch(?:es)?|dash(?:es)?|cloves?|slices?|"
    r"cans?|tins?|packets?|packs?|sticks?|bunch(?:es)?|handfuls?|stalks?|sprigs?|"
    r"pieces?|heads?|jars?|bottles?|bags?)?\b", re.I)
GLUED_UNIT_BOUNDARY = re.compile(
    r"(?<=\d)\s*(kg|mg|ml|cl|g|l)(?=[A-ZÀ-ÖØ-Þ])")
ISO = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?$", re.I)


MARKUP = re.compile(r"<[^>]+>")
ATTR = re.compile(r"\b(href|src|srcset|onerror|onload)\s*=", re.I)
SCHEME = re.compile(r"\b(javascript|data|vbscript)\s*:", re.I)
# A bare URL inside a JSON-LD string is plain text, so stripping markup never
# touched it. Only image_url and source_url may hold a URL (PO, 18-AUG).
BARE_URL = re.compile(
    r"(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|net|org|co\.uk|io|de|fr|es|it|nl|"
    r"co\.za|com\.au|ca|info|biz|us|eu)(?:/\S*)?", re.I)


def clean(s: str, allow_url: bool = False) -> str:
    """Every stored value passes through here. Sites embed markup inside their
    own JSON-LD strings, so `text_content()` never sees it and `<a href>` reaches
    the database. Entities are decoded; vulgar fractions are left as written.

    `allow_url` is set only for the two fields that are meant to hold one.
    """
    s = str(s or "")
    for _ in range(2):                      # &amp;lt; needs two passes
        s = htmllib.unescape(s)
    if "<" in s or ">" in s:
        try:
            s = lxml_html.fromstring(f"<div>{s}</div>").text_content()
        except Exception:
            s = MARKUP.sub(" ", s)
    s = ATTR.sub(" ", s)
    s = SCHEME.sub(" ", s)
    s = BOILER.sub(" ", s)                  # site furniture, any field
    if not allow_url:
        s = BARE_URL.sub(" ", s)
    return " ".join(s.split())


def eltext(el) -> str:
    """Element text with element boundaries preserved as spaces.

    `text_content()` concatenates adjacent elements with nothing between them, so
    `<span>150</span><span>g</span><span>Almonds</span>` came out as `150gAlmonds`
    and a list of links as `garlicWalnutsArborio` (P3-Def-10, PO 19-AUG).
    """
    return " ".join(" ".join(el.itertext()).split())


def txt(v, allow_url: bool = False) -> str:
    if isinstance(v, dict):
        return clean(v.get("url") or v.get("name") or v.get("@id") or ""
                     if allow_url else v.get("name") or v.get("@id") or "",
                     allow_url)
    if isinstance(v, list):
        return "; ".join(t for t in (txt(x, allow_url) for x in v) if t)
    return clean(v, allow_url)


def mins(v) -> str:
    m = ISO.match(str(v or "").strip())
    if not m:
        return txt(v)
    h, mi = int(m.group(1) or 0), int(m.group(2) or 0)
    return str(h * 60 + mi) + " min" if (h or mi) else ""


def jsonld_recipe(doc) -> dict:
    for s in doc.xpath("//script[contains(@type,'ld+json')]"):
        try:
            blob = json.loads((s.text_content() or "").strip())
        except Exception:
            continue
        for node in (blob if isinstance(blob, list) else [blob]):
            if not isinstance(node, dict):
                continue
            for sub in (node.get("@graph") or [node]):
                if not isinstance(sub, dict):
                    continue
                t = sub.get("@type")
                if "Recipe" in [str(x) for x in (t if isinstance(t, list) else [t])]:
                    return sub
    return {}


def vegan_evidence(doc) -> tuple[int | None, str]:
    """Explicit recipe-level vegan classification, never ingredient inference."""
    evidence: list[str] = []
    ld = jsonld_recipe(doc)

    suitable = txt(ld.get("suitableForDiet")).lower().replace(" ", "")
    if "vegandiet" in suitable:
        evidence.append("jsonld:suitableForDiet")

    def taxonomy_values(value) -> list[str]:
        if isinstance(value, list):
            return [part for item in value for part in taxonomy_values(item)]
        return [" ".join(part.lower().split())
                for part in re.split(r"[,;|]", str(value or "")) if part.strip()]

    if "vegan" in taxonomy_values(ld.get("recipeCategory")):
        evidence.append("jsonld:recipeCategory")
    if "vegan" in taxonomy_values(ld.get("keywords")):
        evidence.append("jsonld:keywords")

    for meta in doc.xpath("//meta[@content]"):
        key = (meta.get("property") or meta.get("name") or "").lower()
        value = " ".join((meta.get("content") or "").lower().split())
        if key == "article:tag" and value in {
                "vegan", "vegan recipe", "vegan and vegetarian"}:
            evidence.append("meta:article:tag")
        elif key in {"keywords", "news_keywords"} and (
                "vegan" in taxonomy_values(value)):
            evidence.append(f"meta:{key}")

    if any(re.fullmatch(r"\s*vegan\s*", eltext(tag), re.I)
           for tag in doc.xpath(
               "//a[contains(concat(' ',normalize-space(@rel),' '),' tag ')]")):
        evidence.append("rel:tag")

    title = " ".join(doc.xpath("//h1[1]//text()")).strip()
    if (re.search(r"\bvegan\b", title, re.I)
            and not re.search(r"\bwith\s+vegan\b", title, re.I)):
        evidence.append("h1")

    evidence = list(dict.fromkeys(evidence))
    return (1, ";".join(evidence)) if evidence else (None, "")


def extract(doc, url) -> tuple[dict, dict]:
    """(values, carrier used per field)."""
    v, c = {f: "" for f in FIELDS}, {f: "" for f in FIELDS}

    def put(f, val, carrier):
        # image_url is the one field allowed to hold a URL; every other field is
        # stripped of them, so no link text reaches the app.
        val = txt(val, allow_url=(f == "image_url"))
        if val and not v[f]:
            v[f], c[f] = val, carrier

    ld = jsonld_recipe(doc)
    for k, f in (("name", "recipe_name"), ("author", "author_name"),
                 ("image", "image_url"), ("recipeYield", "servings"),
                 ("recipeCuisine", "recipe_cuisine"), ("recipeCategory", "recipe_category"),
                 ("datePublished", "date_published"),
                 ("isBasedOn", "source")):
        put(f, ld.get(k), f"jsonld {k}")
    for k, f in (("prepTime", "prep_time"), ("cookTime", "cook_time"),
                 ("totalTime", "total_time")):
        if ld.get(k):
            put(f, mins(ld[k]), f"jsonld {k}")
    if isinstance(ld.get("publisher"), dict):
        put("site_name", ld["publisher"].get("name"), "jsonld publisher")

    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        p = (el.get("itemprop") or "").lower()
        for prop, f in (("name", "recipe_name"), ("author", "author_name"),
                        ("recipeyield", "servings"), ("recipecuisine", "recipe_cuisine"),
                        ("recipecategory", "recipe_category"),
                        ("datepublished", "date_published")):
            if p == prop:
                put(f, el.get("content") or eltext(el), f"itemprop {prop}")
        if el.tag == "meta":
            k = (el.get("property") or el.get("name") or "").lower()
            for m, f in (("og:title", "recipe_name"), ("og:image", "image_url"),
                         ("og:site_name", "site_name"),
                         ("article:published_time", "date_published")):
                if k == m:
                    put(f, el.get("content"), f"meta {m}")
        if el.tag == "h1":
            put("recipe_name", eltext(el), "h1")
        if el.tag == "img" and el.get("src"):
            if not v["image_url"]:
                put("image_url", el.get("src"), "img src")
            put("image_alt", el.get("alt"), "img alt")
        cls = (el.get("class") or "").lower()
        if cls:
            t = eltext(el)
            for token, f in (("credit", "image_credit"), ("source", "source"),
                             ("author", "author_name"), ("servings", "servings"),
                             ("yield", "servings"), ("cuisine", "recipe_cuisine"),
                             ("course", "recipe_category"), ("prep", "prep_time"),
                             ("cook", "cook_time")):
                if token in cls and len(txt(t)) < 80:
                    put(f, t, f"class *{token}*")

    # a relative src is useless to the app; resolve against the page
    if v["image_url"] and not v["image_url"].startswith(("http://", "https://")):
        v["image_url"] = urljoin(url, v["image_url"])
    return v, c


RECIPE_HREF = re.compile(r"/(recipe|recept|rezept|recette|receta|ricetta|receita)", re.I)
SKIP_PATH_SEGMENTS = frozenset({
    "blog", "blogs", "article", "articles", "news", "terms",
    "privacy", "legal", "policy", "about", "contact",
})
CHROME_TAGS = frozenset({"nav", "header", "footer", "aside"})
CHROME_ATTR = re.compile(
    r"(^|[\s_-])(nav|menu|header|footer|sidebar|related|share|social|"
    r"comment|breadcrumb)s?([\s_-]|$)",
    re.I,
)


def recipe_path_folders(url: str) -> frozenset[str]:
    """Path folders on `url` that equal a RECIPE_TOKENS value, or that value plus s."""
    found = set()
    for part in urlsplit(url).path.lower().split("/"):
        if not part:
            continue
        base = part.split(".")[0]
        for tok in RECIPE_TOKENS:
            if base == tok or base == tok + "s":
                found.add(base)
                break
    return frozenset(found)


def _in_listing_chrome(el) -> bool:
    """True for navigation, footer, related-content, and similar chrome."""
    for ancestor in (el, *el.iterancestors()):
        tag = getattr(ancestor, "tag", None)
        if not isinstance(tag, str):
            continue
        if tag in CHROME_TAGS:
            return True
        blob = f"{ancestor.get('class') or ''} {ancestor.get('id') or ''}"
        if CHROME_ATTR.search(blob):
            return True
    return False


def recipe_links(doc, url) -> set[str]:
    """Same-host primary-content hrefs whose path is recipe-shaped.

    A listing at `/recipes/` keeps `/recipe/cake` and `/recipes/pie`. Singular
    and plural, and the other RECIPE_TOKENS folders, are the same opportunity.
    Third-party hosts and SKIP_PATH_SEGMENTS (blog, article, terms, …) are
    dropped. Not nav or related.
    """
    host = urlsplit(url).netloc
    roots = doc.xpath("//main|//article") or [doc]
    out = set()
    for root in roots:
        for a in root.xpath(".//a[@href]"):
            if _in_listing_chrome(a):
                continue
            href = (a.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            try:
                full = urljoin(url, href).split("#")[0]
            except ValueError:
                continue
            parsed = urlsplit(full)
            if parsed.netloc != host:
                continue
            path = parsed.path
            segs = {s.lower().split(".")[0] for s in path.split("/") if s}
            if segs & SKIP_PATH_SEGMENTS:
                continue
            if not (recipe_path_folders(full) or RECIPE_HREF.search(path)):
                continue
            out.add(full)
    return out


def looks_like_listing(doc, url) -> int:
    """A page with no ingredients but many recipe-shaped links is a listing,
    whatever its URL said. Returns the link count so the caller can threshold."""
    return len(recipe_links(doc, url))


def clean_recipe_url(url: str) -> str:
    """Strip fragments and reject decoded non-ASCII or encoded hash paths."""
    try:
        base, _ = urldefrag(url)
        decoded = unquote(base)
    except (TypeError, ValueError, UnicodeError):
        return ""
    if not decoded.isascii() or "#" in decoded:
        return ""
    return base


INLINE = {"span", "a", "strong", "b", "em", "i", "small", "sup", "sub", "br",
          "label", "abbr", "u", "mark", "font", "time", "code"}
HEAD_RANK = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
BOILER = re.compile(
    r"save my name,?\s*e-?mail,? and website in this browser for the next time i comment\.?",
    re.I)


def rank_of(el) -> int:
    """Heading rank, or 0 for anything that is not a heading. `strong`, `b` and a
    `field-label` div act as headings on plenty of sites, so they count as h4."""
    tag = el.tag if isinstance(el.tag, str) else ""
    if tag in HEAD_RANK:
        return HEAD_RANK[tag]
    cls = (el.get("class") or "").lower()
    if (tag in ("strong", "b") or "label" in cls or "heading" in cls
            or "title-" in cls or "-title" in cls):
        return 4
    return 0


def ingredient_heading(el) -> bool:
    """True when `el` is a heading that starts an ingredient block (`ING_HEAD`): a heading
    tag, `strong`/`b`, a `div`/`p`/`span` whose own text is the heading, or a tab title;
    not inside a table of contents or nav, not a section stop, not a method step."""
    if not isinstance(el.tag, str):
        return False
    full_text = eltext(el)
    direct_text = " ".join((el.text or "").split())
    label = direct_text if ING_HEAD.match(direct_text) else full_text
    if not ING_HEAD.match(label):
        return False
    cls = (el.get("class") or "").lower()
    in_toc_or_nav = any(
        ancestor.tag == "nav"
        or "toc" in (ancestor.get("class") or "").lower().split()
        or "lwptoc" in (ancestor.get("class") or "").lower()
        for ancestor in el.iterancestors()
        if isinstance(ancestor.tag, str)
    )
    heading_anchor = (
        el.tag in HEAD_RANK
        or el.tag in {"strong", "b"}
        or (el.tag in {"div", "p", "span"} and ING_HEAD.match(direct_text))
        or "tab-title" in cls
    )
    return not (not heading_anchor or in_toc_or_nav
                or (SECTION_STOP.search(label) and not SHOP_HEAD.match(label))
                or METHOD_INGREDIENT_HEADING.match(label))


def heading_lanes(doc) -> list[list[str]]:
    """Everything between an `Ingredients` heading and the next heading of equal or
    higher rank, split on line breaks. One line is one candidate.

    Makes no assumption about `ul`, `li` or `div` — sites use all of them, and the
    earlier sibling-list version missed `<h4>Ingredients</h4>` inside a wrapper,
    plain `<p>` lines, and `<div class="field-label">What you need:</div>`.
    """
    def split_line_node(node) -> list[str]:
        markup = lxml_html.tostring(node, encoding="unicode", with_tail=False)
        markup = re.sub(r"<br\b[^>]*>", "\n", markup, flags=re.I)
        text = lxml_html.fromstring(markup).text_content()
        return [" ".join(part.split()) for part in text.splitlines()
                if " ".join(part.split())]

    lanes: list[list[str]] = []
    for el in doc.iter():
        if not ingredient_heading(el):
            continue
        direct_text = " ".join((el.text or "").split())

        # Ingredient content is often a sibling of the heading's wrapper rather
        # than of the h2 itself. Try the heading, then up to four ancestors.
        anchor = el
        for depth in range(5):
            found: list[str] = []
            consumed: set = set()
            stop = False
            # Some builders store the word `Ingredients` as the container's text
            # and put the list directly inside it (no heading element).
            roots = list(anchor) if depth == 0 and direct_text else []
            if (depth == 1 and el.tag in {"strong", "b"}
                    and el.getparent() is anchor):
                roots.insert(0, anchor)
            roots.extend(anchor.itersiblings())
            for nxt in roots:
                if stop:
                    break
                for node in nxt.iter():
                    if not isinstance(node.tag, str):
                        continue
                    if node.tag in {"script", "style", "noscript", "template", "svg"}:
                        for d in node.iter():
                            consumed.add(d)
                        continue
                    own = " ".join(" ".join(node.itertext()).split())
                    node_cls = (node.get("class") or "").lower()
                    plain_section_title = (
                        node.tag in {"div", "p", "span"}
                        and len(own) <= 80
                        and SECTION_STOP.match(own))
                    kids = [k for k in node if isinstance(k.tag, str)]
                    leading_section_title = (
                        bool(kids)
                        and kids[0].tag in {"strong", "b", *HEAD_RANK}
                        and SECTION_STOP.match(eltext(kids[0])))
                    if SECTION_STOP.match(own) and (
                            rank_of(node) or "tab-title" in node_cls
                            or plain_section_title or leading_section_title):
                        stop = True
                        break
                    if ING_HEAD.match(own) and (
                            rank_of(node) or "tab-title" in node_cls):
                        continue
                    if ((rank_of(node) and node.tag not in {"strong", "b"})
                            or "tab-title" in node_cls):
                        continue                         # subsection label, not a line
                    if node in consumed:
                        continue
                    if (len(found) >= 2 and METHOD_LINE.match(own)
                            and not QTY_UNIT.match(own)):
                        stop = True
                        break
                    class_words = node_cls.split()
                    custom_ingredient_row = any(
                        word.endswith("__ingredient") for word in class_words)
                    if custom_ingredient_row:
                        found.append(own)
                        for d in node.iter():
                            consumed.add(d)
                        continue
                    if node.tag == "tr":
                        cell_nodes = node.xpath("./th|./td")
                        cells = [eltext(cell) for cell in cell_nodes
                                 if eltext(cell)]
                        if cells:
                            all_headers = all(cell.tag == "th" for cell in cell_nodes)
                            if all_headers and not any(
                                    QTY_UNIT.match(cell) for cell in cells):
                                for d in node.iter():
                                    consumed.add(d)
                                continue
                            if len(cells) > 1 and QTY_UNIT.match(cells[-1]):
                                cells = [cells[-1], *cells[:-1]]
                            found.append(" ".join(cells))
                            for d in node.iter():
                                consumed.add(d)
                            continue
                    if node.tag in {"li", "p"}:
                        found.extend(split_line_node(node))
                        for d in node.iter():
                            consumed.add(d)
                        continue
                    if kids and any(k.tag not in INLINE for k in kids):
                        continue                         # container; inspect children
                    if own:
                        found.append(own)
                        for d in node.iter():
                            consumed.add(d)

            out: list[str] = []
            for line in found:
                line = " ".join(BOILER.sub(" ", line).split())
                if (2 < len(line) < 5000
                        and not SECTION_STOP.match(line)
                        and not ING_HEAD.match(line)
                        and line.lower() not in {o.lower() for o in out}):
                    out.append(line)
            if out:
                lanes.append(out)
            anchor = anchor.getparent()
            if anchor is None:
                break
    return lanes


def heading_lane(doc) -> list[str]:
    """Compatibility helper returning the first bounded heading section."""
    return next(iter(heading_lanes(doc)), [])


def heading_lane_old(doc) -> list[str]:
    """Pages with a plain `<h2>Ingredients</h2><ul>` carry no JSON-LD, no
    itemprop and no ingredient class — the other lanes miss them entirely."""
    out = []
    for el in doc.iter():
        if not isinstance(el.tag, str) or el.tag not in (
                "h1", "h2", "h3", "h4", "h5", "strong", "b", "p", "div", "span"):
            continue
        if not ING_HEAD.match(eltext(el)):
            continue
        node = el
        for _ in range(4):                       # the list may sit a level up
            sib = node.getnext()
            while sib is not None:
                if isinstance(sib.tag, str) and sib.tag in ("ul", "ol"):
                    for li in sib.findall(".//li"):
                        t = clean(eltext(li))
                        if 2 < len(t) < 200:
                            out.append(t)
                    if out:
                        return out
                if isinstance(sib.tag, str) and sib.tag in ("h1", "h2", "h3"):
                    break
                sib = sib.getnext()
            node = node.getparent()
            if node is None:
                break
    return out


def ingredients(doc, foods, match_index=None, drop_words=None) -> list[dict]:
    """Use the bounded Ingredients section with the most approved matches."""
    by_len, longest = match_index or index_named_terms(foods)
    candidates = []
    structured, source = ingredient_block(doc, allow_page_fallback=False)
    if structured:
        candidates.append((structured, source))
    for headed in heading_lanes(doc):
        candidates.append((headed, "heading"))

    parsed = []
    for lines, carrier in candidates:
        out = []
        for ln in (clean(x) for x in lines):
            if (INGREDIENT_VALUE_PLACEHOLDER.search(ln)
                    or INGREDIENT_METADATA_LINE.match(ln)):
                continue
            match_line = GLUED_UNIT_BOUNDARY.sub(
                lambda m: f" {m.group(1)} ", ln)
            m = QTY_UNIT.match(match_line)
            qty = (m.group(1) or "").strip() if m else ""
            unit = (m.group(2) or "").strip() if m else ""
            p = phrase(match_line)
            hits, residue = match_all(
                match_line, by_len, longest, drop_words)
            qualifiers = [
                qualifier for qualifier in sorted(INGREDIENT_QUALIFIERS)
                if re.search(rf"\b{re.escape(qualifier)}\b", ln, re.I)]
            out.append({"raw": ln, "phrase": p, "quantity": qty, "unit": unit,
                        "food": hits[0] if hits else "", "foods": hits,
                        "residue": residue, "qualifiers": qualifiers,
                        "carrier": carrier})
        parsed.append((carrier, out))

    def score(candidate):
        carrier, rows = candidate
        hits = sum(len(row["foods"]) for row in rows)
        residue = sum(len(row["residue"]) for row in rows)
        matched_lines = sum(bool(row["foods"]) for row in rows)
        quantity_lines = sum(bool(QTY_UNIT.match(row["raw"])) for row in rows)
        total = max(len(rows), 1)
        # JSON-LD recipeIngredient and itemprop are explicit ingredient data.
        # Heading sections compete by food density, not absolute hits: otherwise
        # a long method/article section beats a short complete ingredient list.
        source_priority = (
            2 if carrier in {"jsonld", "itemprop", "embedded_json"}
            else 1 if carrier == "heading"
            else 0)
        food_density = hits / max(hits + residue, 1)
        return (matched_lines, hits, food_density, quantity_lines / total,
                source_priority, len(rows))

    winner = max(parsed, key=score, default=None)
    return winner[1] if winner else []


def zero_match_review_rows(rows):
    """Retained English-work URL review rows with an ingredient block."""
    for row in rows:
        if (row.get("match_count")
                or row.get("language") != "en"
                or not row.get("ingredient_carrier")):
            continue
        yield {"url": row["url"]}


def open_store(recipes_db, pages_db=None):
    """One connection for a whole run, with `pages.db` attached.

    `store()` used to open `pages.db`, run its schema checks, close it, then
    open `recipes.db` and attach `pages.db` — once per page. At 71 downloads a
    second that is thousands of open/ALTER/attach cycles a minute against two
    files, and pages were lost to `database is locked`, caught and counted as
    `database_locked`. Callers now open once and pass the connection down.
    """
    from phase3.ingredient_dict import connect
    if pages_db:                              # schema check, once per run
        page_conn = sqlite3.connect(pages_db, timeout=BUSY_TIMEOUT_MS / 1000)
        page_conn.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
        page_conn.execute("PRAGMA journal_mode=WAL")
        page_columns = {
            row[1] for row in page_conn.execute("PRAGMA table_info(pages)")
        }
        if "language" not in page_columns:
            page_conn.execute("ALTER TABLE pages ADD COLUMN language TEXT")
        if "language_source" not in page_columns:
            page_conn.execute("ALTER TABLE pages ADD COLUMN language_source TEXT")
        page_conn.commit()
        page_conn.close()
    conn = connect(recipes_db)
    if pages_db:
        conn.execute("ATTACH DATABASE ? AS page_state", (str(pages_db),))
    return conn


def store(recipes_db, rows, ings_by_url, pages_db=None,
          excluded_rows=None, language_decisions=None,
          ingredient_marker_urls=None, conn=None) -> tuple[int, int]:
    """Write to `recipe` in `state/recipes.db`. `ingredients` is a catchall JSON
    array — whatever was pulled off the page, unsplit and unnormalised (B.1b).
    Re-parsing updates the row and moves `parsed_at`; `date_added` never moves.

    A page with no ingredients is not a recipe as far as the product table is
    concerned — listing pages and indexes reach S4 and would otherwise be stored
    as empty rows (P3-Def-7, PO 19-AUG). Returns (stored, refused).

    If `clean_recipe_url()` strips a fragment and that clean URL already has a
    `pages` row, both rows get `parsed=1` and the recipe is stored at the clean
    URL. The fragment row is not renamed (P3-Def-21).
    """
    # `conn` supplied: a caller opened once for the whole run. Not supplied:
    # open and close here, which keeps every existing caller working.
    owned = conn is None
    if owned:
        conn = open_store(recipes_db, pages_db)
    today = date.today().isoformat()
    n = refused = 0
    if pages_db:
        conn.executemany(
            "UPDATE page_state.pages SET language=?, language_source=? WHERE url=?",
            [
                (decision["language"], decision["language_source"], decision["url"])
                for decision in (language_decisions or [])
            ],
        )
    for excluded in excluded_rows or []:
        reason = excluded["reason"]
        if reason not in {
                "explicit_placeholder", "decoded_non_ascii", "html_parse_error"}:
            continue
        raw_url = excluded["url"]
        conn.execute("DELETE FROM recipe WHERE url=?", (raw_url,))
        if pages_db:
            conn.execute(
                "UPDATE page_state.pages SET route='NOT RECIPE',"
                " route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url=?",
                (f"s4:{reason}", raw_url))
    for r in rows:
        url = r["url"]
        raw_url = r.get("url_original") or url
        rejection = ""
        if not r.get("recipe_name"):
            rejection = "no_recipe_name"
        elif (not ings_by_url.get(url)
              and url not in (ingredient_marker_urls or set())):
            rejection = "no_ingredient_block"
        elif not ings_by_url.get(url):
            refused += 1
            if pages_db:
                conn.execute(
                    "UPDATE page_state.pages SET parsed=0 WHERE url=?",
                    (raw_url,))
            continue
        if rejection:
            refused += 1
            conn.execute("DELETE FROM recipe WHERE url IN (?,?)", (raw_url, url))
            if pages_db:
                conn.execute(
                    "UPDATE page_state.pages SET route='NOT RECIPE',"
                    " route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url=?",
                    (f"s4:{rejection}", raw_url))
            continue
        if raw_url != url:
            conn.execute("DELETE FROM recipe WHERE url=?", (raw_url,))
            if pages_db:
                collision = conn.execute(
                    "SELECT 1 FROM page_state.pages WHERE url=?", (url,)).fetchone()
                if collision:
                    conn.execute(
                        "UPDATE page_state.pages SET parsed=1 WHERE url IN (?, ?)",
                        (url, raw_url))
                else:
                    conn.execute(
                        "UPDATE page_state.pages SET url=?, parsed=1 WHERE url=?",
                        (url, raw_url))
        elif pages_db:
            conn.execute(
                "UPDATE page_state.pages SET parsed=1 WHERE url=?", (url,))
        conn.execute(
            "INSERT INTO recipe(url, domain, content_sha256, recipe_name, author_name,"
            " source_name, source_url, image_url, image_alt, image_credit, ingredients,"
            " language, date_published, servings, prep_time, cook_time, total_time,"
            " recipe_cuisine, recipe_category, date_added, parsed_at, language_source,"
            " vegan, vegan_source, validation_status)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(url) DO UPDATE SET"
            "  recipe_name=excluded.recipe_name, author_name=excluded.author_name,"
            "  source_name=excluded.source_name, source_url=excluded.source_url,"
            "  image_url=excluded.image_url, image_alt=excluded.image_alt,"
            "  image_credit=excluded.image_credit, ingredients=excluded.ingredients,"
            "  language=excluded.language, date_published=excluded.date_published,"
            "  servings=excluded.servings, prep_time=excluded.prep_time,"
            "  cook_time=excluded.cook_time, total_time=excluded.total_time,"
            "  recipe_cuisine=excluded.recipe_cuisine,"
            "  recipe_category=excluded.recipe_category, parsed_at=excluded.parsed_at,"
            "  language_source=excluded.language_source, vegan=excluded.vegan,"
            "  vegan_source=excluded.vegan_source,"
            "  validation_status=excluded.validation_status",
            (r["url"], r["domain"], r.get("content_sha256"), r["recipe_name"],
             r.get("author_name"), r.get("site_name"), r.get("source"),
             r.get("image_url"), r.get("image_alt"), r.get("image_credit"),
             json.dumps(ings_by_url.get(r["url"], []), ensure_ascii=False),
             r.get("language") or "und", r.get("date_published"), r.get("servings"),
             r.get("prep_time"), r.get("cook_time"), r.get("total_time"),
             r.get("recipe_cuisine"), r.get("recipe_category"), today, today,
             r.get("language_source") or "und", r.get("vegan"),
             r.get("vegan_source") or None, VALIDATION_LIVE))
        n += 1
    conn.commit()
    if owned:
        conn.close()
    return n, refused


def _decided_match_index(dictionary_db):
    """Every recorded food/non-food decision used to suppress repeat review."""
    if not dictionary_db or not pathlib.Path(dictionary_db).exists():
        return index_named_terms(set())
    conn = sqlite3.connect(f"file:{dictionary_db}?mode=ro", uri=True)
    terms = {r[0] for r in conn.execute(
        "SELECT ingredient FROM ingredients WHERE status='approved'")}
    terms.update(r[0] for r in conn.execute(
        "SELECT recipe_ingredient FROM recipe_ingredients"
        " WHERE status IN ('approved','rejected')"))
    terms.update(r[0] for r in conn.execute("SELECT line_drop FROM line_drops"))
    conn.close()
    return index_named_terms(terms)


def unresolved_english_residue(rows, ings_by_url, decided_index,
                               drop_words=None, words_by_lang=None):
    """Unresolved words from English recipes after every recorded decision."""
    by_len, longest = decided_index
    counts = Counter()
    urls: dict[str, set[str]] = defaultdict(set)
    examples: dict[str, str] = {}
    for row in rows:
        if row.get("language") != "en":
            continue
        url = row["url"]
        ingredient_rows = ings_by_url.get(url, [])
        detected = ingredient_lang(
            [ing["raw"] for ing in ingredient_rows], words_by_lang or {})
        if detected and detected != "en":
            continue
        for ing in ingredient_rows:
            _, residue = match_all(ing["raw"], by_len, longest, drop_words)
            for word in residue:
                counts[word] += 1
                urls[word].add(url)
                examples.setdefault(word, ing["raw"])
    return counts, urls, examples


def _match_terms(foods_csv, dictionary_db=None) -> tuple[set[str], set[str]]:
    terms = set(load_foods(foods_csv))
    drop_words: set[str] = set()
    if dictionary_db and pathlib.Path(dictionary_db).exists():
        conn = sqlite3.connect(f"file:{dictionary_db}?mode=ro", uri=True)
        terms.update(r[0] for r in conn.execute(
            "SELECT ingredient FROM ingredients WHERE status='approved'"))
        terms.update(r[0] for r in conn.execute(
            "SELECT recipe_ingredient FROM recipe_ingredients"
            " WHERE status='approved'"))
        drop_words.update(r[0] for r in conn.execute(
            "SELECT line_drop FROM line_drops"))
        conn.close()
    return matchable_terms(terms, drop_words), drop_words


def load_domain_language_evidence(discovery_db) -> dict[str, tuple[str, str]]:
    if not discovery_db or not pathlib.Path(discovery_db).exists():
        return {}
    conn = sqlite3.connect(f"file:{discovery_db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    evidence = {
        row["domain"].lower().removeprefix("www."): (
            row["language"] or "",
            row["language_source"] or "",
        )
        for row in conn.execute(
            "SELECT domain, language, language_source FROM evidence")
    }
    conn.close()
    return evidence


def html_from_bytes(html_bytes: bytes):
    """GCS objects are gzip HTML. Uncompressed bytes are accepted for tests."""
    try:
        data = gzip.decompress(html_bytes)
    except Exception:
        data = html_bytes
    return lxml_html.fromstring(data)


def process_captured_html(
        raw_url, html_bytes, domain, foods, match_index, drop_words,
        en_words, words_by_lang, domain_language_evidence=None) -> dict:
    """One captured page through P3-21 functions. Does not write databases."""
    excluded_rows: list[dict[str, str]] = []
    flags = {
        "parse_rejected": 0,
        "placeholder_rejected": 0,
        "non_ascii_rejected": 0,
        "fragment_stripped": 0,
        "language_skipped": 0,
        "english_selected": 0,
    }
    empty = {
        "excluded_rows": excluded_rows,
        "language_decision": None,
        "row": None,
        "ings": [],
        "ingredient_marker": False,
        "flags": flags,
        "outcome": "html_parse_error",
        "values": None,
        "carriers": None,
    }
    try:
        doc = html_from_bytes(html_bytes)
    except Exception:
        flags["parse_rejected"] = 1
        excluded_rows.append(
            {"url": raw_url, "reason": "html_parse_error", "clean_url": ""})
        return empty
    if placeholder_page(doc):
        flags["placeholder_rejected"] = 1
        excluded_rows.append(
            {"url": raw_url, "reason": "explicit_placeholder", "clean_url": ""})
        empty["outcome"] = "explicit_placeholder"
        return empty
    url = clean_recipe_url(raw_url)
    if not url:
        flags["non_ascii_rejected"] = 1
        excluded_rows.append(
            {"url": raw_url, "reason": "decoded_non_ascii", "clean_url": ""})
        empty["outcome"] = "decoded_non_ascii"
        return empty
    if url != raw_url:
        flags["fragment_stripped"] = 1
        excluded_rows.append(
            {"url": raw_url, "reason": "fragment_stripped", "clean_url": url})
    # Page language (PO 29-SEP): the page's own text decides (JSON-LD recipe text, else the
    # visible page text); the URL rule only when a page has no text. Only `en` is extracted.
    body_text = page_body_text(doc)
    language, language_source = classify_page_language(
        url, jsonld_recipe_text(jsonld_recipe(doc)), body_text)
    language_decision = {
        "url": raw_url,
        "language": language,
        "language_source": language_source,
    }
    if language != "en":
        flags["language_skipped"] = 1
        excluded_rows.append({
            "url": raw_url,
            "reason": f"language_{language}",
            "clean_url": url,
        })
        return {
            "excluded_rows": excluded_rows,
            "language_decision": language_decision,
            "row": None,
            "ings": [],
            "ingredient_marker": False,
            "flags": flags,
            "outcome": f"language_{language}",
            "values": None,
            "carriers": None,
        }
    flags["english_selected"] = 1
    v, c = extract(doc, url)
    v["vegan"], v["vegan_source"] = vegan_evidence(doc)
    ings = ingredients(doc, foods, match_index, drop_words)
    ingredient_marker = has_ingredient_marker(doc)
    if ings:
        detected = ingredient_lang(
            [ing["raw"] for ing in ings], words_by_lang or {})
        if detected and detected != "en":
            flags["english_selected"] = 0
            flags["language_skipped"] = 1
            language_decision = {
                "url": raw_url,
                "language": detected,
                "language_source": "ingredients",
            }
            excluded_rows.append({
                "url": raw_url,
                "reason": f"language_{detected}",
                "clean_url": url,
            })
            return {
                "excluded_rows": excluded_rows,
                "language_decision": language_decision,
                "row": None,
                "ings": [],
                "ingredient_marker": ingredient_marker,
                "flags": flags,
                "outcome": f"language_{detected}",
                "values": None,
                "carriers": None,
            }
    if not ings:
        outcome = (
            "ingredient_extraction_failed"
            if ingredient_marker else "no_ingredient_block"
        )
        excluded_rows.append(
            {"url": raw_url, "reason": outcome, "clean_url": url})
    else:
        outcome = "extracted"
    v["language"] = language
    c["language"] = language_source
    v["language_source"] = language_source
    hits = [hit for ing in ings for hit in ing["foods"]]
    residues = [word for ing in ings for word in ing["residue"]]
    row = {
        "url": url,
        "url_original": raw_url if raw_url != url else "",
        "domain": domain,
        **v,
        "ingredient_count": len(ings),
        "ingredient_carrier": ings[0]["carrier"] if ings else "",
        "match_count": len(hits),
        "matched_ingredients": " | ".join(hits),
        "residue": " | ".join(residues),
        "ingredients": " | ".join(i["raw"] for i in ings),
        "phrases": " | ".join(i["phrase"] for i in ings if i["phrase"]),
    }
    return {
        "excluded_rows": excluded_rows,
        "language_decision": language_decision,
        "row": row,
        "ings": ings,
        "ingredient_marker": ingredient_marker,
        "flags": flags,
        "outcome": outcome,
        "values": v,
        "carriers": c,
    }


def select_sample_files(files, urls, limit, seed, excluded_urls=None,
                        require_limit=False):
    """Select unique recipe URLs from distinct hosts."""
    excluded = {
        clean_recipe_url(url) or url
        for url in (excluded_urls or set())
    }
    candidates = list(files)
    random.Random(seed).shuffle(candidates)
    picked = []
    seen_hosts = set()
    seen_urls = set()
    for candidate in candidates:
        url = clean_recipe_url(urls[candidate.name])
        if not url or url in excluded or url in seen_urls:
            continue
        host = urlsplit(url).netloc.lower()
        if host in seen_hosts:
            continue
        seen_hosts.add(host)
        seen_urls.add(url)
        picked.append(candidate)
        if limit is not None and len(picked) == limit:
            break
    if require_limit and limit is not None and len(picked) != limit:
        raise ValueError(
            f"fresh_only requested {limit} URLs but only {len(picked)} "
            "previously unseen distinct-host URLs are available")
    return picked


def run(sample_dir, db_path, foods_csv, csv_path, md_path, limit=200, seed=3,
        recipes_db=None, dictionary_db=None, existing_only=False,
        fresh_only=False, discovery_db=None) -> dict:
    if existing_only and fresh_only:
        raise ValueError("existing_only and fresh_only are mutually exclusive")
    foods, drop_words = _match_terms(foods_csv, dictionary_db or recipes_db)
    match_index = index_named_terms(foods)
    en_words = english_slug_words()
    words_by_lang = load_all_recipe_words()
    domain_language_evidence = load_domain_language_evidence(discovery_db)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    page_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(pages)")
    }
    selection_sql = (
        "SELECT url, gcs_html FROM pages"
        " WHERE route='RECIPE' AND gcs_html IS NOT NULL"
    )
    if "language" in page_columns:
        selection_sql += " AND (language IS NULL OR language IN ('en','und'))"
    urls = {
        pathlib.Path(g).name: u
        for u, g in conn.execute(selection_sql)
    }
    conn.close()

    files = [f for f in pathlib.Path(sample_dir).rglob("*.html.gz") if f.name in urls]
    if existing_only:
        source_db = dictionary_db or recipes_db
        if not source_db:
            raise ValueError("existing_only requires dictionary_db or recipes_db")
        existing_conn = sqlite3.connect(f"file:{source_db}?mode=ro", uri=True)
        existing_urls = {r[0] for r in existing_conn.execute("SELECT url FROM recipe")}
        existing_conn.close()
        picked = [f for f in files if urls[f.name] in existing_urls][:limit]
    else:
        excluded_urls = set()
        if fresh_only:
            source_db = dictionary_db or recipes_db
            if not source_db:
                raise ValueError(
                    "fresh_only requires dictionary_db or recipes_db")
            existing_conn = sqlite3.connect(
                f"file:{source_db}?mode=ro", uri=True)
            excluded_urls = {
                row[0] for row in existing_conn.execute("SELECT url FROM recipe")
            }
            existing_conn.close()
        picked = select_sample_files(
            files, urls, None if fresh_only else limit, seed,
            excluded_urls=excluded_urls, require_limit=False)

    rows, cards, filled = [], [], {f: 0 for f in FIELDS}
    ings_by_url = {}
    ingredient_marker_urls: set[str] = set()
    language_decisions: list[dict[str, str]] = []
    residue_counts = Counter()
    residue_urls: dict[str, set[str]] = defaultdict(set)
    residue_examples: dict[str, str] = {}
    excluded_rows: list[dict[str, str]] = []
    fragment_stripped = non_ascii_rejected = placeholder_rejected = parse_rejected = 0
    language_skipped = english_selected = 0
    for f in picked:
        raw_url = urls[f.name]
        page = process_captured_html(
            raw_url, f.read_bytes(), f.parent.name, foods, match_index,
            drop_words, en_words, words_by_lang, domain_language_evidence)
        excluded_rows.extend(page["excluded_rows"])
        if page["language_decision"]:
            language_decisions.append(page["language_decision"])
        parse_rejected += page["flags"]["parse_rejected"]
        placeholder_rejected += page["flags"]["placeholder_rejected"]
        non_ascii_rejected += page["flags"]["non_ascii_rejected"]
        fragment_stripped += page["flags"]["fragment_stripped"]
        language_skipped += page["flags"]["language_skipped"]
        english_selected += page["flags"]["english_selected"]
        if page["ingredient_marker"] and page["row"]:
            ingredient_marker_urls.add(page["row"]["url"])
        if not page["row"]:
            continue
        v, c, ings = page["values"], page["carriers"], page["ings"]
        url = page["row"]["url"]
        for k in FIELDS:
            if v[k]:
                filled[k] += 1
        rows.append(page["row"])
        for ing in ings:
            for word in ing["residue"]:
                residue_counts[word] += 1
                residue_urls[word].add(url)
                residue_examples.setdefault(word, ing["raw"])
        cards.append((url, v, c, ings))
        ings_by_url[url] = ings
        if fresh_only and english_selected == limit:
            break

    if fresh_only and english_selected != limit:
        raise ValueError(
            f"fresh_only requested {limit} English URLs but only "
            f"{english_selected} previously unseen distinct-host English URLs "
            "are available")

    if csv_path:
        csv_path = str(ensure_parent(csv_path))
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["url"])
            w.writeheader()
            w.writerows(rows)
        stem = pathlib.Path(csv_path).with_suffix("")
        with open(f"{stem}-residue.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["residue", "occurrences", "recipes", "example"])
            for word, count in residue_counts.most_common():
                w.writerow([word, count, len(residue_urls[word]), residue_examples[word]])
        unresolved_counts, unresolved_urls, unresolved_examples = (
            unresolved_english_residue(
                rows, ings_by_url, _decided_match_index(dictionary_db or recipes_db),
                drop_words, words_by_lang))
        with open(f"{stem}-residue-unresolved-en.csv", "w", newline="",
                  encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["residue", "occurrences", "recipes", "example"])
            for word, count in unresolved_counts.most_common():
                w.writerow([word, count, len(unresolved_urls[word]),
                            unresolved_examples[word]])
        with open(f"{stem}-zero-matches.csv", "w", newline="", encoding="utf-8") as fh:
            fields = ["url"]
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(zero_match_review_rows(rows))
        with open(f"{stem}-excluded.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["url"])
            w.writeheader()
            w.writerows({"url": row["url"]} for row in excluded_rows)
        with open(f"{stem}-vegan-evidence.csv", "w", newline="",
                  encoding="utf-8") as fh:
            fields = ["url", "domain", "recipe_name", "vegan_source"]
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows({k: row.get(k, "") for k in fields}
                        for row in rows if row.get("vegan") == 1)

    n = max(len(rows), 1)
    md = [f"# S4 extraction — {len(rows)} recipes, one per domain\n",
          "Spreadsheet copy sits beside this file under `reports/s4/`.\n",
          "## Field fill rate\n", "| field | filled | % |", "|---|---:|---:|"]
    for k in FIELDS:
        md.append(f"| {k} | {filled[k]} | {100.0*filled[k]/n:.0f}% |")
    for url, v, c, ings in cards:
        md.append(f"\n---\n\n### {v['recipe_name'] or '(no name)'}\n")
        md.append(f"{url}\n")
        md.append("| field | value | carrier |")
        md.append("|---|---|---|")
        for k in FIELDS:
            if v[k]:
                md.append(f"| {k} | {v[k][:120]} | {c[k]} |")
        if ings:
            md.append(f"\n**Ingredients ({len(ings)})**\n")
            md.append("| line | phrase | qty | unit | foods | residue |")
            md.append("|---|---|---|---|---|---|")
            for i in ings[:25]:
                md.append(f"| {i['raw'][:70]} | {i['phrase']} | {i['quantity']} | "
                          f"{i['unit']} | {'; '.join(i['foods'])} | "
                          f"{'; '.join(i['residue'])} |")
    if md_path:
        ensure_parent(md_path).write_text("\n".join(md) + "\n", encoding="utf-8")

    stored, refused = (
        store(
            recipes_db,
            rows,
            ings_by_url,
            db_path,
            excluded_rows,
            language_decisions,
            ingredient_marker_urls,
        )
        if recipes_db else (0, 0))
    result = {"recipes": len(rows),
              "with_ingredients": sum(1 for r in rows if r["ingredient_count"]),
              "with_match": sum(1 for r in rows if r["match_count"]),
              "matched_occurrences": sum(r["match_count"] for r in rows),
              "distinct_residue": len(residue_counts),
              "fragments_stripped": fragment_stripped,
              "non_ascii_rejected": non_ascii_rejected,
              "placeholder_rejected": placeholder_rejected,
              "parse_rejected": parse_rejected,
              "language_skipped": language_skipped,
              "english_selected": english_selected,
              "vegan_flagged": sum(1 for r in rows if r.get("vegan") == 1),
              "stored": stored, "refused_no_ingredients": refused}
    print(f"s4 extract: {result}"
          + (f" -> {csv_path}, {md_path}" if csv_path else ""), flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--db", default=None)
    ap.add_argument("--recipes-db", default=None)
    ap.add_argument("--discovery-db", default=None)
    ap.add_argument("--no-store", action="store_true",
                    help="report only, do not write recipes.db")
    ap.add_argument("--out-prefix", default="s4-extract",
                    help="report basename under reports/s4/")
    ap.add_argument("--no-report", action="store_true",
                    help="skip the per-recipe CSV and Markdown cards")
    ap.add_argument("--propose", action="store_true",
                    help="after storing, refresh the ingredient review CSV")
    ap.add_argument("--existing-recipes", action="store_true",
                    help="process only URLs already present in recipes.db")
    ap.add_argument("--fresh-only", action="store_true",
                    help="require the requested count of URLs absent from recipes.db")
    args = ap.parse_args()
    # Every report carries the run's timestamp: a re-run never lands on a file the
    # PO is still reviewing, and the review history stays readable by name.
    stamp = datetime.now().strftime("%d%m%Y-%H%M")
    dictionary_db = args.recipes_db or str(ROOT / "state" / "recipes.db")
    recipes_db = None if args.no_store else dictionary_db
    run(str(ROOT / "sample"),
        args.db or str(ROOT / "state" / "pages.db"),
        str(ROOT / "input" / "food-lists" / "ingredients-master.csv"),
        None if args.no_report else str(S4 / f"{args.out_prefix}-{stamp}.csv"),
        None if args.no_report else str(S4 / f"{args.out_prefix}-{stamp}.md"),
        limit=args.limit, seed=args.seed, recipes_db=recipes_db,
        dictionary_db=dictionary_db, existing_only=args.existing_recipes,
        fresh_only=args.fresh_only,
        discovery_db=args.discovery_db or str(ROOT / "state" / "discovery.db"))
    if args.propose:
        if not recipes_db:
            raise SystemExit("--propose needs the rows stored; drop --no-store")
        from phase3.ingredient_dict import coverage, propose
        propose(recipes_db, str(DEFAULT_REVIEW))
        coverage(recipes_db)


if __name__ == "__main__":
    main()
