"""Examples and checks for docs/flow-map/08-raw-flag-CC.md, read by the functions of recipes/raw_flag.py itself.

    venv/bin/python tools/flow_map_raw_flag_detail.py [RUN]      RUN: a sample run folder with p0, p1 ... (default work/v0.1-check-line-writer)

Writes to docs/flow-map/:
- raw-flag-detail-cases.csv: one written recipe per rule: how each produce line is counted, the cups, the deciding step and the value.
- raw-flag-detail-checks.csv: the smaller functions, one call per row.
- raw-flag-detail-sample-counts.csv: every English recipe of the sample run, decided again from the scope and method texts the run kept: counts per
  step, per way of counting produce and per source of the method text; the differences with the flag stored by the run; and what-if counts.
- raw-flag-detail-sample-recipes.csv: up to 12 real recipes per step, and every recipe of a what-if count.
Pure reading: no recipe, database, list or run folder is written, and no saved page is opened. Parts run in parallel.
"""
import collections
import csv
import inspect
import json
import re
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recipes import raw_flag as R  # noqa: E402

OUT = ROOT / "docs/flow-map"
# what-if readings: the comment of recipes/raw_flag.py says "Named both ways = cooked"; the code lets a serving clause overwrite cooked
_space = dict(vars(R))
exec(inspect.getsource(R.produce_status).replace("elif lock:", "elif lock and res[h][0] != 'cooked':"), _space)
STAYS_COOKED, AS_IT_IS = _space["produce_status"], R.produce_status
OFF_HEAT = re.compile(r"(?i)\b(?:from|off) (?:the )?heat\b")                               # "heat" here is no cooking verb: read as "set aside"


def L(raw, food, cls, qty=None, unit="", optional=False, master=None):
    return {"raw": raw, "foods": [[food, master or food, [cls]]], "unit": unit, "qty": qty, "optional": optional}


