"""Fetch primitives (SSOT § D.4): T1 plain HTTP, T2 browser render + screenshot.

T1 — httpx, HTTP/2, realistic headers. Cheap path.
T2 — Playwright Chromium: one render pass returns post-JS HTML AND a
     full-page JPEG (§ 5 of the original plan: one fetch per URL, not two).
Escalation — fetch_with_escalation() runs T1 and re-fetches via T2 when the
     HTML looks like a JS shell; the shell reason is recorded.

Outcome mapping for the politeness scheduler:
  HTTP < 400            → 'ok'
  429, 503              → 'throttled'
  anything else / raise → 'error'
"""

from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import urlsplit
from dataclasses import dataclass
from typing import Awaitable, Callable

import httpx
from playwright.async_api import Browser, async_playwright
from selectolax.parser import HTMLParser

from common.config import load as load_config

REALISTIC_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.8",
}


def chrome_launch_kwargs(*, headless: bool) -> dict:
    """Def-51: Playwright's bundled Chromium is marked automated. Login and
    `--storage-state` fetch use the Mac's installed Google Chrome instead, and
    drop Playwright's `--enable-automation` switch."""
    cfg = load_config()["fetch"]
    return {
        "headless": headless,
        "channel": cfg.get("chrome_channel", "chrome"),
        "ignore_default_args": ["--enable-automation"],
        "args": ["--disable-blink-features=AutomationControlled"],
    }


@dataclass
class FetchResult:
    url: str
    tier: str                      # 'T1' | 'T2'
    outcome: str                   # 'ok' | 'throttled' | 'error'
    final_url: str | None = None   # landed URL after redirects; None on error.
    # Stored, not interpreted (PO, 18-JUL): geo/language redirects (weber.com →
    # /CH/de/home/) mislabel a domain's language as the crawler's location. Which
    # domains redirect becomes a query over the corpus rather than a heuristic
    # guessed at before the pattern is measured.
    http_status: int | None = None
    html: str | None = None
    screenshot: bytes | None = None
    elapsed_ms: int | None = None
    error: str | None = None
    escalated_reason: str | None = None
    retry_after: float | None = None   # Def-31: seconds the server asked us to wait


def _outcome(status: int) -> str:
    if status in (429, 503):
        return "throttled"
    return "ok" if status < 400 else "error"


def looks_like_js_shell(html: str) -> str | None:
    """Reason string if the HTML is a client-side shell needing a render,
    else None. Thresholds from config.yaml → fetch.js_shell_min_bytes."""
    min_bytes = load_config()["fetch"]["js_shell_min_bytes"]
    tree = HTMLParser(html)
    body = tree.body
    text = (body.text(separator=" ", strip=True) if body else "").strip()

    for selector in ("#root", "#app", "#__next"):
        node = tree.css_first(selector)
        if node is not None and not node.text(strip=True) and len(text) < min_bytes:
            return f"empty_app_container:{selector}"

    noscript = tree.css_first("noscript")
    if (
        noscript is not None
        and "javascript" in noscript.text().lower()
        and len(text) < min_bytes
    ):
        return "noscript_warning"

    if len(text) < 200:
        return "thin_body"

    return None


def t1_timeout(cfg=None) -> httpx.Timeout:
    """Granular T1 timeouts (Def-32).

    A single scalar applies the same limit to connect, read, write and pool, so an
    unreachable host held a worker for the full read timeout — 30 s each, 1,936
    times. Connect is the one that must fail fast: a host that has not completed a
    TCP handshake in 5 s is not going to serve a page. Read stays generous, since a
    slow page is still worth waiting for.
    """
    f = (cfg or load_config())["fetch"]
    return httpx.Timeout(
        connect=f.get("t1_connect_timeout_s", 5),
        read=f["t1_timeout_s"],
        write=f.get("t1_write_timeout_s", 10),
        pool=f.get("t1_pool_timeout_s", 10),
    )


