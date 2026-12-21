"""One-time: state/recipes.db holds 5.4 GB; the live code reads only its approved food lists. Writes state/recipes-slim.db with those tables.
    venv/bin/python -I tools/slim_recipes_db.py"""
import sqlite3
from pathlib import Path
S = Path(__file__).resolve().parents[1] / "state"
con = sqlite3.connect(S / "recipes-slim.db", uri=True)
con.execute("ATTACH ? AS o", (f"file:{S / 'recipes.db'}?mode=ro",))
for (t, sql) in con.execute("SELECT name, sql FROM o.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
    n = con.execute(f"SELECT max(rowid) FROM o.{t}").fetchone()[0]
    keep = t in ("ingredients", "recipe_ingredients", "recipe_ingredient_map", "line_drops", "phrase_memory")
    if keep:
        con.execute(sql)
        con.execute(f"INSERT INTO main.{t} SELECT * FROM o.{t}")
    print(t, n, "kept" if keep else "left out")
con.commit()
print((S / "recipes-slim.db").stat().st_size // 1024, "KB")
