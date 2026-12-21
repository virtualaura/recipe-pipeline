"""S2 — return the ingredient phrase, per D.4a.

The product needs the ingredient as written, not a dictionary hit. Quantity,
unit and condition come off; the food and any qualifier that changes what it *is*
stay. `dried` is kept, because dried is a different ingredient from fresh.

    "2 cups fresh basil leaves, chopped"     -> basil leaves
    "1 1/2 cups all-purpose flour, sifted"   -> all-purpose flour
    "3 tbsp Worcestershire sauce"            -> worcestershire sauce

Matched P3-8 terms ride along as normalised tags. A phrase is kept whether or not
it matches: `worcestershire sauce` is an ingredient even though it is not yet in
the list.

CLI:
  python -m phase3.s2_phrases --limit 3000
"""

from __future__ import annotations

import argparse
import gzip
import pathlib
import re
import sqlite3
from collections import Counter, defaultdict

from lxml import html as lxml_html

from common.config import ROOT
from common.report_paths import S2, ensure_parent
from phase3.s2_food_match import ingredient_lines, load_foods

# D.4a: condition and prep are stripped. `dried` is deliberately absent — it is
# kept, being a different ingredient.
STRIP = re.compile(
    r"\b(fresh(?:ly)?|chopped|diced|sliced|minced|grated|shredded|crushed|"
    r"melted|softened|finely|coarsely|thinly|roughly|lightly|well|halved|"
    r"quartered|cubed|julienned|trimmed|peeled|seeded|deseeded|cored|stemmed|"
    r"rinsed|drained|washed|beaten|whisked|sifted|packed|loosely|firmly|"
    r"room temperature|cold|warm|hot|large|medium|small|extra|plus more|"
    r"more to taste|to taste|to serve|for serving|for garnish|garnish|"
    r"optional|divided|separated|approximately|about|roughly|preferably|"
    r"good quality|best quality|store-?bought|homemade|plus extra)\b", re.I)
UNIT = (
    r"(?:cups?|tbsps?|tsps?|tablespoons?|teaspoons?|g|gr|kg|ml|cl|l|litres?|liters?|"
    r"oz|ounces?|lbs?|pounds?|grams?|pinch(?:es)?|dash(?:es)?|cloves?|slices?|"
    r"cans?|tins?|packets?|packs?|sticks?|bunch(?:es)?|handfuls?|stalks?|sprigs?|"
    r"pieces?|heads?|ears?|jars?|bottles?|bags?|boxes?|x)"
)
# ASCII digits, vulgar fractions, plus/ampersand compounds (`2+1/2`, `2 & 1/4`).
QTY = re.compile(
    r"(?:^|\s)(?:\d+|[¼½¾⅓⅔⅛⅜⅝⅞]+)[\d\s/¼½¾⅓⅔⅛⅜⅝⅞.,+&-]*\s*"
    + UNIT + r"\b", re.I)
LEAD_NUM = re.compile(r"^[\s\d/¼½¾⅓⅔⅛⅜⅝⅞.,()x×+&-]+", re.I)
LEAD_UNIT = re.compile(r"^" + UNIT + r"\b\.?", re.I)
UNIT_ONLY = re.compile(r"^" + UNIT + r"\.?$", re.I)
PAREN = re.compile(r"\([^)]*\)")
AFTER_COMMA = re.compile(r",.*$")
NOISE = re.compile(r"\b(of|or|and|the|a|an|for|with|into|plus|see note|note)\b", re.I)


def phrase(line: str) -> str:
    s = " ".join((line or "").split())
    s = PAREN.sub(" ", s)          # "(about 2 cups)" is never the ingredient
    s = AFTER_COMMA.sub("", s)     # ", chopped" and friends sit after a comma
    s = QTY.sub(" ", s)
    s = LEAD_NUM.sub("", s)
    s = LEAD_UNIT.sub("", s)  # leftover unit after a missed compound quantity
    s = STRIP.sub(" ", s)
    s = re.sub(r"^\W+|\W+$", "", s)
    s = NOISE.sub(" ", s) if len(s.split()) > 3 else s
    # `all-purpose flour` and `all purpose flour` are one phrase, not two
    s = s.replace("‐", "-").replace("‑", "-").replace("–", "-")
    s = re.sub(r"\s*-\s*", " ", s)
    s = " ".join(s.split()).lower()
    if not s or UNIT_ONLY.match(s):
        return ""
    return s if 2 < len(s) < 60 else ""


def run(sample_dir, db_path, foods_csv, out_path, limit=3000) -> dict:
    foods = load_foods(foods_csv)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    keep = {pathlib.Path(g).name for g, in conn.execute(
        "SELECT gcs_html FROM pages WHERE route='RECIPE' AND gcs_html IS NOT NULL")}
    conn.close()

    files = []
    for f in pathlib.Path(sample_dir).rglob("*.html.gz"):
        if f.name in keep:
            files.append(f)
            if limit and len(files) >= limit:
                break

    phrases, ph_doms = Counter(), defaultdict(set)
    tagged = Counter()
    lines = kept = 0
    examples = []

    for i, f in enumerate(files, 1):
        try:
            doc = lxml_html.fromstring(gzip.decompress(f.read_bytes()))
        except Exception:
            continue
        dom = f.parent.name
        for ln in ingredient_lines(doc):
            lines += 1
            p = phrase(ln)
            if not p:
                continue
            kept += 1
            phrases[p] += 1
            ph_doms[p].add(dom)
            hits = [t for t in foods if re.search(rf"\b{re.escape(t)}\b", p)]
            if hits:
                tagged[p] += 1
            if len(examples) < 30 and ln.lower() != p:
                examples.append((ln, p, max(hits, key=len) if hits else "—"))
        if i % 1000 == 0:
            print(f"    … {i:,} pages · {kept:,} phrases", flush=True)

    r = [f"# S2 ingredient phrases — {len(files):,} pages\n",
         f"- ingredient lines read: **{lines:,}**",
         f"- phrases returned: **{kept:,}** ({100.0*kept/max(lines,1):.1f}%)",
         f"- distinct phrases: **{len(phrases):,}**",
         f"- phrases carrying a known food tag: **{sum(tagged.values()):,}** "
         f"({100.0*sum(tagged.values())/max(kept,1):.1f}%)\n",
         "## Line to phrase\n", "| line as written | phrase | food tag |", "|---|---|---|"]
    for ln, p, t in examples:
        r.append(f"| {ln[:70]} | **{p}** | {t} |")
    r += ["\n## Distinct phrases, by domain count\n",
          "| phrase | lines | domains | tagged |", "|---|---:|---:|---|"]
    for p, ds in sorted(ph_doms.items(), key=lambda kv: -len(kv[1]))[:400]:
        r.append(f"| {p} | {phrases[p]:,} | {len(ds):,} | "
                 f"{'yes' if tagged[p] else 'NO'} |")
    ensure_parent(out_path).write_text("\n".join(r) + "\n", encoding="utf-8")

    result = {"pages": len(files), "lines": lines, "phrases": kept,
              "distinct": len(phrases), "tagged": sum(tagged.values())}
    print(f"s2 phrases: {result} -> {out_path}", flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3000)
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    run(str(ROOT / "sample"),
        args.db or str(ROOT / "state" / "pages.db"),
        str(ROOT / "input" / "food-lists" / "ingredients-master.csv"),
        args.out or str(S2 / "s2-phrases.md"),
        limit=args.limit)


if __name__ == "__main__":
    main()
