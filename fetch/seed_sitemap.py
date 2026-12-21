"""SD-B1: read one seed host's sitemaps and store every loc (`SEED-DOMAINS-PLAN-22OCT2026.md` C.2, C.3).

Sitemap URLs come from robots.txt `Sitemap:` lines on the host and on `www.<host>`. With none, `/sitemap_index.xml`
and `/sitemap.xml` are tried. Child sitemaps are followed depth first, same registrable domain only. There is no
`frontier_ceiling`. An HTTP error with no locs, or an empty loc set, writes `seed.notes`; nothing is invented from
the home page.

Every loc gets a `state/seed-bar.db` `loc` row. A loc on the host also gets a `crawl-new.db` `urls` row when its
`url_hash` is absent: `discovered_via` `seed:sitemap`, status `scan_hold` until SD-B6 (`fetch/seed_scan.py`) runs.
An existing `urls` row is never updated. The `domains` row is set to `seed-run`, `T1`, delay 1.0 before any insert;
`a6_fetch` selects `crawling` only, so the capture loop does not fetch a `seed-run` host.

`<loc>` is parsed with `xml.etree`: `discovery/a4_qualify.py` `parse_sitemap` imports `crawl.fetch`, which pulls
Playwright.

    ./venv/bin/python -m fetch.seed_sitemap --db state/crawl-new.db --bar state/seed-bar.db --domain maangchi.com
    ./venv/bin/python -m fetch.seed_sitemap --db state/crawl-new.db --bar state/seed-bar.db \\
        --domain ottolenghi.co.uk --path-prefix /pages/recipes/
"""
from __future__ import annotations

import argparse
import gzip
import json
import sqlite3
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from common import crawl_target, db
from crawl.canonicalize import canonicalize, url_hash

SEED_HOSTS = frozenset({
    "maangchi.com", "justonecookbook.com", "basicswithbabish.co", "ottolenghi.co.uk", "bonappetit.com",
})
# The ottolenghi.co.uk seed line is `/pages/recipes/` only (plan C.6). Used when `--path-prefix` is not given.
SEED_PATH_PREFIX = {
    "ottolenghi.co.uk": "/pages/recipes/",
    "bonappetit.com": "/recipe/",
}
# Plan C.4: bonappetit.com is fetched with the stored session, the other four with T1.
SEED_METHOD = {"bonappetit.com": "storage_state"}
STATIC_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf", ".zip", ".css", ".js", ".xml",
                   ".mp4", ".mp3")
VIA = "seed:sitemap"
HOLD = "scan_hold"
# Same values as `crawl/fetch.py` `REALISTIC_HEADERS`, copied: importing that module pulls Playwright.
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
                   " (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.8",
}
REQUEST_DELAY_S = 1.0                       # plan C.2 crawl_delay, between sitemap requests

BAR_SCHEMA = """
CREATE TABLE IF NOT EXISTS seed (
  domain TEXT PRIMARY KEY,
  method TEXT,
  sitemap_completed_at TEXT,
  sitemap_locs INTEGER,
  denominator INTEGER,
  trial_recipe_share REAL,
  notes TEXT
);
CREATE TABLE IF NOT EXISTS loc (
  loc_hash TEXT PRIMARY KEY,
  domain TEXT,
  url TEXT,
  canonical_url TEXT,
  in_denominator INTEGER,
  drop_reason TEXT,
  scan_reason TEXT,
  gate_reason TEXT,
  held_in TEXT
);
CREATE INDEX IF NOT EXISTS loc_domain ON loc(domain);
"""

# fetch(url) -> (text, error). One of the two is None.
Fetch = Callable[[str], "tuple[str | None, str | None]"]


def check_domain(domain: str) -> str:
    if domain not in SEED_HOSTS:
        raise ValueError(f"seed_sitemap: {domain!r} is not one of the five seed hosts")
    return domain


def init_bar(path: str | Path) -> sqlite3.Connection:
    conn = db.connect(path)
    conn.executescript(BAR_SCHEMA)
    conn.commit()
    return conn


def robots_sitemaps(robots_text: str) -> list[str]:
    """`Sitemap:` lines, in file order, without duplicates. The field name is case-insensitive."""
    out: list[str] = []
    for line in robots_text.splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip().lower() == "sitemap":
            url = value.split("#", 1)[0].strip()
            if url and url not in out:
                out.append(url)
    return out


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def parse_sitemap(xml_text: str) -> tuple[str, list[str]]:
    """('index'|'urlset', [loc, ...]), or ('unparseable', []) when the text is not XML.

    Namespaces are ignored, so a sitemap without the sitemaps.org namespace still parses. CDATA is unwrapped by
    the parser. Only `<loc>` directly under `<url>` or `<sitemap>` counts: image and video extension tags also
    carry `<loc>` children, and those are not pages.
    """
    try:
        root = ET.fromstring(xml_text.lstrip("﻿ \t\r\n"))
    except ET.ParseError:
        return "unparseable", []
    kind = "index" if _local(root.tag) == "sitemapindex" else "urlset"
    entry = "sitemap" if kind == "index" else "url"
    locs = []
    for child in root:
        if _local(child.tag) != entry:
            continue
        for sub in child:
            if _local(sub.tag) == "loc" and sub.text and sub.text.strip():
                locs.append(sub.text.strip())
    return kind, locs


