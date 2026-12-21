"""A4 qualifier — heuristics-only (SSOT § C.5, PO decision 2026-07-14).

Per candidate domain, a bounded number of polite T1 fetches produce one
atomic evidence row: homepage, robots.txt, sitemap probe, and up to
`sample_urls_per_domain` sampled pages. Classification:
    yes        — JSON-LD Recipe found, or recipe markup on ≥2 samples
    no         — ≥3 samples fetched, zero recipe signals anywhere
    blocked    — access wall (challenge/403/HTTP≥400) with nothing fetched
    ambiguous  — content uncertain → G1 exception list for PO review
No LLM. DG-LLM (SSOT § E.2) adds a tie-break only if the ambiguous bucket
proves too large for human review.

CLI:
  python -m discovery.a4_qualify --domains a.com,b.com
  python -m discovery.a4_qualify --csv input/cal1_domains.csv --report reports/cal/cal1.md
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import gzip
import json
import pathlib
import re
import socket
import time
import urllib.robotparser
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx
from publicsuffix2 import get_sld
from selectolax.parser import HTMLParser

from common import crawl_target
from common import db
from common.config import ROOT, load as load_config
from common.report_paths import ensure_parent
from common.language_tiers import CCTLD_LANGUAGE, tier_hint
from discovery.r4_gates import BatchGate, GateThresholds
from crawl.canonicalize import canonicalize, skip
from crawl.fetch import REALISTIC_HEADERS, FetchResult, fetch_t1, looks_like_js_shell, t1_timeout
from crawl.politeness import PolitenessScheduler

# --- deterministic page signals ----------------------------------------------

INGREDIENT_WORDS = {
    "ingredients", "zutaten", "ingrédients", "ingredientes", "ingredienti",
    "składniki", "ingrediënten", "ingredienser", "ainekset", "malzemeler",
    "ингредиенты",
    # B5.7: Czech site uses "Ingredience" not "Suroviny"; CJK section labels
    "ingredience", "suroviny", "材料", "食材", "用料", "配料",
}
INSTRUCTION_WORDS = {
    "instructions", "method", "directions", "preparation", "zubereitung",
    "préparation", "preparación", "preparazione", "przygotowanie",
    "bereiding", "instrucciones", "istruzioni", "приготовление", "steps",
    # B5.7: Czech + CJK method labels
    "postup", "作り方", "手順", "做法", "步骤", "方法",
}
RECIPE_PLUGIN_MARKERS = ("wprm-", "tasty-recipes", "mv-create", "recipe-card", "recipe__")
BOT_MARKERS = (
    "just a moment", "attention required", "cf-browser-verification",
    "px-captcha", "are you a robot", "access denied", "captcha",
    "verify you are human",
)
PAYWALL_MARKERS = (
    "subscribe to continue", "sign in to read", "meteredcontent",
    "piano-offer", "regwall", "paywall",
)


def find_jsonld_recipe(html: str) -> bool:
    """True if any application/ld+json block declares @type Recipe
    (top level, list, or @graph)."""
    tree = HTMLParser(html)
    for node in tree.css('script[type="application/ld+json"]'):
        try:
            data = json.loads(node.text())
        except (json.JSONDecodeError, TypeError):
            continue
        stack = [data]
        while stack:
            obj = stack.pop()
            if isinstance(obj, list):
                stack.extend(obj)
            elif isinstance(obj, dict):
                t = obj.get("@type", "")
                types = t if isinstance(t, list) else [t]
                if any(str(x).lower() == "recipe" for x in types):
                    return True
                stack.extend(obj.get("@graph", []))
    return False


# Isolated section title: whole element text is a capitalized "Ingredients"
# word in any pack language, optional trailing colon — not mid-sentence
# (PO 2026-07-14; multilingual per B5.5 after arab.it false-no: pages said
# "Ingredienti:" and the English-only regex missed them).
_ISOLATED_INGREDIENTS = re.compile(
    r"^(Ingredients|Ingredienti|Ingredientes|Ingrédients|Zutaten|Składniki"
    r"|Ingrediënten|Ингредиенты|Malzemeler|Ainekset|Ingredienser|Suroviny"
    r"|Ingredience|Hozzávalók|材料|食材|用料|配料)\s*:?$"    # B5.7: +cs "Ingredience", +CJK
)

# Languages the content-signal vocabulary can actually read. A confident 'no'
# is only allowed when the page's primary language is in this set — otherwise
# zero signals means "we can't read it", not "no recipe here" (B5.7, akazake.com
# false-no: a pure Japanese recipe site scored zero on European-only signals).
COVERED_LANGUAGES = {
    "en", "de", "fr", "es", "it", "pt", "nl", "pl", "cs", "ru",
    "sv", "da", "no", "nn", "fi", "tr", "hu", "ja", "zh",
}


def language_covered(primary_language: str | None) -> bool:
    return bool(primary_language) and primary_language in COVERED_LANGUAGES

# Recipe token anywhere in a link PATH (looser than pack prefixes — catches
# /recipe-index, /recipe/breakfast-recipes/, nav items; B5.5, PO 2026-07-16)
# --- CDX circuit breaker (19-JUL) ------------------------------------------
# index.commoncrawl.org is a single shared host. When it stops answering — as it
# did after R4.2 overloaded it — every domain that reaches the CDX path queues
# behind it and the batch stalls with no completions, so no gate can fire. After
# CDX_FAILURE_LIMIT consecutive empty results it is treated as unavailable for
# the rest of the process and skipped; a success resets the count.
CDX_FAILURE_LIMIT = 5
_cdx_failures = 0


def cdx_record_result(got_urls: bool) -> None:
    global _cdx_failures
    _cdx_failures = 0 if got_urls else _cdx_failures + 1


def cdx_available() -> bool:
    return _cdx_failures < CDX_FAILURE_LIMIT


def cdx_reset() -> None:
    """Batch boundary: a new run re-tests the host."""
    global _cdx_failures
    _cdx_failures = 0


# Seconds between "still running" lines. A long batch must never look frozen:
# with 200 domains in flight a slow cohort can be silent for minutes.
HEARTBEAT_S = 30.0

RECIPE_URL_TOKEN = re.compile(
    r"recipe|rezept|recette|ricett|recet|receit|przepis|opskrift|oppskrift"
    r"|resepti|tarif|рецепт",
    re.I,
)


# --- B14b: language resolution with recorded provenance ----------------------
# Before B14b, `language` was simply langs[0] — i.e. the <html lang> attribute
# whenever present, with no cross-check. Three failure modes came out of the
# 18-JUL pilot review, all silent:
#   chefkoch.de       → 'en'  : German portal, CMS default lang="en" won
#   weber.com         → 'de'  : US/English domain that geo-redirects to
#                               /CH/de/home/ — the crawler's location was
#                               recorded as the site's language
#   supertoinette.com → NULL  : no <html lang>, no usable body text
# Language tier is a primary crawl filter (§ C.6), so a wrong value silently
# mis-tiers a domain. The fix records HOW the language was decided
# (`language_source`) and flags doubt, rather than guessing more confidently.

# ccTLD → language lives in common/language_tiers.py (B14d): the qualifier and
# the R4 router must not drift apart on what a .de means.
_LOCALE_SEGMENT = re.compile(r"^[a-z]{2}([-_][a-z]{2})?$", re.I)


def locale_segments(path: str) -> set[str]:
    """Path segments that look like a locale marker: /de/, /de-DE/, /CH/de/."""
    return {
        seg.lower() for seg in path.split("/")
        if seg and _LOCALE_SEGMENT.match(seg)
    }


def is_geo_redirect(requested: str | None, final: str | None) -> bool:
    """True when the landing URL added a locale marker the request did not have.
    The weber.com shape: https://weber.com/ → https://www.weber.com/CH/de/home/.
    Whatever language such a page is in describes the redirect target, not the
    site — the crawler's location leaking into the data."""
    if not requested or not final or requested == final:
        return False
    gained = locale_segments(urlsplit(final).path) - locale_segments(
        urlsplit(requested).path
    )
    return bool(gained)


