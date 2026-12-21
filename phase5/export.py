"""B24 export: `state/phase5.db` `recipes` and `recipe_processing` -> load files for Postgres (C.7 step 2).

One CSV per table, two columns: `n` (row number) and `rec` (the row as one JSON object, typed for
`jsonb_populate_record` against `phase5/sql/03-create-new-tables.sql`: integers, booleans, lists and JSON as JSON).
Loaded by B22 `phase5/import_test.py` into a staging table, then inserted row by row.

    venv/bin/python -m phase5.export OUT_DIR DOMAIN [DOMAIN ...]
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

from phase5.loader import JSON_COLS, OUT, PROCESSING, RECIPES, SAMPLE

# Line counts and their time, written by Stage 7 (phase5/ingredient_json_write.py). PO 26 Nov: the counts are kept;
# accepted_share and has_rejected are dropped (no longer carried). JSON spec §4.
COUNT_COLS = ["lines_total", "lines_approved", "lines_unknown", "lines_reject", "valued_at"]

INT = {"servings_min", "servings_max", "prep_time", "cook_time", "additional_time", "total_time",
       "total_time_calculated", "url_http_code", "lines_total", "lines_approved", "lines_unknown", "lines_reject"}
BOOL = {"is_raw", "global_avoid"}
FLOAT = set()
# Not exported, so the Supabase default '[]' applies. Hosted `global_avoid` is a jsonb list written by labelling; the
# loader's local False would arrive as the jsonb value false, and labelling/apply_global_avoids.py stops on a non-list.
NOT_EXPORTED = {"global_avoid"}


def typed(c, v):
    if v is None:
        return None
    if c in JSON_COLS:
        return json.loads(v)
    if c in INT:
        return int(v)
    if c in FLOAT:
        return float(v)
    if c in BOOL:
        return bool(int(v)) if str(v) in ("0", "1") else str(v).lower() == "true"
    return v


def main(out_dir, domains, ids=None):
    """Export the rows of `domains`, or, when `ids` is given, only those recipe ids (and their processing rows)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f"file:{OUT}?mode=ro", uri=True)
    if ids is not None:
        where, args = "r.id IN (SELECT value FROM json_each(?))", [json.dumps(sorted(ids))]
    else:
        where, args = f"r.domain IN ({','.join('?' * len(domains))})", list(domains)
    counts = {}
    have = {r[1] for r in db.execute("PRAGMA table_info(recipes)")}
    rcols = [c for c in RECIPES if c not in NOT_EXPORTED] + [c for c in COUNT_COLS if c in have]   # the line counts, where the table has them
    for table, cols, sql in (
            ("recipes", rcols, f"SELECT {', '.join('r.' + c for c in rcols)} FROM recipes r WHERE {where} ORDER BY r.domain, r.url"),
            ("recipe_processing", PROCESSING,
             f"SELECT {', '.join('p.' + c for c in PROCESSING)} FROM recipe_processing p JOIN recipes r ON r.id = p.recipe_id "
             f"WHERE {where} ORDER BY r.domain, r.url")):
        with open(out / f"{table}.stage.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["n", "rec"])
            n = 0
            for n, row in enumerate(db.execute(sql, args), 1):
                w.writerow([n, json.dumps({c: typed(c, v) for c, v in zip(cols, row)}, ensure_ascii=False)])
        counts[table] = n
    print(json.dumps(counts))
    return counts


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or SAMPLE)
