"""How often the stores agree with cc-templates on the Cat3 fields (P5-O18; proposal 5a.3), for a sample
of domains. For each Cat1–2 page (`cc-templates.db` level `1-2` / `1-2-3`) and each Cat3 field, the
cc-templates value is compared with:
  jsonld   `phase4.db` `page.ld_prep`, `ld_cook`, `ld_total`, `ld_category`, `ld_cuisine`
  srp      `verify.db` `recipe` (Supabase copy)
  rgd      `recipes.db` `recipe` (this project's crawl)
All stores are opened read-only.

Before comparing, times are converted to minutes ("1 hr 5 mins", "PT1H5M", "65" → 65; 0 counts as no
value), and category and cuisine to a set of lower-case items (split on "," and ";", HTML entities
decoded, "-" read as a space). Image alt is compared
as lower-case text.

Outcome per page, field and source:
  agree      both have a value and the values match
  partial    category or cuisine: both lists share at least one item, but are not equal
  differ     both have a value and they do not match
  cc only    cc-templates has a value, the source has none
  source only  the source has a value, cc-templates has none
  neither    no value in either

Writes `reports/phase5/cat3-agreement-<date>.csv` (domain × field × source counts) and
`reports/phase5/cat3-agreement-<date>-examples.csv` (up to 5 `differ` and 5 `source only` pages each).

  venv/bin/python -m phase5.cat3_agreement DOMAIN [DOMAIN ...]
"""
import csv
import datetime
import html
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict

from phase5.common import ROOT, cfg

CC = ROOT / "state" / "cc-templates.db"
P4 = ROOT / "state" / "phase4.db"
RGD = ROOT / "state" / "recipes.db"
VERIFY = ROOT / 'state/legacy-verify.db'
OUT = ROOT / "reports" / "phase5"

TIMES = ("prep_time", "cook_time", "total_time")
LISTS = ("recipe_category", "recipe_cuisine")
# field -> column in each source; None = the source has no such field
SOURCES = {
    "jsonld": {"prep_time": "ld_prep", "cook_time": "ld_cook", "total_time": "ld_total",
               "recipe_category": "ld_category", "recipe_cuisine": "ld_cuisine"},
    "srp": {f: f for f in TIMES + LISTS + ("image_alt",)},
    "rgd": {f: f for f in TIMES + LISTS + ("image_alt",)},
}
FIELDS = TIMES + LISTS + ("image_alt",)


def _ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def _load(v):
    if v is None:
        return None
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def minutes(v):
    v = _load(v)
    if v in (None, "", []):
        return None
    if isinstance(v, list):
        v = v[0] if v else None
        if v is None:
            return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().lower()
    if s.isdigit():
        return int(s)
    m = re.fullmatch(r"p(?:\d+y)?(?:\d+m)?(?:(\d+)d)?(?:t(?:(\d+)h)?(?:(\d+)m)?(?:[\d.]+s)?)?", s)
    if m and any(m.groups()):
        d, h, mi = (int(x or 0) for x in m.groups())
        return d * 1440 + h * 60 + mi or None
    d = re.search(r"(\d+)\s*(?:d|day|days)\b", s)
    h = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)\b", s)
    mi = re.search(r"(\d+)\s*(?:m|min|mins|minute|minutes)\b", s)
    if d or h or mi:
        return (int(d.group(1)) * 1440 if d else 0) + int(float(h.group(1)) * 60 if h else 0) + \
            int(mi.group(1) if mi else 0) or None
    return s


def items(v):
    v = _load(v)
    if v in (None, "", []):
        return None
    if not isinstance(v, list):
        v = re.split(r"[,;]", str(v))
    out = frozenset(html.unescape(str(x)).strip().lower().replace("-", " ") for x in v if str(x).strip())
    return out or None


def norm(field, v):
    if field in TIMES:
        return minutes(v)
    if field in LISTS:
        return items(v)
    v = _load(v)
    return html.unescape(str(v)).strip().lower() or None if v not in (None, "") else None


def outcome(a, b):
    if a is None and b is None:
        return "neither"
    if b is None:
        return "cc only"
    if a is None:
        return "source only"
    if a == b:
        return "agree"
    return "partial" if isinstance(a, frozenset) and isinstance(b, frozenset) and a & b else "differ"


def cc_pages(cc, dom):
    run = cc.execute("SELECT last_run FROM domain WHERE domain = ?", (dom,)).fetchone()
    if not run:
        return {}
    vals = defaultdict(dict)
    for url, field, state, vj in cc.execute(
            "SELECT f.url, f.field, f.state, f.value_json FROM field f JOIN page p "
            "ON p.run_id = f.run_id AND p.url = f.url WHERE f.run_id = ? AND p.level IN ('1-2', '1-2-3') "
            f"AND f.field IN ({','.join('?' * len(FIELDS))})", (run[0], *FIELDS)):
        vals[url][field] = vj if state == "captured" else None
    return vals


def main(domains):
    cc, p4, srp, rgd = _ro(CC), _ro(P4), _ro(VERIFY), _ro(RGD)
    cols = ", ".join(FIELDS)
    counts, examples = Counter(), defaultdict(list)
    for dom in domains:
        for url, cv in cc_pages(cc, dom).items():
            src = {
                "jsonld": p4.execute("SELECT ld_prep, ld_cook, ld_total, ld_category, ld_cuisine FROM page "
                                     "WHERE url = ? ORDER BY store = 'rgd' LIMIT 1", (url,)).fetchone(),
                "srp": srp.execute(f"SELECT {cols} FROM recipe WHERE url = ?", (url,)).fetchone(),
                "rgd": rgd.execute(f"SELECT {cols} FROM recipe WHERE url = ?", (url,)).fetchone(),
            }
            for s, row in src.items():
                if row is None:
                    continue
                names = list(SOURCES[s].values()) if s == "jsonld" else list(FIELDS)
                rv = dict(zip(names, row))
                for f, col in SOURCES[s].items():
                    a, b = norm(f, cv.get(f)), norm(f, rv.get(col))
                    o = outcome(a, b)
                    counts[(dom, f, s, o)] += 1
                    if o in ("partial", "differ", "source only") and len(examples[(dom, f, s, o)]) < 5:
                        examples[(dom, f, s, o)].append((url, cv.get(f), rv.get(col)))
    day = datetime.date.today().strftime("%d%b%Y").upper()
    OUT.mkdir(parents=True, exist_ok=True)
    keys = sorted({k[:3] for k in counts})
    order = ("agree", "partial", "differ", "cc only", "source only", "neither")
    with open(OUT / f"cat3-agreement-{day}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("domain", "field", "source", *order, "pages"))
        for k in keys:
            row = [counts[(*k, o)] for o in order]
            w.writerow((*k, *row, sum(row)))
    with open(OUT / f"cat3-agreement-{day}-examples.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("domain", "field", "source", "outcome", "url", "cc_value", "source_value"))
        for k, rows in sorted(examples.items()):
            for r in rows:
                w.writerow((*k, *r))
    tot = Counter()
    for (d, f, s, o), n in counts.items():
        tot[(f, s, o)] += n
    for f in FIELDS:
        for s in SOURCES:
            if f in SOURCES[s]:
                print(f"{f:16}{s:7}" + "  ".join(f"{o} {tot[(f, s, o)]}" for o in order))


if __name__ == "__main__":
    main(sys.argv[1:])