def same_site(url: str, domain: str) -> bool:
    """The host, or its `www.` form. A different subdomain is not this seed.

    Plan C.3. `crawl_target.same_site` is that check. `publicsuffix2.get_sld` would also accept
    `shop.<domain>`, and this trial does not.
    """
    host = (urlsplit(url).hostname or "").lower()
    return bool(host) and crawl_target.same_site(host, domain)


def collect_locs(sitemap_urls: list[str], domain: str, fetch: Fetch) -> tuple[list[str], list[str]]:
    """Depth-first walk from `sitemap_urls`. Returns (page locs in walk order, error notes).

    A child sitemap on another registrable domain is not fetched and is noted.
    """
    locs: list[str] = []
    errors: list[str] = []
    seen: set[str] = set()
    stack = list(reversed(sitemap_urls))
    while stack:
        sm = stack.pop()
        if sm in seen:
            continue
        seen.add(sm)
        if not same_site(sm, domain):
            errors.append(f"other_host_sitemap {sm}")
            continue
        text, err = fetch(sm)
        if err or text is None:
            errors.append(f"{err or 'no body'} {sm}")
            continue
        kind, found = parse_sitemap(text)
        if kind == "unparseable":
            errors.append(f"unparseable {sm}")
        elif kind == "index":
            stack.extend(reversed(found))
        else:
            locs.extend(found)
    return locs, errors


def _segments(path: str) -> list[str]:
    return [s for s in path.split("/") if s]


def prefix_span(url: str, prefix: str) -> tuple[int, int] | None:
    """(start, end) of the segments matching `prefix`, or None.

    Path segments match from the start of the path; any number of leading locale segments may sit in front.
    `/pages/recipes/cake` and `/en/pages/recipes/cake` match `/pages/recipes/`; `/shop/pages/recipes/cake` does
    not. A prefix that ends in `/` matches whole segments, so `/recipe/` does not match `/recipes/`.
    A prefix with no trailing slash still matches the last segment by `startswith`.
    """
    want = [w.lower() for w in _segments(prefix)]
    segs = [s.lower() for s in _segments(urlsplit(url).path)]
    if not want:
        return None
    lead = 0
    while lead < len(segs) and crawl_target.is_locale_prefix(f"/{segs[lead]}/"):
        lead += 1
    have = segs[lead:lead + len(want)]
    if len(have) != len(want) or have[:-1] != want[:-1]:
        return None
    last_ok = have[-1] == want[-1] if prefix.endswith("/") else have[-1].startswith(want[-1])
    if last_ok:
        return lead, lead + len(want)
    return None


def drop_reason(canonical_url: str, path_prefix: str | None) -> str | None:
    if urlsplit(canonical_url).path.lower().endswith(STATIC_SUFFIXES):
        return "static_suffix"
    if path_prefix and prefix_span(canonical_url, path_prefix) is None:
        return "outside_seed_path"
    return None


def mark_domain(crawl: sqlite3.Connection, domain: str) -> None:
    """`seed-run`, T1, delay 1.0. Run before any url insert."""
    crawl.execute("INSERT OR IGNORE INTO domains(domain) VALUES (?)", (domain,))
    crawl.execute("UPDATE domains SET status='seed-run', fetch_tier='T1', crawl_delay=1.0 WHERE domain=?",
                  (domain,))
    crawl.commit()


def _seed_notes(path_prefix: str | None, extra: list[str]) -> str:
    parts = [f"path_prefix={path_prefix}"] if path_prefix else []
    return "; ".join(parts + extra)


def record_failure(bar: sqlite3.Connection, domain: str, path_prefix: str | None, errors: list[str]) -> None:
    """Empty loc set or fetch error: `seed.notes` only. No url row, no domain change."""
    notes = _seed_notes(path_prefix, ["sitemap_failed"] + errors[:20])
    bar.execute(
        "INSERT INTO seed(domain, method, sitemap_completed_at, sitemap_locs, notes) VALUES (?,?,NULL,0,?)"
        " ON CONFLICT(domain) DO UPDATE SET sitemap_completed_at=NULL, sitemap_locs=0, notes=excluded.notes",
        (domain, SEED_METHOD.get(domain, "t1"), notes))
    bar.commit()


