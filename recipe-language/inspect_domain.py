"""Every recipe of the named domains with its verdict, language and basis (recipe_language_id.assess), for
checking a domain verdict by reading its recipes. Python, read-only.
Usage: venv/bin/python -I recipe-language/inspect_domain.py OUT_CSV DOMAIN [DOMAIN ...]"""
import csv
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recipe_language_id as R  # noqa: E402

out, doms = sys.argv[1], sys.argv[2:]
lex, ft = R.Lexicon(), R.FastText()
p5 = sqlite3.connect(f"file:{R.PHASE5}?mode=ro", uri=True)
p4 = sqlite3.connect(f"file:{R.PHASE4}?mode=ro&immutable=1", uri=True)
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["domain", "url", "stored language", "verdict", "assessed language", "basis", "evidence words",
                "recipe name", "line_1", "line_2", "line_3"])
    for d in doms:
        for url, name, raw, stored in p5.execute("select url, recipe_name, ingredients, coalesce(language, '') "
                                                 "from recipes where domain = ?", (d,)):
            lines = R.ingredient_lines(raw)
            row = p4.execute("select ld_instructions from page where url = ? and ld_instructions is not null "
                             "limit 1", (url,)).fetchone()
            method = row[0][:4000] if row and isinstance(row[0], str) else None
            r = R.assess(name, lines, method, stored, lex, ft)
            ln = ([x for x in lines if x.strip()] + ["", "", ""])[:3]
            w.writerow([d, url, stored, r["verdict"], r["language"], r["basis"], r["evidence"], name or ""] + ln)
print("written", out)
