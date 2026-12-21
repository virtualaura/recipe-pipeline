"""Headless installed Google Chrome, as measured on 05-DEC (reports/phase4/throttled_sites_probe.py).

`crawl.fetch.BrowserPool` opens Playwright's bundled Chromium unless a storage_state file is
given, and takes a full-page screenshot; the 05-DEC probe used installed Chrome
(`chrome_launch_kwargs(headless=True)`) with images, media, fonts, styles and other sites'
requests blocked (`block_heavy`), and no screenshot. This class does the same.

A bot-check page that is still showing after `settle_s` comes back as an error whose text starts
with CHALLENGE_PAGE, so a check page is never judged as "not a recipe".
"""
from __future__ import annotations

import asyncio
import time

from common.config import load as load_config
from crawl.fetch import (REALISTIC_HEADERS, FetchResult, _outcome, block_heavy, chrome_launch_kwargs,
                         guard_dialogs)
from crawl.recipe_gate import is_recipe_html
from fetch.challenge_sites import CHECK_TITLES

TIER = "headless"
CHALLENGE_PAGE = "challenge_page"
SETTLE_S = 5.0          # the probe waited 5 s for a JS check page to swap itself out


def is_check_page(title: str, html: str, url: str) -> bool:
    """A check title on a page that is not a recipe page. The gate test keeps a recipe whose
    title happens to hold a CHECK_TITLES word ('human', 'verify')."""
    t = (title or "").lower()
    return any(w in t for w in CHECK_TITLES) and not is_recipe_html(html or "", url)[0]


class HeadlessChrome:
    """Async context manager; `render(url)` returns a crawl.fetch.FetchResult with tier 'headless'."""

    def __init__(self, size: int | None = None, settle_s: float = SETTLE_S):
        cfg = load_config()["fetch"]
        self.size = size or cfg["playwright_contexts"]
        self.timeout_ms = cfg["t2_timeout_s"] * 1000
        self.settle_s = settle_s
        self._pw = None
        self._browser = None
        self._sem: asyncio.Semaphore | None = None

    async def __aenter__(self) -> "HeadlessChrome":
        from playwright.async_api import async_playwright
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(**chrome_launch_kwargs(headless=True))
        self._sem = asyncio.Semaphore(self.size)
        return self

    async def __aexit__(self, *exc) -> None:
        try:
            if self._browser:
                await self._browser.close()
        finally:
            if self._pw:
                await self._pw.stop()

    async def render(self, url: str) -> FetchResult:
        started = time.monotonic()
        async with self._sem:
            ctx = None
            try:
                ctx = await self._browser.new_context(user_agent=REALISTIC_HEADERS["User-Agent"], locale="en-US")
                await block_heavy(ctx, url)
                page = await ctx.new_page()
                guard_dialogs(page)
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                status = resp.status if resp else None
                html = await page.content()
                title = await page.title()
                waited = 0.0
                while is_check_page(title, html, page.url) and waited < self.settle_s:
                    await page.wait_for_timeout(1000)
                    waited += 1.0
                    html, title = await page.content(), await page.title()
                ms = int((time.monotonic() - started) * 1000)
                if is_check_page(title, html, page.url):
                    return FetchResult(url=url, tier=TIER, outcome="error", final_url=page.url,
                                       http_status=status, elapsed_ms=ms,
                                       error=f"{CHALLENGE_PAGE}: {title[:80]}")
                return FetchResult(url=url, tier=TIER, outcome=_outcome(status) if status else "error",
                                   final_url=page.url, http_status=status, html=html, elapsed_ms=ms,
                                   error=None if status else "no_response")
            except Exception as exc:  # noqa: BLE001 — every render failure is data
                return FetchResult(url=url, tier=TIER, outcome="error",
                                   elapsed_ms=int((time.monotonic() - started) * 1000),
                                   error=f"{type(exc).__name__}: {exc}")
            finally:
                if ctx is not None:
                    try:
                        await ctx.close()
                    except Exception:  # noqa: BLE001 — a closed browser is reported by render's result
                        pass