def parse_retry_after(value: str | None) -> float | None:
    """Seconds from a `Retry-After` header, or None (Def-31).

    RFC 9110 allows either delta-seconds or an HTTP-date. Both appear in the wild.
    A malformed value is ignored rather than raised on — a bad header must not kill
    a fetch. Negative or absurd values are clamped out; a server asking for a week
    is answered by the max delay, not by honouring it literally.
    """
    if not value:
        return None
    value = value.strip()
    try:
        secs = float(value)
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime
            import datetime as _dt
            when = parsedate_to_datetime(value)
            if when.tzinfo is None:
                when = when.replace(tzinfo=_dt.timezone.utc)
            secs = (when - _dt.datetime.now(_dt.timezone.utc)).total_seconds()
        except Exception:
            return None
    return secs if 0 < secs < 86_400 else None


CHARSET_IN_PAGE = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_.:-]+)""", re.I)
LATIN_1 = {"iso-8859-1", "latin-1", "latin1", "us-ascii", "ascii"}


def decode_html(content: bytes, content_type: str | None) -> str:
    """The page as text, decoded by the character set it declares (PO 5-NOV).

    The server's header comes first, then the page's own `<meta charset>`, then
    UTF-8. httpx's `resp.text` reads only the header, so a page that declares
    `iso-8859-1` in its HTML had `½` replaced by the broken-character mark.
    `iso-8859-1` is read as Windows-1252, as browsers do. Bytes that still do not
    decode are replaced, never dropped."""
    declared = None
    if content_type:
        m = re.search(r"charset\s*=\s*[\"']?([A-Za-z0-9_.:-]+)", content_type, re.I)
        declared = m.group(1) if m else None
    if not declared:
        m = CHARSET_IN_PAGE.search(content[:8192])
        declared = m.group(1).decode("ascii", "ignore") if m else None
    if declared and declared.lower() in LATIN_1:
        declared = "windows-1252"
    if declared and declared.lower().replace("_", "-") not in ("utf-8", "utf8"):
        try:
            return content.decode(declared, errors="replace")
        except LookupError:
            pass
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("windows-1252", errors="replace") if b"\xef\xbf\xbd" not in content else content.decode("utf-8", errors="replace")


async def fetch_t1(
    url: str, client: httpx.AsyncClient | None = None
) -> FetchResult:
    cfg = load_config()["fetch"]
    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(
            http2=True, timeout=t1_timeout(load_config()), follow_redirects=True,
        )
    started = time.monotonic()
    try:
        resp = await client.get(url, headers=REALISTIC_HEADERS)
        return FetchResult(
            url=url, tier="T1", outcome=_outcome(resp.status_code),
            final_url=str(resp.url),
            http_status=resp.status_code, html=decode_html(resp.content, resp.headers.get("content-type")),
            elapsed_ms=int((time.monotonic() - started) * 1000),
            retry_after=parse_retry_after(resp.headers.get("retry-after")),
        )
    except Exception as exc:  # noqa: BLE001 — every fetch failure is data, never
        # a batch-killer. Seen in the wild: httpx.HTTPError; ValueError from
        # malformed/relative URLs (robots.txt Sitemap lines); raw
        # h2.ProtocolError leaking through httpx on HTTP/2 connection reuse.
        return FetchResult(
            url=url, tier="T1", outcome="error",
            elapsed_ms=int((time.monotonic() - started) * 1000),
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        if own_client:
            await client.aclose()


# Session fetches keep only the HTML. Load test 05-DEC (10 bot-check blog pages at once, twice):
# as-is wall 42 s / 47 s with a 45 s timeout; blocked wall 7 s / 20 s, no timeout, recipe markup
# on 20 of 20 pages.
SKIP_RESOURCE_TYPES = {"image", "media", "font", "stylesheet"}


def _site(host: str | None) -> str:
    return ".".join((host or "").split(".")[-2:])


async def block_heavy(target, page_url: str) -> None:
    """Route on a page or context: abort images, media, fonts, styles and any other site's requests."""
    home = _site(urlsplit(page_url).hostname)

    async def route(r):
        req = r.request
        if req.resource_type in SKIP_RESOURCE_TYPES or _site(urlsplit(req.url).hostname) != home:
            await r.abort()
        else:
            await r.continue_()

    await target.route("**/*", route)


