"""S2 — find each target field by its content, record the markup around it.

Anchors on values, not vocabulary: locate text that is unambiguously an
ingredient line, a servings figure, a title, and so on, then record the element
that holds it. Output is one frequency table per field.

CLI:
  python -m phase3.s1a_inventory
  python -m phase3.s1a_inventory --limit 500
"""

from __future__ import annotations

import argparse
import gzip
import json
import pathlib
import re
from collections import Counter, defaultdict

from lxml import html as lxml_html

from common.config import ROOT
from common.report_paths import S2, ensure_parent
from common.recipe_content import page_has_ingredients

QTY = re.compile(
    r"^\s*[\d¼½¾⅓⅔⅛/.,\-–]+\s*"
    r"(cups?|tbsp|tsp|tablespoons?|teaspoons?|g|kg|ml|l|oz|lb|pounds?|grams?|"
    r"cuillères?|tasses?|gramos?|tazas?|cucharadas?|tassen?|esslöffel|"
    r"cucchia\w+|xícaras?|colheres?)\b", re.I)
SERVINGS = re.compile(r"\b(serves|servings?|yield|makes|portions?|rend|porciones|"
                      r"portionen|porzioni|porções)\b[:\s]*\d", re.I)
TIME = re.compile(r"\b\d+\s*(min|mins|minutes?|hours?|hrs?|std|minuten|minutos?)\b", re.I)
DATE = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\.?\s+\d{4}\b|"
                  r"\b\d{4}-\d{2}-\d{2}\b", re.I)
CREDIT = re.compile(r"\b(photo|image|credit|photograph)\w*\s*(by|:)", re.I)


def sig(el) -> str:
    """What this element looks like, for counting: tag + class + data-* + itemprop."""
    parts = [el.tag]
    for a in ("itemprop", "class", "id"):
        v = el.get(a)
        if v:
            parts.append(f"{a}={' '.join(v.split()[:3])}")
    data = [k for k in el.keys() if k.startswith("data-")]
    if data:
        parts.append("data:" + ",".join(sorted(data)[:4]))
    return " ".join(parts)


def scan_page(raw: bytes) -> dict[str, set[str]]:
    """field -> {markup signature}. A set, so one page counts a signature once."""
    try:
        doc = lxml_html.fromstring(raw)
    except Exception:
        return {}
    for bad in doc.xpath("//script|//style|//noscript"):
        bad.getparent().remove(bad)
    found: dict[str, set[str]] = defaultdict(set)

    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        # text_content(), not el.text: quantity and unit are routinely split across
        # nested spans, so the direct text node is empty on exactly the markup that
        # matters. Bounded by length so a body wrapper is not treated as one line.
        text = " ".join((el.text_content() or "").split())
        if len(text) > 300:
            text = ""

        if el.tag in ("h1", "title"):
            found["recipe_name"].add(sig(el))
        if el.tag == "meta":
            prop = (el.get("property") or el.get("name") or "").lower()
            if prop in ("og:title",):
                found["recipe_name"].add(f"meta {prop}")
            elif prop in ("og:image", "twitter:image"):
                found["image_url"].add(f"meta {prop}")
            elif prop in ("article:published_time", "datepublished"):
                found["date_published"].add(f"meta {prop}")
            elif prop.startswith("og:locale") or prop == "language":
                found["language"].add(f"meta {prop}")
        if el.tag == "html" and el.get("lang"):
            found["language"].add("html lang")
        if el.tag == "img":
            found["image_url"].add(sig(el))
            if el.get("alt"):
                found["image_alt"].add(sig(el))
            if el.get("srcset"):
                found["image_srcset"].add(sig(el))
        if el.tag == "a":
            rel = (el.get("rel") or "")
            if "author" in rel or "author" in (el.get("class") or "").lower():
                found["author"].add(sig(el))

        if not text:
            continue
        if QTY.match(text):
            found["ingredient_line"].add(sig(el))
        if SERVINGS.search(text):
            found["servings"].add(sig(el))
        if TIME.search(text) and len(text) < 60:
            found["time"].add(sig(el))
        if DATE.search(text) and len(text) < 60:
            found["date_published"].add(sig(el))
        if CREDIT.search(text) and len(text) < 120:
            found["image_credit"].add(sig(el))

    return found


def run(sample_dir, out_path, limit=None) -> dict:
    files = sorted(pathlib.Path(sample_dir).rglob("*.html.gz"))
    if limit:
        files = files[:limit]
    pages = Counter()                                     # field -> pages seen on
    domains: dict[str, set[str]] = defaultdict(set)       # field -> domains
    sig_pages: dict[str, Counter] = defaultdict(Counter)  # field -> sig -> pages
    sig_doms: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    jsonld = Counter()
    n = recipe_pages = 0

    for f in files:
        try:
            raw = gzip.decompress(f.read_bytes())
        except Exception:
            continue
        n += 1
        domain = f.parent.name
        text = raw.decode("utf-8", "ignore")
        if page_has_ingredients(text):
            recipe_pages += 1
        for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>',
                             text, re.S | re.I):
            try:
                blob = json.loads(m.group(1).strip())
            except Exception:
                continue
            for node in (blob if isinstance(blob, list) else [blob]):
                if isinstance(node, dict):
                    t = node.get("@type")
                    for tt in (t if isinstance(t, list) else [t]):
                        if tt:
                            jsonld[str(tt)] += 1
        for field, sigs in scan_page(raw).items():
            pages[field] += 1
            domains[field].add(domain)
            for s in sigs:
                sig_pages[field][s] += 1
                sig_doms[field][s].add(domain)
        if n % 2000 == 0:
            print(f"    … {n:,} pages", flush=True)

    lines = [f"# S1a inventory — {n:,} pages, {len({f.parent.name for f in files}):,} domains\n",
             f"- pages with a B20 ingredient signal: **{recipe_pages:,}** "
             f"({100.0*recipe_pages/max(n,1):.1f}%)\n",
             "\n## JSON-LD @type frequency\n",
             "| @type | pages |", "|---|---:|"]
    for t, c in jsonld.most_common(25):
        lines.append(f"| `{t}` | {c:,} |")

    lines.append("\n## Field coverage\n")
    lines.append("| field | pages | domains |")
    lines.append("|---|---:|---:|")
    for field in sorted(pages, key=lambda k: -len(domains[k])):
        lines.append(f"| {field} | {pages[field]:,} | {len(domains[field]):,} |")

    for field in sorted(pages, key=lambda k: -len(domains[k])):
        lines.append(f"\n## {field} — markup, top 40 by domain count\n")
        lines.append("| domains | pages | markup |")
        lines.append("|---:|---:|---|")
        top = sorted(sig_doms[field].items(), key=lambda kv: -len(kv[1]))[:40]
        for s, doms in top:
            lines.append(f"| {len(doms):,} | {sig_pages[field][s]:,} | `{s[:150]}` |")

    ensure_parent(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = {"pages": n, "recipe_pages": recipe_pages, "fields": len(pages)}
    print(f"s2: {result} -> {out_path}", flush=True)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    run(args.sample or str(ROOT / "sample"),
        args.out or str(S2 / "s2-inventory.md"),
        limit=args.limit)


if __name__ == "__main__":
    main()
