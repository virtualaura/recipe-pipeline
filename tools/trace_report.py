"""Paths a traced run looked for that are missing here: python3 tools/trace_report.py TRACE_DIR. First the ones the old repository has."""
import sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; O = R.parent / "recipe-global-database"
p = sorted({l for f in Path(sys.argv[1]).glob("*.txt") for l in f.read_text().splitlines()})
inside = [x for x in p if x.startswith(f"{R}/")]
have = [x for x in inside if (O / Path(x).relative_to(R)).exists()]
print(len(p), "missing or outside paths looked for")
print("PRESENT IN THE OLD REPOSITORY:", *([str(Path(x).relative_to(R)) for x in have] or ["none"]), sep="\n  ")
print("OUTSIDE THIS REPOSITORY:", *([x for x in p if x not in inside] or ["none"]), sep="\n  ")
if "-v" in sys.argv: print("ELSE:", *[str(Path(x).relative_to(R)) for x in inside if x not in have], sep="\n  ")
