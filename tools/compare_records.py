"""compare_records.py A B [--out CSV] [--skip COLUMN ...] : every product column and every ingredient-line key of the recipes in A against B.

A and B: a database with the table `recipes`, a work folder with p*/load/recipes.db, or several separated by a comma.
Prints counts; writes the differing columns and lines to --out CSV. Exit 1 when a compared recipe differs. A recipe of A that is
missing in B is only counted ("not in B"), it does not set the exit code, and a recipe that is only in B is not seen: run both
directions and read the counts."""
import argparse
import collections
import csv
import difflib
import glob
import json
import os
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor

SKIP = {"id", "date_added", "updated_at", "validated_at", "valued_at", "ingredients"}


def files(x):
    return [f for y in x.split(",") for f in (sorted(glob.glob(y + "/p*/load/recipes.db")) if os.path.isdir(y) else [y])]


def ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def one(job):
    f, bs, skip = job
    a, n, rows = ro(f), collections.Counter(), []
    cols = [r[1] for r in a.execute("PRAGMA table_info(recipes)")]
    B = [(ro(b), {r[1] for r in ro(b).execute("PRAGMA table_info(recipes)")}) for b in bs]
    total = n
    for rec in a.execute(f"SELECT {','.join(cols)} FROM recipes"):
        r = dict(zip(cols, rec))
        en = "en" if r["language"] == "en" else "not en"
        n, start = collections.Counter(), len(rows)
        n["recipes"] += 1
        for con, have in B:
            use = [c for c in cols if c in have]
            o = con.execute(f"SELECT {','.join(use)} FROM recipes WHERE url = ?", (r["url"],)).fetchone()
            if o:
                break
        if not o:
            total[f"{en}: recipes"] += 1
            total[f"{en}: not in B"] += 1
            continue
        o = dict(zip(use, o))
        n["compared"] += 1
        for c in use:
            if c not in SKIP and c not in skip and r[c] != o[c]:
                n[f"column {c}"] += 1
                rows.append((r["url"], c, "", r[c], o[c]))
        x, y = json.loads(r["ingredients"] or "[]"), json.loads(o["ingredients"] or "[]")
        n["lines"] += len(x)
        n["recipes with other lines"] += x != y
        n["recipes byte-identical ingredients"] += r["ingredients"] == o["ingredients"]
        if x != y:
            if [l.get("raw") for l in x] != [l.get("raw") for l in y]:
                n["recipes with another raw line list"] += 1
            for op, i, j, k, l in difflib.SequenceMatcher(None, [z.get("raw") for z in x], [z.get("raw") for z in y], autojunk=False).get_opcodes():
                if op == "equal":
                    pairs = zip(x[i:j], y[k:l])
                else:
                    for side, part in (("A", x[i:j]), ("B", y[k:l])):
                        for z in part:
                            what = f"line only in {side}, " + ("with a food" if z.get("food") or z.get("foods") else "no food")
                            n[what] += 1
                            rows.append((r["url"], what, z.get("raw"), json.dumps(z, ensure_ascii=False)[:500] if side == "A" else "",
                                         json.dumps(z, ensure_ascii=False)[:500] if side == "B" else ""))
                    pairs = ()
                for p, q in pairs:
                    if p != q:
                        ks = [c for c in sorted(set(p) | set(q)) if p.get(c) != q.get(c)]
                        n["same printed line, other keys"] += 1
                        rows.append((r["url"], "keys: " + ",".join(ks)[:120], p.get("raw"), json.dumps({c: p.get(c) for c in ks}, ensure_ascii=False)[:500],
                                     json.dumps({c: q.get(c) for c in ks}, ensure_ascii=False)[:500]))
        total.update({f"{en}: {k}": v for k, v in n.items()})
        rows[start:] = [(w[0], en, *w[1:]) for w in rows[start:]]
    return total, rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("--out"); ap.add_argument("--skip", nargs="*", default=[])
    g = ap.parse_args()
    if not files(g.a) or not files(g.b):
        sys.exit("no database found for A or B: nothing compared")
    tot, rows = collections.Counter(), []
    with ProcessPoolExecutor(8) as ex:
        for n, w in ex.map(one, [(f, files(g.b), set(g.skip)) for f in files(g.a)]):
            tot += n
            rows += w
    for k, v in tot.items():
        print(f"{k}: {v}")
    if g.out:
        with open(g.out, "w", newline="") as fh:
            csv.writer(fh).writerows([["url", "language", "what", "line", "A", "B"], *rows])
    sys.exit(bool(rows))
