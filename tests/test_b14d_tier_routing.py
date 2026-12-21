"""B14d — tier-ordered R4 batch selection (§ C.6.1).

The hint routes the queue; it never decides a verdict. A wrong hint costs queue
position only: the domain is still qualified and A4 writes its real language
(B14b). Measured on the R1 corpus 18-JUL: ccTLD resolves 37,452 of 91,588, the
Common Crawl prefix signal resolves 54,119 of the remaining 54,136."""

from common import db
from common.language_tiers import (
    PREFIX_LANGUAGE,
    cctld_language,
    prefix_language,
    tier_hint,
)
from discovery.a4_qualify import select_unqualified, tier_breakdown


def candidate(conn, domain, prefixes=None):
    db.upsert_candidate(conn, domain, "cc")
    for i, (prefix, count) in enumerate(prefixes or []):
        db.cc_add_file_counts(conn, "c1", f"f-{domain}-{i}", [(domain, prefix, count)])


# --- the two signals ---------------------------------------------------------

def test_cctld_resolves_where_it_is_unambiguous():
    assert cctld_language("chefkoch.de") == "de"
    assert cctld_language("marmiton.org") is None       # gTLD says nothing
    assert cctld_language("swissmilk.ch") is None       # .ch is de/fr/it


def test_prefix_signal_is_longest_match():
    assert prefix_language("/recettes/") == "fr"
    assert prefix_language("/rezepte/") == "de"
    assert prefix_language("/recipes/") == "en"
    assert prefix_language("/przepisy/") == "pl"
    assert prefix_language("/blog/") is None
    assert "/рецепт" in PREFIX_LANGUAGE                 # non-Latin packs included


def test_cctld_wins_over_prefix_when_both_exist():
    """A .de domain matching /recipes/ is still German — the ccTLD is about the
    site, the prefix only about one matched path."""
    assert tier_hint("chefkoch.de", {"/recipes/": 900}) == 2


def test_gtld_falls_back_to_the_most_matched_prefix():
    assert tier_hint("example.com", {"/recipes/": 500, "/rezepte/": 10}) == 1
    assert tier_hint("example.com", {"/recipes/": 5, "/recettes/": 800}) == 2
    assert tier_hint("example.com", {"/przepisy/": 40}) == 3


def test_no_signal_yields_no_tier_and_gets_no_special_handling():
    """17 of 91,588 domains. Per PO these are not defaulted anywhere: they match
    no tier filter, so a tier-ordered run does not select them."""
    assert tier_hint("example.com", None) is None
    assert tier_hint("example.com", {"/blog/": 10}) is None


# --- batch selection ---------------------------------------------------------

def test_tier_filter_selects_only_that_tier(tmp_path):
    conn = db.init_discovery(tmp_path / "d.db")
    candidate(conn, "blog.com", [("/recipes/", 100)])       # T1 by prefix
    candidate(conn, "chefkoch.de", [("/rezepte/", 50)])     # T2 by ccTLD
    candidate(conn, "kurashiru.jp", [("/recipes/", 900)])   # T4 by ccTLD
    candidate(conn, "mystery.com", [("/blog/", 10)])        # no signal

    assert [d for d, _ in select_unqualified(conn, language_tier=1)] == ["blog.com"]
    assert [d for d, _ in select_unqualified(conn, language_tier=2)] == ["chefkoch.de"]
    assert [d for d, _ in select_unqualified(conn, language_tier=4)] == ["kurashiru.jp"]
    # the unsignalled domain is in no tier batch — not defaulted into one
    every_tier = {
        d for t in (1, 2, 3, 4, 5) for d, _ in select_unqualified(conn, language_tier=t)
    }
    assert "mystery.com" not in every_tier
    assert len(select_unqualified(conn)) == 4        # unfiltered still sees all


def test_largest_volume_first_within_a_tier(tmp_path):
    conn = db.init_discovery(tmp_path / "d.db")
    candidate(conn, "small.com", [("/recipes/", 5)])
    candidate(conn, "huge.com", [("/recipes/", 90_000)])
    candidate(conn, "mid.com", [("/recipes/", 400)])
    assert [d for d, _ in select_unqualified(conn, language_tier=1)] == [
        "huge.com", "mid.com", "small.com"
    ]


def test_already_qualified_domains_are_never_reselected(tmp_path):
    """R4 runs for days and must be resumable: an evidence row means done."""
    conn = db.init_discovery(tmp_path / "d.db")
    candidate(conn, "done.com", [("/recipes/", 500)])
    candidate(conn, "todo.com", [("/recipes/", 100)])
    db.write_evidence(conn, "done.com", is_recipe_site="yes")
    assert [d for d, _ in select_unqualified(conn, language_tier=1)] == ["todo.com"]


def test_limit_caps_the_batch(tmp_path):
    conn = db.init_discovery(tmp_path / "d.db")
    for i in range(10):
        candidate(conn, f"d{i}.com", [("/recipes/", 100 - i)])
    assert len(select_unqualified(conn, language_tier=1, limit=3)) == 3


def test_observed_urls_travel_with_the_selection(tmp_path):
    conn = db.init_discovery(tmp_path / "d.db")
    db.upsert_candidate(conn, "seeded.com", "cc",
                        observed_url="https://seeded.com/recipes/pie")
    db.cc_add_file_counts(conn, "c1", "f1", [("seeded.com", "/recipes/", 10)])
    selected = select_unqualified(conn, language_tier=1)
    assert selected[0][1] == ["https://seeded.com/recipes/pie"]


def test_breakdown_counts_unqualified_per_tier(tmp_path):
    conn = db.init_discovery(tmp_path / "d.db")
    candidate(conn, "a.com", [("/recipes/", 10)])
    candidate(conn, "b.com", [("/recipes/", 10)])
    candidate(conn, "c.fr", [("/recettes/", 10)])
    candidate(conn, "d.jp", [("/recipes/", 10)])
    candidate(conn, "e.com", [("/blog/", 10)])
    db.write_evidence(conn, "a.com", is_recipe_site="yes")   # done, excluded
    assert tier_breakdown(conn) == {1: 1, 2: 1, 4: 1, None: 1}


def test_r4_from_db_does_not_retag_discovery_channel(tmp_path, monkeypatch):
    """`discovered_via` accumulates as a set. R4 selects candidates A1/A3 already
    discovered, so a default --via would stamp 'seed' onto all 44,688 tier-1
    domains and destroy the channel provenance G1 reports on."""
    import asyncio
    import json
    import sys

    from discovery import a4_qualify

    conn = db.init_discovery(tmp_path / "d.db")
    db.upsert_candidate(conn, "found-by-cc.com", "cc")
    db.cc_add_file_counts(conn, "c1", "f1", [("found-by-cc.com", "/recipes/", 10)])
    conn.commit()
    conn.close()

    async def fake_qualify_domain(domain, *a, **kw):
        return a4_qualify.QualifyResult(
            domain=domain,
            evidence={"is_recipe_site": "yes",
                      "classifier_notes": json.dumps({"fetched": 5})},
        )

    monkeypatch.setattr(a4_qualify, "qualify_domain", fake_qualify_domain)
    monkeypatch.setattr(sys, "argv", [
        "a4_qualify", "--from-db", "--language-tier", "1",
        "--db", str(tmp_path / "d.db"),
    ])
    a4_qualify.main()

    conn = db.init_discovery(tmp_path / "d.db")
    via = conn.execute(
        "SELECT discovered_via FROM candidates WHERE domain=?", ("found-by-cc.com",)
    ).fetchone()[0]
    assert json.loads(via) == ["cc"]        # not ["cc", "seed"]
