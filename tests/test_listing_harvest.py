"""Listing harvest acceptance.

The case that drove the rule: a listing at `/my-salads` whose recipes sit at
the site root with no recipe word anywhere in the address.
"""

import gzip
import sqlite3

from phase3.listing_harvest import (
    SHAPE_GROUP_MIN, address_shape, content_links, is_furniture, run,
    select_listings,
)
from lxml import html as lxml_html

SALADS = """
<html><body>
  <nav><a href="/">Home</a><a href="/about">About</a></nav>
  <main>
    <a href="/caesar-salad">Caesar salad</a>
    <a href="/tuna-salad">Tuna salad</a>
    <a href="/potato-salad">Potato salad</a>
    <a href="/tag/summer">summer</a>
    <a href="/category/salads">salads</a>
    <a href="/page/2">Next page</a>
    <a href="/2019/07/">July 2019</a>
    <a href="/hero.jpg">photo</a>
    <a href="https://instagram.com/mysite">Instagram</a>
    <a href="/my-salads">This page</a>
  </main>
  <footer><a href="/privacy">Privacy</a></footer>
</body></html>
"""

LISTING_URL = "https://mysite.com/my-salads"


def _doc(html):
    return lxml_html.fromstring(html)


def test_root_level_recipes_are_kept():
    """The old rule kept only addresses carrying a recipe word, so a site like
    this lost every link."""
    links = content_links(_doc(SALADS), LISTING_URL)
    assert set(links) == {
        "https://mysite.com/caesar-salad",
        "https://mysite.com/tuna-salad",
        "https://mysite.com/potato-salad",
    }


def test_furniture_and_offsite_are_dropped():
    links = content_links(_doc(SALADS), LISTING_URL)
    for gone in ("/tag/summer", "/category/salads", "/page/2", "/2019/07/",
                 "/hero.jpg", "/privacy", "/about"):
        assert not any(gone in link for link in links), gone
    assert not any("instagram" in link for link in links)
    assert LISTING_URL not in links          # the listing linking to itself


def test_shared_shape_is_recorded_as_evidence():
    links = content_links(_doc(SALADS), LISTING_URL)
    assert set(links.values()) == {3}        # three links share the `/*` shape
    assert all(n >= SHAPE_GROUP_MIN for n in links.values())


def test_address_shape():
    assert address_shape("https://x.com/caesar-salad") == "/*"
    assert address_shape("https://x.com/recipes/caesar-salad") == "/recipes/*"
    assert address_shape("https://x.com/a/b/c") == "/a/b/*"
    assert address_shape("https://x.com/") == "/"


def test_is_furniture():
    assert is_furniture("https://x.com/tag/summer")
    assert is_furniture("https://x.com/about/")    # swept in by shape otherwise
    assert is_furniture("https://x.com/2019/07")
    assert is_furniture("https://x.com/a.jpg")
    assert is_furniture("https://x.com/")
    assert not is_furniture("https://x.com/caesar-salad")
    # recipes do live under /blog/ and /news/, so those are not furniture
    assert not is_furniture("https://x.com/blog/caesar-salad")


# --- the pipeline ------------------------------------------------------------

def _pages_db(tmp_path, rows):
    path = tmp_path / "pages.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE pages(url TEXT PRIMARY KEY, domain TEXT,"
                 " gcs_html TEXT, content_sha256 TEXT, route TEXT,"
                 " route_reason TEXT, routed_at TEXT, confirmed INTEGER,"
                 " parsed INTEGER, language TEXT, language_source TEXT,"
                 " discovered_via TEXT)")
    conn.executemany(
        "INSERT INTO pages(url, domain, gcs_html, route, confirmed)"
        " VALUES (?,?,?,?,?)", rows)
    conn.commit()
    conn.close()
    return str(path)


def _fetch(_name):
    return gzip.compress(SALADS.encode())


def test_dry_run_writes_nothing(tmp_path):
    pages = _pages_db(tmp_path, [
        (LISTING_URL, "mysite.com", "raw/l1", "LISTING", None)])
    result = run(pages, _fetch)
    assert result["listings"] == 1 and result["links"] == 3
    assert result["added"] == 0
    conn = sqlite3.connect(pages)
    assert conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0] == 1
    assert conn.execute(
        "SELECT confirmed FROM pages").fetchone()[0] is None


