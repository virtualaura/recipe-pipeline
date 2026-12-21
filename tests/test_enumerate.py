"""B10 unit acceptance: prefix scoping, frontier insertion via add_url,
hreflang routing, sanity cap — no network (Enumerator methods are pure over
the DB; fetch paths are exercised in IT1)."""

import json
import re

from common import db
from crawl.a5_enumerate import (
    Enumerator, hreflang_alternates, hyphenated_post_slug_url,
    prefixes_block_hyphenated_posts, under_prefixes,
)


def make_enum(tmp_path, prefixes=None, est=100, approved=None):
    conn = db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain) VALUES ('example.com')")
    # discovery tables live in the same tmp DB for candidate-routing tests
    conn.executescript(db.DISCOVERY_SCHEMA)
    prefixes = ["/recipes/"] if prefixes is None else prefixes
    return Enumerator("example.com", prefixes, est, conn,
                      approved or {"example.com", "example.fr"}), conn


def test_under_prefixes_scoping():
    assert under_prefixes("https://x.com/recipes/pie", ["/recipes/"])
    assert not under_prefixes("https://x.com/news/story", ["/recipes/"])
    assert under_prefixes("https://x.com/anything", [])   # no prefixes = whole site


def test_under_prefixes_rejects_deep_escapes(tmp_path=None):
    # Def-25 regression: the old substring test admitted any path merely CONTAINING
    # a prefix. importfood.com's biggest group was 58,564 of these.
    assert not under_prefixes(
        "https://importfood.com/plugins/system/bfnetwork/recipes/recipe/48", ["/recipes/"])
    assert not under_prefixes(
        "https://x.com/a/b/c/recipes/pie", ["/recipes/"])
    # ...and junk that embeds the whole site again
    assert not under_prefixes(
        "https://x.com/http:/www.x.com/en/recipes/soup", ["/recipes/"])


def test_under_prefixes_keeps_locale_paths():
    # Def-25: any number of locale segments may precede the prefix, plus at most one
    # section segment. Every case here is a live URL the PO ruled in scope.
    assert under_prefixes("https://foodcraft.app/fr/recipe/barres", ["/recipe/"])
    assert under_prefixes("https://foodcraft.app/pt-BR/recipe/barras", ["/recipe/"])   # uppercase locale
    assert under_prefixes("https://starbucksathome.com/de/de/rezepte/x", ["/rezepte/"])  # two locales
    assert under_prefixes("https://farmfrites.com/kr-kr/inspiration/recipes/x", ["/recipes/"])
    assert under_prefixes("https://adorit.online/nl/recipes/x", ["/recipes/"])
    assert under_prefixes("https://kidypulse.com/gb/recipes/x", ["/recipes/"])


def test_under_prefixes_matches_language_pack_stem():
    # Def-25: the pack stores the stem `/retsept`; farmfrites' directory is
    # `retseptid`. Exact-segment matching would lose 119 real Estonian recipes.
    assert under_prefixes(
        "https://farmfrites.com/et-ee/inspiratsioon/retseptid/laetud", ["/retsept"])
    # but a stem must not match a different word
    assert not under_prefixes("https://x.com/retro/pie", ["/retsept"])


def test_under_prefixes_multi_segment_prefix():
    # 53 stored prefixes carry two segments, e.g. /category/recipes/
    assert under_prefixes("https://x.com/category/recipes/pie", ["/category/recipes/"])
    assert under_prefixes("https://x.com/fr/category/recipes/pie", ["/category/recipes/"])
    assert not under_prefixes("https://x.com/a/b/category/recipes/pie", ["/category/recipes/"])


def test_hyphenated_post_slug_url():
    assert hyphenated_post_slug_url("https://juliasalbum.com/creamy-tuscan-salmon/")
    assert hyphenated_post_slug_url("https://x.com/fr/creamy-tuscan-salmon/")
    assert not hyphenated_post_slug_url("https://x.com/recipes/pie")
    assert not hyphenated_post_slug_url(
        "https://importfood.com/plugins/system/bfnetwork/recipes/recipe/48")
    assert not hyphenated_post_slug_url("https://x.com/hero-image.jpg")
    assert not hyphenated_post_slug_url("https://x.com/paella/")


def test_prefixes_block_hyphenated_posts():
    prefixes = ["/recipe-collection/"]
    assert prefixes_block_hyphenated_posts(
        prefixes, ["https://x.com/creamy-tuscan-salmon/"])
    assert not prefixes_block_hyphenated_posts(
        prefixes, ["https://x.com/recipe-collection-2/"])
    assert not prefixes_block_hyphenated_posts(
        ["/recipes/"], ["https://x.com/recipes/pie"])
    assert not prefixes_block_hyphenated_posts(
        ["/recipes/"],
        ["https://importfood.com/plugins/system/bfnetwork/recipes/recipe/48"])
    assert not prefixes_block_hyphenated_posts([], ["https://x.com/creamy-tuscan-salmon/"])


