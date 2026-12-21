"""D-8 / D-9 (19-JUL): a malformed href aborted a 2,500-domain run.

D-8 — `_canonical_internal` guarded only canonicalize(), while urljoin() and
urlsplit() — the calls that actually parse page content — sat outside the try.
An href containing an unbalanced '[' is read as an IPv6 literal and raises
ValueError.

D-9 — the amplifier: qualify_many() gathered without return_exceptions, so one
domain's failure killed every domain in flight and named none of them.
"""
import asyncio

import pytest

from discovery.a4_qualify import _canonical_internal, internal_links

# Real shapes seen in the wild: unbalanced brackets in href attributes, usually
# from templating that failed to substitute a placeholder.
MALFORMED = [
    "https://exa[mple.com/recipes/pie",
    "http://[bad/",
    "https://[::1[/x",
    "//exa[mple.com/x",
]


@pytest.mark.parametrize("href", MALFORMED)
def test_malformed_href_returns_none_not_raises(href):
    assert _canonical_internal(href, "example.com") is None


def test_malformed_href_does_not_stop_link_extraction():
    """The valid links on the page must still be found — the bad href is
    skipped, not fatal to the page."""
    html = (
        '<a href="/recipes/one">1</a>'
        '<a href="https://exa[mple.com/recipes/boom">boom</a>'
        '<a href="/recipes/two">2</a>'
    )
    links = internal_links(html, "example.com")
    assert links == ["https://example.com/recipes/one",
                     "https://example.com/recipes/two"]


def test_wellformed_hrefs_still_resolve():
    """Regression guard: widening the try must not swallow valid input."""
    assert _canonical_internal("/recipes/pie", "example.com") == \
        "https://example.com/recipes/pie"
    assert _canonical_internal("https://other.com/x", "example.com") is None
    assert _canonical_internal("mailto:a@b.com", "example.com") is None
    # "[]" no longer resolves: Def-27 rejects square brackets as not-a-URL. The
    # Def-8 guard is that canonicalize does not RAISE on it — hence None, not an error.
    assert _canonical_internal("[]", "example.com") is None


def test_gather_pattern_survives_one_failure():
    """D-9: the batch continues past a failing unit and records it.

    Exercises the wrapper shape used by qualify_many.one() rather than the
    function itself, which needs a live client, a DB and a scheduler.
    """
    failures: list[tuple[str, str]] = []
    done: list[str] = []

    async def work(domain):
        if domain == "bad.com":
            raise ValueError("Invalid IPv6 URL")
        done.append(domain)

    async def one(domain):
        try:
            await work(domain)
        except Exception as exc:                      # noqa: BLE001
            failures.append((domain, repr(exc)))

    async def run():
        await asyncio.gather(*(one(d) for d in ["a.com", "bad.com", "c.com"]))

    asyncio.run(run())
    assert done == ["a.com", "c.com"]
    assert len(failures) == 1 and failures[0][0] == "bad.com"
