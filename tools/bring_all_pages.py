"""One-time: clone the saved page of every address in the push list, pushable or not into mirror/ (APFS clones). bring_all_pages.py OLD_MIRROR"""
import csv, os, sqlite3, subprocess, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT, old, t = Path(__file__).resolve().parents[1], Path(sys.argv[1]), time.time()
want = {r["url"] for r in csv.DictReader(open(ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv"))}
con = sqlite3.connect(f"file:{ROOT / 'state/phase4.db'}?mode=ro", uri=True)
by = defaultdict(list)
for u, p in con.execute("SELECT url, object_path FROM page WHERE missing = 0"):
    if u in want and p:
        by[os.path.dirname(p)].append(os.path.basename(p))
print(f"{sum(map(len, by.values()))} files in {len(by)} folders, {time.time() - t:.0f}s", flush=True)
done = [0, 0]
def folder(item):
    d, names = item
    have = set(os.listdir(ROOT / "mirror" / d)) if (ROOT / "mirror" / d).exists() else set()
    src = set(os.listdir(old / d)) if (old / d).exists() else set()
    todo = [n for n in set(names) - have if n in src]
    (ROOT / "mirror" / d).mkdir(parents=True, exist_ok=True)
    for i in range(0, len(todo), 500):
        subprocess.run(["cp", "-cp", *[str(old / d / n) for n in todo[i:i + 500]], str(ROOT / "mirror" / d)], check=True)
    done[0] += len(todo); done[1] += len(set(names) - src)
    if done[0] % 50000 < len(todo): print(f"{done[0]} cloned, {done[1]} not in the old mirror, {time.time() - t:.0f}s", flush=True)
with ThreadPoolExecutor(6) as ex: list(ex.map(folder, sorted(by.items(), key=lambda x: -len(x[1]))))
print(f"done: {done[0]} cloned, {done[1]} not in the old mirror, {time.time() - t:.0f}s")