def resolve_language(
    domain: str,
    html_lang: str | None,
    body_langs: list[str],
    requested_url: str | None = None,
    final_url: str | None = None,
) -> tuple[str | None, str, list[str]]:
    """(language, source, flags). `source` records how the value was decided so
    ranking can treat a weak determination differently from a strong one; it is
    never a silent overwrite. Precedence is evidence quality, not convenience:
    an unambiguous ccTLD outranks a declaration a CMS may have defaulted, and
    body text outranks a declaration that contradicts it."""
    body = [b for b in body_langs if b]
    tld = domain.rsplit(".", 1)[-1].lower()
    tld_lang = CCTLD_LANGUAGE.get(tld)
    flags: list[str] = []

    if is_geo_redirect(requested_url, final_url):
        flags.append("geo_redirect")
        # The sample describes the redirect target. A ccTLD is independent
        # evidence and still trustworthy; a gTLD leaves the site's own language
        # genuinely unestablished — record what was seen, flag it, and let
        # ranking withhold auto-tiering rather than invent a confident answer.
        if tld_lang:
            return tld_lang, "tld", flags
        seen = html_lang or (body[0] if body else None)
        return seen, "geo_suspect", flags

    if not html_lang and not body:
        return (tld_lang, "tld", ["no_content_signal"]) if tld_lang else (
            None, "none", ["no_signal"]
        )

    if tld_lang:
        # Flag when ANY signal contradicts the ccTLD, not only when all do:
        # chefkoch.de declared lang="en" while its body text read as German, so
        # a "does any signal agree" test would have stayed silent on exactly the
        # case that motivated this.
        if (html_lang and html_lang != tld_lang) or (body and body[0] != tld_lang):
            flags.append("tld_detection_disagree")   # chefkoch.de: .de vs lang="en"
        return tld_lang, "tld", flags

    if html_lang and body:
        if html_lang == body[0]:
            return html_lang, "agreement", flags
        # Content beats declaration: a wrong CMS default is common, prose in the
        # wrong language is not.
        flags.append("html_body_disagree")
        return body[0], "body_over_html", flags

    if html_lang:
        return html_lang, "html_lang", flags
    return body[0], "body_text", flags


# --- B15a: sampled-HTML capture (qualified domains only) ---------------------
# Written as one gzipped JSON-lines file per domain: {url, html} per line.
# One file per domain (not per page) keeps the directory to ~1 entry per
# qualified domain and makes "give me everything for this site" a single read —
# the shape extraction prototyping actually wants.

MAX_STORED_PAGE_BYTES = 500_000     # a 5 MB page adds nothing a 500 KB one lacks
MAX_STORED_PAGES = 12               # sampling can hop; cap the tail


def sampled_html_dir() -> pathlib.Path:
    cfg = load_config()
    configured = cfg.get("qualification", {}).get("sampled_html_dir")
    return ROOT / (configured or "staging/qualify_html")


def store_sampled_html(domain: str, pages: list[tuple[str, str]]) -> pathlib.Path | None:
    """Persist sampled pages for one qualified domain. Best-effort: a storage
    failure must never change a verdict or kill a 5,000-domain batch, so every
    error is swallowed after the first — the evidence row is the product here,
    the HTML is a by-product."""
    if not pages:
        return None
    out_dir = sampled_html_dir()
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        # Domain is safe as a filename (DNS charset), but guard traversal anyway.
        safe = domain.replace("/", "_").replace("..", "_")
        path = out_dir / f"{safe}.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            for url, html in pages[:MAX_STORED_PAGES]:
                if not html:
                    continue
                fh.write(json.dumps(
                    {"url": url, "html": html[:MAX_STORED_PAGE_BYTES]},
                    ensure_ascii=False,
                ) + "\n")
        return path
    except OSError:
        return None                 # disk full / permissions: keep qualifying


def _has_isolated_ingredients_label(tree: HTMLParser) -> bool:
    # b/td/th/li/font added by B5.6: arab.it marks sections as
    # <td><b>Ingredienti:</b></td> — 1990s table markup, selector gap not
    # language gap.
    for node in tree.css("h1,h2,h3,h4,h5,h6,p,div,span,strong,label,dt,b,td,th,li,font"):
        text = node.text(strip=True)
        if text and _ISOLATED_INGREDIENTS.match(text):
            return True
    return False


SIGNAL_WEIGHTS = {
    "schema_microdata": 1,          # itemtype schema.org/Recipe
    "ingredient_markup": 1,         # ingredient-class list items / itemprop
    "ingredient+instruction_headings": 1,   # both word families in headings (11 languages)
    "recipe_plugin_css": 1,         # wprm-/tasty-recipes/mv-create/recipe-card markers
    "isolated_ingredients_label": 2,  # element text exactly 'Ingredients(:)' — PO 2026-07-14
    "recipe_listing_page": 1,       # ≥15 internal links under a recipe prefix (PO 2026-07-15)
    "recipe_directory_leaf": 1,     # leaf page under a vocabulary-confirmed recipe directory (B5.7)
}

LISTING_LINK_THRESHOLD = 15

# B5.7: a domain is a recipe site on STRUCTURE alone when at least this many
# distinct leaf pages sit under a confirmed recipe directory — even with zero
# readable content signals (the /recepty/, /recipe/ directory the PO pointed to;
# language-independent, unlike the per-language content vocabulary).
DIRECTORY_LEAF_YES = 3

# Pagination/index segments masquerading as leaf pages (frasi.net: /ricette/
# antipasti/pagina12.htm ends '.htm' so is_leaf_like called it a recipe). These
# are listing pages, never recipe leaves — excluded from leaf sampling and from
# the recipe-directory-leaf count.
_PAGINATION_SEG = re.compile(
    r"^(pagina|page|seite|strona|sida|sivu|pagina|pag|pg|p|страница)\d+$", re.I
)


def is_pagination(url: str) -> bool:
    segs = [s for s in urlsplit(url).path.split("/") if s]
    if not segs:
        return False
    last = re.sub(r"\.(html?|asp|php)$", "", segs[-1], flags=re.I)
    return bool(_PAGINATION_SEG.match(last))


def _sample_key(url: str) -> tuple[str, str]:
    """Host-variant identity: 'www.' and case folded off the host so
    www/bare/trailing-slash aliases collapse to one sample (B5.7: farmarsky
    sampled the same recipe three times as host variants)."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    return host, parts.path.rstrip("/")


def dedup_host_variants(urls: list[str]) -> list[str]:
    out, seen = [], set()
    for u in urls:
        key = _sample_key(u)
        if key not in seen:
            seen.add(key)
            out.append(u)
    return out


def pack_prefixes(
    urls: list[str], packs: dict[str, list[re.Pattern[str]]]
) -> list[str]:
    """Recipe-directory prefixes confirmed by language-pack vocabulary ONLY (no
    dominant-segment clustering). These are the directories trusted for the
    structural recipe-directory-leaf signal — a clustered '/products/' must
    never qualify (B5.7)."""
    prefixes: set[str] = set()
    for url in urls:
        path = urlsplit(url).path or "/"
        for patterns in packs.values():
            for pattern in patterns:
                m = pattern.search(path)
                if m:
                    prefixes.add(m.group(0))
    return sorted(prefixes)


def is_directory_leaf(url: str, vocab_prefixes: list[str]) -> bool:
    """True when the page is an individual leaf under a vocabulary-confirmed
    recipe directory — the language-independent 'this is a recipe entry'
    signal the PO asked for (a recipe directory of leaf pages IS a recipe
    site). Pagination/index pages under the prefix do not count."""
    if not vocab_prefixes or is_pagination(url):
        return False
    path = urlsplit(url).path
    return is_leaf_like(url) and any(p in path for p in vocab_prefixes)


def is_recipe_listing(html: str, domain: str, prefixes: list[str]) -> bool:
    """Page whose body is a directory of recipe links — evidence of a recipe
    site even when the page itself has no recipe markup (portals, /recipe-index
    hubs). Counts same-domain links under known prefixes OR carrying a recipe
    token in the path (B5.5: prefixes no longer required)."""
    count = 0
    for url in internal_links(html, domain):
        path = urlsplit(url).path
        if any(p in path for p in prefixes) or RECIPE_URL_TOKEN.search(path):
            count += 1
            if count >= LISTING_LINK_THRESHOLD:
                return True
    return False


def nav_recipe_links(homepage_links: list[str]) -> list[str]:
    """Links whose path carries a recipe token (e.g. /recipe-index/, /recetas/)
    — what a human reads off the nav menu. Used as listing seeds and as
    domain-level evidence (B5.5)."""
    return [
        u for u in homepage_links if RECIPE_URL_TOKEN.search(urlsplit(u).path)
    ]


# Anchor TEXT that reads as a bare recipe menu item. Complements
# RECIPE_URL_TOKEN for sites whose recipe section lives on a tokenless path
# (B5.6: menu says "Recipes"/"RECETAS"/"Ricette", href says /cook/).
NAV_RECIPE_TEXT = re.compile(
    r"^(recipes?|recetas?|ricette|recettes?|rezepte?|receitas?|recepten"
    r"|recept|opskrifter|oppskrifter|przepisy|reseptit|tarifler|рецепты)\s*:?$",
    re.I,
)


def nav_recipe_text_links(html: str, domain: str) -> list[str]:
    """Internal links whose anchor text is a recipe menu word — nav evidence
    and hop seeds even when the URL path carries no recipe token (B5.6)."""
    tree = HTMLParser(html)
    out = []
    for a in tree.css("a[href]"):
        text = a.text(strip=True)
        if not text or len(text) > 40 or not NAV_RECIPE_TEXT.match(text):
            continue
        c = _canonical_internal(a.attributes.get("href") or "", domain)
        if c:
            out.append(c)
    return list(dict.fromkeys(out))


def needs_weakness_hop(jsonld_hits: int, scores: list[int]) -> bool:
    """B5.6: samples were fetched but the sampler landed on category/lazy-load
    listing pages — every page weak (bare-slug blogs: pumpkinnspice,
    smalltownwoman, mythreeseasons; lazy-load indexes: ricardocuisine). True
    when the current evidence cannot reach 'yes': no JSON-LD and fewer than 2
    pages with score ≥2 — a hop from a nav/index seed may find real leaf pages."""
    if jsonld_hits > 0 or not scores:
        return False
    return sum(1 for s in scores if s >= 2) < 2


def weakness_resample(hop_links: list[str], sampled: list[str], k: int) -> list[str]:
    """≤k leaf links off a listing/index page for the weakness hop: excludes
    already-sampled URLs and category/tag trees (the pages that scored ≤1 in
    the first place); many-hyphen slugs first — post titles, not categories."""
    out = []
    for u in hop_links:
        path = urlsplit(u).path
        if not is_leaf_like(u) or u in sampled:
            continue
        if "/category/" in path or "/tag/" in path or is_pagination(u):
            continue        # B5.7: pagination .htm pages are listings, not leaves (frasi.net)
        out.append(u)
    out.sort(key=lambda u: (
        -urlsplit(u).path.count("-"),
        0 if RECIPE_URL_TOKEN.search(urlsplit(u).path) else 1,
    ))
    return out[:k]


def recipe_signals(html: str) -> list[str]:
    """Named recipe signals present on a page (audit-grade: names, not numbers)."""
    tree = HTMLParser(html)
    lowered = html.lower()
    signals = []
    if 'itemtype' in lowered and 'schema.org/recipe' in lowered:
        signals.append("schema_microdata")
    if tree.css_first('[class*="ingredient"] li, li[class*="ingredient"], [itemprop="recipeIngredient"]'):
        signals.append("ingredient_markup")
    heading_text = " ".join(
        n.text(strip=True).lower() for n in tree.css("h1,h2,h3,h4")
    )
    if any(w in heading_text for w in INGREDIENT_WORDS) and any(
        w in heading_text for w in INSTRUCTION_WORDS
    ):
        signals.append("ingredient+instruction_headings")
    if any(marker in lowered for marker in RECIPE_PLUGIN_MARKERS):
        signals.append("recipe_plugin_css")
    if _has_isolated_ingredients_label(tree):
        signals.append("isolated_ingredients_label")
    return signals


def recipe_score(html: str) -> int:
    """Weighted sum of recipe_signals — ≥2 on a page is a strong positive
    without JSON-LD. Semantics unchanged from CAL1 #4 (B5.1b weights)."""
    return sum(SIGNAL_WEIGHTS[s] for s in recipe_signals(html))


