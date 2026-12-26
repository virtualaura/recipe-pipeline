"""Choose the ingredient lines that the flow map follows (phase 0a; reads state/phase5.db and input/masters, writes docs/flow-map only).

    venv/bin/python tools/flow_map_lines.py [--extra FILE] [--per-case 2] [--coverage]
Reads every English recipe. For each case below, lines are taken for the written guide, including rare lines: first the matching line
found in the fewest recipes, then, when --per-case is 2 or more, the matching line found in the most recipes. A line found in
one recipe is allowed. No line is taken twice. The cases only choose lines to look at; they are not rules of the pipeline.
--extra: a text file with one printed line per row (PO lines). They are looked up in all recipes; a line not found stops with exit 1
after the files are written, as does a case without a line.
Writes docs/flow-map/trace-lines.csv (case, line, recipes, address, food) and trace-urls.txt (one address per recipe to run).
--coverage also writes every distinct English printed line. Those full lists go in work/flow-map/: coverage-lines.csv
(line, recipes, address, food, cases), coverage-urls.txt, and coverage-counts.csv. Without --coverage only the example files are written.
"""
import argparse
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DB, MASTERS, OUT = ROOT / "state/phase5.db", ROOT / "input/masters", ROOT / "docs/flow-map"
COVER = ROOT / "work/flow-map"
DIGIT = r"[\d½⅓⅔¼¾⅛]"
HEAD = ("case", "line", "recipes", "address", "food")
COVER_HEAD = ("line", "recipes", "address", "food", "cases")


def key(s):
    return " ".join((s or "").lower().split())


def lists(masters=MASTERS):
    """(foods on more than one master list, brand words, words that are not plurals, irregular plurals)."""
    on = {}
    for p in sorted(Path(masters).glob("*.csv")):
        for r in csv.DictReader(open(p, newline="", encoding="utf-8-sig")):
            if key(r.get("food")):
                on.setdefault(key(r["food"]), set()).add(p.name)
    helper = lambda n: list(csv.DictReader(open(Path(masters) / "helper-files" / n, newline="", encoding="utf-8-sig")))
    words = helper("PLURALS.csv")
    return ({f for f, n in on.items() if len(n) > 1}, [key(r["brand"]) for r in helper("JUNK-BRANDS.csv") if key(r["brand"])],
            {key(r["word"]) for r in words if r["kind"] == "not-plural"}, {key(r["word"]) for r in words if r["kind"] == "irregular"})


