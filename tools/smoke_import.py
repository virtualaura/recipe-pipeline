"""Loads every module of this repository, one process per module, and prints the ones that fail."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = ("venv", "state", "input", "mirror", "work", "reports", "tools")
files = [p for p in sorted(ROOT.rglob("*.py")) if p.relative_to(ROOT).parts[0] not in SKIP and "tests" not in p.parts
         and not p.name.startswith("test_") and p.name != "__main__.py"]


def load(p):
    code = f"import sys,runpy; sys.path[:0]=[{str(ROOT)!r},{str(p.parent)!r},{str(ROOT / 'phase4/cc-templates')!r}]; runpy.run_path({str(p)!r}, run_name='smoke')"
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=100)
    return p.relative_to(ROOT), r.returncode, (r.stderr.strip().splitlines() or [""])[-1]


with ThreadPoolExecutor(8) as ex:
    out = list(ex.map(load, files))
bad = [x for x in out if x[1]]
print(len(out), "modules,", len(bad), "fail")
for x in bad:
    print(*x)