def detect_paywall(html: str) -> bool:
    lowered = html.lower()
    if any(m in lowered for m in PAYWALL_MARKERS):
        return True
    return '"isaccessibleforfree":false' in lowered.replace(" ", "")


def detect_bot_protection(status: int | None, html: str | None) -> str | None:
    """Challenge markers must appear in <title> or a tiny-body page — not as
    incidental substrings in normal HTML (CAL1: 'captcha' in unrelated markup)."""
    if html:
        tree = HTMLParser(html)
        title_node = tree.css_first("title")
        title = (title_node.text(strip=True) if title_node else "").lower()
        if any(m in title for m in BOT_MARKERS):
            return "challenge_page"
        body_text = ""
        if tree.body:
            body_text = tree.body.text(separator=" ", strip=True)
        tiny = len(html) < 2500 or len(body_text) < 200
        if tiny:
            lowered = html.lower()
            if any(m in lowered for m in BOT_MARKERS):
                return "challenge_page"
    if status in (403,):
        return "403_wall"
    if status in (429, 503):
        return "rate_limited"
    return None


def is_leaf_like(url: str) -> bool:
    """True for slug-like last segments (recipe pages), False for category indexes."""
    segs = [s for s in urlsplit(url).path.split("/") if s]
    if not segs:
        return False
    last = segs[-1].lower()
    if last.endswith((".html", ".htm")):
        return True
    # B5.8: numeric-ID recipe pages (nourriture.ru /recipes/10008). ≥4 digits
    # distinguishes an article ID from /p/2 pagination; is_pagination still
    # screens explicit pagination words.
    stem = re.sub(r"\.(html?|asp|php)$", "", last)
    if stem.isdigit() and len(stem) >= 4:
        return True
    # one hyphen + length, or ≥2 hyphens — avoids bare /recipes/chicken/
    if last.count("-") >= 2:
        return True
    if last.count("-") >= 1 and len(last) >= 10:
        return True
    return False


def looks_like_listing(url: str) -> bool:
    """Category/index URL under a recipe tree — useful as a second-hop source."""
    segs = [s for s in urlsplit(url).path.split("/") if s]
    if not segs:
        return False
    last = segs[-1]
    return "-" not in last and not last.endswith((".html", ".htm"))


# --- sitemap / robots / prefixes ----------------------------------------------

_LOC = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.S)
_CDATA = re.compile(r"^<!\[CDATA\[(.*?)\]\]>$", re.S)


def _strip_cdata(text: str) -> str:
    m = _CDATA.match(text)
    return m.group(1).strip() if m else text


def parse_sitemap(xml_text: str) -> tuple[str, list[str]]:
    """Returns ('index'|'urlset', [loc, ...]). <loc> values wrapped in CDATA
    are unwrapped (B5.6: canalcocina.es shipped 5/5 unfetchable
    '<![CDATA[…]]>' sample URLs; the wrapper is legal sitemap XML)."""
    kind = "index" if "<sitemapindex" in xml_text[:2000] else "urlset"
    return kind, [_strip_cdata(u.strip()) for u in _LOC.findall(xml_text)]


def load_language_packs() -> dict[str, list[re.Pattern[str]]]:
    import yaml

    raw = yaml.safe_load((ROOT / "input" / "language_packs.yaml").read_text())
    return {
        lang: [re.compile(p, re.I) for p in patterns]
        for lang, patterns in raw.items()
    }


def derive_prefixes(
    urls: list[str],
    packs: dict[str, list[re.Pattern[str]]],
    *,
    cluster_from: list[str] | None = None,
) -> list[str]:
    """Recipe path prefixes: language-pack regex matches on `urls`, plus
    dominant-first-segment clustering on `cluster_from` only (≥50%, ≥4 URLs).

    Clustering defaults to `urls` when `cluster_from` is omitted (unit tests).
    Live qualify passes `cluster_from=observed` so homepage noise cannot invent
    junk prefixes like `/ee/` (CAL1 / § C.5)."""
    prefixes: set[str] = set()
    for url in urls:
        path = urlsplit(url).path or "/"
        for patterns in packs.values():
            for pattern in patterns:
                m = pattern.search(path)
                if m:
                    prefixes.add(m.group(0))

    cluster_urls = urls if cluster_from is None else cluster_from
    first_segments: dict[str, int] = {}
    parsed = 0
    for url in cluster_urls:
        path = urlsplit(url).path or "/"
        segs = [s for s in path.split("/") if s]
        if segs:
            parsed += 1
            first_segments[f"/{segs[0]}/"] = first_segments.get(f"/{segs[0]}/", 0) + 1
    if parsed >= 4:
        top, count = max(first_segments.items(), key=lambda kv: kv[1])
        if count / parsed >= 0.5:
            prefixes.add(top)
    return sorted(prefixes)


def robots_analysis(
    robots_text: str, domain: str, prefixes: list[str]
) -> tuple[list[str], float | None, list[str]]:
    """(excluded_prefixes, crawl_delay, sitemap_urls) from a robots.txt body."""
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots_text.splitlines())
    ua = REALISTIC_HEADERS["User-Agent"]
    excluded = [p for p in prefixes if not rp.can_fetch(ua, f"https://{domain}{p}")]
    delay = rp.crawl_delay(ua)
    sitemaps = [
        urljoin(f"https://{domain}/", line.split(":", 1)[1].strip())
        for line in robots_text.splitlines()
        if line.lower().startswith("sitemap:")
    ]
    sitemaps = [u for u in sitemaps if urlsplit(u).scheme in ("http", "https")]
    return excluded, float(delay) if delay else None, sitemaps


def _canonical_internal(href: str, domain: str) -> str | None:
    """Canonical same-domain URL for an href, or None (offsite / non-http /
    skip-ruled). Shared by internal_links and nav_recipe_text_links."""
    # urljoin/urlsplit parse hostile input and raise on it: an href containing an
    # unbalanced '[' is read as an IPv6 literal and raises ValueError. Guarding only
    # canonicalize() left the two calls that actually touch page content unprotected,
    # and one malformed link on one page aborted a 2,500-domain run (D-8, 19-JUL).
    try:
        absolute = urljoin(f"https://{domain}/", href)
        parts = urlsplit(absolute)
        if parts.scheme not in ("http", "https"):
            return None
        if get_sld(parts.hostname or "") != domain:
            return None
        c = canonicalize(absolute)
    except ValueError:
        return None
    return c if skip(c) is None else None


