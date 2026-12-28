"""The loader's amount reader with its food phrases from recipes.db + phrase_memory (as today) and with the masters only.

Lines: every ingredient line of the English recipes in state/phase5.db whose address is in
docs/results/sample-24000-addresses.txt. Each line is read with recipes.loader.read_line, as the loader reads it.
Masters only: the known phrases, app_foods and approved_foods are the master foods
(phase5.ingredient_json_write_v4.master_foods); changed in memory only, no file is written but OUT.

    venv/bin/python tools/phrases_vs_masters.py read today|masters PART PARTS WORK     (one part; read-only)
    venv/bin/python tools/phrases_vs_masters.py compare PARTS WORK
Writes docs/results/phrases-vs-masters-lines.csv (every line that changes) and phrases-vs-masters-counts.csv.
"""
import csv
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
KEYS = ("quantity", "quantity_min", "quantity_max", "unit", "phrase", "food", "foods", "amounts", "alt_quantity", "alt_unit")


def lines(part, parts):
    urls = sorted(set(open(ROOT / "docs/results/sample-24000-addresses.txt").read().split()))
    urls = urls[part::parts]
    con = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
    for u in urls:
        r = con.execute("SELECT domain, ingredients FROM recipes WHERE url = ? AND language = 'en'", (u,)).fetchone()
        if r and r[1]:
            for pos, ln in enumerate(json.loads(r[1])):
                yield u, r[0], pos, ln.get("raw") or "", ln.get("group")


def read(mode, part, parts, work):
    from phase5 import lines as L, ingredient_lines_v2 as IL
    from recipes import loader as LD
    known = L.load_phrases()
    if mode == "masters":
        from phase5.ingredient_json_write_v4 import master_foods
        known = dict(master_foods())
        foods = frozenset(known)
        for m in (L, IL):
            m.app_foods = m.approved_foods = lambda: foods
    t0, n, cache = time.time(), 0, {}
    with open(Path(work) / f"{mode}-{part}.jsonl", "w") as out:
        for u, dom, pos, raw, group in lines(part, parts):
            e, _ = LD.read_line(dom, raw, group, known, cache)
            out.write(json.dumps([u, pos, raw, {k: e.get(k) for k in KEYS},
                                  (e.get("phrase") or "").lower() in known]) + "\n")
            n += 1
            if n % 5000 == 0:
                print(f"{mode} part {part}: {n} lines, {time.time() - t0:.0f}s", flush=True)
    print(f"{mode} part {part}: {n} lines done, {time.time() - t0:.0f}s", flush=True)


def show(e):
    a = e.get("quantity") or ""
    if e.get("quantity_max") and e.get("quantity_max") != e.get("quantity"):
        a = f"{e.get('quantity_min') or a}-{e['quantity_max']}"
    return a, e.get("unit") or "", e.get("food") or ("; ".join(f.get("food") or "" for f in e["foods"]) if e.get("foods") else "")


def compare(parts, work):
    from phase5.lines import load_phrases
    known = load_phrases()
    rows, n, kinds = [], 0, {}
    for p in range(parts):
        A = [json.loads(x) for x in open(Path(work) / f"today-{p}.jsonl")]
        B = [json.loads(x) for x in open(Path(work) / f"masters-{p}.jsonl")]
        assert len(A) == len(B)
        for a, b in zip(A, B):
            n += 1
            if a[3] == b[3]:
                continue
            (qa, ua, fa), (qb, ub, fb) = show(a[3]), show(b[3])
            kind = ("amount lost" if qa and not qb else "amount gained" if qb and not qa else "other amount" if qa != qb
                    else "other unit" if ua != ub else "other food" if fa != fb else "other key")
            kinds[kind] = kinds.get(kind, 0) + 1
            pa = (a[3].get("phrase") or "")
            rows.append((kind, a[2], qa, ua, fa, pa, "yes" if pa.lower() in known else "no",
                         qb, ub, fb, b[3].get("phrase") or "", "yes" if b[4] else "no", a[0], a[1]))
    with open(ROOT / "docs/results/phrases-vs-masters-lines.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("change", "printed line", "today: amount", "today: unit", "today: food", "today: food phrase",
                    "today: phrase in recipes.db / phrase_memory list", "masters only: amount", "masters only: unit",
                    "masters only: food", "masters only: food phrase", "masters only: phrase in masters",
                    "address", "line position"))
        w.writerows(sorted(rows))
    with open(ROOT / "docs/results/phrases-vs-masters-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("measure", "lines"))
        w.writerow(("English lines read", n))
        w.writerow(("lines that change", len(rows)))
        w.writerows(sorted(kinds.items()))
    print(n, len(rows), kinds)


if __name__ == "__main__":
    if sys.argv[1] == "read":
        read(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        compare(int(sys.argv[2]), sys.argv[3])
