"""open_points_lines.py : per-case files for the open points of the pipeline review (Claude-PIPELINE-OPTIONS-REVIEW-v3), over all
recipes of state/phase5.db; "ready" is the push program's own test (phase5.push_supabase.ready). Read-only. Writes in docs/results/:
  serving-endings.csv        lines that end with `for garnish`, `to garnish`, `for serving` or `to serve`: how they are stored
  serving-endings-lines.csv  the printed lines stored as required, up to 3 example recipes each (decision 3)
  unread-amounts.csv         lines that start with a number and store no amount (no quantity, no amounts, no second amount), by printed form (decision 5, #639)
  unread-amounts-lines.csv   the printed lines, up to 3 example recipes each
  no-amount-food-lines.csv   lines stored as heading (no amount) that name cooking spray, oil, sugar, flour, salt or pepper (decision 2, #625)
  epicurious-authors.csv     epicurious.com recipes with four or more authors
  hindustantimes.csv         every hindustantimes.com recipe: inside the PO rule of 11 Dec (/lifestyle/recipe/) or not, ready or not
Line files: one row per printed line (spaces and capitals as printed, compared case-blind); lines found in one recipe only are
counted in the summary files but left out of the line files."""
import collections, csv, json, re, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))
ro = lambda: sqlite3.connect(f"file:{R}/state/phase5.db?mode=ro", uri=True)
END = re.compile(r"[\s,;:(\-–—]*\b(for garnish|to garnish|for serving|to serve)\b[\s).,;:!*]*(\(optional\))?\s*$", re.I)
MORE = re.compile(r"\b(plus|and) (more|extra|additional)\b", re.I)
NUM = re.compile(r"^\s*[\d½¼¾⅓⅔⅛⅜⅝⅞.]")
FORMS = [("number and fraction (1 and 1/2)", re.compile(r"^\s*\d+\s+and\s+\d+\s*/\s*\d+")),
         ("starts with a dot (.5)", re.compile(r"^\s*\.\d")),
         ("heaping / scant / level", re.compile(r"^\s*[\d½¼¾⅓⅔/ ]+\s*(heaping|heaped|scant|level|rounded)\b", re.I)),
         ("number joined to a word (2x, 3tbsp)", re.compile(r"^\s*\d+[a-zA-Z]")),
         ("range or alternative (2-3, 2 or 3)", re.compile(r"^\s*[\d½¼¾⅓⅔/.]+\s*(-|–|to|or)\s*[\d½¼¾⅓⅔/.]+"))]
FOOD = [("cooking spray", r"\bcooking spray\b|\bnon-?stick spray\b|\blow[- ]calorie spray\b"), ("oil", r"\boil\b"),
        ("sugar", r"\bsugar\b"), ("flour", r"\bflour\b"), ("salt", r"\bsalt\b"), ("pepper", r"\bpepper\b")]
FOOD = [(k, re.compile(v, re.I)) for k, v in FOOD]
key = lambda s: " ".join((s or "").lower().split())

def part(job):
    lo, hi = job
    out = {"end": [], "num": [], "food": [], "auth": [], "ht": []}
    for i, url, dom, lang, ing, auth in ro().execute("SELECT id, url, domain, language, ingredients, author_name FROM recipes WHERE rowid BETWEEN ? AND ?", (lo, hi)):
        if dom.endswith("hindustantimes.com"):
            out["ht"].append((i, url))
        if lang != "en":
            continue
        if dom == "epicurious.com" and auth:
            try: a = json.loads(auth)
            except ValueError: a = [auth]
            if isinstance(a, list) and len(a) >= 4:
                out["auth"].append((i, url, len(a), " | ".join(map(str, a))))
        for e in json.loads(ing or "[]"):
            raw = e.get("raw") or ""
            stored = "heading" if e.get("no_food_reason") == "heading" else "optional" if e.get("optional") else "required"
            m = END.search(raw)
            if m:
                out["end"].append((i, url, raw, m.group(1).lower(), stored, bool(MORE.search(raw))))
            if NUM.match(raw) and not e.get("quantity") and not e.get("amounts") and not e.get("alt_quantity") and stored != "heading":
                form = next((k for k, rx in FORMS if rx.search(raw)), "other")
                out["num"].append((i, url, raw, form))
            if stored == "heading":
                for k, rx in FOOD:
                    if rx.search(raw):
                        out["food"].append((i, url, raw, k)); break
    return out