def internal_links(html: str, domain: str) -> list[str]:
    tree = HTMLParser(html)
    out = []
    for a in tree.css("a[href]"):
        c = _canonical_internal(a.attributes.get("href") or "", domain)
        if c:
            out.append(c)
    return list(dict.fromkeys(out))  # dedup, order-preserving


def pick_sample_urls(
    prefixes: list[str],
    sitemap_locs: list[str],
    homepage_links: list[str],
    observed: list[str],
    k: int,
) -> list[str]:
    """Sample candidates in evidence order. Within each tier, leaf-like URLs
    rank before listing/index URLs. Fallbacks fill zero-sample cases when
    prefixes are empty or only index links exist under a prefix."""

    def under_prefix(url: str) -> bool:
        if not prefixes:
            return False
        path = urlsplit(url).path
        return any(p in path for p in prefixes)

    def leaves_then_rest(urls: list[str]) -> list[str]:
        leaves = [u for u in urls if is_leaf_like(u)]
        rest = [u for u in urls if u not in leaves]
        return leaves + rest

    ranked: list[str] = []
    ranked += leaves_then_rest(list(observed))
    ranked += leaves_then_rest([u for u in sitemap_locs if under_prefix(u)])
    ranked += leaves_then_rest([u for u in homepage_links if under_prefix(u)])
    # Fallbacks when prefix filtering yields nothing (or only non-leaves later):
    ranked += [u for u in homepage_links if is_leaf_like(u)]
    ranked += [u for u in sitemap_locs if is_leaf_like(u)]
    # Listing pages under prefix — kept so a second hop has a seed URL
    ranked += [
        u for u in homepage_links + sitemap_locs
        if under_prefix(u) and looks_like_listing(u)
    ]

    out: list[str] = []
    for u in ranked:
        if u not in out:
            out.append(u)
        if len(out) == k:
            break
    return out


def expand_samples_via_listing(
    samples: list[str],
    listing_links: list[str],
    prefixes: list[str],
    k: int,
) -> list[str]:
    """Fill remaining sample slots with leaf URLs found on one listing page."""
    def under_prefix(url: str) -> bool:
        if not prefixes:
            return True
        path = urlsplit(url).path
        return any(p in path for p in prefixes)

    out = [u for u in samples if is_leaf_like(u)]
    for u in listing_links:
        if not is_leaf_like(u) or not under_prefix(u):
            continue
        if u not in out:
            out.append(u)
        if len(out) == k:
            break
    if len(out) < k:
        for u in samples:
            if u not in out:
                out.append(u)
            if len(out) == k:
                break
    return out[:k]


def classify(
    jsonld_hits: int,
    scores: list[int],
    fetched: int,
    *,
    access_blocked: bool = False,
    sampled: int = 0,
    on_prefix_fetched: int | None = None,
    non_shell_fetched: int | None = None,
    directory_leaf_pages: int = 0,
    language_covered_: bool = True,
) -> str:
    """Verdicts: yes / no / ambiguous / limited_data / blocked
    (criteria in `domain-classifications.md`, PO-validated 2026-07-18).

    - ``yes`` — Recipe JSON-LD (Y1), or recipe markup (score ≥2) on ≥2 pages
      (Y2), or ≥DIRECTORY_LEAF_YES distinct leaf pages under a vocabulary-
      confirmed recipe directory (Y3, language-independent).
    - ``no`` — ≥3 real recipe-section pages read, zero signals on all, in a
      covered language (N1–N5). Conservative: only asserted when we genuinely
      looked at recipe-section content and found nothing.
    - ``ambiguous`` — ≥3 recipe-section pages read, signals genuinely weak/mixed
      (best page <2, no JSON-LD). The human grey zone.
    - ``limited_data`` — we got SOME data but not enough, and a human or a
      targeted machine step can still resolve it: <3 pages fetchable (L1), all
      JS shells (L4), off-section only (L5), or uncovered language (L6).
    - ``blocked`` — NO data obtained: access wall (B1), nothing discoverable
      (B2, sampled==0), or DNS failure (B3, handled before this call). No human
      review value."""
    if access_blocked:
        return "blocked"                       # B1
    if jsonld_hits > 0 or sum(1 for s in scores if s >= 2) >= 2:
        return "yes"                           # Y1 / Y2
    if directory_leaf_pages >= DIRECTORY_LEAF_YES:
        return "yes"                           # Y3 — structural recipe directory
    if sampled == 0:
        return "blocked"                       # B2 — nothing discoverable
    if fetched < 3:
        return "limited_data"                  # L1 — found URLs, too few fetched
    if jsonld_hits == 0 and all(s == 0 for s in scores):
        if non_shell_fetched is not None and non_shell_fetched < 3:
            return "limited_data"              # L4 — JS shells, needs render
        if on_prefix_fetched is not None and on_prefix_fetched < 2:
            return "limited_data"              # L5 — recipe section not sampled
        if not language_covered_:
            return "limited_data"              # L6 — can't read this language
        return "no"                            # N1–N5
    return "ambiguous"                          # real content, weak/mixed signals


def access_blocked(
    bot: str | None, home_status: int | None, fetched: int
) -> bool:
    """True when we could not obtain sample content due to access controls."""
    if fetched > 0:
        return False
    if bot in ("challenge_page", "403_wall"):
        return True
    if home_status is not None and home_status >= 400:
        return True
    return False


# --- per-domain orchestration --------------------------------------------------

@dataclass
class QualifyResult:
    domain: str
    evidence: dict = field(default_factory=dict)
    samples: list[str] = field(default_factory=list)
    samples_detail: list[dict] = field(default_factory=list)  # audit: url, status, jsonld, signals, shell


def verdict_reason(cls: str, jsonld_hits: int, scores: list[int], fetched: int,
                   sampled: int, bot: str | None, cdx_urls: int,
                   on_prefix_fetched: int | None = None,
                   directory_leaf_pages: int = 0,
                   non_shell_fetched: int | None = None,
                   language_covered_: bool = True,
                   primary_language: str | None = None) -> str:
    """One plain-language sentence: why this verdict (PO audit requirement)."""
    if cls == "blocked":
        if sampled == 0 and not bot:
            return "no sample URLs discoverable" + (" (CDX also empty)" if cdx_urls == 0 else "")
        return f"access wall ({bot or 'HTTP hard-fail'}) — no data could be obtained"
    if cls == "yes":
        if jsonld_hits:
            return f"JSON-LD Recipe found on {jsonld_hits}/{fetched} sampled pages"
        strong = sum(1 for s in scores if s >= 2)
        if strong >= 2:
            return f"recipe markup (score ≥2) on {strong}/{fetched} sampled pages"
        return (f"{directory_leaf_pages} distinct leaf pages under a confirmed recipe"
                " directory — structural recipe site")
    if cls == "no":
        return f"zero recipe signals on all {fetched} sampled pages (incl. ≥2 on recipe prefixes)"
    if cls == "limited_data":
        if fetched < 3:
            return f"only {fetched} of {sampled} sample pages fetchable — below the 3 needed to judge"
        if non_shell_fetched is not None and non_shell_fetched < 3:
            return f"all {fetched} fetched pages are JS shells — content unknown, browser render needed"
        if on_prefix_fetched is not None and on_prefix_fetched < 2:
            return (f"only {on_prefix_fetched} of {fetched} fetched pages were in the recipe section"
                    " — recipe area not sampled")
        if not language_covered_:
            return (f"zero signals but page language '{primary_language or '?'}' is outside the"
                    " signal vocabulary — cannot read it")
        return f"insufficient data on {fetched} pages"
    # ambiguous — real content, genuinely weak signals
    strongest = max(scores) if scores else 0
    return f"weak signals only (best page score {strongest}, no JSON-LD) on {fetched} pages"


async def _polite(client, sched, domain, url) -> FetchResult:
    while not sched.try_acquire(domain):
        await asyncio.sleep(min(sched.wait_time(domain), 1.0) or 0.05)
    result = await fetch_t1(url, client)
    sched.record_response(domain, result.outcome)
    return result