def guard_dialogs(page) -> None:
    """Answer every JavaScript dialog on `page` ourselves (alert, confirm, prompt, beforeunload).

    06-DEC: a PO batch printed `Page.handleJavaScriptDialog: No dialog is showing` from the Playwright
    driver (an unhandled rejection in the Node process), then `pipe closed by peer` on every later call.
    The stack runs through the driver's own dismiss of a dialog nobody listened for. With a listener
    here, a dialog that is already gone raises inside this handler, which drops the error.
    Cause read from that stack; not reproduced, and the page that opened the dialog is not known."""
    async def on_dialog(dialog) -> None:
        try:
            if dialog.type == "beforeunload":
                await dialog.accept()      # let the page navigate away
            else:
                await dialog.dismiss()
        except Exception:  # noqa: BLE001 — the dialog may already be closed
            pass

    page.on("dialog", on_dialog)


class CDPPool:
    """Pages as tabs of a normal Google Chrome that is already running with a debugging port
    (fetch/challenge_sites.py). Sites whose bot check rejects any browser Playwright starts
    (callmepmc.com, 05-DEC) accept this one once the PO has passed the check in it.

    `size` tabs are opened once, the window is minimized, and every page is loaded into one of
    those tabs. A new tab per page brought Chrome to the front for every page (05-DEC: the Mac
    was unusable during a batch). No screenshot. The Chrome process is closed by its owner."""

    def __init__(self, cdp_url: str, size: int | None = None):
        cfg = load_config()["fetch"]
        self.cdp_url = cdp_url
        self.size = size or cfg["playwright_contexts"]
        self.timeout_ms = cfg["t2_timeout_s"] * 1000
        self._playwright = None
        self._free: asyncio.Queue | None = None
        self._home: dict = {}

    async def __aenter__(self) -> "CDPPool":
        self._playwright = await async_playwright().start()
        browser = await self._playwright.chromium.connect_over_cdp(self.cdp_url)
        context = browser.contexts[0]
        self._free = asyncio.Queue()
        for _ in range(self.size):
            page = await context.new_page()
            guard_dialogs(page)
            await self._route(page)
            self._free.put_nowait(page)
        try:
            first = await self._free.get()
            cdp = await context.new_cdp_session(first)
            win = await cdp.send("Browser.getWindowForTarget")
            await cdp.send("Browser.setWindowBounds",
                           {"windowId": win["windowId"], "bounds": {"windowState": "minimized"}})
            self._free.put_nowait(first)
        except Exception:  # noqa: BLE001 — cosmetic
            pass
        return self

    async def _route(self, page) -> None:
        """Same blocking as block_heavy, for a tab that loads many sites in turn."""
        async def route(r):
            req = r.request
            home = self._home.get(id(page), "")
            if req.resource_type in SKIP_RESOURCE_TYPES or _site(urlsplit(req.url).hostname) != home:
                await r.abort()
            else:
                await r.continue_()
        await page.route("**/*", route)

    async def __aexit__(self, *exc) -> None:
        if self._playwright:
            await self._playwright.stop()

    async def render(self, url: str) -> FetchResult:
        started = time.monotonic()
        page = await self._free.get()
        try:
            self._home[id(page)] = _site(urlsplit(url).hostname)
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            html = await page.content()
            status = resp.status if resp else None
            return FetchResult(
                url=url, tier="T2",
                outcome=_outcome(status) if status else "error",
                final_url=page.url, http_status=status, html=html, screenshot=None,
                elapsed_ms=int((time.monotonic() - started) * 1000),
                error=None if status else "no_response",
            )
        except Exception as exc:  # noqa: BLE001 — every render failure is data
            return FetchResult(
                url=url, tier="T2", outcome="error",
                elapsed_ms=int((time.monotonic() - started) * 1000),
                error=f"{type(exc).__name__}: {exc}",
            )
        finally:
            self._free.put_nowait(page)


