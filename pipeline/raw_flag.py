"""Raw flag of the recipes in one database: the finished rule (is_raw_final.step), unchanged, on that database's lines.

    python -m pipeline.raw_flag --db DB --work DIR

Method text: read again from the saved page (is_raw_v2_measure.method_for: template method, else JSON-LD, else page text).
Values: true '1', false '0', null empty. A recipe with an ALCOHOL or JUNK food is false (SKIP_CLASS).
A saved page file that cannot be read stops the run. A recipe without a row in phase4.db `page` has no method text (as v15); it is printed.
"""
import argparse
import collections
import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "is-raw-cleanup-16DEC2026"
VALUE = {"true": "1", "false": "0", "null": None}


def methods(items):
    sys.path[:0] = [str(CODE), str(ROOT)]
    from is_raw_v4_methods import work
    return work(items)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--db", required=True)
    a.add_argument("--work", required=True, type=Path)
    a.add_argument("--methods", help="jsonl of {id, src, method} read earlier; ids in it are not read again")
    a.add_argument("--workers", type=int, default=2)
    a = a.parse_args()
    sys.path[:0] = [str(CODE), str(ROOT)]
    import is_raw_final as final
    import is_raw_v4_score as score
    import is_raw_v5_cascade as cascade
    from is_raw_v4_extract import SKIP_CLASS, classes
    a.work.mkdir(parents=True, exist_ok=True)
    score.BIG = score.OUT = a.work
    con = sqlite3.connect(a.db)
    value, todo = {}, []
    with open(a.work / "v4-scope.jsonl", "w") as fh:
        for rid, name, url, dom, ing, path in con.execute(
                "SELECT r.id, r.recipe_name, r.url, r.domain, r.ingredients, json_extract(p.page, '$.object_path') "
                "FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id "
                "WHERE r.language = 'en' AND r.lines_total IS NOT NULL"):
            lines = json.loads(ing or "[]")
            foods = [l.get("foods") or [l] for l in lines]
            if {c.split(":")[0] for fs in foods for f in fs for c in classes(f)} & SKIP_CLASS:
                value[rid] = "0"
                continue
            fh.write(json.dumps({"id": rid, "name": name or "", "url": url, "domain": dom, "path": path, "cook_basis": "", "lines": [
                {"raw": l.get("raw") or "", "foods": [[f.get("food") or "", f.get("master_food") or "", classes(f)] for f in fs],
                 "unit": l.get("unit_standard") or "", "optional": bool(l.get("optional")),
                 "qty": l.get("quantity_min") if l.get("quantity_min") not in (None, "") else l.get("quantity")}
                for l, fs in zip(lines, foods)]}) + "\n")
            todo.append((rid, url, path, dom))
    known = {}
    if a.methods:
        want = {t[0] for t in todo}
        for s in open(a.methods):
            r = json.loads(s)
            if r["id"] in want:
                known[r["id"]] = r
    rest = sorted((t for t in todo if t[0] not in known), key=lambda t: t[3])
    if rest:
        with ProcessPoolExecutor(a.workers) as pool:
            for got in pool.map(methods, [rest[i:i + 100] for i in range(0, len(rest), 100)]):
                known.update({r["id"]: r for r in got})
    no_row = [r["id"] for r in known.values() if r["src"] == "page row not found"]
    if no_row:                               # as v15: read as no method text, but named
        print(f"raw flag: {len(no_row)} recipes without a row in phase4.db page, no method text: {' '.join(no_row[:20])}")
    unread = [r for r in known.values() if r["id"] not in no_row and ("FileNotFound" in r["src"] or "not found" in r["src"])]
    if unread:                               # an unread page would silently become "not raw"
        sys.exit(f"raw flag: {len(unread)} saved pages could not be read, first {unread[0]['id']} ({unread[0]['src']})")
    with open(a.work / "v4-methods.jsonl", "w") as fh:
        for r in known.values():
            fh.write(json.dumps(r) + "\n")
    if todo:
        score.main()
        table = cascade.load_score()
        for s in open(a.work / "v4-scope.jsonl"):
            r = json.loads(s)
            value[r["id"]] = VALUE[final.step(r, table[r["id"]]).split(" ")[1].rstrip(":")]
    con.executemany("UPDATE recipes SET is_raw = ? WHERE id = ?", [(v, i) for i, v in value.items()])
    con.commit()
    err = collections.Counter(r["src"] for r in known.values() if r["src"].startswith("error"))
    src = collections.Counter("no method text" if not r["method"].strip() else "method text" for r in known.values())
    print(f"raw flag: {len(value)} recipes, {dict(collections.Counter(value.values()))}; {dict(src)}; reader errors read as no method {dict(err)}")


if __name__ == "__main__":
    main()