async def qualify_domain(
    domain: str,
    client: httpx.AsyncClient,
    sched: PolitenessScheduler,
    packs: dict,
    observed_urls: list[str] | None = None,
    cdx_crawls: list[str] | None = None,
    cc_prefixes: list[str] | None = None,
    local_cc_urls: list[str] | None = None,   # B16: sample URLs from the local scan
) -> QualifyResult:
    cfg = load_config()["qualification"]
    r = QualifyResult(domain)
    ev = r.evidence

    try:
        socket.getaddrinfo(domain, 443)
        ev["dns_ok"] = 1
    except socket.gaierror:
        try:
            socket.getaddrinfo(f"www.{domain}", 443)
            ev["dns_ok"] = 1
        except socket.gaierror:
            ev["dns_ok"] = 0
            ev["language"] = None
            ev["is_recipe_site"] = "blocked"     # B5.8: DNS failure = no data (B3)
            ev["classifier_notes"] = json.dumps(
                {"reason_class": "dns_failed", "reason": "DNS did not resolve"}
            )
            return r

    home = await _polite(client, sched, domain, f"https://{domain}/")
    ev["http_ok"] = 1 if home.outcome == "ok" else 0
    # 18-JUL: record where the homepage actually landed. Not interpreted here —
    # geo/language redirects make `language` describe the crawler's location, so
    # the redirect is stored and the pattern queried once R4 has a corpus.
    ev["final_url"] = home.final_url
    home_status = home.http_status
    bot = detect_bot_protection(home.http_status, home.html)

    langs: list[str] = []
    html_lang: str | None = None
    body_langs: list[str] = []
    homepage_links: list[str] = []
    if home.html:
        tree = HTMLParser(home.html)
        html_node = tree.css_first("html")
        if html_node and (lang := (html_node.attributes.get("lang") or "")[:2].lower()):
            html_lang = lang
            langs.append(lang)
        body_text = tree.body.text(separator=" ", strip=True)[:2000] if tree.body else ""
        if body_text:
            body_langs = _fasttext_langs(body_text)
            langs += body_langs
        homepage_links = internal_links(home.html, domain)
    langs = list(dict.fromkeys(langs))
    ev["languages"] = json.dumps(langs[:3])
    # B14b: was `langs[0]` — the <html lang> attribute unconditionally. Now
    # resolved across ccTLD / declaration / body text with the deciding signal
    # recorded, because language tier is a primary crawl filter (§ C.6).
    primary_language, language_source, language_flags = resolve_language(
        domain, html_lang, body_langs,
        requested_url=f"https://{domain}/", final_url=home.final_url,
    )
    ev["language"] = primary_language
    ev["language_source"] = language_source

    robots = await _polite(client, sched, domain, f"https://{domain}/robots.txt")
    robots_text = robots.html if robots.outcome == "ok" and robots.html else ""
    ev["robots_txt"] = robots_text or None

    observed = observed_urls or []
    cdx_used = 0
    local_used = 0

    _, crawl_delay, robots_sitemaps = robots_analysis(robots_text, domain, [])
    ev["robots_crawl_delay"] = crawl_delay

    sitemap_locs: list[str] = []
    sitemap_multiplier = 1      # index sitemaps: children × per-child match (est)
    sitemap_candidates = robots_sitemaps or [
        f"https://{domain}/sitemap.xml",
        f"https://{domain}/wp-sitemap.xml",
    ]
    used_sitemaps: list[str] = []
    for sm_url in sitemap_candidates[:2]:
        sm = await _polite(client, sched, domain, sm_url)
        if sm.outcome != "ok" or not sm.html:
            continue
        kind, locs = parse_sitemap(sm.html)
        used_sitemaps.append(sm_url)
        if kind == "urlset":
            sitemap_locs = locs
            break
        # index: try up to 3 children until we get locs (CAL1 zero-sample fix)
        if locs:
            for child_url in locs[:3]:
                child = await _polite(client, sched, domain, child_url)
                if child.outcome != "ok" or not child.html:
                    continue
                _, child_locs = parse_sitemap(child.html)
                if child_locs:
                    sitemap_locs = child_locs
                    sitemap_multiplier = len(locs)
                    break
            break
    ev["sitemap_urls"] = json.dumps(used_sitemaps)

    k = cfg["sample_urls_per_domain"]
    # B16: prefer the locally extracted CC URLs. A1 saw these paths and discarded
    # them, which is why qualification had to re-ask the CDX API — a single
    # rate-limited host that serialised 200 concurrent domains and stalled R4.2.
    # A local lookup has no bucket, no backoff and no shared queue.
    if not observed and local_cc_urls:
        observed = list(local_cc_urls)
        local_used = len(observed)
    if not observed and cdx_crawls and cdx_available():
        # B5.3: no observed evidence → real matched URLs from the CC index.
        # B5.6: only when sitemap/homepage cannot already supply k leaf
        # samples — index.commoncrawl.org is a shared, throttle-prone
        # dependency, not a default source.
        provisional = pick_sample_urls(
            derive_prefixes(homepage_links + sitemap_locs, packs, cluster_from=[]),
            sitemap_locs, homepage_links, [], k,
        )
        if sum(1 for u in provisional if is_leaf_like(u)) < k:
            from discovery.cdx_sample import cdx_sample_urls

            pack_patterns = [p for patterns in packs.values() for p in patterns]
            observed = await cdx_sample_urls(
                domain, cdx_crawls, client, sched, pack_patterns,
                prefixes=cc_prefixes,   # B5.4: aim at known matched prefixes,
            )                           # not the alphabetic head of domain/*
            cdx_used = len(observed)
            cdx_record_result(bool(observed))

    # Pack matches may use homepage links; clustering is observed-only (§ C.5 / CAL1).
    prefixes = derive_prefixes(
        observed + homepage_links + sitemap_locs, packs, cluster_from=observed
    )
    ev["recipe_path_prefixes"] = json.dumps(prefixes)
    excluded, _, _ = robots_analysis(robots_text, domain, prefixes)
    ev["robots_excluded_prefixes"] = json.dumps(excluded)

    est: int | None = None
    est_method: str | None = None
    if prefixes and sitemap_locs:
        matched = sum(1 for u in sitemap_locs if any(p in urlsplit(u).path for p in prefixes))
        est = matched * sitemap_multiplier
        est_method = "sitemap"
    ev["est_recipe_count"] = est
    ev["est_method"] = est_method
    candidates = dedup_host_variants(pick_sample_urls(
        prefixes, sitemap_locs, homepage_links, observed, k,
    ))
    samples = [u for u in candidates if is_leaf_like(u)]
    listing_seed = next((u for u in candidates if looks_like_listing(u)), None)
    if listing_seed is None and prefixes:
        listing_seed = next(
            (
                u for u in homepage_links + sitemap_locs
                if looks_like_listing(u)
                and any(p in urlsplit(u).path for p in prefixes)
            ),
            None,
        )
    nav_links = nav_recipe_links(homepage_links)
    nav_text_links = nav_recipe_text_links(home.html, domain) if home.html else []
    if listing_seed is None and nav_links:
        listing_seed = nav_links[0]     # B5.5: /recipe-index/-style nav link
    if listing_seed is None and nav_text_links:
        listing_seed = nav_text_links[0]    # B5.6: "Recipes" menu text, tokenless path
    hop_used: str | bool = False
    if len(samples) < k and listing_seed:
        listing_page = await _polite(client, sched, domain, listing_seed)
        bot = bot or detect_bot_protection(listing_page.http_status, listing_page.html)
        if listing_page.outcome == "ok" and listing_page.html:
            hop_used = "shortage"
            hop_links = internal_links(listing_page.html, domain)
            samples = expand_samples_via_listing(samples, hop_links, prefixes, k)
    if len(samples) < k:
        for u in candidates:
            if u not in samples:
                samples.append(u)
            if len(samples) == k:
                break
    r.samples = samples

    all_prefixes = list(dict.fromkeys(prefixes + (cc_prefixes or [])))
    jsonld_hits, fetched, scores, paywall, shell_pages, on_prefix = 0, 0, [], 0, 0, 0
    captured: list[tuple[str, str]] = []   # B15a: sampled HTML, written only on 'yes'

    async def sample_page(url: str, detail: dict | None = None) -> None:
        """Fetch one sample URL and fold its signals into the tallies.
        detail=None appends a fresh audit row; passing an existing row
        re-fetches it (retry pass)."""
        nonlocal jsonld_hits, fetched, paywall, shell_pages, on_prefix, bot
        page = await _polite(client, sched, domain, url)
        bot = bot or detect_bot_protection(page.http_status, page.html)
        if detail is None:
            detail = {"url": url, "status": page.http_status, "fetched": False,
                      "jsonld": False, "signals": [], "shell": None}
            r.samples_detail.append(detail)
        if page.outcome != "ok" or not page.html:
            detail["status"] = page.http_status
            detail["error"] = page.error
            return
        fetched += 1
        detail.update(fetched=True, status=page.http_status, error=None)
        if any(p in urlsplit(url).path for p in all_prefixes):
            on_prefix += 1
        shell = looks_like_js_shell(page.html)
        detail["shell"] = shell
        if shell:
            shell_pages += 1        # JS-only rate is measured, not assumed
        detail["jsonld"] = find_jsonld_recipe(page.html)
        if detail["jsonld"]:
            jsonld_hits += 1
        detail["signals"] = recipe_signals(page.html)
        captured.append((url, page.html))   # B15a: kept only if the verdict is 'yes'
        if is_recipe_listing(page.html, domain, all_prefixes):
            detail["signals"].append("recipe_listing_page")   # PO 2026-07-15
        scores.append(sum(SIGNAL_WEIGHTS[s] for s in detail["signals"]))
        paywall |= int(detect_paywall(page.html))

    for url in samples:
        await sample_page(url)

    # B5.5: one retry pass for failed sample fetches (transient errors)
    failed = [d for d in r.samples_detail if not d["fetched"]]
    if failed and fetched < 3:
        for detail in failed[:3]:
            await sample_page(detail["url"], detail)

    # B5.6: listing-hop on WEAKNESS — pages fetched but all weak (category /
    # lazy-load listings). Resample leaf links from up to 3 nav/index seeds
    # and score those pages too.
    hop_sampled: list[str] = []
    if needs_weakness_hop(jsonld_hits, scores):
        seeds = list(dict.fromkeys(
            ([listing_seed] if listing_seed else [])
            + nav_links[:2] + nav_text_links[:2]
        ))
        for seed in seeds[:3]:
            listing_page = await _polite(client, sched, domain, seed)
            bot = bot or detect_bot_protection(listing_page.http_status, listing_page.html)
            if listing_page.outcome != "ok" or not listing_page.html:
                continue
            hop_sampled = weakness_resample(
                internal_links(listing_page.html, domain),
                [d["url"] for d in r.samples_detail] + [seed], k,
            )
            if hop_sampled:
                break
        if hop_sampled:
            hop_used = "weakness"
            samples += hop_sampled
            r.samples = samples
            for url in hop_sampled:
                await sample_page(url)

    # B5.6: second escalation rung — still weak after the static hop means the
    # index pages lazy-load their recipe links (ricardocuisine class): the
    # earlier CDX skip-gate saw enough leaf URLs, but they were the wrong ones.
    # Prefix-targeted CDX supplies real archived recipe URLs instead.
    # B16 fix (19-JUL): the local URL table is consulted here too. B16 replaced
    # only the FIRST sampling path, so this second rung still called the CDX API
    # — a host that refuses this IP — and R4.2 stalled at 232/250 with single
    # domains sitting 60+ minutes in that queue. Up to 20 URLs per domain are
    # stored while only `k` are sampled, so unused ones are free extra samples.
    if needs_weakness_hop(jsonld_hits, scores) and local_cc_urls:
        already_sampled = {d["url"] for d in r.samples_detail}
        spare = [u for u in local_cc_urls if u not in already_sampled][:k]
        if spare:
            local_used += len(spare)
            hop_used = hop_used or "local_extra"
            samples += spare
            r.samples = samples
            for url in spare:
                await sample_page(url)

    if (needs_weakness_hop(jsonld_hits, scores)
            and cdx_used == 0 and not (observed_urls or []) and cdx_crawls
            and not local_cc_urls          # B16: local samples are the fallback
            and cdx_available()):
        from discovery.cdx_sample import cdx_sample_urls

        pack_patterns = [p for patterns in packs.values() for p in patterns]
        cdx_extra = await cdx_sample_urls(
            domain, cdx_crawls, client, sched, pack_patterns,
            prefixes=(cc_prefixes or prefixes),
        )
        cdx_used = len(cdx_extra)
        cdx_record_result(bool(cdx_extra))
        already = {d["url"] for d in r.samples_detail}
        cdx_new = [u for u in cdx_extra if u not in already][:k]
        if cdx_new:
            hop_used = "weakness+cdx"
            samples += cdx_new
            r.samples = samples
            for url in cdx_new:
                await sample_page(url)

    # B5.8: finalize the structural recipe-directory signal AFTER all sampling,
    # over every fetched URL — so directories discovered late by the hop/CDX
    # steps are recognised (farmtocurb `/blogs/recipes/` was found too late for
    # the old single-pass computation). Numeric-ID recipe pages now count as
    # leaves (nourriture `/recipes/10008`). Fold the signal into per-page scores
    # (Y2) and the distinct-leaf count (Y3).
    fetched_urls = [d["url"] for d in r.samples_detail if d["fetched"]]
    vocab_prefixes = pack_prefixes(
        observed + homepage_links + sitemap_locs + fetched_urls, packs
    )
    directory_leaf_slugs: set[tuple[str, str]] = set()
    for d in r.samples_detail:
        if d["fetched"] and not d["shell"] and is_directory_leaf(d["url"], vocab_prefixes):
            if "recipe_directory_leaf" not in d["signals"]:
                d["signals"].append("recipe_directory_leaf")
            directory_leaf_slugs.add(_sample_key(d["url"]))
    scores = [
        sum(SIGNAL_WEIGHTS[s] for s in d["signals"])
        for d in r.samples_detail if d["fetched"]
    ]
    directory_leaf_pages = len(directory_leaf_slugs)

    ev["jsonld_rate"] = (jsonld_hits / fetched) if fetched else None
    ev["paywall_markers"] = paywall
    ev["bot_protection"] = bot or "none"
    blocked = access_blocked(bot, home_status, fetched)
    on_prefix_arg = on_prefix if all_prefixes else None
    non_shell = fetched - shell_pages
    lang_ok = language_covered(primary_language)
    cls = classify(jsonld_hits, scores, fetched, access_blocked=blocked,
                   sampled=len(samples), on_prefix_fetched=on_prefix_arg,
                   non_shell_fetched=non_shell,
                   directory_leaf_pages=directory_leaf_pages,
                   language_covered_=lang_ok)
    # reason_class routes limited_data → its resolver, and blocked → its cause
    reason_class = None
    if cls == "blocked":
        reason_class = "access_wall" if blocked else "no_samples"   # B1 / B2
    elif cls == "limited_data":
        if fetched < 3:
            reason_class = "too_few_pages"        # L1
        elif non_shell < 3:
            reason_class = "js_rendered"          # L4 — browser render
        elif on_prefix < 2:
            reason_class = "off_section"          # L5 — recipe area not sampled
        else:
            reason_class = "language_barrier"     # L6 — uncovered language
    ev["is_recipe_site"] = cls
    # B15a — keep the pages we already fetched, for qualified domains only.
    # ~7 pages per domain are fetched, scored, and were previously discarded, so
    # anything wanted later (extraction prototyping, requalification after a
    # heuristic change, diagnosing a false yes like slavefreetrade.org) meant a
    # fresh polite hit on a site already touched. Storing on 'yes' only keeps it
    # to roughly a quarter of the full corpus.
    if cls == "yes" and captured:
        store_sampled_html(domain, captured)
    ev["classifier_notes"] = json.dumps(
        {
            "sampled": len(samples), "fetched": fetched, "scores": scores,
            "jsonld_hits": jsonld_hits, "js_shell_pages": shell_pages,
            "directory_leaf_pages": directory_leaf_pages,   # B5.7 structural evidence
            "primary_language": primary_language,
            "language_source": language_source,     # B14b: how it was decided
            "language_flags": language_flags,       # B14b: geo_redirect, disagreements
            "language_covered": lang_ok,
            "listing_hop": hop_used, "cdx_urls": cdx_used,
            "local_cc_urls": local_used,     # B16: samples served without CDX
            "on_prefix_fetched": on_prefix,
            "nav_recipe_links": len(nav_links),
            "nav_recipe_text_links": len(nav_text_links),   # B5.6 anchor-text evidence
            "hop_sampled": len(hop_sampled),
            "reason_class": reason_class,
            "sample_urls": samples,             # persisted for offline triage
            "reason": verdict_reason(
                cls, jsonld_hits, scores, fetched, len(samples), bot, cdx_used,
                on_prefix_arg, directory_leaf_pages=directory_leaf_pages,
                non_shell_fetched=non_shell, language_covered_=lang_ok,
                primary_language=primary_language,
            ),
        }
    )
    # The host serving the sampled recipes — enumeration crawls this, not the
    # registrable domain (19-JUL). Falls back to the domain when no samples.
    ev["crawl_host"] = crawl_target.recipe_host(samples) or domain
    return r


