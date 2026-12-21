"""Template texts that compile as a regex in only one Python version. Run with both; prints template, text."""
import json, re, sys, warnings
from pathlib import Path
warnings.simplefilter("ignore")
R = Path(__file__).resolve().parents[1] / "phase4/cc-templates"
def texts(o):
    if isinstance(o, dict):
        for v in o.values(): yield from texts(v)
    elif isinstance(o, list):
        for v in o: yield from texts(v)
    elif isinstance(o, str): yield o
for f in sorted(R.glob("*emplates/*.json")) + sorted(R.glob("pilot2/templates/*.json")):
    for s in set(texts(json.load(open(f)))):
        if not re.search(r"[\\(\[?*+|^$]", s): continue
        try: re.compile(s); ok = 1
        except (re.error, OverflowError): ok = 0
        print(json.dumps([str(f.relative_to(R)), s, ok]))
