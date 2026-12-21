"""Audit of JSON-LD pages whose ingredient list fails the word-for-word page check
(`page.ld_lines_on_page < ld_lines`, 112,157 pages), PO 25-SEP. Read-only.

Per page, each JSON-LD line is compared with the page's visible text (scripts, styles and
the JSON-LD itself removed):
  1. normalised: entities, fraction glyphs (¼ -> 1/4, 1¼ -> 1 1/4), fraction slash, case,
     brackets and punctuation, spacing. A line inside the page text is an exact match.
  2. otherwise word containment: the share of the line's words found together in the page
     text (a window around the line's rarest word). 80% or more is a near match.
Page score = share of JSON-LD lines matched (exact or near). Reason code:
  format       every line matches after normalising
  near         80% or more of the lines match (split spans, small wording changes)
  partial      20-79% of the lines match
  different    under 20% match, the page has an ingredient block with 3+ amount lines, and
               half or more of the list's food words are in the page text
  not-in-html  under 20% match otherwise: the visible list is not in the saved HTML (drawn
               by a script), or the words appear only in title and description
  empty-page   under 20% match and under 1,500 characters of page text

  python -m phase4.ld_mismatch [--workers 3] [--limit N]
Output reports/phase4/ld-mismatch-<DDMMYYYY-HHMM>.md and .jsonl
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import random
import re
import sqlite3
import time
from collections import Counter, defaultdict
from multiprocessing import Pool

from phase4.extract_all import AMOUNT, page_text, text_block
from phase4.lines import DB, normalise
from phase4.working_set import ROOT, mirror_dir

GLYPH = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅛": "1/8",
         "⅜": "3/8", "⅝": "5/8", "⅞": "7/8", "⅕": "1/5", "⅙": "1/6"}
GLYPH_RX = re.compile(r"(\d)?([½⅓⅔¼¾⅛⅜⅝⅞⅕⅙])")
PUNCT = re.compile(r"[^\w/.]+")
STOP = {"and", "or", "of", "the", "a", "to", "for", "with", "in", "di", "cup", "cups", "tsp",
        "tbsp", "teaspoon", "teaspoons", "tablespoon", "tablespoons", "g", "ml", "oz", "lb",
        "l", "qt", "qts", "sachet", "sachets", "tl"}


UNIT = {"grams": "g", "gram": "g", "gr": "g", "kilograms": "kg", "kilogram": "kg",
        "tablespoons": "tbsp", "tablespoon": "tbsp", "tbs": "tbsp", "tbsps": "tbsp",
        "teaspoons": "tsp", "teaspoon": "tsp", "tsps": "tsp", "tl": "tsp",
        "ounces": "oz", "ounce": "oz",
        "pounds": "lb", "pound": "lb", "lbs": "lb", "cups": "cup", "milliliters": "ml",
        "millilitres": "ml", "liters": "l", "litres": "l", "qts": "qt", "quarts": "qt",
        "quart": "qt", "sachets": "sachet", "cloves": "clove", "pieces": "piece"}
DEC = {"0.33": "1/3", ".33": "1/3", "0.5": "1/2", ".5": "1/2", "0.25": "1/4", ".25": "1/4",
       "0.75": "3/4", ".75": "3/4", "0.67": "2/3", ".67": "2/3", "0.66": "2/3", ".66": "2/3"}
TAGS = re.compile(r"<[^>]+>")


def norm(s: str) -> str:
    s = html.unescape(str(s)).replace("⁄", "/").replace(" ", " ")
    s = TAGS.sub(" ", s)
    s = GLYPH_RX.sub(lambda m: (m.group(1) + " " if m.group(1) else "") + GLYPH[m.group(2)], s)
    s = re.sub(r"(\d)([a-z])", r"\1 \2", s.lower())                 # "40g" -> "40 g"
    out = []
    for w in PUNCT.sub(" ", s).split():
        w = w.rstrip(".") if re.match(r"^\.?\d", w) else w.strip(".")
        if not w:
            continue
        w = re.sub(r"^(\d+)\.0+$", r"\1", w)                           # "40.0" -> "40"
        out.append(UNIT.get(w, DEC.get(w, w)))
    return " ".join(out)


def contained(line: list[str], page: list[str], where: dict) -> float:
    if not line:
        return 1.0
    rare = min(line, key=lambda w: len(where.get(w, ())) or 10 ** 9)
    best, need = 0, set(line)
    for i in where.get(rare, [])[:200]:
        win = set(page[max(0, i - 3 * len(line)):i + 3 * len(line)])
        best = max(best, len(need & win))
    return best / len(need)


def grade(lines: list[str], raw: str) -> dict:
    """Reason code for one page's JSON-LD lines against its saved HTML (P4-7 uses this)."""
    text_lines = page_text(raw)
    text = norm(" ".join(text_lines))
    words = text.split()
    where = defaultdict(list)
    for i, w in enumerate(words):
        where[w].append(i)
    exact = near = 0
    misses = []
    for l in lines:
        n = norm(l)
        if n and n in text:
            exact += 1
        elif contained(n.split(), words, where) >= 0.8:
            near += 1
        else:
            misses.append(l)
    total = max(1, len(lines))
    score = (exact + near) / total
    food = {w for l in lines for w in norm(l).split() if w not in STOP and not re.match(r"[\d/.]+$", w)}
    food_share = len(food & set(words)) / max(1, len(food))
    block, _ = text_block(text_lines)
    block_amounts = sum(1 for x in block if AMOUNT.match(normalise(x)))
    if exact == len(lines):
        reason = "format"
    elif score >= 0.8:
        reason = "near"
    elif score >= 0.2:
        reason = "partial"
    elif len(" ".join(text_lines)) < 1500:
        reason = "empty-page"
    elif block_amounts >= 3 and food_share >= 0.5:
        reason = "different"             # the page shows an amount-led list of other lines
    else:
        reason = "not-in-html"           # the list's words are mostly not in the saved text
    return {"lines": len(lines), "exact": exact, "near": near, "score": round(score, 2),
            "food_share": round(food_share, 2), "block_amount_lines": block_amounts,
            "reason": reason, "ld_first": lines[:3], "missed": misses[:3], "block_first": block[:3]}


