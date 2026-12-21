"""missing_files.py OLD_REPO : paths written in the used code that exist in the old repository but not here. Writes docs/port/missing-files.csv."""
import csv, re, sys
from collections import defaultdict
from pathlib import Path
R, O = Path(__file__).resolve().parents[1], Path(sys.argv[1]); hit = defaultdict(set)
for r in csv.DictReader(open(R / "docs/port/used-files.csv")):
    if r["used"] != "1": continue
    s = (R / r["file"]).read_text(errors="replace")
    s = re.sub(r"""["']\s*/\s*f?["']""", "/", s)                       # ROOT / "state" / "x.db" -> state/x.db
    for p in re.findall(r"(?:state|input|reports|output|secrets|recipe-language|ingredient-cleanup|is-raw[\w-]*|backlog-issues|phase\d|learnings|tasks|supabase|tools|docs|html)/[\w./ -]+", s):
        p = p.strip(" ./")
        if (O / p).exists() and not (R / p).exists(): hit[p].add(r["file"])
    for p in re.findall(r"""ROOT\s*/\s*f?["']([\w.-]+\.\w+)["']""", (R / r["file"]).read_text(errors="replace")):   # top-level files
        if (O / p).exists() and not (R / p).exists(): hit[p].add(r["file"])
rows = sorted((p, "folder" if (O / p).is_dir() else (O / p).stat().st_size, "; ".join(sorted(f))) for p, f in hit.items())
csv.writer(open(R / "docs/port/missing-files.csv", "w", newline="")).writerows([("path", "bytes", "named in"), *rows])
[print(*r, sep=" | ") for r in rows]
