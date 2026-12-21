"""Headless download: pending URLs of `crawling` + `headless` sites, through installed Chrome with no window.

Each page goes through `crawl.a6_fetch.FetchWorker.process`, so the recipe gate, the language
check, the staging files (staging/<domain>/<url_hash>.html.gz) and the `urls` updates are the ones
today's download writes; `python -m fetch.upload_new` uploads the result unchanged.

Two differences from a plain pass, both in HeadlessWorker:
- the bot-check pause (over half of the last 200 answers a 403/401/429 or a check page, at least
  20 seen) moves the site to `needs_po`, not `paused`: headless Chrome is the last automatic method;
- a check page still showing after the settle wait counts as a bot-check answer.
"""
from __future__ import annotations

import asyncio
from collections import deque

from common.config import ROOT, load as load_config
from crawl.a6_fetch import (CHALLENGE_MIN_OBSERVED, CHALLENGE_PAUSE_FRACTION, CHALLENGE_WINDOW, MAX_ATTEMPTS,
                            FetchWorker)
from crawl.politeness import PolitenessScheduler
from pipeline import states as S
from pipeline.browser import CHALLENGE_PAGE

REJECT_CSV = S.REPORTS / "capture-rejects-v2.csv"   # same reject log as overnight_capture_v2 and challenge_sites


def staging_dir():
    return ROOT / load_config()["paths"]["staging_dir"]


def scheduler() -> PolitenessScheduler:
    p = load_config()["politeness"]
    return PolitenessScheduler(default_delay=p["default_crawl_delay_s"], max_delay=p["max_crawl_delay_s"],
                               min_delay=p["min_crawl_delay_s"], speedup_after_ok=p["speedup_after_ok"])


class HeadlessWorker(FetchWorker):
    def __init__(self, conn, staging, sched, render, **kw):
        self._render = render
        self._check_page = False
        super().__init__(conn, staging, sched, t2=self._t2, force_t2=True, **kw)

    async def _t2(self, url):
        res = await self._render(url)
        # Read by _challenge_check, which FetchWorker.process calls right after this returns,
        # with no await in between, so another page cannot change the flag first.
        self._check_page = (res.error or "").startswith(CHALLENGE_PAGE)
        return res

    def _challenge_check(self, domain: str, is_challenge: bool) -> None:
        window = self._recent.setdefault(domain, deque(maxlen=CHALLENGE_WINDOW))
        window.append(bool(is_challenge or self._check_page))
        self._check_page = False
        if len(window) >= CHALLENGE_MIN_OBSERVED and sum(window) / len(window) > CHALLENGE_PAUSE_FRACTION:
            S.move(self.conn, domain, frm=S.CRAWLING, to=S.NEEDS_PO, event=S.EV_HEADLESS_CHALLENGE,
                   detail=f"{sum(window)}/{len(window)} in window")
            self.conn.commit()
            window.clear()


def sites_with_work(conn) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT u.domain FROM urls u JOIN domains d ON d.domain=u.domain "
        "WHERE u.status='pending' AND u.attempts < ? AND d.status=? AND d.fetch_tier=? ORDER BY u.domain",
        (MAX_ATTEMPTS, S.CRAWLING, S.TIER_HEADLESS))]


def _still_headless(conn, domain: str) -> bool:
    r = conn.execute("SELECT status, fetch_tier FROM domains WHERE domain=?", (domain,)).fetchone()
    return bool(r) and r[0] == S.CRAWLING and r[1] == S.TIER_HEADLESS


def _pending(conn, domain: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM urls WHERE domain=? AND status='pending' AND attempts < ?",
                        (domain, MAX_ATTEMPTS)).fetchone()[0]


async def fetch_headless(conn, render, *, staging=None, sched=None, pass_limit: int = 100,
                         concurrency: int = 4, should_stop=lambda: False, gate: bool = True,
                         reject_log=REJECT_CSV, log=print) -> dict:
    """Download every crawling+headless site to the end, `concurrency` sites at a time.
    Stops early when `should_stop()` is true or Chrome closes; the rows not reached stay pending."""
    sites = sites_with_work(conn)
    out = {"sites": len(sites), "pages": 0, "browser_closed": False}
    if not sites:
        return out
    worker = HeadlessWorker(conn, staging or staging_dir(), sched or scheduler(), render, gate=gate)
    if reject_log:
        worker.reject_log_path = reject_log
    log(f"headless download: {len(sites)} site(s), "
        f"{sum(_pending(conn, d) for d in sites):,} pending URLs")
    sem = asyncio.Semaphore(max(1, concurrency))

    def stop() -> bool:
        return worker.browser_gone or should_stop()

    async def one(domain):
        async with sem:
            while not stop() and _still_headless(conn, domain) and _pending(conn, domain):
                n = await worker.run_domain_pass(domain, pass_limit)
                out["pages"] += n
                if n == 0:
                    wait = worker.sched.wait_time(domain)
                    if wait <= 0:
                        break               # nothing taken and no back-off: rows are not fetchable
                    await asyncio.sleep(min(wait, 30.0))
            if not _still_headless(conn, domain):
                st = conn.execute("SELECT status FROM domains WHERE domain=?", (domain,)).fetchone()
                log(f"  {domain}: left headless download, status {st[0] if st else '?'}")

    await asyncio.gather(*(one(d) for d in sites))
    out["browser_closed"] = worker.browser_gone
    if worker.gate_counts:
        log("  recipe gate: " + " · ".join(f"{k} {v:,}" for k, v in sorted(worker.gate_counts.items())))
    return out

