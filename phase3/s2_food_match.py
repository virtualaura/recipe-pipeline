"""S2 — can foods be recovered from dirty ingredient text?

The product needs foods, not quantities. This pulls ingredient lines from routed
RECIPE pages by any carrier, however messy, matches them against P3-8, and
reports the hit rate per domain.

Second output, equally important: every word left unmatched, ranked by frequency
and domain count. That list is for PO review. Nothing is added to
`ingredients-master.csv` here.

CLI:
  python -m phase3.s2_food_match --limit 3000
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import pathlib
import re
import sqlite3
from collections import Counter, defaultdict

from lxml import html as lxml_html

from common.config import ROOT
from common.report_paths import S2, ensure_parent

QTY_UNIT = re.compile(
    r"\b\d+[\d\s/¼½¾⅓⅔⅛.,-]*\s*(cups?|tbsps?|tsps?|tablespoons?|teaspoons?|g|kg|ml|l|"
    r"oz|lbs?|pounds?|grams?|pinch|dash|cloves?|slices?|cans?|packets?|sticks?|"
    r"bunch|handful|stalks?|pieces?|x)\b", re.I)
NUM = re.compile(r"[\d¼½¾⅓⅔⅛/.,()-]+")
PREP = re.compile(
    r"\b(raw|uncooked|fresh|cooked|roasted|grilled|fried|baked|boiled|steamed|"
    r"chopped|diced|sliced|minced|grated|shredded|crushed|melted|softened|"
    r"finely|coarsely|thinly|roughly|optional|to taste|divided|drained|rinsed|"
    r"peeled|seeded|trimmed|room temperature|large|medium|small)\b", re.I)
STOP = set("""a an the of and or to for with without in on at by from into plus
about approximately your our my their its it is are be as if then than more most
some any each per use using used well very just only also more extra""".split())
WORD = re.compile(r"[a-zà-ÿ][a-zà-ÿ'-]{2,}", re.I)
PLACEHOLDER_TEXT = re.compile(
    r"\bthis is placeholder text\b|\blorem ipsum\b|"
    r"\bvestibulum ac diam sit amet\b|\bpraesent sapien massa\b|"
    r"\bpellentesque in ipsum\b",
    re.I,
)
NUMBERED_INGREDIENTS = re.compile(
    r"\bingredient\s*1\b.{0,500}\bingredient\s*2\b", re.I | re.S)
INGREDIENT_VALUE_PLACEHOLDER = re.compile(
    r"%\s*ingredient[_\s-]*name\s*%|\{\{\s*ingredient\b",
    re.I,
)
INGREDIENT_MARKER_HEADING = re.compile(
    r"^(?=.{0,100}$).*\b(ingredients?|ingr[ée]dients?|zutaten|ingredi[eë]nten|"
    r"ingredienti|ingredientes|ingredienser|what you need|what you.?ll need|"
    r"you will need|you.?ll need|shop it)\b.*$",
    re.I,
)


def load_foods(path):
    terms = set()
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            t = (r.get("term") or "").strip().lower()
            if len(t) >= 3:
                terms.add(t)
    return terms


def eltext(el) -> str:
    """Element text with element boundaries preserved as spaces.

    `text_content()` concatenates adjacent elements with nothing between them, so
    `<span>150</span><span>g</span><span>Almonds</span>` came out as `150gAlmonds`
    and a list of links as `garlicWalnutsArborio` (P3-Def-10, PO 19-AUG).
    """
    return " ".join(" ".join(el.itertext()).split())


def placeholder_page(doc) -> bool:
    """True only for explicit template filler, never inferred from weak content."""
    text = eltext(doc)
    return bool(PLACEHOLDER_TEXT.search(text) or NUMBERED_INGREDIENTS.search(text))


def ingredient_block(doc, allow_page_fallback=True) -> tuple[list[str], str]:
    """First populated ingredient carrier and its source.

    Structured carriers are tried in evidence order. The optional quantity
    fallback scans the page and is retained for S2 diagnostics only; S4 disables
    it so unrelated quantity-bearing page text never enters a recipe row.
    """

    def collect(elements, max_length=200) -> list[str]:
        out, seen = [], set()
        for s in elements:
            s = " ".join((s or "").split())
            if (3 < len(s) < max_length and not PLACEHOLDER_TEXT.search(s)
                    and not NUMBERED_INGREDIENTS.search(s)
                    and not INGREDIENT_VALUE_PLACEHOLDER.search(s)
                    and s.lower() not in seen):
                seen.add(s.lower())
                out.append(s)
        return out

    jsonld = []

    def loads_jsonld(text):
        raw = (text or "").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return json.loads(re.sub(r"[\n\r]+", " ", raw))

    def add_jsonld_ingredients(value) -> None:
        if isinstance(value, str):
            candidate = value.strip()
            if candidate.startswith(("[", "{")):
                try:
                    decoded = json.loads(candidate)
                except json.JSONDecodeError:
                    decoded = None
                if isinstance(decoded, (list, dict)):
                    add_jsonld_ingredients(decoded)
                    return
            jsonld.append(value)
            return
        if isinstance(value, list):
            for item in value:
                add_jsonld_ingredients(item)
            return
        if isinstance(value, dict):
            food = (
                value.get("ingredient")
                or value.get("food")
                or value.get("name")
                or ""
            )
            if not food:
                return
            amount = value.get("amount") or value.get("quantity") or ""
            unit = value.get("measurement") or value.get("unit") or ""
            jsonld.append(" ".join(str(part) for part in (amount, unit, food) if part))

    for s in doc.xpath("//script[contains(@type,'ld+json')]"):
        try:
            blob = loads_jsonld(s.text_content())
        except Exception:
            continue
        stack = blob if isinstance(blob, list) else [blob]
        for node in stack:
            if not isinstance(node, dict):
                continue
            for sub in (node.get("@graph") or [node]):
                if not isinstance(sub, dict):
                    continue
                for k in ("recipeIngredient", "ingredients"):
                    v = sub.get(k)
                    if v:
                        add_jsonld_ingredients(v)
    out = collect(jsonld, max_length=5000)
    if out:
        return out, "jsonld"

    # Next.js server-rendered pages can carry recipe data in React Flight
    # payloads while rendering only collapsed Ingredients/Method labels in DOM.
    embedded = []
    flight = re.compile(
        r'self\.__next_f\.push\(\[\d+,"((?:\\.|[^"\\])*)"\]\)',
        re.S,
    )
    for script in doc.xpath("//script"):
        text = script.text or ""
        for payload_match in flight.finditer(text):
            try:
                payload = json.loads(f'"{payload_match.group(1)}"')
            except json.JSONDecodeError:
                continue
            for block_match in re.finditer(
                    r'"ingredients":\[(.*?)\](?=,\s*"|\})', payload, re.S):
                block = block_match.group(1)
                for item_match in re.finditer(r"\{(.*?)\}", block, re.S):
                    item = item_match.group(1)
                    name_match = re.search(
                        r'"name":"((?:\\.|[^"\\])*)"', item)
                    if not name_match:
                        continue
                    subtext_match = re.search(
                        r'"subtext":"((?:\\.|[^"\\])*)"', item)
                    try:
                        name = json.loads(f'"{name_match.group(1)}"')
                        subtext = (
                            json.loads(f'"{subtext_match.group(1)}"')
                            if subtext_match else "")
                    except json.JSONDecodeError:
                        continue
                    name = re.sub(r"<[^>]+>", "", name)
                    embedded.append(f"{subtext} {name}".strip())
    out = collect(embedded, max_length=5000)
    if out:
        return out, "embedded_json"

    itemprop = []
    classes = []
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        if (el.get("itemprop") or "").lower() in ("recipeingredient", "ingredients"):
            itemprop.append(eltext(el))
        if el.tag not in ("li", "p", "span", "div", "td"):
            continue
        cls = (el.get("class") or "").lower()
        if "ingredient" not in cls:
            continue
        class_words = cls.split()
        if any(word.endswith("__ingredient") for word in class_words):
            classes.append(eltext(el))
            continue
        parent = el.getparent()
        inside_custom_row = False
        while parent is not None and isinstance(getattr(parent, "tag", None), str):
            parent_words = (parent.get("class") or "").lower().split()
            if any(word.endswith("__ingredient") for word in parent_words):
                inside_custom_row = True
                break
            parent = parent.getparent()
        if inside_custom_row:
            continue
        if any(
                "ingredient" in (child.get("class") or "").lower()
                for child in el.iter()
                if child is not el and isinstance(child.tag, str)):
            continue
        classes.append(eltext(el))
    out = collect(itemprop)
    if out:
        return out, "itemprop"
    out = collect(classes)
    if out:
        return out, "class"

    if not allow_page_fallback:
        return [], ""

    fallback = []
    for el in doc.iter():
        if isinstance(el.tag, str) and el.tag in ("li", "p", "td", "span"):
            t = eltext(el)
            if QTY_UNIT.search(t) and len(t) < 160:
                fallback.append(t)
    out = collect(fallback)
    return out, "quantity_fallback" if out else ""


def ingredient_lines(doc) -> list[str]:
    """Every plausible ingredient line, including S2's page-wide fallback."""
    return ingredient_block(doc, allow_page_fallback=True)[0]