class BrowserPool:
    """Shared Chromium instance; size = max concurrent pages (config
    fetch.playwright_contexts). Use as an async context manager."""

    def __init__(self, size: int | None = None, storage_state: str | None = None):
        cfg = load_config()["fetch"]
        self.size = size or cfg["playwright_contexts"]
        self.timeout_ms = cfg["t2_timeout_s"] * 1000
        self.screenshot_type = cfg["screenshot_format"]
        self.screenshot_quality = cfg["screenshot_quality"]
        self.storage_state = storage_state
        self._playwright = None
        self._browser: Browser | None = None
        self._sem: asyncio.Semaphore | None = None

    def _launch_kwargs(self) -> dict:
        if not self.storage_state:
            return {}
        return chrome_launch_kwargs(headless=True)

    async def __aenter__(self) -> "BrowserPool":
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(**self._launch_kwargs())
        self._sem = asyncio.Semaphore(self.size)   # cap concurrent contexts (§ H.6 T2 bound)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def render(self, url: str) -> FetchResult:
        """One render pass → post-JS HTML + full-page screenshot. Concurrent
        renders are capped at `self.size` (§ H.6 T2 bound): without this, the
        fetch semaphore N would open N Chromium contexts, not `playwright_contexts`."""
        started = time.monotonic()
        async with self._sem:
            ctx_kw = {
                "user_agent": REALISTIC_HEADERS["User-Agent"],
                "locale": "en-US",
            }
            if self.storage_state:
                ctx_kw["storage_state"] = self.storage_state
            context = await self._browser.new_context(**ctx_kw)
            try:
                if self.storage_state:
                    await block_heavy(context, url)
                page = await context.new_page()
                guard_dialogs(page)
                # A logged-in magazine page never goes network-idle (ads keep
                # connecting). Wait for the document, and give the screenshot the
                # same limit, so one page cannot sit past t2_timeout_s.
                wait = "domcontentloaded" if self.storage_state else "networkidle"
                resp = await page.goto(
                    url, wait_until=wait, timeout=self.timeout_ms
                )
                html = await page.content()
                # Session fetches (Def-51, fetch/challenge_sites.py): no screenshot. On ad-heavy
                # blogs the full-page shot hit the 45 s timeout and held a slot (05-DEC batch);
                # no later step reads it, and plain-HTTP pages have none either.
                shot = None if self.storage_state else await page.screenshot(
                    full_page=True,
                    type=self.screenshot_type,
                    quality=self.screenshot_quality,
                    timeout=self.timeout_ms,
                )
                status = resp.status if resp else None
                return FetchResult(
                    url=url, tier="T2",
                    outcome=_outcome(status) if status else "error",
                    final_url=page.url,
                    http_status=status, html=html, screenshot=shot,
                    elapsed_ms=int((time.monotonic() - started) * 1000),
                    error=None if status else "no_response",
                )
            except Exception as exc:  # noqa: BLE001 — every render failure is data
                return FetchResult(
                    url=url, tier="T2", outcome="error",
                    elapsed_ms=int((time.monotonic() - started) * 1000),
                    error=f"{type(exc).__name__}: {exc}",
                )
            finally:
                await context.close()


async def fetch_with_escalation(
    url: str,
    t1: Callable[[str], Awaitable[FetchResult]],
    t2: Callable[[str], Awaitable[FetchResult]],
) -> FetchResult:
    """T1 first; when the result is a JS shell, re-fetch via T2 and record
    the shell reason. t1/t2 injectable (production: fetch_t1 / pool.render)."""
    result = await t1(url)
    if result.outcome != "ok" or result.html is None:
        return result
    reason = looks_like_js_shell(result.html)
    if reason is None:
        return result
    escalated = await t2(url)
    escalated.escalated_reason = reason
    return escalated