def lines_file(name, rows, cols):
    """rows: (id, url, raw, *group): one output row per printed line and group, with recipes and up to 3 example addresses."""
    by = collections.defaultdict(lambda: [None, set(), []])
    for i, url, raw, *g in rows:
        b = by[(key(raw), *g)]
        b[0] = b[0] or raw; b[1].add(i)
        if len(b[2]) < 3 and url not in b[2]: b[2].append(url)
    out = sorted(((b[0], *k[1:], len(b[1]), *(b[2] + ["", "", ""])[:3]) for k, b in by.items() if len(b[1]) > 1), key=lambda r: -r[len(cols) - 4])
    with open(R / f"docs/results/{name}", "w", newline="") as fh:
        csv.writer(fh).writerows([cols, *out])
    return len(out)

if __name__ == "__main__":
    from phase5 import push_supabase as p
    top = ro().execute("SELECT max(rowid) FROM recipes").fetchone()[0]; step = top // 48 + 1
    got = collections.defaultdict(list)
    with ProcessPoolExecutor(8) as pool:
        for o in pool.map(part, [(x, x + step - 1) for x in range(1, top + 1, step)]):
            for k, v in o.items(): got[k] += v
    ready = {r for v in p.ready(ro(), "none")[0].values() for r in v}
    R_ = lambda rows: [r for r in rows if r[0] in ready]
    # 1. endings
    s = collections.defaultdict(lambda: [0, set(), 0, set()])
    for i, url, raw, end, stored, more in got["end"]:
        b = s[(end, stored, "yes" if more else "no")]; b[0] += 1; b[1].add(i)
        if i in ready: b[2] += 1; b[3].add(i)
    with open(R / "docs/results/serving-endings.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("ending", "stored as", "plus more / and more in the line", "lines", "recipes", "lines in ready recipes", "ready recipes"),
                                  *sorted((*k, b[0], len(b[1]), b[2], len(b[3])) for k, b in s.items())])
    n1 = lines_file("serving-endings-lines.csv", [(i, u, raw, end, "yes" if more else "no") for i, u, raw, end, stored, more in R_(got["end"]) if stored == "required"],
                    ("printed line", "ending", "plus more / and more", "ready recipes", "example 1", "example 2", "example 3"))
    # 2. unread amounts
    s = collections.defaultdict(lambda: [0, set()])
    for i, url, raw, form in R_(got["num"]):
        s[form][0] += 1; s[form][1].add(i)
    allr = {r[0] for r in R_(got["num"])}
    with open(R / "docs/results/unread-amounts.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("printed form (ready recipes)", "lines", "recipes"), *sorted(((k, b[0], len(b[1])) for k, b in s.items()), key=lambda r: -r[1]),
                                  ("all", sum(b[0] for b in s.values()), len(allr)), ("ready recipes", len(ready), "")])
    n2 = lines_file("unread-amounts-lines.csv", R_(got["num"]), ("printed line", "printed form", "ready recipes", "example 1", "example 2", "example 3"))
    # 3. no-amount food lines
    n3 = lines_file("no-amount-food-lines.csv", R_(got["food"]), ("printed line", "word", "ready recipes", "example 1", "example 2", "example 3"))
    fsum = collections.Counter(); frec = collections.defaultdict(set)
    for i, u, raw, k in R_(got["food"]): fsum[k] += 1; frec[k].add(i)
    # 4. authors, 5. hindustantimes
    with open(R / "docs/results/epicurious-authors.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("url", "authors", "author names", "ready"), *sorted(((u, n, a, "yes" if i in ready else "no") for i, u, n, a in got["auth"]), key=lambda r: -r[1])])
    with open(R / "docs/results/hindustantimes.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("url", "inside /lifestyle/recipe/ (PO 11 Dec)", "ready"), *sorted((u, "yes" if "/lifestyle/recipe/" in u else "no", "yes" if i in ready else "no") for i, u in got["ht"])])
    print("ready", len(ready))
    print("endings:", len(got["end"]), "lines;", n1, "printed lines (required, ready) in the file")
    print("unread amounts (ready):", len(R_(got["num"])), "lines in", len(allr), "recipes;", n2, "printed lines in the file")
    print("no-amount food lines (ready):", dict(fsum), {k: len(v) for k, v in frec.items()}, ";", n3, "printed lines in the file")
    print("epicurious 4+ authors:", len(got["auth"]), "; hindustantimes:", len(got["ht"]))