def has_ingredient_marker(doc) -> bool:
    """Structured ingredients, ingredient attributes, or a visible heading."""
    structured, _source = ingredient_block(doc, allow_page_fallback=False)
    if structured:
        return True
    for element in doc.iter():
        if not isinstance(element.tag, str):
            continue
        itemprop = (element.get("itemprop") or "").lower()
        identity = " ".join((
            element.get("class") or "",
            element.get("id") or "",
        )).lower()
        if itemprop in {"recipeingredient", "ingredients"}:
            return True
        if "ingredient" in identity:
            return True
        if element.tag not in {
                "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b",
                "label", "dt", "th", "td", "p", "span", "div"}:
            continue
        direct = " ".join((element.text or "").split())
        if direct and INGREDIENT_MARKER_HEADING.match(direct):
            return True
    return False


def residual(line, foods) -> tuple[list[str], list[str]]:
    """(foods matched, words left over) for one ingredient line."""
    low = line.lower()
    hits = sorted((f for f in foods if re.search(rf"\b{re.escape(f)}\b", low)),
                  key=len, reverse=True)
    stripped = low
    for h in hits:
        stripped = re.sub(rf"\b{re.escape(h)}\b", " ", stripped)
    stripped = QTY_UNIT.sub(" ", stripped)
    stripped = PREP.sub(" ", stripped)
    stripped = NUM.sub(" ", stripped)
    left = [w.lower() for w in WORD.findall(stripped) if w.lower() not in STOP]
    return hits, left


