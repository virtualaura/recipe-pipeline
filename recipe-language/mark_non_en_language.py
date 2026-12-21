"""Mark the recipes stored as `en` that are clearly not English with their language (PO 26 Nov, v9 §0.0 decision 2a).

One list from the sources that already name such recipes; nothing is read again:

  A  language reading of 22 Nov (`recipe-language/recipe_language_id.py`): `out-22NOV2026/recipes-non-en.csv`,
     rows stored `en`; new language = the assessed language (2,112 rows).
  (The 63-site list of 3 Nov is not used: PO 26 Nov, not a valid list.)
  C  URL and ingredient text agree on a non-English language (`out-22NOV2026/url-language-recipes.csv`: stored `en`,
     URL language not `en`, `read = URL` yes); new language = that language.

Per recipe (by URL): the sources that name it and the language each gives. One language from every source that names
it -> planned change; two different languages -> listed as a conflict, not changed. Recipes no longer stored `en` are
left alone.

Dry run (default): writes OUT/language-changes-planned.csv, OUT/language-conflicts.csv, OUT/summary.csv.
--write: changes `recipes.language` only, for the planned recipes still stored `en`, in one transaction; refuses while
a launchd loop of this project is loaded; logs every change to the table `language_changes` (stamp, id, url, old, new,
sources) and to OUT/language-changes-written-STAMP.csv. --rollback STAMP puts the old language back on the recipes of
that stamp that still hold the new one. Writing needs the PO's go (database write).

    venv/bin/python recipe-language/mark_non_en_language.py [--out DIR] [--db PATH] [--write] [--rollback STAMP]
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

DB = ROOT / "state/phase5.db"
SRC = HERE / "out-22NOV2026"
OUT = HERE / "out-26NOV2026-mark"
NAMES = {"A": "language reading 22 Nov", "C": "URL and text agree", "P": "PO ruling"}
# PO rulings on recipes where the sources disagree (they decide the language)
PO_RULINGS = {"https://ozviral.com/gratin-de-pizza": "es"}   # PO 26 Nov: "ozviral.com/gratin-de-pizza is ES"
csv.field_size_limit(10 ** 9)


def read_sources(con):
    """{url: {source: language}} for every recipe a source names as non-English while stored `en`."""
    by = defaultdict(dict)
    for r in csv.DictReader(open(SRC / "recipes-non-en.csv", encoding="utf-8")):
        if r["stored language"] == "en" and r["assessed language"] and r["assessed language"] != "en":
            by[r["url"]]["A"] = r["assessed language"]
    for r in csv.DictReader(open(SRC / "url-language-recipes.csv", encoding="utf-8")):
        if r["stored language"] == "en" and r["URL language"] not in ("", "en") and r["read = URL"] == "yes":
            by[r["url"]]["C"] = r["URL language"]
    return by


def plan(by, stored):
    """-> (changes, conflicts). stored: {url: (id, domain, language)} of state/phase5.db."""
    changes, conflicts = [], []
    for url, src in sorted(by.items()):
        if url not in stored:
            continue                                     # not a local recipe (any more)
        rid, dom, lang = stored[url]
        if lang != "en":
            continue                                     # already changed
        if url in PO_RULINGS:                                   # the PO's ruling decides
            src = {**src, "P": PO_RULINGS[url]}
            langs = {PO_RULINGS[url]}
        else:
            langs = set(src.values())
        row = [rid, url, dom, lang, "; ".join("%s: %s" % (NAMES[k], v) for k, v in sorted(src.items()))]
        if len(langs) == 1:
            changes.append(row[:4] + [langs.pop()] + row[4:])
        else:
            conflicts.append(row)
    return changes, conflicts


def loops_loaded():
    try:
        out = subprocess.run(["launchctl", "list"], capture_output=True, text=True).stdout
    except OSError:
        return []
    return [l.split()[-1] for l in out.splitlines() if "recipe-global-database" in l]


def write(db, changes, out):
    if loops_loaded():
        sys.exit("refused: a launchd loop of this project is loaded: %s" % loops_loaded())
    stamp = datetime.now(timezone.utc).isoformat()
    con = sqlite3.connect(db, isolation_level=None)
    con.execute("CREATE TABLE IF NOT EXISTS language_changes (stamp TEXT, recipe_id TEXT, url TEXT, old TEXT, new TEXT, "
                "sources TEXT)")
    con.execute("BEGIN IMMEDIATE")
    done = []
    try:
        for rid, url, dom, old, new, srcs in changes:
            cur = con.execute("UPDATE recipes SET language = ? WHERE id = ? AND language = 'en'", (new, rid))
            if cur.rowcount == 1:
                con.execute("INSERT INTO language_changes VALUES (?,?,?,?,?,?)", (stamp, rid, url, old, new, srcs))
                done.append([rid, url, dom, old, new, srcs])
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    path = out / ("language-changes-written-%s.csv" % stamp.replace(":", ""))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["recipe id", "url", "domain", "old language", "new language", "sources"])
        w.writerows(done)
    print("written: %d recipes, stamp %s; log %s" % (len(done), stamp, path))


def rollback(db, stamp):
    if loops_loaded():
        sys.exit("refused: a launchd loop of this project is loaded: %s" % loops_loaded())
    con = sqlite3.connect(db, isolation_level=None)
    con.execute("BEGIN IMMEDIATE")
    n = 0
    for rid, old, new in con.execute("SELECT recipe_id, old, new FROM language_changes WHERE stamp = ?", (stamp,)).fetchall():
        n += con.execute("UPDATE recipes SET language = ? WHERE id = ? AND language = ?", (old, rid, new)).rowcount
    con.execute("COMMIT")
    print("rollback %s: %d recipes back to their old language" % (stamp, n))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--rollback", metavar="STAMP")
    a = ap.parse_args(argv)
    if a.rollback:
        return rollback(a.db, a.rollback)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    by = read_sources(con)
    stored = {u: (i, d, l) for i, u, d, l in con.execute("SELECT id, url, domain, language FROM recipes")}
    con.close()
    changes, conflicts = plan(by, stored)
    head = ["recipe id", "url", "domain", "old language", "new language", "sources"]
    with open(out / "language-changes-planned.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        w.writerows(changes)
    with open(out / "language-conflicts.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["recipe id", "url", "domain", "stored language", "sources (they disagree)"])
        w.writerows(conflicts)
    by_src = Counter("+".join(sorted(k for k in "ACP" if NAMES[k] in row[5])) for row in changes)
    langs = Counter(row[4] for row in changes)
    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["measure", "recipes"])
        w.writerow(["named by at least one source (stored en)", len(by)])
        w.writerow(["planned changes", len(changes)])
        w.writerow(["conflicts (not changed)", len(conflicts)])
        for k, n in sorted(by_src.items()):
            w.writerow(["planned, named by " + " + ".join(NAMES[x] for x in k.split("+")), n])
        for l, n in langs.most_common():
            w.writerow(["planned, new language " + l, n])
    print("planned %d, conflicts %d; by source %s; languages %s" % (len(changes), len(conflicts), dict(by_src),
                                                                       dict(langs.most_common(8))))
    if a.write:
        write(a.db, changes, out)
    else:
        print("dry run: nothing written (files in %s)" % out)


if __name__ == "__main__":
    main()
