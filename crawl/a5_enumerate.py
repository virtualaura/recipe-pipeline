"""A5 — URL enumeration per approved domain (SSOT § D.2).

Sitemap-first: recurse sitemap index → child sitemaps → <loc> entries, keep
URLs under the domain's recipe path prefixes. Mixed-content domains stay
scoped to prefixes unless sitemap locs (or path-crawl hrefs) include a
hyphenated single-folder post that `under_prefixes()` would drop — then
`recipe_path_prefixes` is cleared for this run so `under_prefixes()` allows
the whole site. Fallback: bounded BFS from each prefix root following only
under-prefix links. Every URL is canonicalized and skip-filtered before
entering the frontier.

hreflang rule (§ D.2): alternates on an approved domain are enqueued;
alternates pointing outside the approved set are recorded as discovery
candidates, never crawled.

Frontier ceiling (D-10): enumeration stops at an absolute cap
(frontier_ceiling); the domain still crawls what was gathered and is flagged
+ event-logged for an additional crawl. A frontier far past the (unreliable)
estimate is a logged warning only, never a pause.

CLI:
  python -m crawl.a5_enumerate --domain example.com   # domain must be loaded first (B17)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from urllib.parse import urljoin, urlsplit

import httpx
from publicsuffix2 import get_sld
from selectolax.parser import HTMLParser

from common import crawl_target, db
from common.config import ROOT, load as load_config
from crawl.canonicalize import canonicalize, skip, url_hash
from crawl.fetch import fetch_t1, t1_timeout
from crawl.politeness import PolitenessScheduler

from discovery.a4_qualify import parse_sitemap  # same <loc> semantics


def classify_url_shape(prefixes: list[str]) -> str:
    """§ H.4 enumeration router. Two cases:
      DIRECTORY     — recipe pages cluster under `recipe_path_prefixes`; scope
                      enumeration to them. `maybe_clear_prefixes_for_hyphenated_posts`
                      may empty the list mid-run when hyphenated single-folder posts
                      sit beside those prefixes.
      NO_INDICATOR  — no prefix; enumerate the whole site and let the B20 content
                      gate keep/drop pages.
    Prefixes are derived at qualification (`derive_prefixes`) and enriched by the
    case-3 directory recheck; enumeration fetches with a browser User-Agent
    (`crawl.fetch.REALISTIC_HEADERS`), so directory discovery is upstream, not here."""
    return "DIRECTORY" if prefixes else "NO_INDICATOR"


# Image/font/script files can be hyphenated single-folder paths. They must not
# empty `recipe_path_prefixes`. `skip()` already drops some binaries; this list
# is only for the hyphenated-post check.
_HYPHENATED_POST_SKIP_EXT = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico",
    ".css", ".js", ".map", ".woff", ".woff2", ".ttf",
)


def hyphenated_post_slug_url(url: str) -> bool:
    """True when the path, after locale folders, is one hyphenated slug.

    Matches `/creamy-tuscan-salmon/` (Julia dish posts). Rejects `/recipes/pie`
    (two folders) and `/plugins/system/bfnetwork/recipes/x` (Def-25 depth).
    """
    segs = _segments(urlsplit(url).path)
    lead = 0
    while lead < len(segs) and crawl_target.is_locale_prefix(f"/{segs[lead].lower()}/"):
        lead += 1
    rest = segs[lead:]
    if len(rest) != 1:
        return False
    slug = rest[0].lower()
    if any(slug.endswith(ext) for ext in _HYPHENATED_POST_SKIP_EXT):
        return False
    return "-" in slug


def prefixes_block_hyphenated_posts(prefixes: list[str], urls) -> bool:
    """True when `recipe_path_prefixes` would drop a hyphenated single-folder post."""
    if not prefixes:
        return False
    for url in urls:
        if hyphenated_post_slug_url(url) and not under_prefixes(url, prefixes):
            return True
    return False


def _segments(s: str) -> list[str]:
    return [x for x in s.split("/") if x]


def under_prefixes(url: str, prefixes: list[str]) -> bool:
    """True if the URL is inside the domain's recipe scope (§ H.4 case-1).

    Def-25: this compares PATH SEGMENTS from the start of the path. It used to be
    `any(p in path for p in prefixes)` — a substring test — which admitted any URL
    whose path merely contained a recipe prefix anywhere. 280,784 frontier URLs
    (33.7%, 264 domains) escaped their declared scope that way; importfood.com's
    largest group was 58,564 `/plugins/system/bfnetwork/recipes/…` payload URLs,
    in scope only because `/recipes/` appeared at depth 3.

    A plain `startswith` is wrong too — it would reject the locale-prefixed paths
    the PO ruled in scope (`foodcraft.app` `/fr/recipe/…`, 54,852 URLs). The rule
    set by the PO: the prefix must be the first or second directory, where any
    number of LOCALE segments may come first. So `/de/de/rezepte/` (two locales)
    and `/kr-kr/inspiration/recipes/` (locale + one section) both match, while
    `/plugins/system/bfnetwork/recipes/` does not.

    The final prefix segment matches by `startswith`, because the language packs
    store stems: `farmfrites.com`'s Estonian directory is `retseptid` while the
    pack holds `/retsept`. Exact-segment matching would have lost 119 real recipes
    that the substring bug had been keeping by accident.
    """
    if not prefixes:
        return True                      # NO_INDICATOR: single-purpose recipe domain, whole site
    segs = _segments(urlsplit(url).path)
    if not segs:
        return False

    # Skip any number of leading locale segments. Segments are lowercased first so
    # `/pt-BR/` counts as a locale (the pattern in crawl_target is lowercase-only).
    lead = 0
    while lead < len(segs) and crawl_target.is_locale_prefix(f"/{segs[lead].lower()}/"):
        lead += 1

    for p in prefixes:
        want = [w.lower() for w in _segments(p)]
        if not want:
            continue
        for start in range(0, lead + 2):          # + one non-locale section segment
            if start + len(want) > len(segs):
                continue
            have = [h.lower() for h in segs[start:start + len(want)]]
            if have[:-1] == want[:-1] and have[-1].startswith(want[-1]):
                return True
    return False


def hreflang_alternates(html: str, base_url: str) -> list[str]:
    tree = HTMLParser(html)
    out = []
    for link in tree.css('link[rel="alternate"][hreflang]'):
        href = link.attributes.get("href")
        if href:
            out.append(urljoin(base_url, href))
    return out


class Enumerator:
    def __init__(self, domain: str, prefixes: list[str], est: int, conn, approved: set[str],
                 host: str | None = None, disc_conn=None):
        cfg = load_config()
        self.domain = domain           # registrable domain — the key for domains/urls rows
        self.host = host or domain     # the host actually crawled (may be a subdomain)
        self.prefixes = prefixes
        self.est = est or 0
        self.conn = conn               # crawl.db — domains/urls/events
        # Discovery db for hreflang candidate writes (the `candidates` table lives
        # there, not in crawl.db). Falls back to conn for the co-located test DB.
        self.disc_conn = disc_conn if disc_conn is not None else conn
        self.approved = approved
        self.cap_multiplier = cfg["enumeration"]["frontier_sanity_multiplier"]
        # B26 ceiling, with a per-domain override (config, not code — the Def-21
        # pattern). The global 5,000 exists to catch traps on domains nobody has
        # looked at; once the PO HAS looked at a domain and approved it, that cap
        # only sends it straight back into the review queue having gained nothing.
        # Reviewed domains get their raised ceiling here.
        self.ceiling = (cfg.get("domain_ceilings") or {}).get(
            domain, cfg["enumeration"]["frontier_ceiling"])
        # Per-domain skip patterns (Def-21). Config, not code, so a rule can land
        # the moment a problem is detected without a release.
        self.extra_patterns = [
            re.compile(p) for p in (cfg.get("domain_rules") or {}).get(domain, [])
        ]
        self.ceiling_hit = False
        self.max_seconds = cfg["enumeration"]["max_seconds_per_domain"]   # Def-12 budget
        self.budget_hit = False
        self.start = time.monotonic()
        self.max_depth = cfg["enumeration"]["max_path_crawl_depth"]
        p = cfg["politeness"]
        self.sched = PolitenessScheduler(
            default_delay=p["default_crawl_delay_s"], max_delay=p["max_crawl_delay_s"],
            min_delay=p["min_crawl_delay_s"], speedup_after_ok=p["speedup_after_ok"],
        )
        self.added = 0

    def _ceiling_reached(self) -> bool:
        """Absolute frontier cap (D-10). Independent of the volume estimate,
        which is unreliable. On hit the domain still crawls what was gathered."""
        return self.added >= self.ceiling

    def _time_up(self) -> bool:
        """Per-domain enumeration wall-clock budget (Def-12), so one slow
        path-crawler cannot hold a concurrency slot for hours."""
        return (time.monotonic() - self.start) > self.max_seconds

    def _should_stop(self) -> bool:
        """Stop enumerating this domain — frontier full or budget spent. Sets
        the matching flag so enumerate_domain can flag it for an additional crawl."""
        if self._ceiling_reached():
            self.ceiling_hit = True
            return True
        if self._time_up():
            self.budget_hit = True
            return True
        return False

    def _over_estimate(self) -> bool:
        """Enumerated well past the estimate — a logged warning, not a pause
        (the estimate undercounts; D-10). Feeds the G2 enumeration-vs-estimate delta."""
        return bool(self.est and self.added > self.cap_multiplier * self.est)

    def add_url(self, url: str, via: str) -> bool:
        """Canonicalize, skip-filter, frontier-insert. Returns True if added.

        The ceiling is enforced HERE, per insert (Def-22). Checking it only
        between work units let one large sitemap insert its whole <loc> set
        first — importfood.com reached 180,788 against a 50,000 cap. Callers
        still break early for efficiency, but correctness no longer depends
        on any caller doing so.
        """
        if self._ceiling_reached():
            self.ceiling_hit = True
            return False
        try:
            c = canonicalize(url)
        except ValueError:
            return False
        host = urlsplit(c).hostname or ""
        if get_sld(host) != self.domain:
            return False
        reason = skip(c, self.extra_patterns)
        if reason:
            db.log_event(self.conn, f"skip:{reason}", self.domain, c)
            return False
        if not under_prefixes(c, self.prefixes):
            return False
        from pipeline.crawl_scope import allowed_url
        if not allowed_url(self.domain, c):
            return False
        if db.insert_url_if_new(self.conn, url_hash(c), self.domain, url, c, via):
            self.added += 1
            return True
        return False

    def maybe_clear_prefixes_for_hyphenated_posts(self, urls) -> bool:
        """Empty `self.prefixes` when they would exclude hyphenated single-folder posts.

        Stored `evidence.recipe_path_prefixes` is not rewritten. The next
        enumerate run reads those prefixes again and may clear them again.
        """
        if prefixes_block_hyphenated_posts(self.prefixes, urls):
            self.prefixes = []
            return True
        return False

    def handle_hreflang(self, alternates: list[str]) -> None:
        for alt in alternates:
            host = urlsplit(alt).hostname or ""
            target = get_sld(host) if host else None
            if not target:
                continue
            if target == self.domain:
                self.add_url(alt, "hreflang")
            elif target in self.approved:
                pass  # enqueued when that domain enumerates; do not cross-write
            else:
                db.upsert_candidate(self.disc_conn, target, "hreflang", alt)

    async def _polite(self, client, url):
        # H-28: rows added since the last fetch are committed before the next network wait. Holding the
        # transaction across sitemap fetches kept crawl-new.db write-locked for minutes and stopped a6 and
        # the uploader on "database is locked" (20-OCT).
        if self.conn.in_transaction:
            self.conn.commit()
        while not self.sched.try_acquire(self.domain):
            await asyncio.sleep(min(self.sched.wait_time(self.domain), 1.0) or 0.05)
        r = await fetch_t1(url, client)
        self.sched.record_response(self.domain, r.outcome)
        return r

    async def from_sitemaps(self, client, sitemap_urls: list[str], max_children: int = 200) -> None:
        queue = list(sitemap_urls)
        seen = set()
        children_fetched = 0
        all_locs: list[str] = []
        while queue and children_fetched < max_children:
            sm_url = queue.pop(0)
            if sm_url in seen:
                continue
            seen.add(sm_url)
            r = await self._polite(client, sm_url)
            children_fetched += 1
            if r.outcome != "ok" or not r.html:
                db.log_event(self.conn, "sitemap_fetch_failed", self.domain, sm_url)
                continue
            kind, locs = parse_sitemap(r.html)
            if kind == "index":
                queue.extend(locs)
            else:
                all_locs.extend(locs)
            if self._should_stop():
                break
        if self.maybe_clear_prefixes_for_hyphenated_posts(all_locs):
            db.log_event(
                self.conn, "prefixes_cleared:hyphenated_posts", self.domain,
                "sitemap locs include hyphenated single-folder posts outside recipe_path_prefixes")
        for i, loc in enumerate(all_locs, 1):
            if self._should_stop():
                return
            self.add_url(loc, "sitemap")
            if i % 1000 == 0:                     # H-28: no long write transaction
                self.conn.commit()

    async def path_crawl(self, client) -> None:
        """Bounded BFS from each prefix root. Follows under-prefix links.

        A hyphenated single-folder href outside `recipe_path_prefixes` clears
        those prefixes for the rest of this run, then those hrefs are added.
        """
        roots = [f"https://{self.host}{p}" for p in self.prefixes] or [f"https://{self.host}/"]
        seen: set[str] = set()
        frontier = [(r, 0) for r in roots]
        fetched = 0
        while frontier:
            url, depth = frontier.pop(0)
            if url in seen or depth > self.max_depth:
                continue
            seen.add(url)
            r = await self._polite(client, url)
            fetched += 1
            # Path-crawl fetches pages at 1 req/s to find links, so a big site is
            # otherwise silent for minutes (§ E). Print progress periodically.
            if fetched % 25 == 0:
                print(f"    {self.host}: path-crawl {fetched} pages fetched, "
                      f"{self.added} URLs found", flush=True)
            if r.outcome != "ok" or not r.html:
                continue
            self.handle_hreflang(hreflang_alternates(r.html, url))
            tree = HTMLParser(r.html)
            for a in tree.css("a[href]"):
                href = urljoin(url, a.attributes.get("href") or "")
                if urlsplit(href).scheme not in ("http", "https"):
                    continue
                if self.maybe_clear_prefixes_for_hyphenated_posts([href]):
                    db.log_event(
                        self.conn, "prefixes_cleared:hyphenated_posts", self.domain,
                        "path-crawl href is a hyphenated single-folder post outside recipe_path_prefixes")
                if self.add_url(href, "pathcrawl"):
                    if under_prefixes(href, self.prefixes):
                        frontier.append((href, depth + 1))
            if self._should_stop():
                return

    def seed_prefix_roots(self) -> None:
        """Put the PO prefix listing into the frontier.

        Path crawl only inserts hrefs from a successful T1 fetch of the listing
        page. A 403/empty shell therefore used to leave 0 URLs, and the engine
        marked the host `done`. The seed path (`/recipes/` on people.com) is
        the listing the PO named; it must be pending even when T1 cannot read it.
        """
        for p in self.prefixes:
            self.add_url(f"https://{self.host}{p}", "po_seed_prefix")



def approved_domains(crawl_conn) -> set[str]:
    """The approved set = every domain the batch loader (B17) has written into
    crawl.db. hreflang alternates outside this set are recorded as discovery
    candidates, never crawled (§ D.2)."""
    return {r["domain"] for r in crawl_conn.execute("SELECT domain FROM domains")}


def domain_context(disc_conn, domain: str) -> tuple[str, list[str], int, list[str]]:
    """Crawl host, recipe prefixes, volume estimate and sitemap URLs for a
    domain, read from qualification evidence (19-JUL). The crawl host is where
    the recipes actually live (e.g. life.wolt.com), which can differ from the
    registrable domain; locale-only prefixes (/en/) are dropped when a real
    recipe prefix remains."""
    ev = disc_conn.execute(
        "SELECT recipe_path_prefixes, est_recipe_count, sitemap_urls, crawl_host"
        " FROM evidence WHERE domain=?", (domain,)).fetchone()
    if ev is None:
        raise SystemExit(f"{domain}: no qualification evidence")
    prefixes = crawl_target.clean_prefixes(json.loads(ev["recipe_path_prefixes"] or "[]"))
    est = int(ev["est_recipe_count"] or 0)
    sitemaps = json.loads(ev["sitemap_urls"] or "[]")
    host = ev["crawl_host"] or domain
    return host, prefixes, est, sitemaps


async def enumerate_shared(domain: str, client, conn, disc) -> str:
    """Enumerate one already-loaded domain using a caller-owned HTTP client and
    crawl.db + discovery.db connections (§ H.5 engine — no per-domain client or
    connection; that was the Def-12 FD crash). Returns 'crawling'. The approved
    set and per-domain context come from the databases, not a CSV — the batch
    loader (B17) has already written the domain into crawl.db."""
    host, prefixes, est, sitemaps = domain_context(disc, domain)

    shape = classify_url_shape(prefixes)          # § H.4 router: DIRECTORY / NO_INDICATOR
    conn.execute(
        "INSERT INTO domains(domain, status) VALUES (?, 'enumerating')"
        " ON CONFLICT(domain) DO UPDATE SET status='enumerating'", (domain,))
    conn.commit()
    db.log_event(conn, f"shape:{shape}", domain, ",".join(prefixes) or None)
    approved = approved_domains(conn)

    e = Enumerator(domain, prefixes, est, conn, approved, host=host, disc_conn=disc)
    # Stored sitemaps belong to the registrable domain (or its www variant), so
    # they apply whenever the crawl host is the same site (Def-13). Only a
    # genuinely different subdomain (life.wolt.com) is the wrong host and must
    # path-crawl.
    if sitemaps and crawl_target.same_site(host, domain):
        await e.from_sitemaps(client, sitemaps)
    if e.added == 0:
        if not crawl_target.same_site(host, domain):
            print(f"{domain}: crawling recipe host {host} via path crawl", flush=True)
        elif sitemaps:
            print(f"{domain}: sitemap yielded 0 URLs — falling back to path crawl", flush=True)
        else:
            print(f"{domain}: no stored sitemaps — path crawl", flush=True)
        await e.path_crawl(client)
    e.seed_prefix_roots()

    # B26 — ceiling hit PAUSES for PO review instead of proceeding to fetch.
    #
    # D-10 originally made a ceiling hit informational: the domain crawled what it
    # had gathered. That is exactly how importfood.com's 180,788 URLs reached the
    # fetch queue with `frontier_ceiling_hit` already recorded in domains.notes —
    # the signal fired and nothing acted on it (Def-28). Under the PO's 26-JUL
    # ruling the response to an anomalous domain is **pause for review, never
    # auto-drop**: foodcraft.app legitimately holds 54,852 URLs and would trip any
    # volume ceiling, so the decision stays with the PO.
    #
    # The budget hit keeps the old behaviour. It means enumeration ran out of wall
    # clock, not that the domain is anomalous, so its partial frontier is fine to
    # fetch.
    if e.ceiling_hit:
        note = (f"frontier_ceiling_hit: {e.added} URLs at ceiling {e.ceiling} — PAUSED for PO "
                f"review (est was {est}). Resume with: UPDATE domains SET status='crawling'")
        conn.execute("UPDATE domains SET notes=? WHERE domain=?", (note, domain))
        conn.commit()
        db.log_event(conn, "frontier_ceiling_hit", domain, f"added={e.added} ceiling={e.ceiling} est={est}")
        db.set_domain_status(conn, domain, "paused")
        print(f"{domain}: {e.added} URLs hit the {e.ceiling} ceiling (est {est}) "
              f"→ status=PAUSED for review", flush=True)
        return "paused"

    if e.budget_hit:
        conn.execute(
            "UPDATE domains SET notes=? WHERE domain=?",
            (f"enumeration_budget_hit: truncated at {e.added} (budget {e.max_seconds}s); "
             "additional crawl needed for the remainder", domain))
        conn.commit()
        db.log_event(conn, "enumeration_budget_hit", domain,
                     f"added={e.added} budget={e.max_seconds}s")
    elif e._over_estimate():
        db.log_event(conn, "frontier_over_estimate", domain,
                     f"added={e.added} est={est} multiplier={e.cap_multiplier}x")
    db.set_domain_status(conn, domain, "crawling")
    tail = " [truncated — additional crawl needed]" if e.budget_hit else ""
    print(f"{domain}: {e.added} URLs in frontier (est {est}) → status=crawling{tail}", flush=True)
    return "crawling"


async def enumerate_domain(domain: str, db_path: str, discovery_db_path: str) -> str:
    """Standalone/CLI wrapper: opens the HTTP client + both connections, then
    delegates to enumerate_shared. The engine (B18, § H.5) calls enumerate_shared
    directly with shared resources instead."""
    cfg = load_config()
    conn = db.init_crawl(db_path)
    disc = db.init_discovery(discovery_db_path)
    async with httpx.AsyncClient(
        http2=True, timeout=t1_timeout(cfg), follow_redirects=True
    ) as client:
        status = await enumerate_shared(domain, client, conn, disc)
    conn.close()
    disc.close()
    return status


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True)
    ap.add_argument("--db", default=None, help="crawl.db path")
    ap.add_argument("--discovery-db", default=None, help="discovery.db path")
    args = ap.parse_args()
    cfg = load_config()
    asyncio.run(enumerate_domain(
        args.domain,
        args.db or str(ROOT / cfg["paths"]["crawl_db"]),
        args.discovery_db or str(ROOT / cfg["paths"]["discovery_db"]),
    ))


if __name__ == "__main__":
    main()
