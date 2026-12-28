"""How many site templates take a value from the page's JSON-LD, per field. Reads the template files only.

    venv/bin/python tools/template_jsonld_use.py      -> docs/flow-map/template-jsonld-use.csv
"""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/flow-map/template-jsonld-use.csv"


def uses(template):
    """{field: True when JSON-LD is its first place, else False} for the fields with a JSON-LD place; ingredients: the fallback option."""
    out = {}
    for name, spec in (template.get("fields") or {}).items():
        places = [str(c).startswith("ld:") for c in (spec or {}).get("css") or []]
        if any(places):
            out[name] = places[0]
    if (template.get("ingredients") or {}).get("ld_fallback"):
        out["ingredients (only when no line was found)"] = False
    return out


def main(folder=ROOT / "phase4/cc-templates/templates", out=OUT):
    found = [uses(json.loads(p.read_text())) for p in sorted(Path(folder).glob("*.json"))]
    total, first = Counter(k for u in found for k in u), Counter(k for u in found for k, v in u.items() if v)
    rows = [("all templates", len(found), ""), ("any field", sum(map(bool, found)), sum(any(u.values()) for u in found))]
    rows += [(k, n, first[k]) for k, n in total.most_common()]
    with open(out, "w", newline="") as fh:
        csv.writer(fh).writerows([("field", "templates that may use JSON-LD", "of these, JSON-LD is the first place"), *rows])
    return rows


if __name__ == "__main__":
    for r in main():
        print(*r, sep=", ")
