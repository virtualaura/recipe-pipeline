"""Crawl-target resolution — the host and prefixes a domain is actually crawled on.

Qualification keys a domain by its registrable domain (`wolt.com`), but the
recipes may live on a subdomain (`life.wolt.com`) and behind a locale prefix
(`/en/`). Crawling the registrable domain then hits the wrong host — for
`wolt.com`, the delivery app (zero recipes, 50k+ junk URLs). This module derives
the real crawl host from the sampled recipe URLs, rejects non-production
subdomains, and strips locale-only path prefixes.

Shared by the qualifier (writes `evidence.crawl_host`), the backfill (fills it
for existing rows) and enumeration (crawls that host with cleaned prefixes).
"""

from __future__ import annotations

import re
from collections import Counter
from urllib.parse import urlsplit

# A path prefix that is only a language/locale code — /en/, /de/, /en-us/ — is
# not a recipe scope; crawling it covers the whole localised site.
_LOCALE_PREFIX = re.compile(r"/[a-z]{2}(-[a-z]{2})?/?$")

# Subdomain labels that mark a non-production host that must never be crawled.
JUNK_LABELS = {
    "dev", "staging", "stage", "test", "uat", "qa", "sandbox",
    "manage", "admin", "cms", "internal", "backend", "preprod",
}


def recipe_host(sample_urls: list[str] | None) -> str | None:
    """The host serving the sampled recipe pages — the most common netloc across
    the samples — lowercased, or None when there are no samples."""
    hosts = [urlsplit(u).netloc.lower() for u in (sample_urls or []) if u]
    hosts = [h for h in hosts if h]
    if not hosts:
        return None
    return Counter(hosts).most_common(1)[0][0]


def same_site(host: str, domain: str) -> bool:
    """True when host and domain differ only by a `www.` prefix — the same site
    (Def-13). `www.X` shares `X`'s sitemap; only a genuinely different subdomain
    (`life.wolt.com`) is a distinct site that must path-crawl."""
    return (host or "").removeprefix("www.") == (domain or "").removeprefix("www.")


def is_junk_host(host: str | None) -> bool:
    """True when any subdomain label marks a non-production host."""
    if not host:
        return False
    return any(label in JUNK_LABELS for label in host.split("."))


def is_locale_prefix(prefix: str) -> bool:
    return bool(_LOCALE_PREFIX.fullmatch(prefix))


def clean_prefixes(prefixes: list[str]) -> list[str]:
    """Drop locale-only prefixes when a real recipe prefix remains; otherwise
    keep the list unchanged (never leave a domain with no scope)."""
    recipe = [p for p in prefixes if not is_locale_prefix(p)]
    return recipe or prefixes
