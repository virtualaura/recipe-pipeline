"""S1 — route each page by its URL. pages where no ingredient line was found, classified by URL.

Hypothesis to validate (PO, 18-AUG): a URL alone predicts what the page is.
`/recipes/` plural implies a listing page whose value is the links on it.
`/recipe/` singular, or a hyphenated slug carrying a food term, implies a recipe.

Writes one row per sampled page: URL, verdict, why. For PO review — the verdict
is a proposal, not a measurement.

CLI:
  python -m phase3.s1_route_urls --limit 200
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import pathlib
import random

from common.config import ROOT
from common.reject_domains import listing_url_keys, not_recipe_url_keys, rejected_domains
from common.report_paths import S1, ensure_parent
from phase3.s2_inventory import scan_page

LISTING_PATHS = ("/category/", "/tag/", "/cuisine/", "/course/", "/collections/")

# Rules set by the PO 18-AUG from reviewing the first 200:
# 1. an asset URL should never have been crawled — flag, do not classify
# 2. `recipe*` anywhere in the path means recipe content, listing or page
# 3. the recipe token exists in each tier-1/2 language
# 4. percent-encoded CJK is out of scope until non-tier-1/2 is addressed
ASSET_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf", ".mp4",
             ".mp3", ".zip", ".css", ".js", ".ico", ".woff", ".woff2")
ASSET_PATHS = ("/wp-content/uploads/", "/wp-includes/", "/assets/", "/static/")
RECIPE_TOKENS = ("recipe", "recept", "rezept", "recette", "receta", "ricetta",
                 "receita", "kochrezept")
LISTING_SUFFIX = ("-category", "-categories", "-course", "-type", "-index",
                  "-collection", "-collections", "-search", "-archive")
PO_LISTING_URLS = frozenset({
    "merryabouttown.com/recipes-2/desserts",
    "mealprep.com.au/recipes/high-protein",
    "recipesious.com/recipe-badges",
    "bottlegreendrinks.com/recipes",
    "diversivore.com/recipes/vegan",
}) | listing_url_keys()   # pages marked on the reject page (input/listing-urls.csv)
PO_NOT_RECIPE_URLS = frozenset({
    "tastelist.com.au/recipe/exquisite-hake-in-sauce-for-christmas/"
    "iko_a4adzwpzl4mat80v",
}) | not_recipe_url_keys()   # pages marked on the reject page (input/not-recipe-urls.csv)
PO_RECIPE_URLS = frozenset({
    "saturdaykitchenrecipes.com/recipe/apple-crumble-jamie-oliver-style",
    "chefit.app/recipes/beef-stroganoff-with-mashed-potatoes",
    "kitchenfun.com.au/recipe/trout-bruchetta",
    "komeko-jp.com/recipe/lemon-chiffon-cake-with-rice-flour",
    "regenerationfamilyfarm.com/recipes/spatchcock-chicken",
    "tastelist.co.uk/recipe/sushi-rice/o2yv8gztxh7filtkh3hr",
})
PO_NOT_RECIPE_DOMAINS = frozenset({
    # PO 17-SEP: reviewed while they were the last hosts still crawling.
    # thelazyantelope.com had 3,417 pages refused by the B30 gate against
    # 529 kept; fungaiolisiciliani.it 357 against 102.
    "thelazyantelope.com",
    "fungaiolisiciliani.it",
    # PO 17-SEP, from the paused-host review file. 62,724 pending addresses
    # between them; 12 sat at the 5,000 ceiling having captured nothing.
    "activitv.com",
    "geniwit.com",
    "gogreen.ch",
    "grupoanimal.mx",
    "hundeinfoportal.de",
    "kraskizhizni.com",
    "lebonbon.fr",
    "machi-cafe.com",
    "omothermix.com",
    "periodistadigital.com",
    "savencia-fd-foodservice.com",
    "tuberecipe.com",
    "tutallernatural.com",
    "uni-muenster.de",
    "wir-in-tf.de",
    "xn--albario-9za.com",      # albariño.com
    "zinzino.com",
    "all-creatures.org",
    "anniesquilts.co.nz",
    "askdrsears.com",
    "baptisthealth.com",
    "barsys.com",
    "blimburnseeds.com",
    "caloriesinformation.com",
    "campbellrivergardenclub.com",
    "cannabis.net",
    "ceramicartsnetwork.org",
    "chameleon.io",
    "cheftap.com",
    "chp.edu",
    "clock.org",
    "cmu.edu",
    "contentkitchen.com",
    "cookinghub.com",
    "cornucopiahealthfoods.com",
    "dailyburn.com",
    "desportesseafood.com",
    "dpcedcenter.org",
    "drbobenterprises.com",
    "elgustoglobal.com",
    "emeraldcoastorganicfoodcoop.org",
    "envs.net",
    "feelhealthy2day.com",
    "femininehealthclub.com",
    "ffxivpro.com",
    "foodkingcostplus.com",
    "fourpawsusa.org",
    "gallotails.com",
    "girolle.co.uk",
    "gohealthyeating.com",
    "growthhacker.tv",
    "informationaboutdiabetes.com",
    "ircagroup.com",
    "jd.pwdatabase.com",
    "keto-sa.co.za",
    "kidypulse.com",
    "lowesmarket.com",
    "lowesmercado.com",
    "membership.neighborhoodfarmsusa.org",
    "mibrewsupply.com",
    "mu2197.tokyo",
    "mymilitarysavings.com",
    "mysupersave.com",
    "neighborhoodfresh.com",
    "newmexicomagazine.org",
    "nib.com.au",
    "ourhealthministry.com",
    "panasonic.co.uk",
    "patsfoodsiga.com",
    "penguin.com.au",
    "prospre.io",
    "pwdatabase.com",
    "redis.io",
    "richmondmagazine.com",
    "saatva.club",
    "sinodis.com",
    "siuleeboss.com",
    "snowythemouse.com",
    "teluguone.com",
    "tcbbuffalo.com",
    "thecommunityleader.com.au",
    "thedrinkguy.com",
    "thelondoneconomic.com",
    "thesouthafrican.com",
    "theuxcookbook.com",
    "trailmix.cc",
    "uada.edu",
    "unileverfoodsolutions.co.za",
    "vencobbchicken.com",
    "vrs.co.za",
    "webliminal.com",
    "weeatt.com",
    "wetleather.com",
    "whatsupmag.com",
    "xn--j1agri5c.xn--p1ai",
    "yellowpages.ca",
    "yourcareeverywhere.com",
    "yummymummyfitness.co.nz",
    "ziploc.com",
    "zonkerala.com",
}) | rejected_domains()   # domains rejected with the reject-domain page (input/rejected-domains.csv)


def load_foods(path) -> set[str]:
    terms = set()
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            t = (r.get("term") or "").strip().lower()
            if len(t) >= 4:                 # short words match noise in slugs
                terms.add(t.replace(" ", "-"))
    return terms


def url_for(sample_file: pathlib.Path, manifest_dir: pathlib.Path) -> str | None:
    shard = manifest_dir / f"{sample_file.parent.name}.jsonl.gz"
    if not shard.exists():
        return None
    want = sample_file.name
    with gzip.open(shard, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if (r.get("gcs_html") or "").endswith(want):
                return r.get("url")
    return None


def classify(url: str, foods: set[str]) -> tuple[str, str]:
    u = url.lower()
    po_key = u.split("://", 1)[-1].split("?", 1)[0].rstrip("/")
    if po_key.startswith("www."):
        po_key = po_key[4:]
    po_host = po_key.split("/", 1)[0]
    if any(po_host == domain or po_host.endswith(f".{domain}")
           for domain in PO_NOT_RECIPE_DOMAINS):
        return "NOT RECIPE", "PO-confirmed non-recipe domain"
    if po_key in PO_NOT_RECIPE_URLS:
        return "NOT RECIPE", "PO-confirmed non-recipe page"
    if po_key in PO_RECIPE_URLS:
        return "RECIPE", "PO-confirmed recipe page"
    if po_key in PO_LISTING_URLS:
        return "LISTING", "PO-confirmed listing page"
    path = u.split("//", 1)[-1]
    path = path[path.find("/"):] if "/" in path else "/"
    bare = path.split("?")[0].split("#")[0].rstrip("/")
    slug = bare.rsplit("/", 1)[-1]

    # 1. assets — never should have been crawled
    if bare.endswith(ASSET_EXT) or any(a in path for a in ASSET_PATHS):
        return "ASSET", "file or upload path — should not have been crawled"

    # 4. percent-encoded non-latin — out of scope for tier 1/2
    if "%e" in path or "%d" in path:
        return "DEFER", "percent-encoded non-latin path — not tier 1/2"

    tok = next((t for t in RECIPE_TOKENS if t in bare), None)
    hits = sorted((f for f in foods if f in slug), key=len, reverse=True)[:3]

    # 2/3. any recipe token, in any tier-1/2 language, means recipe content.
    # Pagination only means "listing" alongside such a token — every archive
    # paginates, so /page/ on its own says nothing about the subject.
    if tok:
        if bare.endswith(tok) or bare.endswith(tok + "s") or "/page/" in path:
            return "LISTING", f"path ends at '{tok}' index, or is paginated"
        if any(s in bare for s in LISTING_SUFFIX) or any(k in path for k in LISTING_PATHS):
            return "LISTING", f"'{tok}' + listing path — scrape its links"
        if hits:
            return "RECIPE", f"'{tok}' path + food in slug ({', '.join(hits)})"
        return "RECIPE", f"'{tok}' path segment"

    # A category of *something* is only a recipe listing when the something is
    # food. `/category/projects/organization/` is a listing, just not of recipes.
    if any(k in path for k in LISTING_PATHS):
        # over the whole path, not the slug: /category/desserts/page/2/ has "2"
        # as its slug, and the subject sits further up
        path_hits = sorted((f for f in foods if f in bare), key=len, reverse=True)[:3]
        if path_hits:
            return "LISTING", f"category path + food ({', '.join(path_hits)})"
        return "NOT RECIPE", "category or tag path, but no recipe token and no food term"

    # 6. no recipe token and no food term is not a recipe
    if hits and slug.count("-") >= 1:
        return "RECIPE", f"hyphenated slug + food ({', '.join(hits)})"
    if slug in ("", "index.html", "home"):
        return "NOT RECIPE", "site root or index"
    return "NOT RECIPE", "no recipe token, no food term in slug"


def run(sample_dir, manifest_dir, foods_csv, out_path, limit=200, seed=451) -> dict:
    rng = random.Random(seed)
    foods = load_foods(foods_csv)
    domains = sorted(p for p in pathlib.Path(sample_dir).iterdir() if p.is_dir())
    rng.shuffle(domains)

    rows, checked = [], 0
    for dom in domains:
        if len(rows) >= limit:
            break
        for f in sorted(dom.glob("*.html.gz")):
            checked += 1
            try:
                raw = gzip.decompress(f.read_bytes())
            except Exception:
                continue
            if "ingredient_line" in scan_page(raw):
                continue                     # this page did match; not our target
            url = url_for(f, pathlib.Path(manifest_dir))
            if not url:
                continue
            verdict, why = classify(url, foods)
            rows.append((dom.name, url, verdict, why))
            break                            # one page per domain

    lines = [f"# No-ingredient-line pages — URL classification ({len(rows)} domains)\n",
             "Verdict is CC's reading of the URL only. No page content was used.",
             "**LISTING** = index of recipes, value is the links on the page.",
             "**RECIPE** = expected to be a recipe, so extraction failed on it.",
             "**NOT RECIPE** = neither. **ASSET** = should not have been crawled. **DEFER** = non-tier-1/2.\n",
             "| # | verdict | URL | why |", "|---:|---|---|---|"]
    for i, (dom, url, verdict, why) in enumerate(rows, 1):
        lines.append(f"| {i} | **{verdict}** | {url} | {why} |")

    from collections import Counter
    tally = Counter(v for _, _, v, _ in rows)
    lines += ["", "## Tally", "", "| verdict | count |", "|---|---:|"]
    for v, c in tally.most_common():
        lines.append(f"| {v} | {c} |")

    ensure_parent(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"nomatch: {len(rows)} rows from {checked} pages -> {out_path}", flush=True)
    print(f"tally: {dict(tally)}", flush=True)
    return {"rows": len(rows), "tally": dict(tally)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    run(str(ROOT / "sample"), str(ROOT / "manifest"),
        str(ROOT / "input" / "food-lists" / "ingredients-master.csv"),
        args.out or str(S1 / "s1-routed-urls.md"),
        limit=args.limit)


if __name__ == "__main__":
    main()
