"""One-pass page scan of the Phase 4 working set (PO 24-SEP: run once).

For every working-set page, one row in `state/phase4.db` table `page`:
  identity   url, store, domain, object_path, bytes, missing
  markup     jsonld (count of Recipe blocks), microdata, plugin name
  language   <html lang>, JSON-LD inLanguage
  page facts title, canonical URL, og:image
  size       visible-text characters (for the model input cap)
  signals    an "Ingredients" heading in the text
  JSON-LD    first Recipe block's fields verbatim: name, author, yield, times,
             dates, category, cuisine, image, ingredient lines, method text
  guard      JSON-LD ingredient lines found word-for-word in the visible text
  dedupe     hash of normalised name + ingredient lines

Regex and json only, no model. Reads join.db, pages.db and the mirror
read-only; writes only state/phase4.db. Totals to reports/phase4/.

  python -m phase4.markup_census --limit 5000     # trial into a fresh table
  python -m phase4.markup_census                  # full working set
  python -m phase4.markup_census --add-new        # add rows only: pages of the new pipeline uploaded to GCS new/

--add-new (20-OCT, SSOT "Seed and fetch backlog", gap 3): reads state/crawl-new.db rows with status 'uploaded' and
gcs_html under new/, skips URLs that already have a page row, scans the rest into the same table with store 'new'. The
table is not dropped and no other row changes.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html as htmllib
import json
import re
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime
from multiprocessing import Pool

from common.report_paths import ensure_parent
from phase4.working_set import ROOT, connect, mirror_dir

DB = ROOT / "state" / "phase4.db"
LD_BLOCK = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)
MICRO = re.compile(r'itemtype\s*=\s*["\']https?://schema\.org/Recipe', re.I)
PLUGINS = [("wprm", re.compile(r"wprm-recipe")), ("tasty", re.compile(r"tasty-recipes")),
           ("mv-create", re.compile(r"mv-create")), ("easyrecipe", re.compile(r"easyrecipe")),
           ("zlrecipe", re.compile(r"zlrecipe"))]
LANG = re.compile(r'<html[^>]*\blang\s*=\s*["\']?([\w-]+)', re.I)
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
CANON = re.compile(r'<link[^>]*rel\s*=\s*["\']canonical["\'][^>]*>', re.I)
OGIMG = re.compile(r'<meta[^>]*property\s*=\s*["\']og:image["\'][^>]*>', re.I)
HREF = re.compile(r'(?:href|content)\s*=\s*["\']([^"\']+)["\']', re.I)
DROP = re.compile(r'<(script|style|noscript|svg|template)\b.*?</\1\s*>', re.S | re.I)
TAG = re.compile(r'<[^>]+>')
ING_HEAD = re.compile(r'\bingredients?\b', re.I)

ALL_SQL = """
SELECT r.url, 'srp', r.domain, r.srp_gcs_html FROM recipe r
 WHERE r.srp_gcs_html IS NOT NULL AND r.srp_gcs_html != ''
   AND COALESCE(r.srp_validation_status, '') != 'non_recipe'
UNION ALL
SELECT r.url, 'rgd', r.domain, p.gcs_html FROM recipe r JOIN pg.pages p ON p.url = r.url
 WHERE r.in_rgd = 1 AND COALESCE(r.srp_gcs_html, '') = ''
   AND p.gcs_html IS NOT NULL AND p.gcs_html != ''