_ft_model = None


def _fasttext_langs(text: str) -> list[str]:
    global _ft_model
    if _ft_model is None:
        import fasttext

        _ft_model = fasttext.load_model(str(ROOT / "input" / "lid.176.bin"))
    labels, probs = _ft_model.predict(text.replace("\n", " "), k=2)
    return [
        label.removeprefix("__label__")
        for label, prob in zip(labels, probs)
        if prob >= 0.15
    ]


# --- batch runner + CLI --------------------------------------------------------

async def qualify_many(
    domains: list[tuple[str, list[str]]], db_path: str, via: str | None = "seed",
    gate: BatchGate | None = None, progress: bool = False,
) -> list[QualifyResult]:
    """via=None: qualify without re-tagging discovered_via (candidates already
    carry their true discovery channel — used by CAL2).

    `gate` (R4): a BatchGate with halt authority. Domains not yet started are
    skipped once it trips, so a broken run costs minutes rather than days.
    Domains already in flight finish and are recorded — their evidence rows are
    valid, and dropping them would only mean re-fetching later."""
    cfg = load_config()
    packs = load_language_packs()
    sched = PolitenessScheduler(
        default_delay=cfg["politeness"]["default_crawl_delay_s"],
        max_delay=cfg["politeness"]["max_crawl_delay_s"],
        min_delay=cfg["politeness"]["min_crawl_delay_s"],
        speedup_after_ok=cfg["politeness"]["speedup_after_ok"],
    )
    conn = db.init_discovery(db_path)
    results: list[QualifyResult] = []
    failures: list[tuple[str, str]] = []   # (domain, exception) — see one() below
    total = len(domains)
    concurrency = cfg["qualification"]["concurrent_domains"]
    sem = asyncio.Semaphore(concurrency)
    if progress:
        print(f"Qualifying {total:,} domains · up to {concurrency} in flight · "
              f"≤{cfg['qualification']['max_fetches_per_domain']} fetches each · "
              f"one line per completed domain, heartbeat every {HEARTBEAT_S:.0f} s",
              flush=True)
    cdx_crawls = [
        r["crawl"] for r in conn.execute(
            "SELECT DISTINCT crawl FROM cc_files_done ORDER BY crawl DESC"
        )
    ]
    # B16: local CC sample URLs, loaded once per batch — one query instead of a
    # remote call per domain. Empty until the extraction pass has run, in which
    # case qualification falls back to CDX exactly as before.
    local_url_map: dict[str, list[str]] = {}
    for row in conn.execute(
        "SELECT domain, url FROM cc_sample_urls ORDER BY domain"
    ):
        local_url_map.setdefault(row["domain"], []).append(row["url"])

    # B5.4: each domain's known matched prefixes aim its CDX queries
    cc_prefix_map: dict[str, list[str]] = {}
    for row in conn.execute(
        "SELECT domain, matched_prefix, sum(url_count) n FROM cc_counts"
        " WHERE matched_prefix != '' GROUP BY domain, matched_prefix ORDER BY n DESC"
    ):
        cc_prefix_map.setdefault(row["domain"], []).append(row["matched_prefix"])

    async with httpx.AsyncClient(
        http2=True, timeout=t1_timeout(cfg), follow_redirects=True
    ) as client:
        async def one(domain: str, observed: list[str]):
            # A batch must survive one domain's failure. gather() without
            # return_exceptions propagates the first exception and kills every
            # domain in flight, losing hours of work over one bad page and naming
            # no domain in the traceback (D-9, 19-JUL). Failures are recorded
            # against the domain and the batch continues.
            try:
                await _one(domain, observed)
            except Exception as exc:                     # noqa: BLE001 - see above
                failures.append((domain, repr(exc)))
                print(f"[!] {domain}: qualification failed — {type(exc).__name__}: "
                      f"{exc}. Batch continues; domain left unqualified.", flush=True)

        async def _one(domain: str, observed: list[str]):
            async with sem:
                if gate is not None and gate.halted:
                    return                    # gate tripped before this one started
                started = time.monotonic()
                res = await qualify_domain(
                    domain, client, sched, packs, observed,
                    cdx_crawls=cdx_crawls,
                    cc_prefixes=cc_prefix_map.get(domain, [])[:3],
                    local_cc_urls=local_url_map.get(domain),
                )
                if via:
                    db.upsert_candidate(conn, domain, via)
                db.write_evidence(conn, domain, **res.evidence)
                results.append(res)
                elapsed = time.monotonic() - started
                notes = json.loads(res.evidence.get("classifier_notes") or "{}")
                if gate is not None:
                    was_halted = gate.halted
                    gate.record(
                        res.evidence.get("is_recipe_site"),
                        fetched=notes.get("fetched", 0),
                        seconds=elapsed,
                    )
                    if gate.halted and not was_halted:
                        print(f"\n*** BATCH HALTED after {gate.total} domains: "
                              f"{gate.halted_reason}\n"
                              "Evidence rows are written per domain — rerun the same "
                              "command to resume.\n", flush=True)
                if progress:
                    # One line per completed domain. A long run must never look
                    # frozen: the PO follows the terminal live, and silence is
                    # indistinguishable from a hang (§ E human-visible output).
                    done = len(results)
                    ev = res.evidence
                    tally = ""
                    if gate is not None:
                        tally = (f" | yes {gate.counts.get('yes', 0)}"
                                 f" amb {gate.counts.get('ambiguous', 0)}"
                                 f" ltd {gate.counts.get('limited_data', 0)}"
                                 f" blk {gate.counts.get('blocked', 0)}")
                    print(
                        f"[{done:>{len(str(total))}}/{total}] {domain[:34]:34} "
                        f"{str(ev.get('is_recipe_site')):12} "
                        f"lang={str(ev.get('language') or '?'):3}/"
                        f"{str(ev.get('language_source') or '?'):14} "
                        f"fetched={notes.get('fetched', 0)} "
                        f"{elapsed:5.1f}s{tally}",
                        flush=True,
                    )

        async def heartbeat():
            """Progress even when nothing completes for a while: with 200 domains
            in flight, a slow cohort can produce minutes of silence, which reads
            as a hang. Prints elapsed, rate, and an ETA."""
            while True:
                await asyncio.sleep(HEARTBEAT_S)
                done = len(results)
                mins = (time.monotonic() - batch_started) / 60
                rate = done / mins if mins else 0
                left = total - done
                eta = f"{left / rate:.0f} min" if rate > 0 and left else "—"
                print(f"    … running {mins:.1f} min · {done}/{total} done · "
                      f"{rate:.1f} domains/min · ETA {eta}", flush=True)

        batch_started = time.monotonic()
        beat = asyncio.create_task(heartbeat()) if progress else None
        try:
            await asyncio.gather(*(one(d, o) for d, o in domains))
        finally:
            if beat is not None:
                beat.cancel()
    conn.close()
    if progress:
        mins = (time.monotonic() - batch_started) / 60
        print(f"\nBatch finished: {len(results)}/{total} domains in {mins:.1f} min "
              f"({len(results) / mins:.1f}/min)" if mins else "", flush=True)
    if failures:
        # Surfaced at the end, not only inline: a failure 900 domains ago has
        # scrolled away, and an unqualified domain that nobody notices is the
        # silent version of the bug this reporting exists to prevent.
        print(f"\n{len(failures)} domain(s) failed and were left unqualified — "
              f"rerun the same command to retry them:", flush=True)
        for domain, exc in failures[:20]:
            print(f"    {domain}: {exc}", flush=True)
        if len(failures) > 20:
            print(f"    … and {len(failures) - 20} more", flush=True)
    return results


