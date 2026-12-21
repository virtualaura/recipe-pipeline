"""manifest.py OLD_REPO : every tracked file of this repository that comes from the old one: same, changed (lines), or new here."""
import csv, difflib, hashlib, subprocess, sys
from collections import Counter
from pathlib import Path
R, O = Path(__file__).resolve().parents[1], Path(sys.argv[1])
old = {l.split("\t")[1]: l.split()[2] for l in subprocess.run(["git", "ls-tree", "-r", "HEAD"], cwd=O, capture_output=True, text=True).stdout.splitlines()}
rows, n = [], Counter()
for f in subprocess.run(["git", "ls-files"], cwd=R, capture_output=True, text=True).stdout.splitlines():
    if not (R / f).is_file(): continue
    b = (R / f).read_bytes(); sha = hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()
    k, ch = ("new here", "") if f not in old else ("same", 0) if old[f] == sha else ("changed", "")
    if k == "changed" and f.endswith((".py", ".sh", ".toml", ".json")):
        a = subprocess.run(["git", "show", f"HEAD:{f}"], cwd=O, capture_output=True, text=True).stdout
        ch = sum(l[0] in "+-" and l[:3] not in ("+++", "---") for l in difflib.unified_diff(a.splitlines(), b.decode().splitlines(), lineterm="", n=0))
    rows.append([f, k, ch, sha]); n[k] += 1
csv.writer(open(R / "docs/port/manifest.csv", "w", newline="")).writerows([["file", "against old HEAD", "lines added or removed", "git blob"], *rows])
print(dict(n)); [print(r[:3]) for r in rows if r[1] == "changed"]
