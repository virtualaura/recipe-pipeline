"""Language tiers (SSOT § C.6.1, PO decision 18-JUL-2026) — one home for the map.

Tier 1 (en) and tier 2 (fr/es/it/de) are immediate production; 3–5 are
nice-to-have. Used in two different places for two different jobs:

- **Routing (B14d, before qualification):** `tier_hint()` orders the R4 queue so
  production domains qualify first. A hint is cheap evidence — the ccTLD, or
  which language-pack prefix Common Crawl matched — and it is NEVER a verdict.
- **Ranking (B14c, after qualification):** the authoritative language comes from
  the qualifier (`resolve_language`, B14b) and decides the site list.

A hint that turns out wrong costs queue position, nothing more: the domain is
still qualified, and its real language is written by A4.
"""

from __future__ import annotations

LANGUAGE_TIER = {
    "en": 1,
    "fr": 2, "es": 2, "it": 2, "de": 2,
    "pt": 3, "tr": 3, "nl": 3, "cs": 3, "pl": 3, "fi": 3, "hu": 3, "sv": 3,
    "da": 3, "no": 3, "el": 3, "ru": 3, "uk": 3, "ro": 3, "bg": 3, "sk": 3,
    "hr": 3, "sr": 3, "sl": 3, "et": 3, "lv": 3, "lt": 3, "he": 3,
    "zh": 4, "ja": 4, "ko": 4,
}
PRODUCTION_TIERS = (1, 2)

# Unambiguous ccTLD → language. Excludes multilingual countries (.ch de/fr/it,
# .be, .ca) and every gTLD: a .com says nothing about language. Those fall to
# the Common Crawl prefix signal, which covered 54,119 of 54,136 such domains
# in the R1 corpus (measured 18-JUL).
CCTLD_LANGUAGE = {
    "de": "de", "at": "de", "fr": "fr", "es": "es", "it": "it", "pt": "pt",
    "nl": "nl", "pl": "pl", "cz": "cs", "hu": "hu", "fi": "fi", "se": "sv",
    "dk": "da", "no": "no", "gr": "el", "ru": "ru", "ua": "uk", "tr": "tr",
    "jp": "ja", "kr": "ko", "cn": "zh", "uk": "en", "ie": "en", "au": "en",
    "nz": "en", "us": "en", "in": "en", "za": "en", "br": "pt", "mx": "es",
    "ar": "es", "cl": "es", "co": "es", "pe": "es", "ro": "ro", "bg": "bg",
    "sk": "sk", "hr": "hr", "rs": "sr", "si": "sl", "ee": "et", "lv": "lv",
    "lt": "lt", "il": "he", "kz": "ru", "by": "ru", "hk": "zh", "tw": "zh",
}

# Language-pack path prefixes A1 matched during discovery (`cc_counts.
# matched_prefix`). Longest match wins, so /recettes beats /recette.
PREFIX_LANGUAGE = {
    "/recipe": "en", "/recipes": "en",
    "/rezept": "de", "/rezepte": "de",
    "/recette": "fr", "/recettes": "fr",
    "/receta": "es", "/recetas": "es",
    "/ricett": "it", "/ricette": "it",
    "/receita": "pt", "/receitas": "pt",
    "/przepis": "pl", "/opskrift": "da", "/oppskrift": "no",
    "/resepti": "fi", "/tarif": "tr", "/retsept": "ru", "/рецепт": "ru",
    "/recept": "nl",
}
_PREFIXES_BY_LENGTH = sorted(PREFIX_LANGUAGE.items(), key=lambda kv: -len(kv[0]))


def cctld_language(domain: str) -> str | None:
    return CCTLD_LANGUAGE.get(domain.rsplit(".", 1)[-1].lower())


def prefix_language(matched_prefix: str) -> str | None:
    p = matched_prefix.lower().rstrip("/")
    for prefix, lang in _PREFIXES_BY_LENGTH:
        if p.startswith(prefix):
            return lang
    return None


def tier_of(language: str | None) -> int | None:
    """Tier for a language, 5 for anything mapped but unlisted, None if unknown."""
    if not language:
        return None
    return LANGUAGE_TIER.get(language, 5)


def tier_hint(domain: str, prefix_counts: dict[str, int] | None = None) -> int | None:
    """Routing hint for the R4 queue: (tier, ) from ccTLD, else from the
    language-pack prefix Common Crawl matched most often for this domain.

    None when neither signal exists — 17 domains of 91,588 in the R1 corpus.
    Per PO (18-JUL) those get **no special handling**: they match no tier filter
    and simply are not selected by a tier-ordered run. The point of the hint is
    to surface the priority domains, not to classify every domain.
    """
    lang = cctld_language(domain)
    if lang is None and prefix_counts:
        by_lang: dict[str, int] = {}
        for prefix, count in prefix_counts.items():
            plang = prefix_language(prefix)
            if plang:
                by_lang[plang] = by_lang.get(plang, 0) + count
        if by_lang:
            lang = max(by_lang.items(), key=lambda kv: (kv[1], kv[0]))[0]
    return tier_of(lang)
