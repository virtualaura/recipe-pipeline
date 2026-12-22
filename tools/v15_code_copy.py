"""v15_code_copy.py OLD_REPO DEST : the committed code of recipe-global-database (git HEAD), with only the folder-path edits of
tools/port_paths.py, for comparisons of v15 code and v0 on the same pages. Data folders (state, mirror, input, venv) are links to
this repository, so both read the same databases and saved pages. phase5/foods/compounds-added.txt and templates saved by the
learn loop are not in git there; v15 reads them from disk, so they are copied from the old working folder (as v0 did on 21 Dec)."""
import shutil, subprocess, sys, tarfile, io
from pathlib import Path
R, O, D = Path(__file__).resolve().parents[1], Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(R / "tools"))
import port_paths
CODE = ["common", "crawl", "discovery", "fetch", "ingredient-cleanup/capture-v3", "ingredient-cleanup/CC-shared-cleanup-v14",
        "is-raw-cleanup-16DEC2026", "is-raw-cleanup-24NOV2026", "phase3", "phase4", "phase5", "pipeline", "recipe-language",
        "config.yaml", "all-recipe-words.csv"]
if D.exists():
    sys.exit(f"{D} exists")
D.mkdir(parents=True)
tar = subprocess.run(["git", "archive", "HEAD", "--", *CODE], cwd=O, capture_output=True, check=True).stdout
t = tarfile.open(fileobj=io.BytesIO(tar))
keep = [m for m in t.getmembers() if not ("/run-" in m.name or m.name.endswith((".jsonl", ".db")))]
t.extractall(D, members=keep, filter="data")
shutil.copy2(O / "phase5/foods/compounds-added.txt", D / "phase5/foods/compounds-added.txt")
# templates saved by the learn loop but never committed there (2 on 22 Dec); v15 reads them from disk
loose = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "phase4/cc-templates/templates"], cwd=O, capture_output=True, text=True).stdout.split()
for f in loose:
    shutil.copy2(O / f, D / f)
for rel, a, b in port_paths.EDITS:
    p = D / rel
    s = p.read_text()
    assert s.count(a) == 1, (rel, a, s.count(a))
    p.write_text(s.replace(a, b))
for name in ("state", "mirror", "input", "venv", "reports", "tools"):
    (D / name).symlink_to(R / name)
print(len(keep), "files from", O, "HEAD", subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=O, capture_output=True, text=True).stdout.strip(),
      f"+ compounds-added.txt + {len(loose)} templates not in git;", len(port_paths.EDITS), "path edits;", D)