V, F, H = "VEGGIES:OTHER", "FRUIT:OTHER", "HERBS"
LETTUCE, TOMATO = L("4 cups lettuce", "lettuce", V, "4", "cup"), L("2 cups tomatoes", "tomatoes", V, "2", "cup")
PASTA, CHICKEN = L("2 cups pasta", "pasta", "WHEAT:PASTA", "2", "cup"), L("1 lb chicken", "chicken", "MEAT:WHITE:CHICKEN", "1", "lb")
BOIL = "Boil the pasta. "
CASES = (                                                                                    # rule, name, lines, method
    ("D3", "Plate", [L("2 cups frozen tomatoes", "tomatoes", V, "2", "cup")], "Mix."), ("D3", "Plate", [L("1 can tomatoes", "tomatoes", V, "1", "can")], "Mix."),
    ("D4", "Plate", [L("2 cups roasted tomatoes", "tomatoes", V, "2", "cup")], "Mix."), ("D5", "Plate", [L("2 cups tomatoes, optional", "tomatoes", V, "2", "cup", True)], "Mix."),
    ("D6", "Plate", [L("2 cups tomatoes for garnish", "tomatoes", V, "2", "cup")], "Mix."), ("D7", "Plate", [L("2 cups zzq", "zzq", V, "2", "cup")], "Mix."),
    ("D7", "Plate", [L("2 cups potatoes", "potatoes", V, "2", "cup")], "Mix."),
    ("F1", "Roasted Tomato Plate", [TOMATO], "Mix."), ("F2", "Plate", [TOMATO], ""), ("F3", "Plate", [TOMATO], "Mix the tomatoes."),
    ("F4", "Plate", [TOMATO, PASTA], BOIL + "Fry the tomatoes."), ("F5", "Plate", [LETTUCE, PASTA], BOIL + "Tear the lettuce."), ("F5", "Plate", [LETTUCE, PASTA], BOIL),
    ("F6", "Plate", [TOMATO, PASTA], BOIL), ("F7", "Plate", [TOMATO, PASTA], BOIL + "Serve with the tomatoes."), ("F7", "Tomato Salad", [TOMATO, PASTA], BOIL + "Serve with the tomatoes."),
    ("F8", "Tomato Salad", [TOMATO, PASTA], BOIL + "Chop the tomatoes."), ("F9", "Plate", [TOMATO, PASTA], BOIL + "Chop the tomatoes."),
    ("G2", "Tuna Ceviche", [CHICKEN], "Mix."), ("G2", "Tomato Salsa with Chips", [CHICKEN], "Mix."), ("G2", "Fish with Mango Salsa", [CHICKEN], "Mix."), ("G2", "Berry Smoothie Bowl", [PASTA], "Mix."),
    ("G3", "Garlic Sauce", [PASTA], "Mix."), ("G3", "Tomato Dip", [TOMATO], "Mix."), ("G3", "Pasta in Tomato Sauce", [PASTA], "Mix."), ("G3", "Guacamole", [L("1 cup tomatoes", "tomatoes", V, "1", "cup")], "Mix."),
    ("G4", "Plate", [TOMATO, PASTA], "Mix."), ("G4", "Plate", [LETTUCE, PASTA], "Mix."), ("G4", "Plate", [LETTUCE, L("2 cups smoked salmon", "salmon", "FISH&SEAFOOD", "8", "cup")], "Mix."),
    ("G5", "Plate", [TOMATO], "Mix."), ("G6", "Plate", [L("1 cup tomatoes", "tomatoes", V, "1", "cup")], "Mix."), ("G6", "Plate", [TOMATO, L("8 cups milk", "milk", "DAIRY:MILK", "8", "cup")], "Mix."),
)
METHODS = (                                                                                  # rule, method, produce, other foods
    ("E3", "Fry the tomatoes.", ["tomatoes"], []), ("E3", "Cook the tomatoes until tender.", ["tomatoes"], []), ("E3", "Leave the tomatoes until soft.", ["tomatoes"], []), ("E3", "Leave the tomatoes 10 minutes.", ["tomatoes"], []),
    ("E4", "Add roasted tomatoes.", ["tomatoes"], []), ("E5", "Put the tomatoes in a large pan.", ["tomatoes"], []), ("E6", "Fry the pasta. Add the tomatoes.", ["tomatoes"], ["pasta"]),
    ("E6", "Fry the pasta. Remove from the heat. Add the tomatoes.", ["tomatoes"], ["pasta"]), ("E7", "Chop the tomatoes, then fry with oil.", ["tomatoes"], []), ("E7", "Chop the tomatoes and salt, fry with oil.", ["tomatoes"], []),
    ("E8", "Boil the pasta. Serve with the tomatoes.", ["tomatoes"], ["pasta"]), ("E8", "Fry the tomatoes. Serve with the tomatoes.", ["tomatoes"], []), ("E9", "Boil the pasta. Chop the tomatoes.", ["tomatoes"], ["pasta"]),
    ("E10", "Chop the tomatoes. Bake 25 minutes.", ["tomatoes"], []), ("E10", "Chop the tomatoes. Pour into the pan.", ["tomatoes"], []), ("E10", "Chop the tomatoes. Bake the pasta.", ["tomatoes"], ["pasta"]),
    ("E10", "Chop the tomatoes. Set aside. Bake 25 minutes.", ["tomatoes"], []), ("E10", "Chop the tomatoes. In a bowl, mix the oil. Bake 25 minutes.", ["tomatoes"], []),
    ("E11", "Boil the pasta.", ["tomatoes"], ["pasta"]), ("E2", "Slice the pearl onions. Bake.", ["peas"], []), ("E2", "Season with black pepper and fry.", ["pepper"], []),
    ("E6", "Fry the pasta. Set aside. Add the tomatoes.", ["tomatoes"], ["pasta"]), ("E10", "Chop the tomatoes. Remove from the heat.", ["tomatoes"], []),
    ("E3", "While the pasta cooks, chop the tomatoes.", ["tomatoes"], ["pasta"]),
)


def scored(name, lines, method, food, title):
    r = {"id": "x", "name": name, "url": "", "lines": lines}
    x = R.score_recipe(r, method, food, title)
    return r, x, R.step(r, x)


