"""I-5 step 1: move a small S2 slice from pages-new.db into crawl-new.db as pending.

S2 = recipe URLs found on listing pages (G-v2-6). They sit in pages-new with state
'queued' and empty HTML. a6_fetch only downloads crawl-new rows with status
'pending' on domains with status 'crawling'.

Default is dry-run (counts only). --apply writes crawl-new and marks pages-new
state 'enqueued'.

    ./venv/bin/python -m fetch.queue_s2_batch                 # dry-run, limit 5000
    ./venv/bin/python -m fetch.queue_s2_batch --limit 1000
    ./venv/bin/python -m fetch.queue_s2_batch --limit 5000 --apply
    ./venv/bin/python -m fetch.queue_s2_batch --domain tasteofhome.com --apply

Discovered_via on new rows: new:s2 (never new:join:%).
"""
from __future__ import annotations

import argparse
import random
import sqlite3
import threading
from collections import Counter, defaultdict, deque
from pathlib import Path
from urllib.parse import urlparse

from common.config import ROOT, load as load_config
from common.db import init_crawl
from crawl.canonicalize import canonicalize, skip, url_hash
from fetch import drop_no_recipe_domains

PAGES_NEW = ROOT / "state/pages-new.db"
CRAWL_NEW = ROOT / "state/crawl-new.db"
VIA = "new:s2"
PAGES_STATE_DONE = "enqueued"
SKIP_DOMAINS = {"cookbooks.com", "177milkstreet.com", "wsj.com"}
DO_NOT_CHASE = ("fetch_error", "nxdomain", "unreachable", "redirect_gone")

# Same origin cut as G-v2-6 S2 (recipe found on a listing page).
S2_WHERE = """
  route = 'RECIPE'
  AND state = 'queued'
  AND coalesce(gcs_html, '') = ''
  AND source = 'pages.db'
  AND (
    source_page = 'listing'
    OR discovered_via = 'listing'
    OR discovered_via LIKE 'listing%'
  )
"""


def host(u: str) -> str:
    return (urlparse(u).netloc or "").lower().removeprefix("www.")


def join_db_path() -> Path | None:
    cfg = load_config()
    raw = (cfg.get("phase4") or {}).get("join_db") or cfg.get("join_db")
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_file() else None


# One join.db per process. Key is path, mtime_ns, size, so a newer file reloads.
# Callers must not mutate the cached set.
_DO_NOT_CHASE_CACHE: dict[tuple[str, int, int], set[str]] = {}
_DO_NOT_CHASE_LOCK = threading.Lock()


def _do_not_chase_key(join_path: Path) -> tuple[str, int, int]:
    st = join_path.stat()
    return (str(join_path.resolve()), st.st_mtime_ns, st.st_size)


def _read_do_not_chase(join_path: Path) -> set[str]:
    conn = sqlite3.connect(f"file:{join_path}?mode=ro", uri=True)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(recipe)")}
        if "srp_url_status" not in cols:
            return set()
        q = (
            "SELECT url FROM recipe WHERE srp_url_status IN "
            f"({','.join('?' * len(DO_NOT_CHASE))})"
        )
        return {u for (u,) in conn.execute(q, DO_NOT_CHASE)}
    finally:
        conn.close()


def load_do_not_chase_cached(join_path: Path | None) -> tuple[set[str], bool]:
    """Do-not-chase URLs, and whether this call reused the process cache.

    The set is held for the process. A changed join.db (path, mtime_ns, or size)
    drops it and reads again. The lock is held for the read so a second enqueue
    waits and then reuses the set.
    """
    if join_path is None:
        return set(), False
    key = _do_not_chase_key(join_path)
    with _DO_NOT_CHASE_LOCK:
        hit = _DO_NOT_CHASE_CACHE.get(key)
        if hit is not None:
            return hit, True
        urls = _read_do_not_chase(join_path)
        _DO_NOT_CHASE_CACHE.clear()
        _DO_NOT_CHASE_CACHE[key] = urls
        return urls, False


def load_do_not_chase(join_path: Path | None) -> set[str]:
    """URLs already classed do-not-chase in join.db (PO: never fetch again)."""
    urls, _hit = load_do_not_chase_cached(join_path)
    return urls


