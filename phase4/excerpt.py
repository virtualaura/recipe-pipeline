"""Reading aid for Coderbot's reference extraction (Gate 1).

Not input to the local model. For one mirror page, writes a markdown file with:
  - page size, title, canonical URL, recipe plugin class names found
  - every JSON-LD block whose @type includes Recipe, verbatim
  - whether microdata `itemtype=...Recipe` is present
  - the visible text of elements whose class or id names ingredients or
    instructions, and of the section under a heading naming them

Coderbot opens the full raw page whenever the excerpt leaves a value unclear.

  python -m phase4.excerpt                  # every page in pages.csv
  python -m phase4.excerpt --url <url>
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import pathlib
import re

from bs4 import BeautifulSoup

from common.report_paths import ensure_parent
from phase4.working_set import dev_set_dir, mirror_dir

# Class-name prefixes of common recipe plugins. Reported, not used to extract.
PLUGIN_MARKERS = ["wprm-", "tasty-recipe", "mv-create", "easyrecipe", "zlrecipe",
                  "recipe-card", "o-Ingredients", "structured-ingredients",
                  "ingredients-section", "recipe-ingredients"]
BLOCK_RE = re.compile(r"ingredient|instruction|direction|method|preparation",
                      re.I)
HEADING_RE = re.compile(r"^\s*(ingredients?|instructions?|directions?|method|"
                        r"preparation|you will need|what you need)\b", re.I)
MAX_BLOCK_CHARS = 6000


def url_hash(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:16]


def _types(node) -> list[str]:
    t = node.get("@type", []) if isinstance(node, dict) else []
    return t if isinstance(t, list) else [t]


def recipe_jsonld(soup: BeautifulSoup) -> list[dict]:
    found = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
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


def text_of(el) -> str:
    return re.sub(r"\n\s*\n+", "\n", el.get_text("\n", strip=True))


def blocks(soup: BeautifulSoup) -> list[tuple[str, str]]:
    out, seen = [], set()
    for el in soup.find_all(True):
        label = " ".join(el.get("class", [])) + " " + (el.get("id") or "")
        if el.name in ("script", "style") or not BLOCK_RE.search(label):
            continue
        # Outermost matching element only.
        if any(id(p) in seen for p in el.parents):
            continue
        seen.add(id(el))
        txt = text_of(el)
        if txt:
            out.append((f"<{el.name} {label.strip()}>", txt[:MAX_BLOCK_CHARS]))
    for h in soup.find_all(re.compile(r"^h[1-6]$")):
        if HEADING_RE.search(h.get_text(" ", strip=True)):
            parts = []
            for sib in h.find_next_siblings():
                if re.match(r"^h[1-6]$", sib.name or "") and sib.name <= h.name:
                    break
                parts.append(text_of(sib))
            txt = "\n".join(p for p in parts if p)
            if txt:
                out.append((f"heading <{h.name}> {h.get_text(' ', strip=True)}",
                            txt[:MAX_BLOCK_CHARS]))
    return out


def excerpt(path: pathlib.Path, url: str) -> str:
    raw = gzip.open(path, "rb").read()
    soup = BeautifulSoup(raw, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    canon = soup.find("link", rel="canonical")
    html = raw.decode("utf-8", "replace")
    plugins = [m for m in PLUGIN_MARKERS if m in html]
    micro = bool(soup.find(attrs={"itemtype": re.compile(r"schema\.org/Recipe", re.I)}))
    lds = recipe_jsonld(soup)
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    lines = [f"# {url}", "",
             f"- file: `{path}`",
             f"- bytes: {len(raw)}",
             f"- title: {title}",
             f"- canonical: {canon.get('href') if canon else ''}",
             f"- recipe plugins: {', '.join(plugins) or 'none found'}",
             f"- microdata Recipe: {'yes' if micro else 'no'}",
             f"- JSON-LD Recipe blocks: {len(lds)}", ""]
    for i, ld in enumerate(lds, 1):
        lines += [f"## JSON-LD Recipe {i}", "```json",
                  json.dumps(ld, indent=1, ensure_ascii=False)[:20000], "```", ""]
    for label, txt in blocks(soup):
        lines += [f"## {label}", "```", txt, "```", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url")
    args = ap.parse_args(argv)
    with (dev_set_dir() / "pages.csv").open() as fh:
        rows = [r for r in csv.DictReader(fh)
                if not args.url or r["url"] == args.url]
    for r in rows:
        out = ensure_parent(dev_set_dir() / "excerpts" /
                            f"{r['domain']}--{r['role']}--{url_hash(r['url'])}.md")
        out.write_text(excerpt(mirror_dir() / r["object_path"], r["url"]))
    print(f"wrote {len(rows)} excerpts under {dev_set_dir() / 'excerpts'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
