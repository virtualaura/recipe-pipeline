"""Headless test: does installed Chrome, with no window, get recipe pages from a `needs_headless` site?

Per site, up to SAMPLE_PAGES pending URLs are loaded (pipeline.browser.HeadlessChrome). A page
counts when it loads with HTTP < 400 and `crawl.recipe_gate.is_recipe_html` keeps it.
  PASS_PAGES or more counted (PO 05-DEC: 3 of 5) -> status crawling, fetch_tier headless
  fewer                                          -> status needs_po (the PO's Chrome)
A site with fewer pending URLs than PASS_PAGES passes only when every sampled page counts
(CC rule, open for a PO ruling: pipeline/README.md, Known gaps).
A site with no pending URL is not tested. If Chrome closes mid-test the site is left as it was.

The test writes no `urls` row: the pages are downloaded by pipeline.fetch afterwards.
One CSV row per tested site: reports/phase4/pipeline-headless-classify.csv.
"""
from __future__ import annotations

import asyncio
import csv
import pathlib

from common import db
from crawl.a6_fetch import browser_closed
from crawl.recipe_gate import is_recipe_html
from pipeline import states as S

CLASSIFY_CSV = S.REPORTS / "pipeline-headless-classify.csv"
FIELDS = ["ts", "domain", "sampled", "recipe_pages", "needed", "verdict", "status_after", "pages"]


def needed(sampled: int, pass_pages: int = S.PASS_PAGES) -> int:
    return min(pass_pages, sampled)


def sites_waiting(conn) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT d.domain FROM domains d WHERE d.status=? AND EXISTS "
        "(SELECT 1 FROM urls u WHERE u.domain=d.domain AND u.status='pending') ORDER BY d.domain",
        (S.NEEDS_HEADLESS,))]


def sample_urls(conn, domain: str, n: int = S.SAMPLE_PAGES) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT canonical_url FROM urls WHERE domain=? AND status='pending' "
        "ORDER BY attempts, url_hash LIMIT ?", (domain, n))]


def page_counts(result) -> tuple[bool, str]:
    if result.outcome != "ok" or not result.html:
        return False, (result.error or f"http_{result.http_status}")[:60]
    keep, reason = is_recipe_html(result.html, result.final_url or result.url)
    return keep, reason


async def classify_site(conn, domain: str, render, *, sample: int = S.SAMPLE_PAGES,
                        pass_pages: int = S.PASS_PAGES, csv_path: pathlib.Path | None = CLASSIFY_CSV) -> str | None:
    """Returns 'pass', 'fail', or None when the site was not decided (no pending URL, Chrome closed)."""
    urls = sample_urls(conn, domain, sample)
    if not urls:
        return None
    marks = []
    for url in urls:
        res = await render(url)
        if browser_closed(res):
            return None
        marks.append((url, *page_counts(res)))
    good = sum(1 for _, ok, _ in marks if ok)
    need = needed(len(urls), pass_pages)
    verdict = "pass" if good >= need else "fail"
    detail = f"{good}/{len(urls)} recipe pages (need {need})"
    if verdict == "pass":
        S.move(conn, domain, frm=S.NEEDS_HEADLESS, to=S.CRAWLING, tier=S.TIER_HEADLESS,
               event=S.EV_HEADLESS_PASS, detail=detail)
    else:
        S.move(conn, domain, frm=S.NEEDS_HEADLESS, to=S.NEEDS_PO, event=S.EV_HEADLESS_FAIL, detail=detail)
    conn.commit()
    after = conn.execute("SELECT status FROM domains WHERE domain=?", (domain,)).fetchone()[0]
    if csv_path is not None:
        _append(csv_path, {"ts": db.utcnow(), "domain": domain, "sampled": len(urls), "recipe_pages": good,
                           "needed": need, "verdict": verdict, "status_after": after,
                           "pages": " | ".join(f"{u} {r}" for u, _, r in marks)})
    return verdict


async def classify_waiting(conn, render, *, concurrency: int = 4, should_stop=lambda: False,
                           log=print, **kw) -> dict:
    """Test every needs_headless site with pending URLs, `concurrency` sites at a time."""
    sites = sites_waiting(conn)
    out = {"pass": 0, "fail": 0, "undecided": 0}
    if not sites:
        return out
    log(f"headless test: {len(sites)} site(s) waiting")
    sem = asyncio.Semaphore(max(1, concurrency))

    async def one(d):
        async with sem:
            if should_stop():
                out["undecided"] += 1
                return
            v = await classify_site(conn, d, render, **kw)
            out[v or "undecided"] += 1
            if v:
                log(f"  {d}: {S.PO_REVIEW if v == 'fail' else v}")

    await asyncio.gather(*(one(d) for d in sites))
    return out


def _append(path: pathlib.Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
