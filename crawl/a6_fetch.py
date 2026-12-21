"""A6 — fetch workers (SSOT § D.4).

Processes pending frontier URLs for every domain with status='crawling'.
Tier per domain (`domains.fetch_tier`): T1 plain HTTP with JS-shell
escalation to T2, or T2 render+screenshot directly (pilot default).
Artifacts land in the staging ring buffer:
    staging/{domain}/{url_hash}.html.gz  (+ .jpg when rendered)
The uploader (A7) moves them to GCS and deletes local copies.

Failure taxonomy (§ D.4):
    404/410            → failed, no retry
    timeout / 5xx      → retry up to 3 attempts (later passes pick them up)
    403 / challenge    → counted per domain; >50% of the last 200 responses
                         (min 20 observed) → domain auto-paused, event logged
Every worker checks the domain's status before each fetch — the kill switch
is a DB write.

CLI:
  python -m crawl.a6_fetch --pass-limit 50        # one pass, ≤50 URLs/domain
  python -m crawl.a6_fetch --domain example.com   # only this host; repeat the flag
  python -m crawl.a6_fetch --domain wsj.com --storage-state secrets/wsj.storage_state.json
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import functools
import gzip
import hashlib
import pathlib
import random
import re
import resource
import socket
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack

import httpx
from urllib.parse import urlsplit

from common import db
from common.config import ROOT, load as load_config
from crawl.canonicalize import canonicalize, url_hash
from crawl.fetch import BrowserPool, CDPPool, FetchResult, fetch_t1, fetch_with_escalation, t1_timeout
from crawl.politeness import PolitenessScheduler
from crawl.recipe_gate import gate_verdict, resolve_gate_mode


def _page_key(url: str) -> str:
    """Address with scheme, leading www. and a trailing slash removed."""
    return re.sub(r"^www\.", "", re.sub(r"^[a-zA-Z]+://", "", url)).rstrip("/")


def saved_address(requested: str, final: str | None) -> str:
    """The address of the page that was saved.

    A scheme, www. or trailing-slash change is the same page. Any other landing
    address is a different page, and that address is the one kept.
    """
    if not final or _page_key(final) == _page_key(requested):
        return requested
    return final


def _host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


MAX_ATTEMPTS = 3
# Def-31: a domain whose politeness delay exceeds this hands its worker back to
# the queue instead of sleeping on it. Set above the 1 s default so a healthy
# domain is never deferred, and well below the 30 s cap so a throttled one is
# always deferred rather than pinning a slot.
DEFER_AFTER_S = 5.0
REFILL_INTERVAL_S = 5.0    # how often the refiller wakes snoozed domains and tops up
CHALLENGE_WINDOW = 200
CHALLENGE_MIN_OBSERVED = 20
CHALLENGE_PAUSE_FRACTION = 0.50
# Def-48: Def-36 stopped 429/503 consuming an attempt, because throttling is not
# the URL's fault. Nothing then capped it per host, so a host returning 503
# forever was retried forever — chefsousa.com stayed `crawling` on 503/522 with
# 133 of its 154 URLs never attempted. A host that throttles this many times in a
# row with nothing fetched between is pausing itself; honour that and stop.
THROTTLE_PAUSE_STREAK = 25
# H-28: an exception in a domain's turn ended that worker with no log line; the domain stayed in `active`,
# was never re-queued, and the drain never ended (foodnetwork.com, 2 hours, 20-OCT). Now the error is
# logged and the domain snoozed for WORKER_ERROR_SNOOZE_S; after WORKER_ERROR_LIMIT errors in a row it
# leaves this run. A run in which no URL got any response for STALL_END_S while work is pending ends.
WORKER_ERROR_SNOOZE_S = 60.0
WORKER_ERROR_LIMIT = 3
STALL_END_S = 600.0
# Ship 5b (08-DEC): after the pass budget, or when the pass task is cancelled (pipeline run: --hours or a
# signal), no domain in the queue gets another turn. Turns in flight get this long to finish; after it
# they are cancelled and their pending URLs stay `pending` for the next pass.
HARD_STOP_GRACE_S = 60.0
# 21-OCT: httpx resolves each host through loop.getaddrinfo, which runs on asyncio's default executor
# (min(32, cpus + 4) = 18 threads here) inside the connect timeout. With 150 connections to ~10,000
# different hosts per batch, lookups queued behind 18 threads and the queue wait counted as connect
# time: 18,047 ConnectTimeout failures in 2 hours, on 11,540 hosts, 1,732 of which served other pages in
# the same window. Lookups now get their own pool, and an answer is reused for DNS_TTL_S.
DNS_THREADS = 64
DNS_TTL_S = 600.0


def install_dns_cache(loop, threads: int = DNS_THREADS, ttl: float = DNS_TTL_S):
    """Route `loop.getaddrinfo` through a dedicated thread pool and a per-host answer cache.
    Failed lookups are not cached. Returns the pool so the caller can shut it down."""
    pool = ThreadPoolExecutor(max_workers=threads, thread_name_prefix="dns")
    cache: dict[tuple, tuple[float, list]] = {}

    async def getaddrinfo(host, port, *, family=0, type=0, proto=0, flags=0):
        key = (host, port, family, type, proto, flags)
        hit = cache.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        res = await loop.run_in_executor(
            pool, functools.partial(socket.getaddrinfo, host, port, family, type, proto, flags))
        cache[key] = (time.monotonic() + ttl, res)
        return res

    loop.getaddrinfo = getaddrinfo
    return pool


def browser_closed(result) -> bool:
    # 05-DEC 16:10: a Chrome crash surfaced as "Page.goto: Connection closed while reading from the driver"
    # on 2,419 rows; the first two strings alone missed it.
    err = result.error or ""
    return (err.startswith("TargetClosedError") or "browser has been closed" in err
            or "Connection closed while reading from the driver" in err)


def pass_stop_reason(budget_s: float | None, browser_gone: bool) -> str:
    """Why `over_budget()` ended a pass. It is true after a lost browser as well as after a time
    budget, and `budget_s` is None for a run to empty (fetch/challenge_sites.py), so the budget
    text cannot be formatted in every case (06-DEC: TypeError at the end of a PO batch)."""
    if browser_gone:
        return "browser closed"
    if budget_s is None:
        return "pass stopped"
    return f"pass budget {budget_s:.0f} s reached"


def domain_in_this_pass(status: str | None, *, named: bool) -> bool:
    """`crawling` is the capture loop. `seed-run` and `browser` (PO-solved bot check,
    fetch/challenge_sites.py) are fetched only when `--domain` names the host."""
    if status == "crawling":
        return True
    return bool(named and status in ("seed-run", "browser"))


# Ship 1 (pipeline/README.md): sites on these download methods are fetched by `python -m pipeline`
# (headless) or the PO's Chrome (cdp), never by the plain pass. No site has them unless pipeline set them.
PIPELINE_TIERS = ("headless", "cdp")
PLAIN_PASS_SQL = "d.status='crawling' AND d.fetch_tier NOT IN ('headless','cdp')"


def domain_status_sql(named: bool) -> str:
    if named:
        return "d.status IN ('crawling','seed-run','browser')"
    return PLAIN_PASS_SQL


class FetchWorker:
    """One pass over pending URLs. t1/t2 injectable for tests; production
    wiring is fetch_t1 + BrowserPool.render."""

    def __init__(self, conn, staging_dir: pathlib.Path, sched: PolitenessScheduler,
                 t1=None, t2=None, gate=True, gate_dry_run=False, force_t2=False,
                 named_domain: bool = False):
        self.conn = conn
        self.staging = staging_dir
        self.sched = sched
        self.t1 = t1 or fetch_t1
        self.t2 = t2
        # Def-51: a logged-in Chromium session. T1 is skipped because that is
        # the path that got HTTP 403 on WSJ.
        self.force_t2 = bool(force_t2)
        self.named_domain = bool(named_domain)
        self.browser_gone = False
        # B30: default is enforce (discard non-recipes). `gate_dry_run` counts
        # and still stores; `--no-gate` skips the check.
        self.gate = gate
        self.gate_dry_run = gate_dry_run
        self.gate_counts: dict[str, int] = {}
        cols = {r[1] for r in conn.execute("PRAGMA table_info(urls)")}
        if self.gate and "language" not in cols:
            conn.execute("ALTER TABLE urls ADD COLUMN language TEXT")   # PO 4-NOV, K-13
            cols.add("language")
        # INV-0831 / capture-validity 04-DEC: record why a page was kept or refused.
        if "keep_reason" not in cols:
            conn.execute("ALTER TABLE urls ADD COLUMN keep_reason TEXT")
            cols.add("keep_reason")
        if self.gate or "keep_reason" in cols:
            conn.commit()
        self._recent: dict[str, deque] = {}   # domain → recent challenge flags
        self._throttles: dict[str, int] = {}  # domain → consecutive 429/503 (Def-48)
        self.last_response = time.monotonic()  # H-28: time any URL last got a response
        self.drop_listing_keeps = False  # overnight v2: do not stage recipe_links-only pages
        self.reject_log_path: pathlib.Path | None = None  # CSV of gate rejects + shapes

    # --- outcome recording -----------------------------------------------------

    def _log_reject(self, *, url: str, domain: str, reason: str,
                    language: str | None, discovered_via: str | None,
                    http_status: int | None) -> None:
        """Append one gate-reject row so overnight analysis can group by address_shape."""
        path = self.reject_log_path
        if path is None:
            return
        try:
            from phase3.listing_harvest import address_shape
            shape = address_shape(url)
        except Exception:
            shape = ""
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.is_file()
        with path.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=[
                "ts", "url", "domain", "reason", "address_shape",
                "discovered_via", "language", "http_status",
            ])
            if new:
                w.writeheader()
            w.writerow({
                "ts": db.utcnow(),
                "url": url,
                "domain": domain,
                "reason": reason,
                "address_shape": shape,
                "discovered_via": discovered_via or "",
                "language": language or "",
                "http_status": http_status if http_status is not None else "",
            })

    def _stage(self, domain: str, url_hash_hex: str, result: FetchResult) -> None:
        d = self.staging / domain
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{url_hash_hex}.html.gz").write_bytes(gzip.compress(result.html.encode()))
        if result.screenshot:
            (d / f"{url_hash_hex}.jpg").write_bytes(result.screenshot)

    def _set_language(self, url_hash_hex: str, language: str | None) -> None:
        if language:
            self.conn.execute("UPDATE urls SET language=? WHERE url_hash=?", (language, url_hash_hex))

    def _set_keep_reason(self, url_hash_hex: str, reason: str | None) -> None:
        if reason:
            self.conn.execute(
                "UPDATE urls SET keep_reason=? WHERE url_hash=?", (reason, url_hash_hex))

    def _save_under_landed(self, row, address: str, result: FetchResult, sha: str, now: str,
                           language: str | None = None) -> None:
        """Store the page under the address that answered. The asked address keeps no copy."""
        try:
            canonical = canonicalize(address)
        except ValueError:
            canonical = address
        landed_hash = url_hash(canonical)
        landed_domain = _host(canonical) or row["domain"]
        self._stage(landed_domain, landed_hash, result)
        existing = self.conn.execute(
            "SELECT status FROM urls WHERE url_hash=?", (landed_hash,)
        ).fetchone()
        from pipeline.crawl_scope import allowed_url
        if existing is None and allowed_url(landed_domain, canonical):
            self.conn.execute(
                "INSERT INTO urls (url_hash, domain, url, canonical_url, discovered_via,"
                " status, http_status, tier_used, content_sha256, fetched_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (landed_hash, landed_domain, address, canonical, row["discovered_via"],
                 "fetched", result.http_status, result.tier, sha, now),
            )
        elif existing["status"] != "uploaded":
            self.conn.execute(
                "UPDATE urls SET status='fetched', http_status=?, tier_used=?,"
                " content_sha256=?, fetched_at=?, last_error=NULL WHERE url_hash=?",
                (result.http_status, result.tier, sha, now, landed_hash),
            )
        self._set_language(landed_hash, language)
        self.conn.execute(
            "UPDATE urls SET status='skipped', http_status=?, last_error='redirected',"
            " content_sha256=NULL, fetched_at=? WHERE url_hash=?",
            (result.http_status, now, row["url_hash"]),
        )

    def _gate_verdict(self, url: str, html: str) -> tuple[bool, str, str | None]:
        """B30 verdict and page language, counted per reason. A gate fault keeps the page."""
        if not self.gate:
            return True, "gate_off", None
        try:
            keep, reason, language = gate_verdict(html, url)
        except Exception as exc:                  # never end a pass on the gate
            print(f"[gate] {url}: {exc} — keeping", flush=True)
            return True, "gate_error", None
        key = reason if keep else f"reject:{reason}"
        self.gate_counts[key] = self.gate_counts.get(key, 0) + 1
        return keep, reason, language

    def _throttle_check(self, domain: str, throttled: bool) -> None:
        """Pause a host that only ever throttles (Def-48). Any other outcome,
        including a plain failure, resets the streak — the target is a host that
        is saying 'come back later' and never means it."""
        if not throttled:
            self._throttles[domain] = 0
            return
        streak = self._throttles.get(domain, 0) + 1
        self._throttles[domain] = streak
        if streak >= THROTTLE_PAUSE_STREAK:
            db.set_domain_status(self.conn, domain, "paused")
            db.log_event(self.conn, "auto_pause_throttled", domain,
                         f"{streak} consecutive 429/503 with nothing fetched")
            self._throttles[domain] = 0

    def _challenge_check(self, domain: str, is_challenge: bool) -> None:
        window = self._recent.setdefault(domain, deque(maxlen=CHALLENGE_WINDOW))
        window.append(is_challenge)
        if (
            len(window) >= CHALLENGE_MIN_OBSERVED
            and sum(window) / len(window) > CHALLENGE_PAUSE_FRACTION
        ):
            db.set_domain_status(self.conn, domain, "paused")
            db.log_event(self.conn, "auto_pause_challenge_rate", domain,
                         f"{sum(window)}/{len(window)} in window")

    async def process(self, domain: str, row) -> FetchResult | None:
        """Fetch one URL and record it. Returns the result so the caller can feed
        the real outcome back to the politeness scheduler (Def-31)."""
        url = row["canonical_url"]
        from pipeline.crawl_scope import allowed_url
        if not allowed_url(domain, url):
            self.conn.execute(
                "UPDATE urls SET status='skipped', last_error='crawl_scope' WHERE url_hash=?",
                (row["url_hash"],),
            )
            self.conn.commit()
            return None
        tier = self.conn.execute(
            "SELECT fetch_tier, status FROM domains WHERE domain=?", (domain,)
        ).fetchone()
        if not domain_in_this_pass(None if tier is None else tier["status"], named=self.named_domain):
            return None  # kill switch honored mid-pass

        if self.t2 is None:                       # Def-19: T1-only — no render path
            result = await self.t1(url)
        elif self.force_t2:
            result = await self.t2(url)
        elif tier["fetch_tier"] == "T1":
            result = await fetch_with_escalation(url, self.t1, self.t2)
        else:
            result = await self.t2(url)

        is_challenge = result.http_status in (403,) or (
            result.outcome == "error" and result.http_status in (401, 429)
        )
        self._challenge_check(domain, is_challenge)

        now = db.utcnow()
        if result.outcome == "ok" and result.html:
            self._throttle_check(domain, False)
            address = saved_address(url, result.final_url)
            moved = address != url
            keep, reason, language = self._gate_verdict(address, result.html)
            # Listing-only keeps: optional drop (overnight v2 / 4-OCT proposal).
            if keep and self.drop_listing_keeps and reason == "recipe_links":
                keep = False
                reason = "listing_not_stored"
            if not keep and not self.gate_dry_run:
                # B30: no staging file, no GCS object, no manifest line, no
                # pages.db row. The row stays so the URL is never fetched twice.
                self._set_language(row["url_hash"], language)
                self._set_keep_reason(row["url_hash"], reason)
                self._log_reject(
                    url=address, domain=domain, reason=reason, language=language,
                    discovered_via=row["discovered_via"],
                    http_status=result.http_status,
                )
                self.conn.execute(
                    "UPDATE urls SET status='rejected', http_status=?, tier_used=?,"
                    " last_error=?, fetched_at=? WHERE url_hash=?",
                    (result.http_status, result.tier, reason, now, row["url_hash"]),
                )
                self.conn.commit()
                return result
            self._set_keep_reason(row["url_hash"], reason)
            sha = hashlib.sha256(result.html.encode()).hexdigest()
            if moved:
                self._save_under_landed(row, address, result, sha, now, language)
            else:
                self._stage(domain, row["url_hash"], result)
                self._set_language(row["url_hash"], language)
                self.conn.execute(
                    "UPDATE urls SET status='fetched', http_status=?, tier_used=?,"
                    " content_sha256=?, fetched_at=?, last_error=NULL WHERE url_hash=?",
                    (result.http_status, result.tier, sha, now, row["url_hash"]),
                )
        elif result.http_status in (404, 410):
            self.conn.execute(
                "UPDATE urls SET status='failed', http_status=?, attempts=attempts+1,"
                " last_error='gone', fetched_at=? WHERE url_hash=?",
                (result.http_status, now, row["url_hash"]),
            )
        elif browser_closed(result):
            # 05-DEC challenge_sites batch: Chrome closed at 12:57:58Z and the pass then burned
            # 3 attempts on 2,925 URLs (and 1-2 on 15,634 more) in 6 minutes without loading a
            # page. A closed browser is not the URL's fault: leave the row untouched and stop.
            if not self.browser_gone:
                print("[worker] browser closed: stopping this pass; rows left as they were", flush=True)
            self.browser_gone = True
            return result
        else:
            # Def-36: throttling is not the URL's fault. A 429/503 says "come back
            # later", so it must not consume one of MAX_ATTEMPTS — 12,662 URLs were
            # burned to `failed` that way, and the same URLs then failed again after
            # the recovery reset because attempts still counted.
            throttled = result.http_status in (429, 503)
            self._throttle_check(domain, throttled)
            attempts = row["attempts"] + (0 if throttled else 1)
            status = "failed" if attempts >= MAX_ATTEMPTS else "pending"
            self.conn.execute(
                "UPDATE urls SET status=?, http_status=?, attempts=?, last_error=?,"
                " fetched_at=? WHERE url_hash=?",
                (status, result.http_status, attempts,
                 result.error or f"http_{result.http_status}", now, row["url_hash"]),
            )
        self.conn.commit()
        return result

    async def run_domain_pass(self, domain: str, limit: int) -> int:
        rows = self.conn.execute(
            "SELECT * FROM urls WHERE domain=? AND status='pending'"
            " AND attempts < ? ORDER BY attempts, url_hash LIMIT ?",
            (domain, MAX_ATTEMPTS, limit),
        ).fetchall()
        done = 0
        for row in rows:
            status = self.conn.execute(
                "SELECT status FROM domains WHERE domain=?", (domain,)
            ).fetchone()
            if not domain_in_this_pass(None if status is None else status["status"], named=self.named_domain):
                break
            # Def-31: a throttled host must not hold a worker. Once its delay has
            # grown past the threshold, hand the slot back and let the queue give
            # this domain another turn later — 100 URLs at a 30 s delay would pin
            # one of N workers for 50 minutes.
            if self.sched.wait_time(domain) > DEFER_AFTER_S:
                break
            while not self.sched.try_acquire(domain):
                await asyncio.sleep(min(self.sched.wait_time(domain), 1.0) or 0.05)
            result = await self.process(domain, row)
            self.last_response = time.monotonic()   # H-28 stall check
            # Def-31: the REAL outcome, not a hardcoded "ok". Recording "ok"
            # unconditionally meant the 429/503 backoff never fired, and worse —
            # `consecutive_ok` counted failures, so after 50 responses the delay
            # was cut by 0.75 and the crawler sped up while being rate-limited.
            # 905 http_429 accumulated in 90 minutes that way.
            if result is not None:
                self.sched.record_response(domain, result.outcome,
                                           retry_after=result.retry_after)
            done += 1
            # Progress during a long pass (§ E): at ~1 req/s a big --pass-limit is
            # minutes-to-hours per domain; without this the terminal looks hung.
            # Threshold ≤ limit so a small --pass-limit still prints (P-15: it was
            # a fixed 25, so --pass-limit 20 never tripped it).
            if done % max(1, min(25, limit)) == 0:
                print(f"  {domain}: {done}/{len(rows)} fetched", flush=True)
        return done


def _fetch_concurrency(cfg) -> int:
    """Domains fetched at once, and the client's connection-pool cap — bounded by
    the OS file-descriptor limit, the same model as the § H.5 enumeration engine.
    Without this, all `crawling` domains gathered at once through a default
    100-connection client, jamming the pool: `PoolTimeout`, HTTP/2 protocol
    errors, and DNS-resolver saturation that returned false "host not found" for
    live domains (Def-15)."""
    cap = cfg["enumeration"]["enumerate_concurrency"]
    try:
        soft, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
    except Exception:
        return cap
    return max(4, min(cap, (soft - 64) // 3))


def _only_domains(domains: list[str] | None) -> list[str] | None:
    """Lowercased unique hosts, or None when the caller did not restrict."""
    if not domains:
        return None
    out: list[str] = []
    seen: set[str] = set()
    for raw in domains:
        name = (raw or "").strip().lower()
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out or None


def _in_clause(n: int) -> str:
    return ",".join("?" * n)


async def run_pass(db_path: str, pass_limit: int, top_up=None,
                   domains: list[str] | None = None,
                   gate=True, gate_dry_run=False,
                   storage_state: str | None = None,
                   budget_s: float | None = None,
                   reject_log: str | pathlib.Path | None = None,
                   drop_listing_keeps: bool = False,
                   cdp_url: str | None = None, conn=None) -> dict[str, int]:
    """Drain the frontier with a work queue, not a barrier (Def-30).

    The old shape gathered one task per `crawling` domain and returned only when
    every one had finished. Two consequences, both measured on R11: 2,862 domains
    with nothing pending were dispatched as no-ops, and the machine idled through
    the tail — 2,983 of 2,985 domains done, **in-flight 2**, for the remaining
    minutes of a 1,272 s pass. A domain that had used its `pass_limit` share but
    still held URLs waited for the slowest domain before getting another turn, and
    the Def-29 top-up could not fire because it only ran between passes.

    Now: only domains holding pending URLs are queued; N workers pull from it; a
    domain that still has work after its slice is re-queued immediately; and when
    the queue empties the top-up runs *inside* the drain rather than after it.
    `domains` restricts that queue (CLI `--domain`); the refiller cannot add any
    other crawling host.

    `budget_s` (21-OCT, capture_loop; finished 23-OCT): after this many seconds the refiller
    stops topping up and stops waking snoozed domains. A domain that still has pending rows
    is not given another turn. Turns already in flight finish. Those rows stay for the next
    pass, and the capture loop then uploads.

    Hard stop (Ship 5b, 08-DEC): after the budget, or once this task is cancelled, a domain
    already in the queue is not started either. Turns in flight get HARD_STOP_GRACE_S to
    finish; then they are cancelled and the pass returns (or, when cancelled, re-raises).

    `conn` (Ship 5c, 08-DEC): the caller's connection, used instead of opening one and not closed here.
    `pipeline run` passes its own, so the plain pass writes on the run's only writing connection.
    """
    cfg = load_config()
    own_conn = conn is None
    conn = db.init_crawl(db_path) if own_conn else conn
    p = cfg["politeness"]
    sched = PolitenessScheduler(
        default_delay=p["default_crawl_delay_s"], max_delay=p["max_crawl_delay_s"],
        min_delay=p["min_crawl_delay_s"], speedup_after_ok=p["speedup_after_ok"],
    )
    staging = ROOT / cfg["paths"]["staging_dir"]
    N = _fetch_concurrency(cfg)
    t1_only = bool(cfg["fetch"].get("t1_only", False))   # Def-19: no render path
    only = _only_domains(domains)
    if storage_state or cdp_url:
        if not only:
            raise ValueError(
                "--storage-state / cdp_url requires --domain so the session is not sent to other hosts")
        t1_only = False   # Def-51: Chromium for this invocation only

    def domains_with_work() -> list[str]:
        sql = (
            "SELECT u.domain FROM urls u JOIN domains d ON d.domain = u.domain"
            f" WHERE u.status='pending' AND {domain_status_sql(bool(only))}"
        )
        params: list[str] = []
        if only:
            sql += f" AND u.domain IN ({_in_clause(len(only))})"
            params.extend(only)
        # PO 21-OCT: spread across hosts (shuffle). Biggest-pile-first pinned one
        # site while others idled behind its politeness delay.
        sql += " GROUP BY u.domain"
        out = [r["domain"] for r in conn.execute(sql, params)]
        random.shuffle(out)
        return out

    if only:
        pending0 = conn.execute(
            f"SELECT count(*) FROM urls WHERE status='pending' AND domain IN ({_in_clause(len(only))})",
            only,
        ).fetchone()[0]
        scope = "only " + ", ".join(only)
    else:
        pending0 = conn.execute("SELECT count(*) FROM urls WHERE status='pending'").fetchone()[0]
        scope = "every crawling host"

    queued = domains_with_work()
    extra = ""
    if storage_state:
        extra = f" - Chromium storage_state={storage_state} (T1 skipped)"
    elif t1_only:
        extra = " - T1-only (no T2 render)"
    print(f"a6_fetch: {len(queued)} domain(s) with work ({scope}), {pending0} pending URLs, "
          f"<={pass_limit}/domain per turn, up to {N} in parallel{extra}", flush=True)

    stats: dict[str, int] = {}
    limits = httpx.Limits(max_connections=N, max_keepalive_connections=N)
    start = time.monotonic()
    uploaded0 = conn.execute(
        "SELECT COUNT(*) FROM urls WHERE status='uploaded'").fetchone()[0]
    prog = {"inflight": 0, "fetched": 0, "visits": 0,
            "mark_t": time.monotonic(), "mark_f": 0, "uploaded0": uploaded0,
            "deferred": 0}
    active: set[str] = set()          # domains queued or in flight — never double-dispatch
    snoozed: dict[str, float] = {}    # domain -> monotonic time its backoff expires
    errors: dict[str, int] = {}       # domain -> worker exceptions in a row (H-28)
    dropped: set[str] = set()         # domains that left this run after WORKER_ERROR_LIMIT errors
    queue: asyncio.Queue = asyncio.Queue()
    for d in queued:
        active.add(d)
        queue.put_nowait(d)

    worker_impl = None
    hard = {"cancelled": False, "since": None}   # Ship 5b hard stop

    def over_budget() -> bool:
        if worker_impl is not None and worker_impl.browser_gone:
            return True
        return budget_s is not None and time.monotonic() - start > budget_s

    def no_new_turns() -> bool:
        if hard["cancelled"] or over_budget():
            if hard["since"] is None:
                hard["since"] = time.monotonic()
            return True
        return False

    async with AsyncExitStack() as stack:
        dns_pool = install_dns_cache(asyncio.get_running_loop())
        stack.callback(dns_pool.shutdown, wait=False)
        client = await stack.enter_async_context(httpx.AsyncClient(
            http2=True, limits=limits, timeout=t1_timeout(cfg),
            follow_redirects=True,
        ))
        if cdp_url:   # challenge_sites: tabs of the PO's normal Chrome
            pool = await stack.enter_async_context(CDPPool(cdp_url))
        else:
            pool = None if t1_only else await stack.enter_async_context(
                BrowserPool(storage_state=storage_state))

        async def t1(url):
            return await fetch_t1(url, client)
        worker_impl = FetchWorker(conn, staging, sched, t1=t1,
                                  gate=gate, gate_dry_run=gate_dry_run,
                                  t2=(None if pool is None else pool.render),
                                  force_t2=bool(storage_state or cdp_url),
                                  named_domain=bool(only))
        worker_impl.drop_listing_keeps = bool(drop_listing_keeps)
        if reject_log:
            worker_impl.reject_log_path = pathlib.Path(reject_log)

        async def heartbeat():                  # P-15/P-17: never silent
            while True:
                await asyncio.sleep(15)
                el = max(1, int(time.monotonic() - start))
                row = conn.execute(
                    "SELECT"
                    " (SELECT COUNT(DISTINCT u.domain) FROM urls u JOIN domains d"
                    f"    ON d.domain=u.domain WHERE u.status='pending' AND {PLAIN_PASS_SQL}),"
                    " (SELECT COUNT(*) FROM urls WHERE status='fetched'),"
                    " (SELECT COUNT(*) FROM urls WHERE status='failed'),"
                    " (SELECT COUNT(*) FROM urls WHERE status='uploaded')").fetchone()
                # Rate over the interval, not since start: a cumulative average hides
                # a stall behind a good first hour.
                window = max(1.0, time.monotonic() - prog["mark_t"])
                rate = (prog["fetched"] - prog["mark_f"]) / window
                prog["mark_t"] = time.monotonic()
                prog["mark_f"] = prog["fetched"]
                print(f"heartbeat: {row[0]} domains crawling · in-flight {prog['inflight']}"
                      f" · {rate:.1f} URL/s"
                      f" · fetched {prog['fetched']:,} this run"
                      f" · uploaded {row[3] - prog['uploaded0']:,} this run"
                      f" · staged {row[1]:,} · failed {row[2]:,}"
                      f" · snoozed {len(snoozed):,} · deferrals {prog['deferred']:,}"
                      f" · elapsed {el}s", flush=True)

        async def drain_worker():
            while True:
                domain = await queue.get()
                if domain is None:
                    queue.task_done()
                    return
                if no_new_turns():              # Ship 5b: queued, not started; its URLs stay pending
                    active.discard(domain)
                    queue.task_done()
                    continue
                # Def-31: skip a domain that is still in backoff — re-queue it and
                # take the next one, so a throttled host costs no worker time.
                wait = worker_impl.sched.wait_time(domain)
                if wait > DEFER_AFTER_S:
                    # Def-36: SNOOZE, do not re-queue. Sleeping briefly and putting
                    # the domain straight back produced 156,474 deferrals in 7,214 s
                    # — every worker cycling the same backed-off domains. The domain
                    # leaves the queue entirely and the refiller returns it once its
                    # backoff has actually expired.
                    snoozed[domain] = time.monotonic() + wait
                    prog["deferred"] += 1
                    queue.task_done()
                    continue
                prog["inflight"] += 1
                try:
                    try:
                        n = await worker_impl.run_domain_pass(domain, pass_limit)
                    except Exception as exc:          # H-28: never end a worker silently
                        if conn.in_transaction:
                            conn.rollback()
                        errors[domain] = errors.get(domain, 0) + 1
                        print(f"[worker] {domain}: {type(exc).__name__}: {exc} "
                              f"(error {errors[domain]} of {WORKER_ERROR_LIMIT})", flush=True)
                        try:
                            db.log_event(conn, "a6_worker_error", domain, f"{type(exc).__name__}: {exc}"[:500])
                            conn.commit()
                        except Exception:
                            pass
                        if errors[domain] >= WORKER_ERROR_LIMIT:
                            active.discard(domain)
                            dropped.add(domain)
                            print(f"[worker] {domain}: left this run after {WORKER_ERROR_LIMIT} errors in a row",
                                  flush=True)
                        else:
                            snoozed[domain] = time.monotonic() + WORKER_ERROR_SNOOZE_S
                        continue
                    errors.pop(domain, None)
                    stats[domain] = stats.get(domain, 0) + n
                    prog["fetched"] += n
                    prog["visits"] += 1
                    left = conn.execute(
                        "SELECT count(*) FROM urls WHERE domain=? AND status='pending'",
                        (domain,)).fetchone()[0]
                    still_crawling = conn.execute(
                        "SELECT status FROM domains WHERE domain=?", (domain,)).fetchone()
                    # Re-queue on progress, or when the turn was cut short by a
                    # backoff that grew mid-turn (Def-31) — otherwise a throttled
                    # domain would be dropped for the rest of the drain. A turn that
                    # fetched nothing for any other reason is NOT re-queued, so a
                    # domain with only exhausted-attempt rows cannot spin.
                    # After the pass budget, do not give another turn. The pages
                    # already in flight finish; the rest wait for the next pass
                    # so the capture loop can upload (23-OCT).
                    deferred = worker_impl.sched.wait_time(domain) > DEFER_AFTER_S
                    if deferred and n == 0:
                        prog["deferred"] += 1
                    if (not over_budget() and left and (n > 0 or deferred)
                            and domain_in_this_pass(
                                None if not still_crawling else still_crawling[0],
                                named=bool(only))):
                        queue.put_nowait(domain)          # stays in `active`
                    else:
                        active.discard(domain)
                finally:
                    prog["inflight"] -= 1
                    queue.task_done()

        async def refiller():
            """Keep the queue fed (Def-30/36).

            Two jobs. Wake snoozed domains whose backoff has expired — they left the
            queue rather than spinning in it. And top the working set up, which means
            load AND enumerate: `load_batch` only writes `domains` rows, so a loaded
            domain has no URLs until A5 runs. Loading without enumerating stranded
            1,000 domains in `queued` and reported `0 with work` every cycle.
            """
            while True:
                await asyncio.sleep(REFILL_INTERVAL_S)
                now = time.monotonic()
                # After the budget, leave snoozed domains out. Waking them would
                # fill the queue again and the pass would not end for upload.
                woken = [] if over_budget() else [d for d, t in snoozed.items() if t <= now]
                for d in woken:
                    del snoozed[d]
                    queue.put_nowait(d)
                if woken:
                    print(f"  {len(woken)} domain(s) off backoff, re-queued", flush=True)
                # Def-37: `snoozed` used to gate this too, so top-up never fired
                # once any domain was in backoff — in production that is almost
                # always true, so top-up never ran at all. A snoozed domain is not
                # spare capacity; it says nothing about whether the working set
                # needs topping up.
                if queue.qsize() or prog["inflight"] > N // 4 or over_budget():
                    continue
                # `--domain` must not load or enqueue any other crawling host.
                added = 0 if only else (await top_up() if top_up else 0)
                fresh = [d for d in domains_with_work() if d not in active and d not in dropped]
                if added or fresh:
                    print(f"  top-up: {added} domain(s) loaded+enumerated, "
                          f"{len(fresh)} with work queued mid-drain", flush=True)
                for d in fresh:
                    active.add(d)
                    queue.put_nowait(d)

        hb = asyncio.create_task(heartbeat())
        rf = asyncio.create_task(refiller())
        workers = [asyncio.create_task(drain_worker()) for _ in range(N)]
        try:
            # Def-36: queue.join() alone ends the drain while domains are snoozed —
            # they are not in the queue, so their work would be abandoned. Finish
            # only when the queue is empty, nothing is in flight, nothing is
            # snoozed, and no fresh work appeared.
            idle_ticks = 0
            while True:
                await asyncio.sleep(1)
                quiet = (queue.empty() and prog["inflight"] == 0 and not snoozed)
                idle_ticks = idle_ticks + 1 if quiet else 0
                left = [d for d in domains_with_work() if d not in dropped]
                if idle_ticks >= 3 and not left:
                    break
                if over_budget() and queue.empty() and prog["inflight"] == 0:
                    print(f"a6_fetch: {pass_stop_reason(budget_s, bool(worker_impl and worker_impl.browser_gone))}; "
                          f"no further turns; "
                          f"{len(snoozed)} snoozed domain(s) keep their pending URLs "
                          f"for the next pass", flush=True)
                    break
                if no_new_turns() and time.monotonic() - hard["since"] > HARD_STOP_GRACE_S:
                    print(f"a6_fetch: {pass_stop_reason(budget_s, bool(worker_impl and worker_impl.browser_gone))}; "
                          f"{prog['inflight']} turn(s) still in flight after {HARD_STOP_GRACE_S:.0f} s are "
                          f"cancelled; their pending URLs stay for the next pass", flush=True)
                    break
                stalled = time.monotonic() - worker_impl.last_response
                if left and stalled > STALL_END_S:
                    print(f"a6_fetch: no URL got a response for {stalled:.0f} s with {len(left)} domain(s) "
                          f"still pending; run ends (H-28). Resumable: rerun the same command.", flush=True)
                    db.log_event(conn, "a6_stall_end", None, f"{stalled:.0f}s, {len(left)} domains pending")
                    conn.commit()
                    break
        except asyncio.CancelledError:
            hard["cancelled"] = True        # Ship 5b: pipeline run cancels the pass on --hours or a signal
            no_new_turns()
            print(f"a6_fetch: pass cancelled; no further turns; {prog['inflight']} turn(s) in flight get "
                  f"up to {HARD_STOP_GRACE_S:.0f} s", flush=True)
            raise
        finally:
            hb.cancel()
            if rf:
                rf.cancel()
            for _ in workers:
                queue.put_nowait(None)
            try:
                if hard["since"] is not None:       # hard stop: in-flight turns get what is left of the grace
                    left_s = max(0.0, HARD_STOP_GRACE_S - (time.monotonic() - hard["since"]))
                    _done, late = await asyncio.wait(workers, timeout=left_s)
                    for w in late:
                        w.cancel()
                await asyncio.gather(*workers, return_exceptions=True)
            finally:
                for w in workers:               # a second cancel during the grace: leave no worker behind
                    w.cancel()
                if conn.in_transaction:
                    conn.rollback()

    if only:
        remaining = conn.execute(
            f"SELECT count(*) FROM urls WHERE status='pending' AND domain IN ({_in_clause(len(only))})",
            only,
        ).fetchone()[0]
    else:
        remaining = conn.execute("SELECT count(*) FROM urls WHERE status='pending'").fetchone()[0]
    drained = sum(1 for d in stats if conn.execute(
        "SELECT count(*) FROM urls WHERE domain=? AND status='pending'", (d,)).fetchone()[0] == 0)
    extra = ""
    if only:
        extra = " (other hosts untouched)"
    print(f"drain complete: {sum(stats.values()):,} URLs across {len(stats)} domain(s) "
          f"in {prog['visits']} turn(s) ({drained} fully drained), {remaining:,} still pending{extra}",
          flush=True)
    if worker_impl.gate_counts:
        mode = "dry-run, nothing discarded" if gate_dry_run else "enforcing"
        tally = " · ".join(f"{k} {v:,}" for k, v in
                           sorted(worker_impl.gate_counts.items(),
                                  key=lambda kv: -kv[1]))
        print(f"recipe gate ({mode}): {tally}", flush=True)
    if own_conn:
        conn.close()
    return stats


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--pass-limit", type=int, default=100)
    ap.add_argument(
        "--domain", action="append", default=None,
        help="fetch only this host (repeatable). Default: every crawling domain with pending URLs",
    )
    ap.add_argument(
        "--gate-enforce", action="store_true",
        help="B30: discard non-recipe pages. This is the default; the flag is kept "
             "so older commands still parse",
    )
    ap.add_argument(
        "--gate-dry-run", action="store_true",
        help="B30: count the verdict but store the page anyway",
    )
    ap.add_argument(
        "--no-gate", action="store_true",
        help="skip the B30 check entirely (pre-B30 behaviour)",
    )
    ap.add_argument(
        "--budget-min", type=float, default=None,
        help="stop handing out new turns after this many minutes; turns in flight finish "
             "(at most --pass-limit URLs per domain more). Pending rows stay for the next run",
    )
    ap.add_argument(
        "--storage-state", default=None,
        help="Playwright storage_state JSON (Def-51). Requires --domain. "
             "Opens Chromium even when fetch.t1_only is true; T1 is skipped.",
    )
    args = ap.parse_args(argv)
    if args.storage_state and not args.domain:
        ap.error("--storage-state requires --domain")
    state = args.storage_state
    if state:
        path = pathlib.Path(state)
        if not path.is_file():
            ap.error(f"--storage-state file not found: {path}")
        state = str(path.resolve())
    cfg = load_config()
    gate, gate_dry_run = resolve_gate_mode(
        no_gate=args.no_gate, gate_dry_run=args.gate_dry_run,
        gate_enforce=args.gate_enforce)
    asyncio.run(run_pass(
        args.db or str(ROOT / cfg["paths"]["crawl_db"]),
        args.pass_limit,
        domains=args.domain,
        gate=gate,
        gate_dry_run=gate_dry_run,
        storage_state=state,
        budget_s=None if args.budget_min is None else args.budget_min * 60,
    ))


if __name__ == "__main__":
    main()