def cases(known):
    """[(case, test on the printed line and its stored line JSON)], the order in which lines are taken."""
    from phase5.word_decisions import OTHER_SCRIPT
    twice, brands, not_plural, irregular = known
    brand = re.compile(r"\b(?:" + "|".join(map(re.escape, brands)) + r")\b", re.I) if brands else re.compile(r"(?!x)x")

    def plural(raw, line):
        w = (key(line.get("food")).split() or [""])[-1]
        return w in irregular or (len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us")) and w not in not_plural)

    def text(pattern):
        p = re.compile(pattern, re.I)
        return lambda raw, line: bool(p.search(raw))
    is_heading = lambda raw, line: line.get("no_food_reason") == "heading"
    food = lambda test: lambda raw, line: not is_heading(raw, line) and test(raw, line)
    return [("non-Latin text", lambda raw, line: bool(OTHER_SCRIPT.search(raw))),
            ("heading", is_heading),
            ("brand", food(lambda raw, line: bool(brand.search(raw)))),
            ("optional", food(lambda raw, line: bool(line.get("optional")))),
            ("and / or after a comma", food(text(r",[^,]*\b(?:and|or)\b"))),
            ("amount range", food(text(rf"{DIGIT}\s*(?:-|–|—|to)\s*{DIGIT}"))),
            ("brackets", food(text(r"[(\[]"))),
            ("or", food(text(r"\bor\b"))),
            ("and", food(text(r"\band\b"))),
            ("no amount or to taste", food(lambda raw, line: "to taste" in raw.lower() or not re.search(DIGIT, raw) and not line.get("quantity"))),
            ("qualifier word", food(lambda raw, line: bool(line.get("qualifiers")))),
            ("food on more than one master list", food(lambda raw, line: key(line.get("food")) in twice)),
            ("comma", food(text(","))),
            ("plural", food(plural))]


def english(recipes):
    """(printed line -> [recipes, address, small line dict], English recipe count)."""
    seen, n_recipes = {}, 0
    keep = ("food", "optional", "no_food_reason", "quantity", "qualifiers")
    for url, ing in recipes:
        n_recipes += 1
        for raw, line in {ln.get("raw"): ln for ln in json.loads(ing or "[]") if (ln.get("raw") or "").strip()}.items():
            if raw in seen:
                seen[raw][0] += 1
            else:
                seen[raw] = [1, url, {k: line[k] for k in keep if line.get(k)}]
    return seen, n_recipes


def choose(recipes, known, per_case):
    """(rows, cases without enough lines) from (address, ingredient JSON) pairs."""
    seen, _ = english(recipes)
    found = [(n, raw, url, line) for raw, (n, url, line) in seen.items()]
    rare = sorted(found, key=lambda x: (x[0], x[1]))
    common = sorted(found, key=lambda x: (-x[0], x[1]))
    rows, taken, short = [], set(), []

    def take(name, test, pool):
        for n, raw, url, line in pool:
            if key(raw) not in taken and test(raw, line):
                taken.add(key(raw))
                rows.append((name, raw, n, url, line.get("food") or ""))
                return True
        return False

    for name, test in cases(known):
        got = 0
        if take(name, test, rare):
            got += 1
        if per_case >= 2 and take(name, test, common):
            got += 1
        while got < per_case and take(name, test, rare):
            got += 1
        if got < per_case:
            short.append((name, got))
    return rows, short


def find_extra(db, wanted):
    """The PO's lines in all English recipes: rows for those found, and the lines not found."""
    n, first = dict.fromkeys(wanted, 0), {}
    for url, ing in db.execute("SELECT url, ingredients FROM recipes WHERE language = 'en'"):
        if not any(json.dumps(w, ensure_ascii=False)[1:-1] in (ing or "") for w in wanted):
            continue
        for raw, food in {ln.get("raw"): ln.get("food") for ln in json.loads(ing)}.items():
            if raw in n:
                n[raw] += 1
                first.setdefault(raw, (url, food or ""))
    return [("extra", w, n[w], *first[w]) for w in wanted if w in first], [w for w in wanted if w not in first]


def coverage_rows(seen, known):
    """One row per distinct English line, with the cases it matches, in the case order of this tool."""
    tests = cases(known)
    rows = []
    for raw, (n, url, line) in seen.items():
        names = [name for name, test in tests if test(raw, line)]
        rows.append((raw, n, url, line.get("food") or "", "; ".join(names)))
    rows.sort(key=lambda r: r[0])
    return rows


def write_coverage(seen, n_recipes, known, dest):
    Path(dest).mkdir(parents=True, exist_ok=True)
    rows = coverage_rows(seen, known)
    with open(Path(dest) / "coverage-lines.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([COVER_HEAD, *rows])
    urls = list(dict.fromkeys(r[2] for r in rows))
    (Path(dest) / "coverage-urls.txt").write_text("".join(u + "\n" for u in urls))
    counts = [("English recipes", n_recipes), ("distinct lines", len(rows)),
              ("lines found in one recipe", sum(1 for r in rows if r[1] == 1))]
    for name, _ in cases(known):
        counts.append((name, sum(1 for r in rows if name in r[4].split("; "))))
    with open(Path(dest) / "coverage-counts.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([("measure", "count"), *counts])
    return rows, urls


def main(argv=None, db=DB, masters=MASTERS, out=OUT, coverage_out=COVER):
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra"); ap.add_argument("--per-case", type=int, default=2)
    ap.add_argument("--coverage", action="store_true")
    a = ap.parse_args(argv)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    recipes = list(con.execute("SELECT url, ingredients FROM recipes WHERE language = 'en' ORDER BY rowid"))
    known = lists(masters)
    rows, short = choose(recipes, known, a.per_case)
    lost = []
    if a.extra:
        wanted = list(dict.fromkeys(x.strip() for x in Path(a.extra).read_text(encoding="utf-8").splitlines() if x.strip()))
        more, lost = find_extra(con, [w for w in wanted if w not in {r[1] for r in rows}])
        rows += more
    Path(out).mkdir(parents=True, exist_ok=True)
    with open(Path(out) / "trace-lines.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([HEAD, *rows])
    urls = list(dict.fromkeys(r[3] for r in rows))
    (Path(out) / "trace-urls.txt").write_text("".join(u + "\n" for u in urls))
    print(f"{len(rows)} lines in {len(urls)} recipes")
    if a.coverage:
        seen, n_recipes = english(recipes)
        cover, cover_urls = write_coverage(seen, n_recipes, known, coverage_out)
        print(f"{len(cover)} distinct English lines in {len(cover_urls)} recipes, in {coverage_out}")
    for name, got in short:
        print(f"case with fewer lines than asked: {name}, {got}")
    for w in lost:
        print(f"extra line in no English recipe: {w}")
    return int(bool(lost) or any(got == 0 for _, got in short))


if __name__ == "__main__":
    sys.exit(main())