"""

COLS = ["url", "store", "domain", "object_path", "bytes", "missing", "markup",
        "jsonld_recipes", "microdata", "plugin", "html_lang", "ld_language", "title",
        "canonical", "og_image", "visible_chars", "ingredients_heading",
        "ld_name", "ld_author", "ld_yield", "ld_prep", "ld_cook", "ld_total",
        "ld_published", "ld_modified", "ld_category", "ld_cuisine", "ld_image",
        "ld_ingredients", "ld_instructions", "ld_lines", "ld_lines_on_page",
        "recipe_hash"]


def _norm(s: str) -> str:
    return re.sub(r"[\W_]+", " ", htmllib.unescape(s).lower()).strip()


def _types(node) -> list:
    t = node.get("@type", []) if isinstance(node, dict) else []
    return t if isinstance(t, list) else [t]


def _recipes(raw: str) -> list[dict]:
    found = []
    for block in LD_BLOCK.findall(raw):
        try:
            data = json.loads(block.strip())
        except (json.JSONDecodeError, ValueError):
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack += node
            elif isinstance(node, dict):
                if "Recipe" in _types(node):
                    found.append(node)
                stack += [v for v in node.values() if isinstance(v, (list, dict))]
    return found


def _instructions(x) -> list[str]:
    if isinstance(x, list):
        return [s for y in x for s in _instructions(y)]
    if isinstance(x, dict):
        if "itemListElement" in x:
            return _instructions(x["itemListElement"])
        return [str(x.get("text", ""))]
    return [str(x)] if x else []


def _j(v):
    return None if v in (None, "", []) else json.dumps(v, ensure_ascii=False)


def scan(item: tuple[str, str, str, str]) -> tuple:
    url, store, domain, obj = item
    row = dict.fromkeys(COLS)
    row.update(url=url, store=store, domain=domain, object_path=obj, missing=0)
    try:
        data = gzip.open(f"{mirror_dir()}/{obj}", "rb").read()
    except (OSError, EOFError):
        row.update(missing=1, markup="missing")
        return tuple(row[c] for c in COLS)
    raw = data.decode("utf-8", "replace")
    row["bytes"] = len(data)
    recs = _recipes(raw)
    row["jsonld_recipes"] = len(recs)
    row["microdata"] = int(bool(MICRO.search(raw)))
    row["plugin"] = next((n for n, rx in PLUGINS if rx.search(raw)), None)
    row["markup"] = ("jsonld" if recs else "microdata" if row["microdata"]
                     else "plugin-only" if row["plugin"] else "none")
    if m := LANG.search(raw):
        row["html_lang"] = m.group(1).lower()
    if m := TITLE.search(raw):
        row["title"] = htmllib.unescape(TAG.sub("", m.group(1))).strip()[:500]
    if m := CANON.search(raw):
        h = HREF.search(m.group(0))
        row["canonical"] = h.group(1) if h else None
    if m := OGIMG.search(raw):
        h = HREF.search(m.group(0))
        row["og_image"] = h.group(1) if h else None
    text = htmllib.unescape(TAG.sub(" ", DROP.sub(" ", raw)))
    row["visible_chars"] = len(re.sub(r"\s+", " ", text))
    row["ingredients_heading"] = int(bool(ING_HEAD.search(text)))
    if recs:
        r = recs[0]
        ings = [str(x) for x in (r.get("recipeIngredient") or r.get("ingredients") or [])
                if isinstance(x, (str, int, float))]
        page = " " + _norm(text) + " "
        row.update(
            ld_name=str(r.get("name") or "")[:500] or None,
            ld_author=_j(r.get("author")), ld_yield=_j(r.get("recipeYield")),
            ld_prep=_j(r.get("prepTime")), ld_cook=_j(r.get("cookTime")),
            ld_total=_j(r.get("totalTime")), ld_published=_j(r.get("datePublished")),
            ld_modified=_j(r.get("dateModified")), ld_category=_j(r.get("recipeCategory")),
            ld_cuisine=_j(r.get("recipeCuisine")), ld_image=_j(r.get("image")),
            ld_language=_j(r.get("inLanguage")), ld_ingredients=_j(ings),
            ld_instructions="\n".join(_instructions(r.get("recipeInstructions")))[:20000] or None,
            ld_lines=len(ings),
            ld_lines_on_page=sum(1 for i in ings if _norm(i) and f" {_norm(i)} " in page),
            recipe_hash=hashlib.sha1((_norm(str(r.get("name") or "")) + "|" +
                                      "|".join(sorted(_norm(i) for i in ings))).encode()).hexdigest()[:16])
    return tuple(row[c] for c in COLS)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--add-new", action="store_true", help="add rows for uploaded new-pipeline pages; drop nothing")
    ap.add_argument("--domain", help="with --add-new: one site only")
    ap.add_argument("--rescan", action="store_true",
                    help="with --add-new: scan rows that already exist again (HTML replaced by import_collection --replace)")
    args = ap.parse_args(argv)
    db = sqlite3.connect(DB)
    if args.add_new:
        have = {u for u, in db.execute("SELECT url FROM page")}
        with sqlite3.connect(f"file:{ROOT / 'state/crawl-new.db'}?mode=ro", uri=True) as cn:
            q = "SELECT url, 'new', domain, gcs_html FROM urls WHERE status='uploaded' AND gcs_html LIKE 'new/%'"
            q += " AND domain IN (?,?)" if args.domain else ""
            items = [r for r in cn.execute(q, (args.domain, 'www.' + args.domain) if args.domain else ())
                     if args.rescan or r[0] not in have]
    else:
        items = list(connect().execute(ALL_SQL))
        db.execute("DROP TABLE IF EXISTS page")     # this table is rebuilt whole by each scan
        db.execute(f"CREATE TABLE page ({', '.join(COLS)}, PRIMARY KEY (url, store))")
    if args.limit:
        items = items[:args.limit]
    print(f"{len(items)} pages", flush=True)
    total, t0, batch = Counter(), time.time(), []
    ins = f"INSERT OR REPLACE INTO page VALUES ({', '.join('?' * len(COLS))})"
    with Pool(args.workers) as pool:
        for i, row in enumerate(pool.imap_unordered(scan, items, chunksize=100), 1):
            total[row[COLS.index("markup")]] += 1
            batch.append(row)
            if len(batch) >= 5000:
                db.executemany(ins, batch); db.commit(); batch = []
            if i % 100000 == 0:
                print(f"{i} done, {time.time() - t0:.0f}s, {dict(total)}", flush=True)
    db.executemany(ins, batch)
    db.execute("CREATE INDEX IF NOT EXISTS page_domain ON page(domain)")
    db.execute("CREATE INDEX IF NOT EXISTS page_markup ON page(markup)")
    db.commit()
    stamp = f"{datetime.now():%d%m%Y-%H%M}"
    n = sum(total.values())
    if n == 0:    # PO 05-DEC: 6,977 empty reports flooded reports/phase4; an empty scan writes no file
        print("page scan: 0 new pages", flush=True)
        return 0
    md = [f"# Page scan — {stamp}", "", f"{n:,} pages, {time.time() - t0:.0f} s. Rows in "
          f"`state/phase4.db` table `page`.", "", "| markup | pages | share |", "|---|---:|---:|"]
    md += [f"| {k} | {v:,} | {100 * v / n:.1f}% |" for k, v in total.most_common()]
    out = ensure_parent(ROOT / "reports" / "phase4" / f"page-scan-{stamp}.md")
    out.write_text("\n".join(md) + "\n")
    print("\n".join(md), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