def test_apply_writes_addresses_and_marks_the_listing_done(tmp_path):
    pages = _pages_db(tmp_path, [
        (LISTING_URL, "mysite.com", "raw/l1", "LISTING", None)])
    result = run(pages, _fetch, apply=True)
    assert result["added"] == 3

    conn = sqlite3.connect(pages)
    conn.row_factory = sqlite3.Row
    rows = {r["url"]: r for r in conn.execute("SELECT * FROM pages")}
    seeded = rows["https://mysite.com/caesar-salad"]
    assert seeded["route"] == "RECIPE"
    assert seeded["gcs_html"] == ""            # no HTML yet — nothing fetched
    assert seeded["discovered_via"] == "listing"
    assert "group=3" in seeded["route_reason"]
    assert seeded["domain"] == "mysite.com"
    # the listing is marked so the next run skips it
    assert rows[LISTING_URL]["confirmed"] == 1
    assert rows[LISTING_URL]["route"] == "LISTING"


def test_marked_listings_are_not_read_again(tmp_path):
    pages = _pages_db(tmp_path, [
        (LISTING_URL, "mysite.com", "raw/l1", "LISTING", None)])
    run(pages, _fetch, apply=True)
    assert select_listings(pages) == []
    assert run(pages, _fetch, apply=True)["listings"] == 0


def test_existing_recipe_row_is_not_overwritten(tmp_path):
    pages = _pages_db(tmp_path, [
        (LISTING_URL, "mysite.com", "raw/l1", "LISTING", None),
        ("https://mysite.com/caesar-salad", "mysite.com", "raw/r1", "RECIPE", None),
    ])
    result = run(pages, _fetch, apply=True)
    assert result["added"] == 2                # the third already existed
    conn = sqlite3.connect(pages)
    assert conn.execute(
        "SELECT gcs_html FROM pages WHERE url='https://mysite.com/caesar-salad'"
    ).fetchone()[0] == "raw/r1"                # its captured HTML survives


def test_unreadable_page_is_counted_and_skipped(tmp_path):
    pages = _pages_db(tmp_path, [
        (LISTING_URL, "mysite.com", "raw/l1", "LISTING", None)])

    def broken(_name):
        raise RuntimeError("object gone")

    result = run(pages, broken, apply=True)
    assert result["read_failed"] == 1 and result["added"] == 0
    conn = sqlite3.connect(pages)
    # not marked done: a re-run retries it
    assert conn.execute(
        "SELECT confirmed FROM pages WHERE url=?", (LISTING_URL,)).fetchone()[0] is None


def test_every_site_is_covered_without_an_allow_list(tmp_path):
    """The old harvest ran only against a named list of sites; the unharvested
    listings sit on 18,459 of them."""
    pages = _pages_db(tmp_path, [
        (LISTING_URL, "mysite.com", "raw/l1", "LISTING", None),
        ("https://other.com/salads", "other.com", "raw/l2", "LISTING", None),
        ("https://third.com/salads", "third.com", "raw/l3", "LISTING", None),
    ])
    assert run(pages, _fetch)["listings"] == 3
    assert run(pages, _fetch, domain="other.com")["listings"] == 1


def test_repetition_decides_not_markup():
    """Three DOM-position rules failed on real pages: no main/article element,
    one outer div classed `...-menu` (035e.com, 369 of 392 links lost), a body
    wrapped in a chrome tag (1000stonefarm.com, all 137 lost). A listing links
    many pages of one shape; navigation links one of each."""
    html = """
    <html><body><header><div class="site-menu">
      <a href="/about/">About</a>
      <a href="/cart/">Cart</a>
      <a href="/asian-cucumber-salad/">Cucumber</a>
      <a href="/chicken-kale-soup/">Soup</a>
      <a href="/carrot-cake/">Cake</a>
      <a href="/deep/one-off/">Deep singleton</a>
    </div></header></body></html>
    """
    links = content_links(_doc(html), "https://1000stonefarm.com/recipes/")
    assert set(links) == {
        "https://1000stonefarm.com/asian-cucumber-salad/",
        "https://1000stonefarm.com/chicken-kale-soup/",
        "https://1000stonefarm.com/carrot-cake/",
    }
    assert "https://1000stonefarm.com/cart/" not in links       # furniture
    assert "https://1000stonefarm.com/about/" not in links      # furniture
    assert "https://1000stonefarm.com/deep/one-off/" not in links  # singleton


def test_a_shape_seen_once_is_not_harvested():
    html = """
    <html><body><main>
      <a href="/shop/knives">Knives</a>
      <a href="/caesar-salad">Caesar</a>
      <a href="/tuna-salad">Tuna</a>
      <a href="/potato-salad">Potato</a>
    </main></body></html>
    """
    links = content_links(_doc(html), "https://mysite.com/my-salads")
    assert "https://mysite.com/shop/knives" not in links
    assert len(links) == 3