def store_locs(crawl: sqlite3.Connection, bar: sqlite3.Connection, domain: str, locs: list[str],
               path_prefix: str | None = None, errors: list[str] | None = None) -> dict:
    """Write `loc` rows and absent `urls` rows. Returns counts. An empty `locs` is recorded as a failure."""
    check_domain(domain)
    errors = errors or []
    if not locs:
        record_failure(bar, domain, path_prefix, errors)
        return {"locs": 0, "failed": True}

    mark_domain(crawl, domain)
    counts = {"locs": 0, "new_loc_rows": 0, "new_url_rows": 0, "existing_url_rows": 0,
              "static_suffix": 0, "outside_seed_path": 0, "other_host": 0, "invalid_url": 0}
    for i, raw in enumerate(dict.fromkeys(locs), 1):
        counts["locs"] += 1
        try:
            c = canonicalize(raw)
        except ValueError:
            c = None
        if c is None:
            reason, h = "invalid_url", url_hash(raw.strip())
        elif not same_site(c, domain):
            reason, h = "other_host", url_hash(c)
        else:
            reason, h = drop_reason(c, path_prefix), url_hash(c)
        if reason:
            counts[reason] += 1
        cur = bar.execute(
            "INSERT OR IGNORE INTO loc(loc_hash, domain, url, canonical_url, in_denominator, drop_reason,"
            " scan_reason, gate_reason, held_in) VALUES (?,?,?,?,0,?,NULL,NULL,NULL)",
            (h, domain, raw, c, reason))
        counts["new_loc_rows"] += cur.rowcount
        from pipeline.crawl_scope import allowed_url
        if c is not None and reason != "other_host" and allowed_url(domain, c):
            cur = crawl.execute(
                "INSERT OR IGNORE INTO urls(url_hash, domain, url, canonical_url, discovered_via, status,"
                " last_error) VALUES (?,?,?,?,?,?,?)",
                (h, domain, raw, c, VIA, HOLD, reason))
            counts["new_url_rows" if cur.rowcount == 1 else "existing_url_rows"] += 1
        if i % 1000 == 0:                       # no long write transaction (H-28)
            bar.commit()
            crawl.commit()

    bar.execute(
        "INSERT INTO seed(domain, method, sitemap_completed_at, sitemap_locs, notes) VALUES (?,?,?,?,?)"
        " ON CONFLICT(domain) DO UPDATE SET method=excluded.method,"
        " sitemap_completed_at=excluded.sitemap_completed_at, sitemap_locs=excluded.sitemap_locs,"
        " notes=excluded.notes",
        (domain, SEED_METHOD.get(domain, "t1"), db.utcnow(), counts["locs"], _seed_notes(path_prefix, errors[:20])))
    db.log_event(crawl, "seed_sitemap_done", domain, json.dumps(counts))
    bar.commit()
    crawl.commit()
    return counts


def http_fetch(client) -> Fetch:
    """Live fetch for `main()` only. A gzip body (`sitemap.xml.gz`) is unpacked."""
    def fetch(url: str) -> tuple[str | None, str | None]:
        time.sleep(REQUEST_DELAY_S)
        try:
            r = client.get(url)
        except Exception as e:                   # one failed URL must not end the walk
            return None, f"{type(e).__name__}"
        if r.status_code != 200:
            return None, f"http_{r.status_code}"
        body = r.content
        if body[:2] == b"\x1f\x8b":
            try:
                body = gzip.decompress(body)
            except OSError:
                return None, "bad_gzip"
        return body.decode(r.encoding or "utf-8", errors="replace"), None
    return fetch


def sitemap_start(domain: str, fetch: Fetch) -> list[str]:
    """robots.txt `Sitemap:` lines on the host and `www.` host, else the two fixed sitemap paths."""
    found: list[str] = []
    for host in (domain, f"www.{domain}"):
        text, _ = fetch(f"https://{host}/robots.txt")
        for sm in robots_sitemaps(text or ""):
            if sm not in found:
                found.append(sm)
    return found or [f"https://{domain}/sitemap_index.xml", f"https://{domain}/sitemap.xml"]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--db", required=True, help="crawl DB, e.g. state/crawl-new.db")
    ap.add_argument("--bar", required=True, help="seed bar DB, e.g. state/seed-bar.db (created if absent)")
    ap.add_argument("--domain", required=True)
    ap.add_argument("--path-prefix", default=None)
    args = ap.parse_args(argv)
    try:
        domain = check_domain(args.domain)
    except ValueError as e:
        ap.error(str(e))
    path_prefix = args.path_prefix or SEED_PATH_PREFIX.get(domain)

    import httpx

    crawl = db.init_crawl(args.db)
    bar = init_bar(args.bar)
    with httpx.Client(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
        fetch = http_fetch(client)
        locs, errors = collect_locs(sitemap_start(domain, fetch), domain, fetch)
    counts = store_locs(crawl, bar, domain, locs, path_prefix, errors)
    print(json.dumps({"domain": domain, "path_prefix": path_prefix, **counts, "errors": errors[:20]}))


if __name__ == "__main__":
    main()
