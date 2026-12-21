"""Host and path limits for URL supply and capture (PO 11-DEC-2026).

nytimes.com is not captured. cooking.nytimes.com is the recipe host.
hindustantimes.com is captured only under /lifestyle/recipe/.
faxo.com is not a recipe site and is never queued.
"""
from __future__ import annotations

from urllib.parse import urlsplit

BLOCKED_DOMAINS = frozenset({"nytimes.com", "faxo.com"})
NEWS_HOSTS = frozenset({"nytimes.com"})
DROP_HOSTS = frozenset({"faxo.com"})


def bare(name: str | None) -> str:
    host = (name or "").lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def blocked_domain(domain: str | None) -> bool:
    """True when refresh must not check this stored domain."""
    return bare(domain) in BLOCKED_DOMAINS


def _lifestyle_recipe(path: str) -> bool:
    p = (path or "").lower()
    return p == "/lifestyle/recipe" or p.startswith("/lifestyle/recipe/")


def allowed_url(domain: str | None, url: str | None) -> bool:
    """True when this address may be queued or downloaded for the stored domain."""
    if not url:
        return False
    host = bare(urlsplit(url).hostname or "")
    d = bare(domain)
    if d in DROP_HOSTS or host in DROP_HOSTS or d == "faxo.com" or host.endswith(".faxo.com"):
        return False
    if d in NEWS_HOSTS or host in NEWS_HOSTS:
        return False
    if d == "hindustantimes.com" or host == "hindustantimes.com":
        return _lifestyle_recipe(urlsplit(url).path)
    return True


def site_ceiling(domain: str | None) -> int:
    """Per-site frontier_ceiling, or the domain_ceilings override."""
    from common.config import load as load_config

    cfg = load_config()
    key = bare(domain)
    ceilings = cfg.get("domain_ceilings") or {}
    if key in ceilings:
        return int(ceilings[key])
    return int(cfg["enumeration"]["frontier_ceiling"])