def format_result_line(r: QualifyResult) -> str:
    ev = r.evidence
    return (
        f"{r.domain:26} {ev.get('is_recipe_site', '?'):9} "
        f"jsonld={ev.get('jsonld_rate') if ev.get('jsonld_rate') is not None else '-':<5} "
        f"langs={ev.get('languages', '[]'):18} "
        f"prefixes={ev.get('recipe_path_prefixes', '[]'):28} "
        f"est={ev.get('est_recipe_count') or '-':<7} "
        f"bot={ev.get('bot_protection', '?'):16} "
        f"robots_excl={ev.get('robots_excluded_prefixes', '[]')} "
        f"notes={ev.get('classifier_notes', '')}"
    )


def format_audit_block(r: QualifyResult) -> str:
    """PO audit view: verdict + reason, evidence line, every sampled URL with
    the named signals that fired on it."""
    ev = r.evidence
    notes = json.loads(ev.get("classifier_notes") or "{}") if str(
        ev.get("classifier_notes", "")).startswith("{") else {}
    lines = [
        f"### {r.domain} — **{ev.get('is_recipe_site', '?').upper()}**",
        f"reason: {notes.get('reason', ev.get('classifier_notes', ''))}",
        f"langs={ev.get('languages')} prefixes={ev.get('recipe_path_prefixes')} "
        f"est={ev.get('est_recipe_count') or '-'} jsonld_rate={ev.get('jsonld_rate')} "
        f"bot={ev.get('bot_protection')} robots_excl={ev.get('robots_excluded_prefixes')} "
        f"cdx_urls={notes.get('cdx_urls', 0)} listing_hop={notes.get('listing_hop', False)}",
        "sampled URLs:",
    ]
    if not r.samples_detail:
        lines.append("  (none)")
    for i, d in enumerate(r.samples_detail, 1):
        if d["fetched"]:
            marks = []
            if d["jsonld"]:
                marks.append("JSON-LD:Recipe")
            marks += d["signals"]
            if d["shell"]:
                marks.append(f"js_shell:{d['shell']}")
            lines.append(f"  {i}. {d['url']}  →  {', '.join(marks) or 'no signals'}")
        else:
            lines.append(f"  {i}. {d['url']}  →  NOT FETCHED ({d.get('error') or d['status']})")
    return "\n".join(lines)