def select_candidates(
    pages: sqlite3.Connection,
    *,
    limit: int,
    domain: str | None,
    already: set[str],
    do_not_chase: set[str],
    hold_listing_harvest: bool = False,
    hold_log: Path | None = None,
    stopped: frozenset[str] | set[str] = frozenset(),
) -> tuple[list[tuple[str, str, str, str]], Counter]:
    """Return [(url, domain, canonical, url_hash), ...] and skip counts.

    PO 21-OCT spread: shuffle hosts and round-robin URLs so one site cannot fill
    the whole enqueue batch (that is what parked tasteofhome at the 5k ceiling).

    `hold_listing_harvest` (PO 04-DEC pure B): leave `listing_harvest%` rows queued;
    do not insert. Optional `hold_log` CSV records held URL + address_shape.
    """
    from phase3.listing_harvest import address_shape

    c = Counter()
    dom_sql = f"SELECT domain FROM pages WHERE {S2_WHERE}"
    dom_params: list = []
    if domain:
        dom_sql += " AND domain = ?"
        dom_params.append(domain)
    # Pure B: only consider hosts that still have a non-harvest S2 row, so we do
    # not burn the round-robin budget on all-harvest domains.
    if hold_listing_harvest:
        dom_sql = (
            f"SELECT domain FROM pages WHERE {S2_WHERE}"
            " AND coalesce(route_reason,'') NOT LIKE 'listing_harvest%'"
        )
        if domain:
            dom_sql += " AND domain = ?"
    dom_sql += " GROUP BY domain"
    domains = [d for (d,) in pages.execute(dom_sql, dom_params)]
    # Sites stopped in crawl-new (dropped_no_recipe, INV-0423; PO rejected) get no new URLs.
    n_all = len(domains)
    domains = [d for d in domains if d.lower().removeprefix("www.") not in stopped]
    c["skip_stopped_domain_sites"] = n_all - len(domains)
    random.shuffle(domains)

    # Fair share per host; cap at 200 when many hosts so one site cannot dominate.
    n = max(1, len(domains))
    if domain:
        per_domain = limit
    else:
        fair = (limit + n - 1) // n
        per_domain = min(fair, 200) if n >= 50 else fair
    buckets: dict[str, deque] = defaultdict(deque)
    for dom in domains:
        for url, d, rr in pages.execute(
            f"SELECT url, domain, route_reason FROM pages WHERE {S2_WHERE} "
            "AND domain = ? ORDER BY url LIMIT ?",
            (dom, per_domain * 3 if hold_listing_harvest else per_domain),
        ):
            buckets[dom].append((url, d, rr or ""))

    order = [d for d in domains if buckets[d]]
    random.shuffle(order)
    out: list[tuple[str, str, str, str]] = []
    seen_hash: set[str] = set()
    hold_rows: list[dict] = []

    def accept(url: str, dom: str, route_reason: str) -> tuple[str, str, str, str] | None:
        dom = (dom or host(url)).lower().removeprefix("www.")
        if hold_listing_harvest and route_reason.startswith("listing_harvest"):
            c["hold_listing_harvest"] += 1
            hold_rows.append({
                "url": url, "domain": dom, "route_reason": route_reason,
                "address_shape": address_shape(url),
            })
            return None
        if dom in SKIP_DOMAINS:
            c["skip_domain"] += 1
            return None
        from pipeline.crawl_scope import allowed_url, blocked_domain
        if blocked_domain(dom) or not allowed_url(dom, url):
            c["skip_crawl_scope"] += 1
            return None
        if url in already:
            c["already_in_crawl_new"] += 1
            return None
        if url in do_not_chase:
            c["do_not_chase"] += 1
            return None
        try:
            canon = canonicalize(url)
        except Exception:
            c["cannot_canonicalize"] += 1
            return None
        reason = skip(canon)
        if reason:
            c[f"skip_rule:{reason}"] += 1
            return None
        h = url_hash(canon)
        if h in seen_hash:
            c["dup_in_batch"] += 1
            return None
        seen_hash.add(h)
        return (url, dom, canon, h)

    while len(out) < limit and order:
        next_order: list[str] = []
        for dom in order:
            if len(out) >= limit:
                next_order.append(dom)
                continue
            while buckets[dom]:
                url, d, rr = buckets[dom].popleft()
                row = accept(url, d, rr)
                if row is None:
                    continue
                out.append(row)
                c["selected"] += 1
                break
            if buckets[dom]:
                next_order.append(dom)
        order = next_order

    if hold_log is not None and hold_rows:
        import csv
        from common.db import utcnow
        hold_log.parent.mkdir(parents=True, exist_ok=True)
        new = not hold_log.is_file()
        with hold_log.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(
                fh, fieldnames=["ts", "url", "domain", "route_reason", "address_shape"])
            if new:
                w.writeheader()
            ts = utcnow()
            for r in hold_rows:
                w.writerow({"ts": ts, **r})
    return out, c