def test_maybe_clear_prefixes_then_add_hyphenated_post(tmp_path):
    e, conn = make_enum(tmp_path, prefixes=["/recipe-collection/"])
    assert e.add_url("https://example.com/creamy-tuscan-salmon", "sitemap") is False
    locs = [
        "https://example.com/recipe-collection-2/",
        "https://example.com/creamy-tuscan-salmon/",
    ]
    assert e.maybe_clear_prefixes_for_hyphenated_posts(locs) is True
    assert e.prefixes == []
    assert e.add_url("https://example.com/creamy-tuscan-salmon", "sitemap") is True
    row = conn.execute("SELECT canonical_url FROM urls").fetchone()
    assert row["canonical_url"] == "https://example.com/creamy-tuscan-salmon"


def test_add_url_canonicalizes_filters_and_dedups(tmp_path):
    e, conn = make_enum(tmp_path)
    assert e.add_url("https://example.com/recipes/pie?utm_source=x", "sitemap") is True
    assert e.add_url("https://example.com/recipes/pie", "sitemap") is False      # same canonical
    assert e.add_url("https://example.com/news/story", "sitemap") is False       # off-prefix
    assert e.add_url("https://other.com/recipes/pie", "sitemap") is False        # wrong domain
    assert e.add_url("https://example.com/recipes/tag/pies", "sitemap") is False # skip rule
    rows = conn.execute("SELECT canonical_url, discovered_via, status FROM urls").fetchall()
    assert len(rows) == 1
    assert rows[0]["canonical_url"] == "https://example.com/recipes/pie"
    assert rows[0]["status"] == "pending"
    skip_events = conn.execute("SELECT detail FROM events WHERE kind LIKE 'skip:%'").fetchall()
    assert len(skip_events) == 1                                                  # tag page logged


def test_hreflang_routing(tmp_path):
    e, conn = make_enum(tmp_path)
    e.handle_hreflang([
        "https://example.com/recipes/pie-de",     # same domain → frontier
        "https://example.fr/recettes/tarte",      # approved other domain → ignored here
        "https://example-network.it/ricette/x",   # outside set → discovery candidate
    ])
    urls = [r["canonical_url"] for r in conn.execute("SELECT canonical_url FROM urls")]
    assert urls == ["https://example.com/recipes/pie-de"]
    cands = conn.execute("SELECT domain, discovered_via, observed_urls FROM candidates").fetchall()
    assert len(cands) == 1 and cands[0]["domain"] == "example-network.it"
    assert json.loads(cands[0]["discovered_via"]) == ["hreflang"]
    assert json.loads(cands[0]["observed_urls"]) == ["https://example-network.it/ricette/x"]


def test_hreflang_candidate_writes_to_discovery_db(tmp_path):
    # Regression (§ H.5 smoke, 22-JUL): the `candidates` table lives in
    # discovery.db, not crawl.db. With separate DBs (production layout), an
    # external hreflang alternate must be written to disc_conn — writing it to
    # the crawl conn raised `no such table: candidates`.
    crawl_conn = db.init_crawl(tmp_path / "c.db")
    crawl_conn.execute("INSERT INTO domains(domain) VALUES ('example.com')")
    disc_conn = db.init_discovery(tmp_path / "d.db")
    e = Enumerator("example.com", ["/recipes/"], 100, crawl_conn,
                   {"example.com"}, disc_conn=disc_conn)
    e.handle_hreflang(["https://example-network.it/ricette/x"])   # outside approved set
    cands = disc_conn.execute("SELECT domain FROM candidates").fetchall()
    assert [c["domain"] for c in cands] == ["example-network.it"]


def test_hreflang_extraction():
    html = """<html><head>
      <link rel="alternate" hreflang="de" href="/rezepte/kuchen"/>
      <link rel="alternate" hreflang="fr" href="https://example.fr/recettes/tarte"/>
      <link rel="stylesheet" href="/style.css"/>
    </head><body></body></html>"""
    alts = hreflang_alternates(html, "https://example.com/recipes/cake")
    assert alts == [
        "https://example.com/rezepte/kuchen",
        "https://example.fr/recettes/tarte",
    ]


