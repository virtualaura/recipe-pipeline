"""non_latin_values.py V15_PHASE5_DB : what removing non-Latin letters before the push (phase5.push_supabase.strip) does, per recipe.
Read-only. Writes three files in docs/results/:
  non-latin-held-v15.csv, non-latin-held-v0.csv : recipes the push test holds because the name, an ingredient line or a food is empty
      after the strip, with the value before and after;
  non-latin-stripped-values.csv : every value of a recipe that is ready in v0 which the strip changes (name, printed line, food,
      picture link, address), before and after. The address and picture link rows are also in links-changed-by-push.csv."""
import csv, json, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))
from phase5 import push_supabase as p
ro = lambda f: sqlite3.connect(f"file:{f}?mode=ro", uri=True)

def held(db):
    c = ro(db); _, h = p.ready(c, "none")
    out = []
    for dom, url, *_, why in h:
        if not why.startswith("non-Latin"):
            continue
        name, ing = c.execute("SELECT recipe_name, ingredients FROM recipes WHERE url=?", (url,)).fetchone()
        if "recipe_name" in why:
            out.append((url, why, "recipe_name", name, p.strip(name or "")))
        for e in json.loads(ing or "[]"):
            s = p.strip(e)
            foods = [f.get("food") for f in e["foods"]] if e.get("foods") else [e.get("food")] if e.get("food") is not None else []
            sf = [f.get("food") for f in s["foods"]] if s.get("foods") else [s.get("food")] if s.get("food") is not None else []
            if "ingredient" in why and (not s.get("raw") or any(not f for f in sf)):
                out.append((url, why, "ingredient line" if not s.get("raw") else "food", e.get("raw") if not s.get("raw") else " + ".join(map(str, foods)),
                            s.get("raw") if not s.get("raw") else " + ".join(map(str, sf))))
    return out

def changed(job):
    lo, hi, ready = job
    c, out = ro(R / "state/phase5.db"), []
    for i, url, name, ing, img in c.execute("SELECT id, url, recipe_name, ingredients, image_url FROM recipes WHERE rowid BETWEEN ? AND ?", (lo, hi)):
        if i not in ready:
            continue
        for field, v in (("address", url), ("recipe_name", name), ("picture link", img)):
            if v and p.strip(v) != v:
                out.append((url, field, v, p.strip(v)))
        for e in json.loads(ing or "[]"):
            if e.get("raw") and p.strip(e["raw"]) != e["raw"]:
                out.append((url, "printed line", e["raw"], p.strip(e["raw"])))
            for f in (e.get("foods") or [e]):
                if f.get("food") and p.strip(f["food"]) != f["food"]:
                    out.append((url, "food", f["food"], p.strip(f["food"])))
    return out

if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool:
        f15, f0 = pool.submit(held, sys.argv[1]), pool.submit(held, R / "state/phase5.db")
        ready = {r for v in p.ready(ro(R / "state/phase5.db"), "none")[0].values() for r in v}
        top = ro(R / "state/phase5.db").execute("SELECT max(rowid) FROM recipes").fetchone()[0]; step = top // 24 + 1
        rows = [r for part in pool.map(changed, [(x, x + step - 1, ready) for x in range(1, top + 1, step)]) for r in part]
        h15, h0 = f15.result(), f0.result()
    head = ("url", "reason the push test gives", "part", "before the strip", "after the strip")
    for name, h in (("non-latin-held-v15.csv", h15), ("non-latin-held-v0.csv", h0)):
        csv.writer(open(R / "docs/results" / name, "w", newline="")).writerows([head, *h])
        print(name, len({r[0] for r in h}), "recipes,", len(h), "rows")
    csv.writer(open(R / "docs/results/non-latin-stripped-values.csv", "w", newline="")).writerows([("url", "value", "before the strip", "after the strip"), *rows])
    import collections
    print("ready recipes changed:", len({r[0] for r in rows}), dict(collections.Counter(r[1] for r in rows)))
