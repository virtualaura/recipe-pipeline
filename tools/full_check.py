"""Rebuild every pushable recipe with this repository and compare it with the stored recipes, in rounds.

    venv/bin/python tools/full_check.py OUT_DIR [--parts 8] [--per-part 6000] [--merge]
Per round: `pipeline records` steps (load, languages, capture, leftover, line JSON, raw flag) in parallel parts; every product
column and line compared with state/phase5.db as it is before the round's merge; differences appended to OUT_DIR/differences.csv
(no header row); then, with --merge, the round is merged; the work folder is removed; the counts go to OUT_DIR/round-K.json, one
file per round, and a round with that file is not repeated. After the last round the sums go to OUT_DIR/totals.csv: a run without
it is not complete. Stops before a round when less than 12 GB is free; the same command continues from there.
"""
import argparse
import collections
import csv
import json
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import compare_records as cr
from pipeline import records as rec

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("out", type=Path); a.add_argument("--parts", type=int, default=8)
    a.add_argument("--per-part", type=int, default=6000); a.add_argument("--merge", action="store_true")
    a = a.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    urls = rec.groups({r["url"] for r in csv.DictReader(open(rec.PUSHABLE, newline="")) if r["pushable"] == "1"})   # groups of spellings
    size, t = a.parts * a.per_part, time.time()
    rounds = [urls[i:i + size] for i in range(0, len(urls), size)]
    print(f"{len(urls)} recipe addresses, {len(rounds)} rounds", flush=True)
    for k, chunk in enumerate(rounds):
        mark = a.out / f"round-{k}.json"
        if mark.exists():
            continue
        free = shutil.disk_usage(ROOT).free // 10**9
        if free < 12:
            sys.exit(f"stopped before round {k + 1}: {free} GB free, 12 needed; start again to continue")
        run = ROOT / f"work/full-{k}"
        shutil.rmtree(run, ignore_errors=True)
        parts = [run / f"p{i}" for i in range(a.parts)]
        for i, p in enumerate(parts):
            p.mkdir(parents=True)
            (p / "urls.txt").write_text("\n".join(u for g in chunk[i::a.parts] for u in g) + "\n")
        with ThreadPoolExecutor(a.parts) as pool:
            list(pool.map(lambda p: rec.one_part(p, rec.MASTERS / "not-main/UNCLEAR.csv"), parts))
        n, rows = collections.Counter(), []
        with ProcessPoolExecutor(a.parts) as pool:
            for c, w in pool.map(cr.one, [(str(p / "load/recipes.db"), [str(rec.DB)], set()) for p in parts]):
                n += c
                rows += w
        with open(a.out / "differences.csv", "a", newline="") as fh:
            csv.writer(fh).writerows(rows)
        if a.merge:
            n.update({f"merge {x}": v for x, v in rec.merge(parts).items()})
        shutil.rmtree(run)
        mark.write_text(json.dumps(n))
        print(f"round {k + 1}/{len(rounds)} {time.time() - t:.0f}s free {shutil.disk_usage(ROOT).free // 10**9} GB {json.dumps(n)}", flush=True)
    tot = collections.Counter()
    for f in a.out.glob("round-*.json"):
        tot.update(json.loads(f.read_text()))
    csv.writer(open(a.out / "totals.csv", "w", newline="")).writerows([["measure", "value"], *sorted(tot.items())])
    print(json.dumps(tot))
