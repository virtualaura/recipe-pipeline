"""Corpus test of the colon suggestions (PO 25-SEP: "hard to tell if these will hold across
a larger corpus so run a test"). Read-only.

Runs extract_all.derive with tracing over every recipe's raw lines, counts how often each
suggestion fires, and samples 25 hits per suggestion with the next 3 lines.

`restored(ings)` rebuilds raw lines from stored records and re-inserts heading lines from
the `group` field. The page pass and re-derivations up to e459b21 stored no heading
records, so a snapshot's headings survive only as `group`.

  python -m phase4.colon_test [--db path]
Output reports/phase4/colon-test-<DDMMYYYY-HHMM>.md
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import time
from collections import Counter, defaultdict

from phase4 import extract_all as ex
from phase4.lines import DB
from phase4.working_set import ROOT


def restored(ings: str) -> list[str]:
    out, prev = [], None
    for it in json.loads(ings):
        g = it.get("group")
        if it.get("heading"):
            prev = g
        elif g and g != prev:
            out.append(g if g.endswith(":") else f"{g}:")
            prev = g
        out.append(it["raw"])
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", default=str(DB))
    a = ap.parse_args(argv)
    ex._init()
    db = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    random.seed(25)
    n, recipes, hits = Counter(), Counter(), defaultdict(list)
    total = 0
    for url, source, ings in db.execute("SELECT url, source, ingredients FROM recipe_out"):
        total += 1
        raws = restored(ings)
        tr: list = []
        ex.derive(raws, source, ex._KNOWN, trace=tr)
        for name in {t[0] for t in tr}:
            recipes[name] += 1
        for name, line in tr:
            n[name] += 1
            h = hits[name]                                     # reservoir sample of 25
            i = raws.index(line) if line in raws else -1
            rec = (url, line, raws[i + 1:i + 4] if i >= 0 else [])
            if len(h) < 25:
                h.append(rec)
            elif (j := random.randrange(n[name])) < 25:
                h[j] = rec
    stamp = time.strftime("%d%m%Y-%H%M")
    md = [f"# Colon suggestions — corpus test {stamp}", "",
          f"{total:,} recipes. Hits = lines where the suggestion fired.", "",
          "| suggestion | lines | recipes |", "|---|---:|---:|"]
    md += [f"| {k} | {n[k]:,} | {recipes[k]:,} |" for k in sorted(n, key=lambda k: -n[k])]
    for k in sorted(n, key=lambda k: -n[k]):
        md += ["", f"## {k} — 25 random hits", ""]
        for url, line, nxt in hits[k]:
            md.append(f"- **{line}** → {' / '.join(nxt) or '(nothing below)'}  \n  {url}")
    out = ROOT / "reports" / "phase4" / f"colon-test-{stamp}.md"
    out.write_text("\n".join(md) + "\n")
    print(out)
    print("\n".join(md[:14]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
