"""CDX hang fix (19-JUL) — three defects found when R4.2 stalled at 232/250.

All CDX calls share one politeness bucket for index.commoncrawl.org. With 200
domains in flight and the delay backed off to 30 s, a domain could wait in the
acquire loop without limit: greatchefs.com sat there 3,669 s. B16 had replaced
only the FIRST sampling path, so the weakness-hop escalation still reached for
that host, and a hung call produces no completion — so no batch gate could fire.

Fixes: unused local URLs feed the escalation, CDX calls carry a wall-clock
budget, and repeated failures trip a circuit breaker for the rest of the run."""

import asyncio
import re
import time

import httpx
import pytest

from crawl.fetch import FetchResult
from crawl.politeness import PolitenessScheduler
from discovery import a4_qualify, cdx_sample


@pytest.fixture(autouse=True)
def reset_breaker():
    a4_qualify.cdx_reset()
    cdx_sample._response_cache.clear()
    yield
    a4_qualify.cdx_reset()


# --- circuit breaker ---------------------------------------------------------

def test_breaker_opens_after_repeated_empty_results():
    assert a4_qualify.cdx_available()
    for _ in range(a4_qualify.CDX_FAILURE_LIMIT):
        a4_qualify.cdx_record_result(False)
    assert not a4_qualify.cdx_available()


def test_one_success_resets_the_breaker():
    for _ in range(a4_qualify.CDX_FAILURE_LIMIT - 1):
        a4_qualify.cdx_record_result(False)
    a4_qualify.cdx_record_result(True)
    assert a4_qualify.cdx_available()
    for _ in range(a4_qualify.CDX_FAILURE_LIMIT - 1):
        a4_qualify.cdx_record_result(False)
    assert a4_qualify.cdx_available()          # count restarted from the success


def test_breaker_resets_at_a_batch_boundary():
    for _ in range(a4_qualify.CDX_FAILURE_LIMIT):
        a4_qualify.cdx_record_result(False)
    a4_qualify.cdx_reset()
    assert a4_qualify.cdx_available()


# --- wall-clock budget -------------------------------------------------------

def test_cdx_gives_up_when_the_queue_budget_is_spent(monkeypatch):
    """The exact R4.2 shape: the bucket never grants a token. Waiting must end,
    not continue for an hour."""
    class NeverFree:
        def try_acquire(self, host):
            return False

        def wait_time(self, host):
            return 30.0

        def record_response(self, host, outcome):
            pass

    monkeypatch.setattr(
        cdx_sample, "load_config",
        lambda: {"qualification": {"cdx_max_attempts": 4, "cdx_backoff_base_s": 2.0,
                                   "cdx_budget_s": 0.05}},
    )

    async def run():
        return await cdx_sample._cdx_fetch(
            "https://index.commoncrawl.org/q", client=None, sched=NeverFree()
        )

    started = time.monotonic()
    assert asyncio.run(run()) is None
    assert time.monotonic() - started < 5      # bounded, not unbounded


def test_a_healthy_cdx_call_still_returns(monkeypatch):
    class Free:
        def try_acquire(self, host):
            return True

        def wait_time(self, host):
            return 0.0

        def record_response(self, host, outcome):
            pass

    async def ok_fetch(url, client=None):
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200,
                           html="CDX BODY", final_url=url)

    monkeypatch.setattr(cdx_sample, "fetch_t1", ok_fetch, raising=False)
    monkeypatch.setattr("crawl.fetch.fetch_t1", ok_fetch)

    async def run():
        return await cdx_sample._cdx_fetch(
            "https://index.commoncrawl.org/q2", client=None, sched=Free()
        )

    assert asyncio.run(run()) == "CDX BODY"


# --- the escalation path no longer reaches for CDX ---------------------------

def test_weakness_escalation_uses_spare_local_urls_not_cdx(monkeypatch):
    """232 of 232 domains had local URLs, yet 44 still called CDX because the
    second escalation rung ignored them. Up to 20 are stored, only 5 sampled —
    the spares are free."""
    async def boom(*a, **kw):
        raise AssertionError("CDX must not be called when spare local URLs exist")

    monkeypatch.setattr(cdx_sample, "cdx_sample_urls", boom)

    weak = "<html lang='en'><body><p>a page with very little on it at all</p></body></html>"

    async def fake_fetch(url, client=None):
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200,
                           html=weak, final_url=url)

    monkeypatch.setattr(a4_qualify, "fetch_t1", fake_fetch)

    async def run():
        async with httpx.AsyncClient() as client:
            return await a4_qualify.qualify_domain(
                "example.com", client, PolitenessScheduler(default_delay=0),
                {"en": [re.compile(r"/recipes/", re.I)]},
                observed_urls=None,
                cdx_crawls=["CC-MAIN-2026-25"],
                local_cc_urls=[f"https://example.com/recipes/{i}" for i in range(20)],
            )

    res = asyncio.run(run())
    notes = __import__("json").loads(res.evidence["classifier_notes"])
    assert notes["cdx_urls"] == 0
    assert notes["local_cc_urls"] > 5           # spares were used beyond the first k