def raw_cups(x):
    return sum(x[f"cups_{t}"] for t in R.TIERS.split("+"))


def cases(food, title):
    for rule, name, lines, method in CASES:
        r, x, st = scored(name, lines, method, food, title)
        yield (rule, name, " | ".join(l["raw"] for l in lines), method, x["produce"] or "(no produce counted)", x["cups_total"], raw_cups(x), R.main_cups(r), st, {"1": "raw", "0": "not raw", None: "empty"}[R.VALUE[st.split(" ")[1].rstrip(":")]])


def checks(food, title):
    for q in ("1/2", "1½", "1 1/2", "2-3", "1-1/2", "1/2-3/4", "1,5", "⅝", "a few", ""): yield "C1", "qty", q, R.qty(q)
    for q, u, item in (("2", "cup", 1), ("8", "oz", 1), ("200", "g", 1), ("1", "can", 1), (None, "bunch", 1), (None, "handful", 1), (None, "cup", 1), ("2", "", 0.25), ("1", "head", 4), ("1", "head", 0.03), ("3", "clove", 1), ("2", "zzq", 1)):
        yield "C2", "cups, one piece = %s cup" % item, "%s %s" % (q or "(none)", u or "(no unit)"), round(R.cups({"qty": q, "unit": u}, item), 3)
    for w in ("lettuce", "tomatoes", "garlic", "cilantro", "potatoes", "shiitake mushrooms", "corn"):
        yield "D7", "food code, cups of one piece", w, "%s, %s" % (food[w]["code"], food[w]["item"]) if w in food else "(not on the list)"
    for s, u in (("1 lemon, zested and juiced", ""), ("1 cucumber, peeled", ""), ("sun-dried tomatoes", ""), ("tomatoes", "can"), ("ground coriander", ""), ("fresh basil", "")): yield "D3", "form_of, unit %s" % (u or "none"), s, ", ".join(R.form_of(s, "", u)) or "fresh"
    for s in ("Mix and serve.", "Bake for 20 minutes.", "Pour into a pan.", "Preheat the oven.", "Soften the butter.", "Put in the oven dish.", "Heat-proof bowl", "Remove from the heat."): yield "E1", "has_heat", s, "heats" if R.has_heat(s) else "heats nothing"
    for s in ("Chop the onion, then fry it (in oil). 2) Season with salt and pepper",): yield "E2", "clauses", s, " | ".join("%d: %s" % c for c in R.clauses(s))
    for w, t in (("tomatoes", "tomato"), ("berries", "berry"), ("peas", "pearl"), ("lettuce", "lettuces"), ("leaves", "leaf"), ("peas", "pears")): yield "E2", "word_re, produce %s" % w, t, "same word" if R.word_re(w).search(t) else "no"
    for rule, m, heads, others in METHODS:
        for h, (st, why) in R.produce_status(m, heads, others).items(): yield rule, "produce_status, produce %s" % h, m, "%s%s" % (st, " (%s)" % why.split(":")[0] if st in ("cooked", "raw") else "")
    for n in ("Tomato Salsa with Chips", "Easy Pesto (vegan)", "Green Smoothie Recipe", "Slaw - a side", "Dressing for Salad", "Best Dip Ever"): yield "G1", "title_head", n, R.title_head(n)
    for n in ("Tuna Ceviche", "Ceviche Sauce", "Raw Vegan Brownies", "Tomato Salad"):
        yield "G2", "title code", n, "word in name: %s; code on the list: %s" % ("yes" if R.RAW_TITLE.search(n) else "no", (title.get(n.lower()) or {}).get("code") or "(not on the list)")


