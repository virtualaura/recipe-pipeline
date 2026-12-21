"""B5.3 — per-domain sample URLs from the Common Crawl CDX API (SSOT § A.5).

CC-channel candidate domains carry counts but no example URLs (B7 stores
aggregates only). At qualification time, one CDX query per domain fetches
real matched URLs so sampling hits recipe pages instead of guessing from
the homepage — the root cause of CAL2 #1's 50% ambiguous rate.

All CDX calls hit index.commoncrawl.org and share ONE politeness bucket.
Failures return [] — qualification then falls back to homepage sampling.
"""

from __future__ import annotations

import time
import json

from common.config import load as load_config
from crawl.canonicalize import canonicalize, skip

CDX_HOST = "index.commoncrawl.org"

# B5.6: query URL → response body. The B5.5 validation run hammered the index
# to a full-run zero; retries and re-runs must not repeat answered queries.
_response_cache: dict[str, str] = {}


async def _cdx_fetch(url: str, client, sched, *,
                     attempts: int | None = None,
                     backoff_base_s: float | None = None) -> str | None:
    """One CDX query: cache, politeness bucket, exponential backoff between
    attempts (B5.6 — the index throttles bursts; before this, one 503 lost
    the domain's CDX evidence for good)."""
    import asyncio

    from crawl.fetch import fetch_t1

    if url in _response_cache:
        return _response_cache[url]
    cfg = load_config()["qualification"]
    attempts = attempts or cfg.get("cdx_max_attempts", 4)
    backoff_base_s = backoff_base_s or cfg.get("cdx_backoff_base_s", 2.0)
    # 19-JUL: hard wall-clock budget per domain. All CDX calls share ONE
    # politeness bucket, so with 200 domains in flight and the delay backed off
    # to 30 s a single domain waited unboundedly in the acquire loop —
    # greatchefs.com sat 3,669 s there and R4.2 stalled at 232/250. Waiting is
    # now capped; giving up costs a few samples, hanging costs the batch.
    budget_s = cfg.get("cdx_budget_s", 60.0)
    deadline = time.monotonic() + budget_s
    for attempt in range(attempts):
        if attempt:
            await asyncio.sleep(backoff_base_s * 2 ** (attempt - 1))
        while not sched.try_acquire(CDX_HOST):
            if time.monotonic() > deadline:
                return None                      # queue budget spent
            await asyncio.sleep(min(sched.wait_time(CDX_HOST), 1.0) or 0.05)
        if time.monotonic() > deadline:
            return None
        result = await fetch_t1(url, client)
        sched.record_response(CDX_HOST, result.outcome)
        if result.outcome == "ok" and result.html:
            _response_cache[url] = result.html
            return result.html
    return None


def _leaf_like(url: str) -> bool:
    import re
    from urllib.parse import urlsplit

    segs = [s for s in urlsplit(url).path.split("/") if s]
    if not segs:
        return False
    last = segs[-1].lower()
    stem = re.sub(r"\.(html?|asp|php)$", "", last)   # B5.8: numeric-ID recipe pages
    return last.endswith((".html", ".htm")) or (stem.isdigit() and len(stem) >= 4) or (
        last.count("-") >= 2
    ) or (last.count("-") >= 1 and len(last) >= 10)


def parse_cdx(text: str, pack_patterns, k: int = 8) -> list[str]:
    """Rank CDX JSON-lines into ≤k sample URLs: HTML 200s only, canonical,
    deduped, skip-filtered; pack-matched leaf pages first, then pack-matched,
    then leaf-like."""
    seen: set[str] = set()
    buckets: dict[int, list[str]] = {0: [], 1: [], 2: []}
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if str(row.get("status", "")) != "200":
            continue
        mime = row.get("mime-detected") or row.get("mime") or ""
        if "html" not in mime:
            continue
        try:
            c = canonicalize(row["url"])
        except (ValueError, KeyError):
            continue
        if c in seen or skip(c) is not None:
            continue
        seen.add(c)
        from urllib.parse import urlsplit

        path = urlsplit(c).path
        pack_hit = any(p.search(path) for p in pack_patterns)
        leaf = _leaf_like(c)
        if pack_hit and leaf:
            buckets[0].append(c)
        elif pack_hit:
            buckets[1].append(c)
        elif leaf:
            buckets[2].append(c)
    ranked = buckets[0] + buckets[1] + buckets[2]
    return ranked[:k]


def build_cdx_queries(domain: str, prefixes: list[str] | None) -> list[str]:
    """Prefix-targeted query paths (B5.4). CDX results are urlkey-ALPHABETICAL,
    so `domain/*` returns the alphabetic head of the URL space — on portals
    that is /actualidad/ or /articles/, never /recetas/ (CAL2 #2 false
    negatives). Querying under each known matched prefix aims the sample at
    the recipe evidence. Fallback: whole domain."""
    targeted = [f"{domain}{p.rstrip('/')}/*" for p in (prefixes or []) if p.startswith("/")]
    return targeted[:3] or [f"{domain}/*"]


async def cdx_sample_urls(
    domain: str,
    crawls: list[str],
    client,
    sched,
    pack_patterns,
    k: int = 8,
    prefixes: list[str] | None = None,
) -> list[str]:
    """≤k real URLs for a domain, prefix-targeted, from the newest crawl
    that yields any."""
    from urllib.parse import quote

    limit = load_config()["qualification"].get("cdx_line_limit", 500)
    queries = build_cdx_queries(domain, prefixes)
    for crawl in crawls:
        collected: list[str] = []
        for q in queries:
            url = (
                f"https://{CDX_HOST}/{crawl}-index"
                f"?url={quote(q, safe='')}&output=json&limit={limit}"
            )
            body = await _cdx_fetch(url, client, sched)
            if body is None:
                continue
            for u in parse_cdx(body, pack_patterns, k):
                if u not in collected:
                    collected.append(u)
            if len(collected) >= k:
                return collected[:k]
        if collected:
            return collected[:k]
    return []