def select_unqualified(
    conn, language_tier: int | None = None, limit: int | None = None
) -> list[tuple[str, list[str]]]:
    """R4 batch selection: candidates with no evidence row yet, optionally
    restricted to one language tier (B14d, § C.6.1).

    The tier is a **routing hint** derived before qualification — ccTLD first,
    else the language-pack prefix Common Crawl matched most for the domain
    (`cc_counts.matched_prefix`). Measured on the R1 corpus (18-JUL): ccTLD
    resolves 37,452 of 91,588, the prefix signal resolves 54,119 of the
    remaining 54,136, and 17 domains have neither signal. Per PO those 17 get
    no special handling — they match no tier and a tier-ordered run simply does
    not select them. The hint never overrides the qualifier: A4 still detects
    the real language and writes it (B14b).

    Ordering within a tier is by observed Common Crawl volume, so the largest
    domains in the priority tier qualify first and a partial run is still useful.
    """
    prefix_counts: dict[str, dict[str, int]] = {}
    for domain, prefix, count in conn.execute(
        "SELECT domain, matched_prefix, url_count FROM cc_counts"
    ):
        prefix_counts.setdefault(domain, {})[prefix] = (
            prefix_counts.setdefault(domain, {}).get(prefix, 0) + count
        )

    rows = conn.execute(
        "SELECT c.domain, c.observed_urls FROM candidates c"
        " LEFT JOIN evidence e ON e.domain = c.domain"
        " WHERE e.domain IS NULL"
    ).fetchall()

    selected: list[tuple[int, str, list[str]]] = []
    for domain, observed in rows:
        counts = prefix_counts.get(domain)
        if language_tier is not None and tier_hint(domain, counts) != language_tier:
            continue
        volume = sum(counts.values()) if counts else 0
        selected.append((volume, domain, json.loads(observed or "[]")))

    selected.sort(key=lambda t: (-t[0], t[1]))
    if limit:
        selected = selected[:limit]
    return [(domain, urls) for _, domain, urls in selected]


def tier_breakdown(conn) -> dict[int | None, int]:
    """Unqualified candidate counts per tier hint — the R4 planning view."""
    prefix_counts: dict[str, dict[str, int]] = {}
    for domain, prefix, count in conn.execute(
        "SELECT domain, matched_prefix, url_count FROM cc_counts"
    ):
        prefix_counts.setdefault(domain, {})[prefix] = count
    out: dict[int | None, int] = {}
    for (domain,) in conn.execute(
        "SELECT c.domain FROM candidates c LEFT JOIN evidence e"
        " ON e.domain = c.domain WHERE e.domain IS NULL"
    ):
        tier = tier_hint(domain, prefix_counts.get(domain))
        out[tier] = out.get(tier, 0) + 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domains", help="comma-separated domains")
    ap.add_argument("--csv", help="csv: domain[,expected[,known_url]]")
    ap.add_argument("--db", default=None)
    ap.add_argument("--report", default=None)
    ap.add_argument(
        "--via", default=None,
        help="discovery channel tag for candidates (default: 'seed' for"
             " --domains/--csv; NEVER applied to --from-db, where candidates"
             " already carry their true channel from A1/A3)",
    )
    ap.add_argument(
        "--from-db", action="store_true",
        help="R4 batch: qualify unqualified candidates from the DB (resumable —"
             " a domain with an evidence row is never re-selected)",
    )
    ap.add_argument(
        "--language-tier", type=int, default=None,
        help="restrict --from-db to one language tier (1=en, 2=fr/es/it/de,"
             " 3=secondary European, 4=zh/ja/ko, 5=rest). § C.6.1 priority order",
    )
    ap.add_argument("--limit", type=int, default=None, help="cap domains this batch")
    ap.add_argument(
        "--gate-min-sample", type=int, default=50,
        help="domains before rate gates start evaluating (default 50). The"
             " dead-streak gate always applies, at any sample size",
    )
    ap.add_argument(
        "--plan", action="store_true",
        help="print the per-tier breakdown of unqualified candidates and exit —"
             " no fetching, nothing written",
    )
    args = ap.parse_args()

    cfg = load_config()
    db_path = args.db or str(ROOT / cfg["paths"]["discovery_db"])

    if args.plan:
        conn = db.init_discovery(db_path)
        counts = tier_breakdown(conn)
        conn.close()
        total = sum(counts.values())
        print(f"Unqualified candidates: {total:,}\n", flush=True)
        labels = {1: "en", 2: "fr/es/it/de", 3: "secondary European",
                  4: "zh/ja/ko", 5: "rest of world", None: "no tier signal"}
        for tier in [1, 2, 3, 4, 5, None]:
            n = counts.get(tier, 0)
            if n:
                print(f"  tier {str(tier):<4} {labels[tier]:<20} {n:>7,}"
                      f"  {n / total:6.2%}", flush=True)
        production = counts.get(1, 0) + counts.get(2, 0)
        print(f"\n  production (tiers 1–2): {production:,} "
              f"({production / total:.1%})", flush=True)
        return

    targets: list[tuple[str, list[str]]] = []
    expected: dict[str, str] = {}
    if args.domains:
        targets += [(d.strip(), []) for d in args.domains.split(",") if d.strip()]
    if args.csv:
        with open(args.csv) as fh:
            for row in csv.reader(fh):
                if not row or row[0].startswith("#"):
                    continue
                domain = row[0].strip()
                if len(row) > 1 and row[1].strip():
                    expected[domain] = row[1].strip()
                urls = (
                    [u.strip() for u in row[2].split("|") if u.strip()]
                    if len(row) > 2 and row[2].strip()
                    else []
                )
                targets.append((domain, urls))

    gate: BatchGate | None = None
    if args.from_db:
        conn = db.init_discovery(db_path)
        targets += select_unqualified(conn, args.language_tier, args.limit)
        conn.close()
        tier_label = f"tier {args.language_tier}" if args.language_tier else "all tiers"
        # R4 batches always run under a gate: abort conditions are fixed before
        # the run, not judged during it (PO 18-JUL).
        gate = BatchGate(GateThresholds(min_sample=args.gate_min_sample))
        t = gate.thresholds
        print(f"R4 batch: {len(targets):,} unqualified candidates selected "
              f"({tier_label}, largest CC volume first)", flush=True)
        print(f"Gates (halt the batch): blocked >{t.max_blocked_rate:.0%} · "
              f"limited_data >{t.max_limited_data_rate:.0%} · "
              f"yes <{t.min_yes_rate:.0%} · {t.max_dead_streak} dead domains in a row · "
              f"under {t.min_domains_per_minute:.0f} domains/min "
              f"(rates over the last {t.window} domains, from {t.min_sample}; "
              "baseline CAL2 #7 74/0/6/16/4)", flush=True)

    # R4 (--from-db) must not re-tag: `discovered_via` accumulates as a set, so a
    # default tag here would stamp 'seed' onto every candidate A1/A3 discovered and
    # destroy the channel provenance G1 reports on. Explicit --via still wins.
    via = args.via if args.via is not None else (None if args.from_db else "seed")
    results = asyncio.run(qualify_many(targets, db_path, via=via, gate=gate,
                                       progress=args.from_db))
    results.sort(key=lambda r: r.domain)

    lines, correct = [], 0
    for r in results:
        line = format_result_line(r)
        if r.domain in expected:
            got = r.evidence.get("is_recipe_site")
            ok = got == expected[r.domain]
            correct += ok
            line = ("OK   " if ok else "MISS ") + line + f"  expected={expected[r.domain]}"
        lines.append(line)
    output = "\n".join(lines)
    if expected:
        output += f"\n\n{correct}/{len(expected)} match expected"
    if gate is not None:
        output += "\n\n" + "\n".join(gate.drift_report())

    # Terminal/report split (PO 18-JUL, after R4.1): the per-domain audit block
    # was built for CAL1/CAL2, where the PO adjudicated every one of 12–100
    # domains. At R4 scale it is unreadable — a 5,000-domain chunk is ~5 MB of
    # terminal text — and it buries the two things worth watching live: that the
    # run is moving, and whether the verdict mix is drifting. On --from-db the
    # terminal keeps progress lines + drift table; the full detail goes to the
    # report file (and every field is in evidence.classifier_notes regardless).
    if args.from_db:
        if gate is not None:
            print("\n" + "\n".join(gate.drift_report()), flush=True)
        if args.report:
            print(f"\nPer-domain detail for all {len(results)} domains: "
                  f"{args.report}", flush=True)
        else:
            print("\n(no --report given: per-domain detail is in "
                  "evidence.classifier_notes only)", flush=True)
    else:
        print(output)

    if args.report:
        ensure_parent(args.report).write_text(output + "\n")


if __name__ == "__main__":
    main()
