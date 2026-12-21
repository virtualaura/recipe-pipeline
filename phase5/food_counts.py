"""How often each food is written on its own: every single-food line of the Cat1–2 corpus through
`phase5.ingredient_lines.extract`, counted by occurrence. Written to `state/phase5.db` table `food_count`
(food lower case, n). Used to decide two-food lines ("corn or peanut oil" = corn oil or peanut oil:
"corn oil" is written alone 639 times; "butter or olive oil" stays butter or olive oil: "butter oil" 43 times
against 113,206 for "olive oil").

  venv/bin/python -m phase5.food_counts LINES.tsv
"""
import csv
import sqlite3
import sys
from collections import Counter

from phase5.lines import load_phrases
from phase5.common import ROOT

DB = ROOT / "state" / "phase5.db"


def build(src: str) -> int:
    from phase5.ingredient_lines import extract
    known = load_phrases()
    seen = Counter(t for _, _, _, t in csv.reader(open(src, newline=""), delimiter="\t"))
    n = Counter()
    for text, occ in seen.items():
        r = extract(text, None, known, counts={})
        if r["word"] and not r["foods"]:
            n[r["word"].lower()] += occ
    con = sqlite3.connect(DB)
    con.execute("DROP TABLE IF EXISTS food_count")
    con.execute("CREATE TABLE food_count (food TEXT PRIMARY KEY, n INTEGER NOT NULL)")
    con.executemany("INSERT INTO food_count VALUES (?, ?)", n.items())
    con.commit()
    return len(n)


_COUNTS: dict[str, int] | None = None


def counts() -> dict[str, int]:
    """food (lower case) -> times written alone; empty when the table is not built."""
    global _COUNTS
    if _COUNTS is None:
        try:
            con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            _COUNTS = dict(con.execute("SELECT food, n FROM food_count"))
        except sqlite3.Error:
            _COUNTS = {}
    return _COUNTS


if __name__ == "__main__":
    print(build(sys.argv[1]), "foods")
