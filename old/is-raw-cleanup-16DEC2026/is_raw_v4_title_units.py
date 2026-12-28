"""is_raw v4, step 4: title review units. Read-only on reports/is-raw-review-16DEC2026/v4-scope.jsonl.

Every distinct in-scope recipe name holding a raw-dish word (RAW_TITLE; the A13 list plus raw fish and meat dishes)
becomes one unit for readers, with one example id and its ingredient lines (first 8, 40 characters each).
Writes review-v4/title-units.csv and review-v4/units/TV-<n>.txt (<= 200 KB each).
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v4_title_units.py
"""
import collections, csv, json, re, sys
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from is_raw_v4_words import alt  # masters/helper-files/IS-RAW-WORDS.csv

H = Path(__file__).resolve().parent
ROOT = H.parent
OUT = H / "review-v4"
RAW_TITLE = re.compile(r"(?i)\b(" + alt("RAW_TITLE") + r")\b")


def main():
    names = collections.Counter(); ex = {}
    for s in open(ROOT / "reports/is-raw-review-16DEC2026/v4-scope.jsonl"):
        r = json.loads(s)
        n = " ".join(r["name"].split())
        if RAW_TITLE.search(n):
            k = n.lower(); names[k] += 1
            ex.setdefault(k, (n, r["id"], " ; ".join(l["raw"][:40] for l in r["lines"][:8])))
    rows = [[f"T{i}", ex[k][0], n, ex[k][1], ex[k][2]] for i, (k, n) in enumerate(names.most_common())]
    with open(OUT / "title-units.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["uid", "recipe_name", "recipes", "example_id", "example_lines"]); w.writerows(rows)
    part, size, chunks = [], 0, []
    for r in rows:
        t = "|".join(str(x).replace("|", "/").replace("\n", " ") for x in (r[0], r[1], r[4])) + "\n"
        if size + len(t) > 200_000 and part:
            chunks.append(part); part, size = [], 0
        part.append(t); size += len(t)
    chunks.append(part)
    for i, p in enumerate(chunks, 1):
        (OUT / "units" / f"TV-{i}.txt").write_text("".join(p))
    terms = collections.Counter(m.group(1).lower() for k, n in names.items() for m in [RAW_TITLE.search(k)] for _ in range(n))
    print(f"title units {len(rows)}, recipes {sum(names.values())}, chunks {len(chunks)}")
    print(terms.most_common())


if __name__ == "__main__":
    sys.exit(main())
