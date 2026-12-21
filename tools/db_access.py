"""db_access.py : for each database in state/, its tables and the used code files that name the table in SQL, split in readers and writers.
Text match on SQL statements of the files in docs/port/used-files.csv that also name the database. Writes docs/port/db-access.csv."""
import csv, re, sqlite3
from pathlib import Path
R = Path(__file__).resolve().parents[1]
used = [r["file"] for r in csv.DictReader(open(R / "docs/port/used-files.csv")) if r["used"] == "1"]
text = {f: (R / f).read_text(errors="replace") for f in used}
alias = {"crawl-new": r"crawl-new\.db|init_crawl|db\.connect|conn\b", "pages-new": r"pages-new\.db|PAGES_NEW", "phase4": r"phase4\.db|PHASE4|markup_census|connect\(\)", "cc-templates": r"cc-templates\.db|DB\b",
         "phase5": r"phase5\.db|PHASE5|\bDB\b", "recipes": r"recipes\.db|recipes_db", "legacy-join": r"legacy-join|JOIN|join_db", "legacy-verify": r"legacy-verify|VERIFY", "legacy-hygiene": r"legacy-hygiene|HYGIENE", "seed-bar": r"seed-bar"}
rows = []
for d, pat in alias.items():
    p = R / f"state/{d}.db"
    if not p.exists(): print("absent", d); continue
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY 1").fetchall():
        rd, wr = [], []
        for f, s in text.items():
            if not re.search(pat, s): continue
            if re.search(rf"(?i)\b(insert\s+(or\s+\w+\s+)?into|update|delete\s+from|alter\s+table|drop\s+table(\s+if\s+exists)?|create\s+table(\s+if\s+not\s+exists)?)\s+(\w+\.)?{re.escape(t)}\b", s): wr.append(f)
            if re.search(rf"(?i)\b(from|join)\s+(\w+\.)?{re.escape(t)}\b", s): rd.append(f)
        rows.append([d, t, len(rd), len(wr), "; ".join(rd), "; ".join(wr)])
csv.writer(open(R / "docs/port/db-access.csv", "w", newline="")).writerows([["database", "table", "files that read", "files that write", "readers", "writers"], *rows])
for r in rows: print(r[0], r[1], "R", r[2], "W", r[3], "|", r[5][:200])