def audit(row: tuple) -> dict:
    url, store, obj, ld = row
    lines = [y.strip() for x in json.loads(ld or "[]")
             for y in re.split(r"\n|<br\s*/?>", html.unescape(str(x))) if y.strip()]
    try:
        raw = gzip.open(f"{mirror_dir()}/{obj}").read().decode("utf-8", "replace")
    except (OSError, EOFError):
        raw = ""
    return {"url": url, "store": store, **grade(lines, raw)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = db.execute("SELECT url, store, object_path, ld_ingredients FROM page WHERE markup = 'jsonld' "
                      "AND ld_lines > 0 AND ld_lines_on_page < ld_lines").fetchall()
    if a.limit:
        rows = rows[:a.limit]
    t0, res = time.time(), []
    with Pool(a.workers) as pool:
        for i, r in enumerate(pool.imap_unordered(audit, rows, chunksize=100), 1):
            res.append(r)
            if i % 10000 == 0:
                print(f"{i} pages, {time.time() - t0:.0f}s", flush=True)
    stamp = time.strftime("%d%m%Y-%H%M")
    out = ROOT / "reports" / "phase4" / f"ld-mismatch-{stamp}"
    with out.with_suffix(".jsonl").open("w") as fh:
        for r in res:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    c = Counter(r["reason"] for r in res)
    order = ["format", "near", "partial", "not-in-html", "different", "empty-page"]
    md = [f"# JSON-LD pages failing the word-for-word check — {stamp}", "",
          f"{len(res):,} pages, {time.time() - t0:.0f} s. Read-only.", "",
          "| reason | pages | share |", "|---|---:|---:|"]
    md += [f"| {k} | {c[k]:,} | {c[k] / max(1, len(res)):.1%} |" for k in order]
    random.seed(25)
    md += ["", "Top sites per reason:", ""]
    for k in order:
        d = Counter(r["url"].split("/")[2].removeprefix("www.") for r in res if r["reason"] == k)
        md.append(f"- **{k}**: " + ", ".join(f"{s} {n:,}" for s, n in d.most_common(8)))
    for k in order:
        pick = random.sample([r for r in res if r["reason"] == k], min(20, c[k]))
        md += ["", f"## {k} — 20 random pages", ""]
        for r in pick:
            md.append(f"- {r['url']}  \n  score {r['score']:.0%} ({r['exact']} exact, {r['near']} near of "
                      f"{r['lines']}); food words on page {r['food_share']:.0%}; page block amount lines "
                      f"{r['block_amount_lines']}  \n  JSON-LD: {' · '.join(x[:70] for x in r['ld_first'])}"
                      + (f"  \n  not found: {' · '.join(x[:70] for x in r['missed'])}" if r['missed'] else "")
                      + (f"  \n  page block: {' · '.join(x[:70] for x in r['block_first'])}" if r['block_first'] else ""))
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print(out.with_suffix(".md"))
    print("\n".join(md[:12]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
