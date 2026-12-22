"""Also writes cut-amounts-lines.csv next to OUT: every cut line with the full line of the page.
Recipes whose stored lines lost the printed amount: the hidden recipe data of the page (phase4.db ld_ingredients) has the line with
its amount, the stored line is the same text without it (`1/3 cup whole milk` on the page, `/3 cup whole milk` stored). Read-only.
Only recipes whose page carries hidden lines can be checked; the output says how many those are.
    venv/bin/python tools/cut_amounts.py OUT.csv [--parts 7]"""
import argparse, collections, csv, html, json, re, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
NUM = r"[\d½¼¾⅓⅔⅛⅜⅝⅞⅕⅖⅗⅘⅙⅚⅐⅑⅒⁄/.,\-–—~]|to|or|x|about"
UNIT = r"cups?|tablespoons?|teaspoons?|tbsps?|tsps?|tbs|pounds?|ounces?|oz|lbs?|g|grams?|kg|ml|l|cloves?|sticks?|pinch|c|t"
CUT = re.compile(rf"^(?=.*[\d½¼¾⅓⅔⅛⅜⅝⅞⅕⅖⅗⅘⅙⅚])(?!\d+[.)]$)(?:{NUM})+$")
CUT_UNIT = re.compile(rf"^(?=.*[\d½¼¾⅓⅔⅛⅜⅝⅞⅕⅖⅗⅘⅙⅚])(?:{NUM})+(?:{UNIT})\.?$")
H = ["recipes", "recipes with hidden lines", "recipes with a cut amount", "of these ready to push", "recipes with 3 or more cut amounts",
     "lines with a cut amount", "lines without amount and unit", "recipes without amount and unit in 3 or more lines", "of those ready to push"]


def flat(s):
    return re.sub(r"\s+", "", html.unescape(html.unescape(s or ""))).lower()


def part(job):
    lo, hi, ready = job
    p5, p4 = (sqlite3.connect(f"file:{ROOT}/state/{n}.db?mode=ro", uri=True) for n in ("phase5", "phase4"))
    n, ex, cuts = collections.defaultdict(collections.Counter), {}, []
    for i, dom, url, ing in p5.execute("SELECT id, domain, url, ingredients FROM recipes WHERE language = 'en' AND rowid BETWEEN ? AND ?", (lo, hi)):
        k = n[dom]; k[H[0]] += 1
        r = p4.execute("SELECT ld_ingredients FROM page WHERE url = ? AND ld_ingredients IS NOT NULL", (url,)).fetchone()
        try:
            hidden = [flat(x) for x in json.loads(r[0]) if isinstance(x, str)] if r else []
        except (ValueError, TypeError):
            hidden = []
        if not hidden:
            continue
        k[H[1]] += 1
        whole, cut, unit = set(hidden), 0, 0
        for line in json.loads(ing or "[]"):
            raw = flat(line.get("raw"))
            if len(raw) < 4 or raw in whole:
                continue
            front = [h[:-len(raw)] for h in hidden if h.endswith(raw)]
            if any(CUT.match(f) for f in front):
                cut += 1; ex.setdefault(dom, (url, line["raw"]))
                full = next((x for x in json.loads(r[0]) if isinstance(x, str) and flat(x).endswith(raw) and CUT.match(flat(x)[:-len(raw)])), "")
                cuts.append((dom, url, "yes" if i in ready else "no", line["raw"], html.unescape(full)))
            elif any(CUT_UNIT.match(f) for f in front):
                unit += 1
        k[H[2]] += cut > 0; k[H[3]] += cut > 0 and i in ready; k[H[4]] += cut > 2; k[H[5]] += cut
        k[H[6]] += unit; k[H[7]] += unit > 2; k[H[8]] += unit > 2 and i in ready
    return dict(n), ex, cuts


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--parts", type=int, default=7); a = a.parse_args()
    from phase5 import push_supabase as p
    db = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
    ready = {r[0] if isinstance(r, (tuple, list)) else r for v in p.ready(db, "none")[0].values() for r in v}
    top = db.execute("SELECT max(rowid) FROM recipes").fetchone()[0]; step = top // (a.parts * 4) + 1
    print(len(ready), "ready to push", flush=True)
    n, ex, cuts = collections.defaultdict(collections.Counter), {}, []
    with ProcessPoolExecutor(a.parts) as pool:
        for m, e, c in pool.map(part, [(x, x + step - 1, ready) for x in range(1, top + 1, step)]):
            for d, k in m.items(): n[d] += k
            ex.update({d: v for d, v in e.items() if d not in ex}); cuts += c
    rows = sorted(((d, k) for d, k in n.items() if k[H[2]] or k[H[6]]), key=lambda x: -(x[1][H[2]] + x[1][H[7]]))
    with open(a.out, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["site", *H, "example address", "example line"])
        w.writerow(["ALL", *(sum(k[h] for k in n.values()) for h in H), "", ""])
        w.writerows([d, *(k[h] for h in H), *ex.get(d, ("", ""))] for d, k in rows)
    with open(Path(a.out).with_name("cut-amounts-lines.csv"), "w", newline="") as fh:
        csv.writer(fh).writerows([("site", "url", "ready to push", "stored line", "line in the page's hidden recipe data"), *sorted(cuts)])
    for h in H: print(h, sum(k[h] for k in n.values()))
    for d, k in rows[:30]: print(d, [k[h] for h in H], ex.get(d))