def part(folder):
    folder, food, title = Path(folder), R.load_codes("food"), R.load_codes("title")
    raw = folder / "raw"
    pick = lambda n: next(p for p in (raw / n, raw / f"v4-{n}") if p.exists())
    con = sqlite3.connect(f"file:{folder / 'load/recipes.db'}?mode=ro", uri=True)
    stored = dict(con.execute("SELECT id, is_raw FROM recipes WHERE language = 'en' AND lines_total IS NOT NULL"))
    meth = {m["id"]: m for m in map(json.loads, open(pick("methods.jsonl"), encoding="utf-8"))}
    n, rows, seen = collections.Counter(), [], set()
    for r in map(json.loads, open(pick("scope.jsonl"), encoding="utf-8")):
        m = meth.get(r["id"], {})
        x = R.score_recipe(r, m.get("method"), food, title)
        st = R.step(r, x); v = R.VALUE[st.split(" ")[1].rstrip(":")]
        seen.add(r["id"]); n["decided", st] += 1; n["method text from", m.get("src")] += 1; n["method", x["method"]] += 1
        n["compared", "equal to the stored flag" if v == stored[r["id"]] else "DIFFERENT from the stored flag"] += 1
        for ev in filter(None, x["produce"].split(" ## ")):
            f = ev.split("|"); n["produce lines", {"-": "cooked"}.get(f[3], f[3])] += 1
        for l in r["lines"]:
            q = l["qty"]
            n["lines", "all"] += 1
            if q in (None, ""): n["lines", "without a quantity"] += 1
            elif R.qty(q) is None: n["lines", "quantity not read as a number"] += 1
            if q not in (None, "") and l["unit"] and l["unit"] not in R.UNIT and l["unit"] not in R.HEAD_UNIT: n["lines", "with a unit that has no cups (weighs 0)"] += 1; n["unit without cups", l["unit"]] += 1
        what, text = [], m.get("method")
        R.produce_status = STAYS_COOKED; z = R.score_recipe(r, text, food, title); R.produce_status = AS_IT_IS
        w = R.score_recipe(r, OFF_HEAT.sub("set aside", text), food, title) if text and OFF_HEAT.search(text) else x
        for name, y in (("produce named in a serving clause counted", dict(x, cups_B=x["cups_B"] + x["cups_D"])), ("cooked stays cooked", z), ("'from the heat' is no cooking", w)):
            new = R.step(r, y)
            if R.VALUE[new.split(" ")[1].rstrip(":")] != v: what.append(f"{name}: {new}"); n["what if: value changes", f"{name}, step {st[0]} -> {new[0]}"] += 1
        what = " / ".join(what)
        rows.append((folder.name, st, what, r["name"], r["url"], x["cups_total"], round(raw_cups(x), 2), round(R.main_cups(r), 2), m.get("src"), x["produce"][:400]))
    skipped = [i for i in stored if i not in seen]
    n["decided", "1 false: alcohol or junk"] += len(skipped)
    n["compared", "alcohol or junk, stored as not raw"] += sum(stored[i] == "0" for i in skipped)
    return n, rows


def main():
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "work/v0.1-check-line-writer"
    food, title = R.load_codes("food"), R.load_codes("title")
    n, rows = collections.Counter(), []
    with ProcessPoolExecutor(4) as pool:
        for a, b in pool.map(part, sorted(map(str, run.glob("p[0-9]*")))):
            n.update(a); rows += b; print(f"  {len(rows)} recipes decided again", flush=True)
    per, some = collections.Counter(), []
    for r in rows:
        per[r[1]] += 1
        if r[2] or per[r[1]] <= 12: some.append(r)
    for name, head, data in (
            ("cases", ("rule", "name", "lines", "method text", "produce: food | code | in the method | counted as | cups | why", "cups of all lines", "raw produce cups", "cooked main cups", "step", "value"), list(cases(food, title))),
            ("checks", ("rule", "function", "input", "result"), list(checks(food, title))),
            ("sample-counts", ("what", "value", "count"), [(*k, c) for k, c in sorted(n.items(), key=lambda t: (t[0][0], -t[1]))]),
            ("sample-recipes", ("part", "step", "what if", "name", "address", "cups of all lines", "raw produce cups", "cooked main cups", "method text from", "produce"), some)):
        with open(OUT / f"raw-flag-detail-{name}.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([head, *data])
        print(f"{len(data)} rows in docs/flow-map/raw-flag-detail-{name}.csv", flush=True)


if __name__ == "__main__":
    main()
