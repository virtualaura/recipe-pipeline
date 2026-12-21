"""Model input for one mirror page. Gate 2 v2 compares two inputs (PO 24-SEP):

  visible   page facts + JSON-LD Recipe verbatim + the page's visible text.
            No recipe-sign parsing: the model reads what a person reads.
  region    page facts + JSON-LD Recipe verbatim + the text of blocks a script
            located by class names and headings (phase4.excerpt.blocks).

Page facts are the <title>, canonical link and og:image tags. A page over the
token budget is split into overlapping chunks; each chunk is extracted and the
results merged (phase4.flow).
"""
from __future__ import annotations

import gzip
import json
import pathlib

from bs4 import BeautifulSoup

from phase4.excerpt import blocks, recipe_jsonld

CHARS_PER_TOKEN = 4.2          # measured 24-SEP: 96k chars of HTML-like text = 22.8k tokens
INPUTS = ("visible", "region")


def _facts(s: BeautifulSoup) -> list[str]:
    title = s.title.get_text(strip=True) if s.title else ""
    canon = s.find("link", rel="canonical")
    og = s.find("meta", property="og:image")
    og_alt = s.find("meta", property="og:image:alt")
    return [f"PAGE TITLE: {title}",
            f"CANONICAL URL: {canon.get('href') if canon else ''}",
            f"OG:IMAGE: {og.get('content') if og else ''}",
            f"OG:IMAGE:ALT: {og_alt.get('content') if og_alt else ''}"]


def build(path: pathlib.Path, kind: str) -> str:
    s = BeautifulSoup(gzip.open(path).read(), "lxml")
    parts = _facts(s)
    lds = recipe_jsonld(s)
    if lds:
        parts += ["", "JSON-LD RECIPE (as on the page; may be wrong or incomplete):",
                  json.dumps(lds, ensure_ascii=False)]
    for tag in s(["script", "style", "noscript", "svg", "template"]):
        tag.decompose()
    if kind == "visible":
        parts += ["", "PAGE TEXT:", s.get_text("\n", strip=True)]
    elif kind == "region":
        parts += ["", "RECIPE BLOCKS (located by class names and headings):"]
        parts += [f"[{label}]\n{txt}" for label, txt in blocks(s)]
    else:
        raise ValueError(kind)
    return "\n".join(parts)


def tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN)


def chunks(text: str, budget_tokens: int, overlap_chars: int = 4000) -> list[str]:
    """Split on line boundaries; each chunk repeats the page facts header."""
    limit = int(budget_tokens * CHARS_PER_TOKEN)
    if len(text) <= limit:
        return [text]
    head = "\n".join(text.split("\n")[:4]) + "\n(continued)\n"
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + limit - len(head))
        cut = text.rfind("\n", start, end)
        end = cut if cut > start and end < len(text) else end
        out.append((head if start else "") + text[start:end])
        if end >= len(text):
            break
        start = max(end - overlap_chars, start + 1)
    return out