def test_frontier_ceiling_is_absolute(tmp_path):
    # D-10: the hard cap is an absolute count, independent of the estimate.
    e, conn = make_enum(tmp_path, est=1)
    e.ceiling = 5
    for i in range(4):
        e.add_url(f"https://example.com/recipes/dish-number-{i}", "sitemap")
    assert e._ceiling_reached() is False
    e.add_url("https://example.com/recipes/dish-number-4", "sitemap")
    assert e._ceiling_reached() is True


def test_ceiling_bounds_every_insert_not_the_work_unit(tmp_path):
    # Def-22 regression. The ceiling used to be checked only BETWEEN work units,
    # so one large sitemap inserted its whole <loc> set first — importfood.com
    # reached 180,788 against a 50,000 cap (3.6x). add_url must refuse past the
    # cap even when a caller never breaks out of its loop.
    e, conn = make_enum(tmp_path, est=0)
    e.ceiling = 5
    for i in range(500):                       # a "sitemap" far larger than the cap
        e.add_url(f"https://example.com/recipes/dish-{i}", "sitemap")
    assert e.added == 5
    assert e.ceiling_hit is True
    assert conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0] == 5


def test_domain_rules_from_config_reach_skip(tmp_path):
    # Def-21: per-domain patterns are config, not code, and must be applied by
    # add_url. importfood.com's two rules kill the category cross-product and
    # the duplicate /component/yoorecipe/ alias route.
    e, conn = make_enum(tmp_path)
    e.extra_patterns = [re.compile(r"/recipes/[^/]+/recipe/"),
                        re.compile(r"/component/yoorecipe/")]
    assert e.add_url("https://example.com/recipes/recipe/1298-som-tum", "sitemap") is True
    assert e.add_url("https://example.com/recipes/vegetarian/recipe/1218-eggs", "sitemap") is False
    assert e.add_url("https://example.com/component/yoorecipe/recipe/146-curry", "sitemap") is False
    assert e.added == 1
    reasons = [r["kind"] for r in conn.execute(
        "SELECT kind FROM events WHERE kind LIKE 'skip:domain_rule%'")]
    assert len(reasons) == 2


def test_ceiling_holds_without_an_estimate(tmp_path):
    # D-10: no estimate must not disable the ceiling (the old multiplier cap did).
    e, conn = make_enum(tmp_path, est=0)
    e.ceiling = 3
    for i in range(3):
        e.add_url(f"https://example.com/recipes/dish-number-{i}", "sitemap")
    assert e._ceiling_reached() is True
    assert e._over_estimate() is False           # no estimate -> no warning


def test_time_budget_stops_enumeration(tmp_path):
    # Def-12: a spent wall-clock budget stops enumeration and flags budget_hit,
    # so one slow path-crawler cannot hold a concurrency slot.
    e, conn = make_enum(tmp_path)
    e.max_seconds = 0.0                 # budget already spent
    assert e._time_up() is True
    assert e._should_stop() is True
    assert e.budget_hit is True
    assert e.ceiling_hit is False       # stopped on time, not on the frontier cap


def test_over_estimate_is_warning_not_pause(tmp_path):
    # D-10: far past the estimate but under the ceiling -> flagged by _over_estimate,
    # but the domain is not paused (status logic in enumerate_domain).
    e, conn = make_enum(tmp_path, est=1)         # 20x = 20
    for i in range(25):
        e.add_url(f"https://example.com/recipes/dish-number-{i}", "sitemap")
    assert e._over_estimate() is True
    assert e._ceiling_reached() is False         # 25 << default ceiling


def test_classify_url_shape():
    # § H.4 router: prefixes present → DIRECTORY (scope); empty → NO_INDICATOR (whole-site).
    from crawl.a5_enumerate import classify_url_shape
    assert classify_url_shape(["/recipes/"]) == "DIRECTORY"
    assert classify_url_shape(["/blogs/recipes/", "/en/recipes/"]) == "DIRECTORY"
    assert classify_url_shape([]) == "NO_INDICATOR"


