"""Line-level detail, stored database (v15) against v0. Read-only on both databases.

    venv/bin/python tools/line_detail.py changed      -> docs/results/changed-values-lines.csv
        every line of docs/results/changed-values.csv: each key that differs, stored value and v0 value
    venv/bin/python tools/line_detail.py notready     -> docs/results/no-longer-ready-lines.csv, no-longer-ready-recipes.csv
        every line of the recipes in docs/results/no-longer-ready.csv, in both versions, with state and heading mark

Lines of one recipe are matched by printed text, in page order (a repeated text is matched to its next copy).
A heading line is one with no_food_reason 'heading' (phase5/line_state_v15.heading_lines, as the push program counts).
"""
import collections
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OLD = "/Users/laura/GitHub-mini2025/recipe-global-database/state/phase5.db"
RES = ROOT / "docs/results"
csv.field_size_limit(sys.maxsize)
ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
DB = {"stored": ro(OLD), "v0": ro(ROOT / "state/phase5.db")}


def recipe(side, url):
    r = DB[side].execute("SELECT recipe_name, domain, ingredients, lines_total, lines_approved, lines_heading "
                         "FROM recipes WHERE url = ?", (url,)).fetchone()
    return (r[0], r[1], json.loads(r[2] or "[]"), r[3:]) if r else (None, None, [], (None,) * 3)


def pair(a, b):
    """Match lines by printed text in order; yields (position stored, line stored, position v0, line v0)."""
    left = collections.defaultdict(collections.deque)
    for i, x in enumerate(a):
        left[x.get("raw")].append(i)
    used = set()
    for j, y in enumerate(b):
        q = left.get(y.get("raw"))
        i = q.popleft() if q else None
        if i is not None:
            used.add(i)
        yield i, a[i] if i is not None else None, j, y
    for i, x in enumerate(a):
        if i not in used:
            yield i, x, None, None


def v(x):
    return "" if x is None else json.dumps(x, ensure_ascii=False) if isinstance(x, (list, dict)) else str(x)


def changed():
    rows = list(csv.DictReader(open(RES / "changed-values.csv", newline="")))
    by = collections.defaultdict(list)
    for r in rows:
        by[r["address"]].append(r)
    out, n = [], 0
    for url, rs in by.items():
        sn, sd, sa, _ = recipe("stored", url)
        vn, vd, va, _ = recipe("v0", url)
        want = collections.Counter(r["printed line"] for r in rs)
        kind = {r["printed line"]: r["change"] for r in rs}
        for i, x, j, y in pair(sa, va):
            if not (x and y) or want[x.get("raw")] <= 0 or x == y:
                continue
            want[x.get("raw")] -= 1
            n += 1
            for k in [k for k in dict.fromkeys([*x, *y]) if x.get(k) != y.get(k)]:
                out.append((url, vd or sd, vn or sn, i, x.get("raw"), kind.get(x.get("raw"), ""), k, v(x.get(k)), v(y.get(k))))
    with open(RES / "changed-values-lines.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("address", "site", "recipe name", "line position", "printed line", "change (changed-values.csv)",
                    "key", "stored value", "v0 value"))
        w.writerows(out)
    print(f"{len(rows)} lines asked, {n} found, {len(out)} changed keys")


def notready():
    from phase5.line_heading import is_heading
    rows = list(csv.DictReader(open(RES / "no-longer-ready.csv", newline="")))
    lines, recs = [], []
    for r in rows:
        url = r["url"]
        sn, sd, sa, sc = recipe("stored", url)
        vn, vd, va, vc = recipe("v0", url)
        c = collections.Counter()
        bad = []
        for i, x, j, y in pair(sa, va):
            hx = x is not None and x.get("no_food_reason") == "heading"
            hy = y is not None and y.get("no_food_reason") == "heading"
            sx, sy = (x or {}).get("line_state"), (y or {}).get("line_state")
            change = ("only in v0" if x is None else "only in stored" if y is None else
                      "state changed" if sx != sy else "heading mark changed" if hx != hy else
                      "food changed" if x.get("food") != y.get("food") else "same")
            c[change] += 1
            if y is not None and sy != "approved":
                bad.append(f"{y.get('raw')} [{sy}]")
            lines.append((url, vd or sd, vn or sn, r["reason"], change, i if i is not None else "", j if j is not None else "",
                          (x or y).get("raw"), sx or "", sy or "", "yes" if hx else "no" if x else "",
                          "yes" if hy else "no" if y else "", v((x or {}).get("food")), v((y or {}).get("food")),
                          v((y or {}).get("no_food_reason")), "yes" if is_heading((x or y).get("raw") or "") else "no"))
        share = lambda h, t: f"{int(h) / int(t):.2f}" if h is not None and t else ""
        recs.append((url, vd or sd, vn or sn, r["reason"], *sc, share(sc[2], sc[0]), *vc, share(vc[2], vc[0]),
                     c["only in v0"], c["only in stored"], c["state changed"], c["heading mark changed"],
                     " | ".join(bad)))
    with open(RES / "no-longer-ready-lines.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("address", "site", "recipe name", "reason not ready in v0", "line change", "position stored",
                    "position v0", "printed line", "stored line_state", "v0 line_state", "stored heading", "v0 heading",
                    "stored food", "v0 food", "v0 no_food_reason", "is_heading today (phase5/line_heading.py)"))
        w.writerows(lines)
    with open(RES / "no-longer-ready-recipes.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("address", "site", "recipe name", "reason not ready in v0",
                    "stored lines_total", "stored lines_approved", "stored lines_heading", "stored heading share",
                    "v0 lines_total", "v0 lines_approved", "v0 lines_heading", "v0 heading share",
                    "lines only in v0", "lines only in stored", "lines with another state", "lines with another heading mark",
                    "v0 lines not approved [state]"))
        w.writerows(sorted(recs, key=lambda x: (x[3], x[1], x[0])))
    print(f"{len(recs)} recipes, {len(lines)} lines")


if __name__ == "__main__":
    {"changed": changed, "notready": notready}[sys.argv[1]]()