def run(sample_dir, db_path, foods_csv, out_path, terms_path, limit=3000) -> dict:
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

    pages_with_lines = pages_matched = total_lines = matched_lines = 0
    doms_lines, doms_matched = set(), set()
    unmatched = Counter()
    unmatched_doms = defaultdict(set)
    per_dom_rate = {}
    examples_nomatch = []

    for i, f in enumerate(files, 1):
        try:
            doc = lxml_html.fromstring(gzip.decompress(f.read_bytes()))
        except Exception:
            continue
        dom = f.parent.name
        lines = ingredient_lines(doc)
        if not lines:
            continue
        pages_with_lines += 1
        doms_lines.add(dom)
        hit_here = 0
        for ln in lines:
            total_lines += 1
            hits, left = residual(ln, foods)
            if hits:
                matched_lines += 1
                hit_here += 1
            elif len(examples_nomatch) < 40:
                examples_nomatch.append(ln)
            for w in set(left):
                unmatched[w] += 1
                unmatched_doms[w].add(dom)
        if hit_here:
            pages_matched += 1
            doms_matched.add(dom)
        per_dom_rate.setdefault(dom, [0, 0])
        per_dom_rate[dom][0] += hit_here
        per_dom_rate[dom][1] += len(lines)
        if i % 1000 == 0:
            print(f"    … {i:,} pages · {total_lines:,} lines", flush=True)

    poor = sorted(((d, m, t) for d, (m, t) in per_dom_rate.items() if t >= 3),
                  key=lambda x: x[1] / x[2])[:30]

    r = [f"# S2 food match — {len(files):,} routed-RECIPE pages\n",
         f"- pages yielding ingredient lines: **{pages_with_lines:,}** "
         f"({100.0*pages_with_lines/max(len(files),1):.1f}%)",
         f"- domains yielding lines: **{len(doms_lines):,}**",
         f"- ingredient lines found: **{total_lines:,}**",
         f"- lines matching ≥1 known food: **{matched_lines:,}** "
         f"({100.0*matched_lines/max(total_lines,1):.1f}%)",
         f"- domains with ≥1 matched line: **{len(doms_matched):,}** "
         f"({100.0*len(doms_matched)/max(len(doms_lines),1):.1f}% of those with lines)\n",
         "## Domains with the lowest match rate\n",
         "| domain | matched | lines | rate |", "|---|---:|---:|---:|"]
    for d, m, t in poor:
        r.append(f"| {d} | {m} | {t} | {100.0*m/t:.0f}% |")
    r += ["\n## Lines matching no known food\n"]
    r += [f"- {e}" for e in examples_nomatch]
    ensure_parent(out_path).write_text("\n".join(r) + "\n", encoding="utf-8")

    t = ["# Unmatched words in ingredient lines — for PO review\n",
         "Words left after removing known foods, quantities, units and prep verbs.",
         "**Nothing here has been added to `ingredients-master.csv`.**",
         "Mark the real foods and they can be added on your go.\n",
         "| word | lines | domains |", "|---|---:|---:|"]
    for w, c in unmatched.most_common(400):
        t.append(f"| {w} | {c:,} | {len(unmatched_doms[w]):,} |")
    ensure_parent(terms_path).write_text("\n".join(t) + "\n", encoding="utf-8")

    result = {"pages": len(files), "with_lines": pages_with_lines,
              "lines": total_lines, "matched": matched_lines,
              "unmatched_words": len(unmatched)}
    print(f"s2 food match: {result}", flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3000)
    ap.add_argument("--db", default=None)
    args = ap.parse_args()
    run(str(ROOT / "sample"),
        args.db or str(ROOT / "state" / "pages.db"),
        str(ROOT / "input" / "food-lists" / "ingredients-master.csv"),
        str(S2 / "s2-food-match.md"),
        str(S2 / "s2-unmatched-terms.md"),
        limit=args.limit)


if __name__ == "__main__":
    main()
