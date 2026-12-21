"""Listing harvest — collect recipe addresses from stored listing pages.

A listing page is a page of links to recipes: `/recipes/`, `/salads/`,
`/category/desserts/`. Its value is the links, not its own content.

**Why this is not `corpus_extract --listings`.** That option lives on the
extraction program and inherits two rules from it that do not belong here:

  1. It refuses to run without a file naming which sites to work on. Extraction
     works in reviewable batches; collecting links does not. The unharvested
     listings sit on 18,459 sites.
  2. It keeps only links whose address contains a recipe word — `recipe`,
     `recette`, `receta`, `rezept`, … A site that puts recipes at the root
     (`mysite.com/caesar-salad`, `mysite.com/tuna-salad`) loses every link,
     though the listing is plainly a list of recipes.

**The rule here (PO 16-SEP).** On a listing page the context already says the
links are recipes: they sit in the main content, they point at the same site,
and many of them share an address shape. So take same-site links from the main
content, drop the furniture — navigation, tags, categories, pagination, author
and date archives, login, cart, files — and keep the rest. Where several links
on one page share an address shape, that shape is the site's recipe pattern and
is recorded as evidence for the group.

Nothing is fetched from the web. Listing HTML is read from GCS, which already
holds it.

CLI:
  python -m phase3.listing_harvest                      # count, write nothing
  python -m phase3.listing_harvest --limit 100
  python -m phase3.listing_harvest --apply              # write the addresses
  python -m phase3.listing_harvest --domain example.com # one site
"""

from __future__ import annotations

import argparse
import gzip
import re
import sqlite3
from urllib.parse import urljoin, urlsplit

from lxml import html as lxml_html

from common.config import ROOT, load as load_config
from common.db import BUSY_TIMEOUT_MS

# Address segments that are never a recipe. Deliberately shorter than
# `s4_extract.SKIP_PATH_SEGMENTS`: that list drops `blog`, `article` and `news`,
# and plenty of sites publish recipes under exactly those folders.
FURNITURE_SEGMENTS = frozenset({
    "tag", "tags", "category", "categories", "categorie", "categorias",
    "author", "authors", "page", "pages", "search", "feed", "rss", "amp",
    "login", "signin", "signup", "register", "account", "cart", "checkout",
    "wishlist", "privacy", "terms", "legal", "policy", "cookie", "cookies",
    "impressum", "datenschutz", "contact", "kontakt", "sitemap", "wp-json",
    "wp-admin", "wp-content", "comment", "comments", "print", "share",
    # Shape clustering sweeps these in on flat sites: one `/about/` sits in the
    # same `/*` shape as fifty recipes. They are never a recipe, so name them.
    "about", "about-us", "aboutus", "contact-us", "contactus", "shop", "store",
    "subscribe", "newsletter", "faq", "faqs", "home", "index",
})
FILE_SUFFIXES = re.compile(
    r"\.(jpe?g|png|gif|webp|svg|ico|css|js|pdf|zip|mp4|mp3|xml|json)$", re.I)
# `/2019/`, `/2019/07/` — a date archive is a listing, not a recipe.
DATE_SEGMENT = re.compile(r"^(19|20)\d{2}$|^\d{1,2}$")
# A shape shared by at least this many links on one page is the site's pattern.
SHAPE_GROUP_MIN = 3

def address_shape(url: str) -> str:
    """`/recipes/caesar-salad` → `/recipes/*`; `/caesar-salad` → `/*`.

    The last segment is the dish; everything above it is the pattern. Two
    recipes on one site share a shape, a recipe and a contact page do not.
    """
    path = urlsplit(url).path.rstrip("/")
    parts = [p for p in path.split("/") if p]
    if not parts:
        return "/"
    return "/" + "/".join(parts[:-1] + ["*"]) if len(parts) > 1 else "/*"


def is_furniture(url: str) -> bool:
    path = urlsplit(url).path
    if FILE_SUFFIXES.search(path):
        return True
    parts = [p.lower() for p in path.split("/") if p]
    if not parts:
        return True                      # the site root is not a recipe
    if any(p in FURNITURE_SEGMENTS for p in parts):
        return True
    if all(DATE_SEGMENT.match(p) for p in parts):
        return True
    return False


