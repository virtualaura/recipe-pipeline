"""bring_pages.py OLD_MIRROR --urls FILE | --domains D ... : clone the saved pages of these addresses into mirror/ (APFS clone, no extra space)."""
import argparse
import os
import sqlite3
import subprocess
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
a = argparse.ArgumentParser()
a.add_argument("old", type=Path)
g = a.add_mutually_exclusive_group(required=True)
g.add_argument("--urls"); g.add_argument("--domains", nargs="+")
a = a.parse_args()
t = time.time()
con = sqlite3.connect(f"file:{ROOT / 'state/phase4.db'}?mode=ro", uri=True)
if a.urls:
    paths = {p for u in Path(a.urls).read_text().split("\n") if u for (p,) in con.execute("SELECT object_path FROM page WHERE url = ?", (u,)) if p}
else:
    paths = {p for d in a.domains for (p,) in con.execute("SELECT object_path FROM page WHERE domain IN (?,?) AND missing = 0", (d, "www." + d)) if p}
by, gone = defaultdict(list), 0
for p in paths:
    if (ROOT / "mirror" / p).exists():
        continue
    if not (a.old / p).exists():
        gone += 1
        continue
    by[os.path.dirname(p)].append(str(a.old / p))
for d, files in by.items():
    (ROOT / "mirror" / d).mkdir(parents=True, exist_ok=True)
    for i in range(0, len(files), 400):
        subprocess.run(["cp", "-cp", *files[i:i + 400], str(ROOT / "mirror" / d)], check=True)
print(f"{len(paths)} pages, {sum(map(len, by.values()))} cloned, {gone} not in the old mirror, {time.time() - t:.0f}s")