def test_ceiling_hit_pauses_for_review(tmp_path, monkeypatch):
    """B26: a ceiling hit PAUSES the domain instead of crawling what it gathered.

    D-10 made a hit informational, which is how importfood.com's 180,788 URLs
    reached the fetch queue with `frontier_ceiling_hit` already in domains.notes —
    the signal fired and nothing acted on it (Def-28).
    """
    import asyncio
    from crawl import a5_enumerate as a5

    conn = db.init_crawl(tmp_path / "c.db")
    conn.executescript(db.DISCOVERY_SCHEMA)
    conn.execute("INSERT INTO domains(domain, status) VALUES ('big.com','queued')")
    conn.execute("INSERT INTO candidates(domain, discovered_via, first_seen_at)"
                 " VALUES ('big.com', '[\"cc\"]', '2026-07-26')")
    conn.execute("INSERT INTO evidence(domain, recipe_path_prefixes, est_recipe_count,"
                 " sitemap_urls, crawl_host) VALUES ('big.com','[\"/recipes/\"]',40,'[]','big.com')")
    conn.commit()

    async def fake_path_crawl(self, client):
        self.ceiling = 5
        for i in range(20):                      # far past the ceiling
            self.add_url(f"https://big.com/recipes/dish-{i}", "pathcrawl")
    monkeypatch.setattr(a5.Enumerator, "path_crawl", fake_path_crawl)

    status = asyncio.run(a5.enumerate_shared("big.com", None, conn, conn))
    assert status == "paused"
    row = conn.execute("SELECT status, notes FROM domains WHERE domain='big.com'").fetchone()
    assert row["status"] == "paused"
    assert "PAUSED for PO review" in row["notes"]
    assert conn.execute("SELECT COUNT(*) FROM urls WHERE domain='big.com'").fetchone()[0] == 5


def test_budget_hit_still_crawls_what_it_gathered(tmp_path, monkeypatch):
    """B26 must not change the budget path: running out of wall clock is not
    evidence the domain is anomalous, so its partial frontier still crawls."""
    import asyncio
    from crawl import a5_enumerate as a5

    conn = db.init_crawl(tmp_path / "c.db")
    conn.executescript(db.DISCOVERY_SCHEMA)
    conn.execute("INSERT INTO domains(domain, status) VALUES ('slow.com','queued')")
    conn.execute("INSERT INTO candidates(domain, discovered_via, first_seen_at)"
                 " VALUES ('slow.com', '[\"cc\"]', '2026-07-26')")
    conn.execute("INSERT INTO evidence(domain, recipe_path_prefixes, est_recipe_count,"
                 " sitemap_urls, crawl_host) VALUES ('slow.com','[\"/recipes/\"]',40,'[]','slow.com')")
    conn.commit()

    async def fake_path_crawl(self, client):
        self.add_url("https://slow.com/recipes/pie", "pathcrawl")
        self.max_seconds = 0.0                   # budget spent
        self._should_stop()
    monkeypatch.setattr(a5.Enumerator, "path_crawl", fake_path_crawl)

    status = asyncio.run(a5.enumerate_shared("slow.com", None, conn, conn))
    assert status == "crawling"
    row = conn.execute("SELECT status, notes FROM domains WHERE domain='slow.com'").fetchone()
    assert row["status"] == "crawling"
    assert "enumeration_budget_hit" in row["notes"]


def test_domain_ceiling_override_beats_the_global(tmp_path, monkeypatch):
    # A PO-reviewed domain must not be sent back to the review queue by the same
    # 5,000 cap that flagged it. Config, not code (the Def-21 pattern).
    import crawl.a5_enumerate as a5
    from common.config import load as load_cfg
    cfg = dict(load_cfg())
    cfg["domain_ceilings"] = {"example.com": 42}
    monkeypatch.setattr(a5, "load_config", lambda: cfg)
    e, _ = make_enum(tmp_path)
    assert e.ceiling == 42


def test_unreviewed_domain_keeps_the_global_ceiling(tmp_path, monkeypatch):
    import crawl.a5_enumerate as a5
    from common.config import load as load_cfg
    cfg = dict(load_cfg())
    cfg["domain_ceilings"] = {"someone-else.com": 42}
    monkeypatch.setattr(a5, "load_config", lambda: cfg)
    e, _ = make_enum(tmp_path)
    assert e.ceiling == cfg["enumeration"]["frontier_ceiling"]


def test_reviewed_domains_in_config_actually_have_raised_ceilings():
    # Guards against a typo'd key silently doing nothing: the 17-AUG-2026 PO
    # verdicts approved these, so they must outrank the global cap.
    from common.config import load as load_cfg
    cfg = load_cfg()
    ceilings = cfg.get("domain_ceilings") or {}
    glob = cfg["enumeration"]["frontier_ceiling"]
    for dom in ("sunset.com", "searchrecipes.org", "bonapeti.com"):
        assert ceilings.get(dom, 0) > glob, dom


def test_seed_prefix_roots_inserts_the_listing_url(tmp_path):
    e, conn = make_enum(tmp_path, prefixes=["/recipes/"])
    e.seed_prefix_roots()
    row = conn.execute("SELECT url, canonical_url FROM urls").fetchone()
    assert row["canonical_url"].endswith("/recipes") or row["canonical_url"].endswith("/recipes/")
    assert e.added == 1


def test_seed_prefix_roots_does_nothing_without_prefixes(tmp_path):
    e, conn = make_enum(tmp_path, prefixes=[])
    e.seed_prefix_roots()
    assert conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0] == 0