def apply_batch(
    crawl: sqlite3.Connection,
    pages: sqlite3.Connection,
    rows: list[tuple[str, str, str, str]],
) -> Counter:
    c = Counter()
    for url, dom, canon, h in rows:
        cur = crawl.execute(
            "INSERT OR IGNORE INTO urls "
            "(url_hash, domain, url, canonical_url, discovered_via, status) "
            "VALUES (?,?,?,?,?, 'pending')",
            (h, dom, url, canon, VIA),
        )
        if cur.rowcount != 1:
            c["insert_ignored"] += 1
            continue
        c["inserted"] += 1
        crawl.execute(
            "INSERT OR IGNORE INTO domains (domain, status, fetch_tier, notes) "
            "VALUES (?, 'crawling', 'T1', ?)",
            (dom, "I-5 S2 batch from pages-new (queue_s2_batch)"),
        )
        # a6 only drains domains with status='crawling'. A paused host stays paused
        # (challenge / throttle pause, a6_fetch); backpressure resume is a7_upload's (B68, K-8).
        # needs_headless / needs_po belong to `python -m pipeline` (Ship 1); enqueue never re-arms them.
        crawl.execute(
            "UPDATE domains SET status='crawling' WHERE domain=? "
            "AND status NOT IN ('paused', 'dropped_no_recipe', 'dropped_tld', 'dropped_brand',"
            " 'rejected', 'browser', 'needs_headless', 'needs_po')",
            (dom,),
        )
        pages.execute(
            "UPDATE pages SET state=? WHERE url=? AND state='queued'",
            (PAGES_STATE_DONE, url),
        )
        c["pages_marked_enqueued"] += 1
    crawl.commit()
    pages.commit()
    return c


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=5000, help="max new pending URLs")
    ap.add_argument("--domain", default=None, help="optional single host filter")
    ap.add_argument("--apply", action="store_true", help="write crawl-new + pages-new")
    ap.add_argument("--pages-new", type=Path, default=PAGES_NEW)
    ap.add_argument("--crawl-new", type=Path, default=CRAWL_NEW)
    ap.add_argument(
        "--no-join-filter",
        action="store_true",
        help="do not read join.db for do-not-chase statuses",
    )
    ap.add_argument(
        "--hold-listing-harvest",
        action="store_true",
        help="pure B (PO 04-DEC): do not enqueue route_reason listing_harvest%%",
    )
    ap.add_argument(
        "--hold-log",
        type=Path,
        default=None,
        help="CSV append path for held listing_harvest URLs + address_shape",
    )
    args = ap.parse_args(argv)

    if not args.pages_new.is_file():
        raise SystemExit(f"missing {args.pages_new}")
    if args.apply and not args.crawl_new.parent.is_dir():
        raise SystemExit(f"missing parent of {args.crawl_new}")

    join_path = None if args.no_join_filter else join_db_path()
    do_not_chase, from_cache = load_do_not_chase_cached(join_path)
    print(f"do_not_chase urls loaded: {len(do_not_chase)}"
          + (" (cached)" if from_cache else "")
          + (f" from {join_path}" if join_path else " (join.db not found — filter off)"))

    pages = sqlite3.connect(f"file:{args.pages_new}?mode=ro", uri=True)
    eligible = pages.execute(f"SELECT COUNT(*) FROM pages WHERE {S2_WHERE}").fetchone()[0]
    print(f"pages-new S2 eligible (queued RECIPE from listings): {eligible:,}")

    already: set[str] = set()
    stopped: set[str] = set()
    if args.crawl_new.is_file():
        # INV-0423: drop sites with >= 50 rejected pages and none kept, before selecting.
        if args.apply:
            cr_w = sqlite3.connect(str(args.crawl_new), timeout=60)
            cr_w.execute("PRAGMA busy_timeout=60000")
            dropped = drop_no_recipe_domains.drop(cr_w, apply=True)
            cr_w.close()
            print(f"dropped_no_recipe this enqueue: {len(dropped)} site(s)"
                  + (": " + ", ".join(r["domain"] for r in dropped[:10]) if dropped else ""))
        cr_ro = sqlite3.connect(f"file:{args.crawl_new}?mode=ro", uri=True)
        already = {u for (u,) in cr_ro.execute("SELECT url FROM urls")}
        stopped = {d.lower().removeprefix("www.") for (d,) in cr_ro.execute(
            "SELECT domain FROM domains WHERE status IN (?, ?)",
            drop_no_recipe_domains.STOPPED_STATUSES)}
        if not args.apply:
            would = drop_no_recipe_domains.candidates(cr_ro)
            stopped |= {r["domain"] for r in would}
            print(f"dropped_no_recipe would drop: {len(would)} site(s) (dry-run)")
        cr_ro.close()
        print(f"crawl-new existing urls: {len(already):,}; stopped sites: {len(stopped):,}")

    rows, skips = select_candidates(
        pages, limit=args.limit, domain=args.domain,
        already=already, do_not_chase=do_not_chase,
        hold_listing_harvest=args.hold_listing_harvest,
        hold_log=args.hold_log,
        stopped=stopped,
    )
    pages.close()
    print("selection:", dict(skips))
    by_dom = Counter(d for _, d, _, _ in rows)
    print(f"batch size: {len(rows)} across {len(by_dom)} domain(s)")
    for d, n in by_dom.most_common(15):
        print(f"  {d}: {n}")

    if not args.apply:
        print("dry-run only (pass --apply to write)")
        return 0

    crawl = init_crawl(str(args.crawl_new))
    pages_w = sqlite3.connect(str(args.pages_new), timeout=60)
    pages_w.execute("PRAGMA busy_timeout=60000")
    written = apply_batch(crawl, pages_w, rows)
    crawl.close()
    pages_w.close()
    print("applied:", dict(written))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