def content_links(doc, url: str) -> dict[str, int]:
    """Same-site links whose address shape repeats on the page → group size.

    **Shape clustering, not DOM position.** Three attempts to find the content
    by its markup all failed on real pages: `//main|//article` is absent on many
    themes, `s4_extract`'s chrome filter discarded 369 of 392 links on 035e.com
    because one outer div was classed `...-menu`, and bounding that walk still
    lost all 137 links on 1000stonefarm.com, which wraps its whole body in a
    chrome tag. Markup says where a link sits; it does not say what it is.

    What does say it is repetition. A listing of recipes links many pages of the
    same shape — `/caesar-salad/`, `/tuna-salad/`, `/beet-salad/` — while
    navigation links one of each: one about, one cart, one contact. So keep the
    shapes that repeat at least `SHAPE_GROUP_MIN` times and drop the singletons,
    after the furniture list has removed tags, categories, pagination, archives
    and files.

    No word filter: `mysite.com/caesar-salad` carries no recipe word and is a
    recipe. Some navigation on a flat site shares the recipes' shape and will be
    kept — it costs one fetch, and the capture-time check (B30) refuses it
    before anything is stored.
    """
    host = (urlsplit(url).netloc or "").lower().removeprefix("www.")
    found: set[str] = set()
    for a in doc.xpath("//a[@href]"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        try:
            full = urljoin(url, href).split("#")[0].split("?")[0]
        except ValueError:
            continue
        link_host = (urlsplit(full).netloc or "").lower().removeprefix("www.")
        if link_host != host:
            continue
        if full.rstrip("/") == url.rstrip("/"):
            continue                     # the listing linking to itself
        if is_furniture(full):
            continue
        found.add(full)

    shapes: dict[str, int] = {}
    for link in found:
        shape = address_shape(link)
        shapes[shape] = shapes.get(shape, 0) + 1
    return {link: shapes[address_shape(link)] for link in found
            if shapes[address_shape(link)] >= SHAPE_GROUP_MIN}


def select_listings(pages_db: str, domain=None, limit=None) -> list[dict]:
    conn = sqlite3.connect(f"file:{pages_db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    sql = ("SELECT url, domain, gcs_html FROM pages WHERE route='LISTING'"
           " AND (confirmed IS NULL OR confirmed != 1)"
           " AND gcs_html IS NOT NULL AND trim(gcs_html) != ''")
    params: list = []
    if domain:
        sql += " AND (lower(domain)=? OR lower(domain)=?)"
        params += [domain.lower(), f"www.{domain.lower()}"]
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
    rows = [dict(r) for r in conn.execute(sql, params)]
    conn.close()
    return rows


def _store(pages_db: str, listing_url: str, links: dict[str, int],
           domain: str) -> int:
    """New addresses as RECIPE rows with no HTML; the listing marked done."""
    conn = sqlite3.connect(pages_db)
    conn.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    added = 0
    for link, group in sorted(links.items()):
        reason = (f"listing_harvest shape={address_shape(link)} group={group}")
        cur = conn.execute(
            "INSERT INTO pages(url, domain, gcs_html, route, route_reason,"
            " routed_at, discovered_via)"
            " VALUES (?,?,'', 'RECIPE', ?, datetime('now'), 'listing')"
            " ON CONFLICT(url) DO NOTHING",
            (link, (urlsplit(link).netloc or domain).lower().removeprefix("www."),
             reason))
        added += cur.rowcount if cur.rowcount > 0 else 0
    # Marked whatever the link count: a listing read and found empty is done,
    # and re-reading it next run would find the same nothing.
    conn.execute("UPDATE pages SET confirmed=1 WHERE url=?", (listing_url,))
    conn.commit()
    conn.close()
    return added


def _open_bucket(cfg):
    from crawl.a7_upload import _new_storage_client
    client = _new_storage_client(str(ROOT / cfg["gcs"]["key_file"]))
    return client.bucket(cfg["gcs"]["bucket"])


def run(pages_db: str, fetch, domain=None, limit=None, apply=False) -> dict:
    listings = select_listings(pages_db, domain=domain, limit=limit)
    result = {"listings": len(listings), "read": 0, "read_failed": 0,
              "links": 0, "added": 0, "patterned": 0, "empty": 0,
              "applied": bool(apply)}
    for i, row in enumerate(listings, 1):
        try:
            raw = fetch(row["gcs_html"])
            doc = lxml_html.fromstring(gzip.decompress(raw))
        except Exception:
            result["read_failed"] += 1
            continue
        result["read"] += 1
        links = content_links(doc, row["url"])
        if not links:
            result["empty"] += 1
        result["links"] += len(links)
        result["patterned"] += sum(1 for n in links.values() if n >= SHAPE_GROUP_MIN)
        if apply:
            result["added"] += _store(pages_db, row["url"], links, row["domain"])
        if i % 500 == 0:
            print(f"  {i:,}/{len(listings):,} listings · "
                  f"{result['links']:,} links · {result['added']:,} new",
                  flush=True)
    label = "listing harvest" if apply else "listing harvest (dry-run)"
    print(f"{label}: {result}", flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages-db", default=None)
    ap.add_argument("--domain", default=None, help="one site only")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--apply", action="store_true",
                    help="write the addresses. Without it nothing is written")
    args = ap.parse_args()
    cfg = load_config()
    bucket = _open_bucket(cfg)

    def fetch(name: str) -> bytes:
        return bucket.blob(name).download_as_bytes()

    run(args.pages_db or str(ROOT / "state" / "pages.db"), fetch,
        domain=args.domain, limit=args.limit, apply=args.apply)


if __name__ == "__main__":
    main()
