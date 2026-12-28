"""Examples and checks for docs/flow-map/06-leftover-detail-CC.md, read by the functions of the leftover step itself.

    venv/bin/python tools/flow_map_leftover_detail.py [RUN]      RUN: a sample run folder with p0, p1 ... (default work/v0.1-check-line-writer)

Writes to docs/flow-map/:
- leftover-detail-cases.csv: one written example per rule: the capture state, then the leftover rule and its result. The amount is typed in here
  as the loader would store it; the lines are made for one rule each and are not a count of anything.
- leftover-detail-checks.csv: the smaller functions of the reading chain, one call per row.
- leftover-detail-lines.csv: every unknown line of the sample run, replayed: where it leaves the step, compared with changes.csv of the run.
- leftover-detail-carry-over.csv: and/or lines read again after two different previous lines (the amount kept from the previous line).
Pure reading: no recipe, database, master list or run folder is written.
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from phase5.line_heading_v15 import is_heading  # noqa: E402
from phase5.line_optional_v15 import optional_reason  # noqa: E402
from phase5.raw_clean_v15 import clean_raw  # noqa: E402
from pipeline.records import CAPTURE_TESTS  # noqa: E402
from recipes import leftover as left  # noqa: E402

cap = left.cap
OUT = ROOT / "docs/flow-map"
CAPTURE = (set(CAPTURE_TESTS) | cap.PO_ON) - cap.P0_TESTS
LEFTOVER = left.RUN_TESTS | cap.PO_ON
P0 = set(CAPTURE_TESTS) & cap.P0_TESTS

A = lambda q=None, u=None: {"quantity": q, "unit": u}
CASES = (                                                                                    # rule, line, amount, site
    ("B2", "Rub", A("1"), ""), ("B2", "Glaze 2", A("2"), ""), ("B3", "Makes about 1 cup", A(), ""), ("B3", "Serves 4 people", A("4"), ""),
    ("B4", "2 cups Stellino Rub (See Below)", A("2", "cups"), ""), ("B4", "2 cups zzq mix (see notes)", A("2", "cups"), ""),
    ("B4", "1 batch zzq mix, recipe above", A("1", "batch"), ""), ("B4", "1 batch zzq mix (see the recipe on page 4)", A("1", "batch"), ""),
    ("B5", "Header, 2 Cheddar Waffles", A("2"), "boarshead.com"), ("B5", "Header, 2 zzqfood", A("2"), "other.com"),
    ("B6", "Glaze (optional)", A("1"), ""), ("B6", "Rub (optional)", A("1"), ""), ("B6", "Optional: Glaze", A("1"), ""),
    ("C1", "1-1/2 cup [DOLE ® Frozen Fruit Frozen Blueberries", A("1 1/2", "cup"), ""),
    ("D1", "Seeds from 1 pomegranate", A("1"), ""), ("D1", "Seeds of 1 large pomegranate", A("1"), ""), ("D1", "Seeds from 1 ripe pomegranate", A("1"), ""),
    ("D2", "Salt - Pepper", A("1"), ""), ("D2", "Salt - Black Pepper", A("1"), ""),
    ("D3", "Ghee - To Grease", A("1"), ""), ("D3", "1 Ghee - to grease the tin", A("1"), ""),
    ("D4", "White Balsamic vinegar Maison Brémond 1830", A(), ""), ("D4", "60g of hazelnut & olive oil spread Maison Brémond 1830", A("60", "g"), ""),
    ("D5", "1 tbsp of milk;", A("1", "tbsp"), ""), ("D5", "1 pinch of Salt!", A("1", "pinch"), ""), ("D5", "3 fresh lambs' kidneys", A("3"), ""),
    ("D5", "1 cup of milk;?", A("1", "cup"), ""),
)
SEVERAL = (                                                                                  # rule, phrases, relation, structure, optional
    ("E1", ["parsley", "zzqfood"], "and", "", False), ("E1", ["parsley", "zzqfood"], "or", "", False), ("E4", ["parsley", "seeds from 1 pomegranate"], "and", "", False),
    ("E4", ["parsley", "Salt - Pepper"], "and", "", False), ("E5", ["parsley", "White Balsamic vinegar Maison Brémond 1830"], "and", "", False), ("E5", ["parsley", "'nduja"], "and", "", False),
    ("E5", ["parsley", "milk;"], "and", "", False), ("E6", ["zzqfood", "milk;"], "and", "", True), ("E6", ["zzqfood", "milk;"], "and", "", False),
    ("E6", ["zzqfood", "milk;", "parsley"], "mixed", "(1 OR 2) AND 3", False), ("E6", ["zzqfood", "milk;", "parsley"], "mixed", "1 OR 2", False),
)


def switch(on):
    cap.TESTS.clear(); cap.TESTS.update(on)
    cap.P0_ON.clear(); cap.P0_ON.update(P0)


def shown(j):
    return " + ".join("%s -> %s" % (i.get("food") or "(no food)", i.get("master_food") or "(no master)") for i in (j.get("foods") or [j]))


def cases(ctx):
    rows = []
    for rule, raw, amount, site in CASES:
        ln = dict(dict.fromkeys(cap.LOADER), raw=raw, optional=False, **amount)
        switch(CAPTURE); ctx.dom = site or None
        j, state = cap.build(raw, ln, ctx)
        ctx.dom = None
        before = (rule, raw, amount["quantity"] or "", amount["unit"] or "", site, state, j.get("no_food_reason") or "", j.get("phrase") or "")
        # one_food is also called when the capture has already decided the line, to show the rule itself; the column says so
        switch(LEFTOVER)
        got = left.one_food(dict(j, domain=site), ctx, set()) if not j.get("foods") else left.several_foods(j, ctx, set())
        rows.append((*before, "yes" if state == "unknown" else "no: only to show the rule", *((got[0], got[2], got[1].get("no_food_reason") or "", got[1].get("phrase") or "", shown(got[1])) if got else ("none", state, "", "", ""))))
    for rule, phrases, rel, structure, opt in SEVERAL:
        switch(LEFTOVER); ctx.t.ln = {}; ctx.t.raw = ""
        items = []
        for p in phrases:
            g = left.read_item(p, ctx) if p == "parsley" else None
            items.append(g or {"phrase": p, "food": p, "qualifiers": [], "master_food": "", "classification": ""})
        j = dict(raw=" / ".join(phrases), foods=items, food_relation=rel, structure=structure, optional=opt)
        got = left.several_foods(j, ctx, set())
        rows.append((rule, "foods: " + " | ".join(phrases), "", "", "", "unknown", "", f"{rel} {structure} {'optional' if opt else ''}".strip(), "yes",
                     *((got[0], got[2], "", " | ".join(i["phrase"] for i in got[1]["foods"]), shown(got[1])) if got else ("none", "unknown", "", "", ""))))
    return rows


def checks(ctx):
    switch(LEFTOVER)
    M, toks, ctx.t.ln, ctx.t.raw = ctx.M, cap.TOK.findall, {}, ""
    pr = lambda t: cap.printed(t)
    run = lambda s: (lambda r: "none" if r is None else "%s (%d candidate%s)" % (pr(toks(s)[r[0]:r[0] + r[1]]), r[2], "s" * (r[2] > 1)))(cap.longest_run(toks(s), M))

    def match(s):
        f, row, r, note = cap.match_food(toks(s), ctx)
        return "%s -> %s, %s%s" % (pr(f), row["food"] if row else "(no master)", row["classification"] if row else "-", " [%s]" % note if note else "")

    def phrase(s, q=None, u=None, raw=None, words=(), stage3=False):
        ctx.t.ln = {"raw": raw or s, "quantity": q, "unit": u}; ctx.t.raw = raw or s; ctx.t.cur_unclear = None
        kind, got, rel = cap.read_phrase(s, ctx, set(words), stage3=stage3)
        out = "no food: " + got if kind == "none" else " + ".join("%s -> %s%s" % (i["food"] or "(no food)", i["master_food"] or "(no master)",
              " {%s}" % ", ".join(w["word"] for w in i["qualifiers"]) if i["qualifiers"] else "") for i in got) + ("" if rel in ("none", "") else " [%s]" % rel)
        ctx.t.ln, ctx.t.raw = {}, ""
        return out

    def built(s, q=None, u=None):
        ctx.dom = None
        j, st = cap.build(s, dict(dict.fromkeys(cap.LOADER), raw=s, quantity=q, unit=u), ctx)
        return "%s; %s" % (st, j.get("no_food_reason") or shown(j))

    rows = []
    add = lambda rule, name, inp, result: rows.append((rule, name, inp.replace("\x96", "[U+0096]").replace("\ufe0f", "[U+FE0F]"), result))
    for s in ("Butter\x96 2 tbsp", "Spaccatella n° 171", "Bake at 110° F", "✔️ 1 cup milk", "- 1 cup milk", '1 cup ""milk"" --', "Water-3/4 cup", "semi-sweet", "V-8 juice", "Level-1", "Sugar – 1cup", "1 cup – 200g flour"):
        add("R1", "clean_raw", s, clean_raw(s))
    for s in ("berries (such as blueberries), washed", "1 cup cheese, such as cheddar and brie"): add("R3", "strip_such_as", s, cap.strip_such_as(s))
    for s in ("1 cup nuts (optional)", "salt, plus more, optional", "Optionally basil", "To serve: basil", "basil"): add("R2", "optional_reason", s, str(optional_reason(s, None)))
    add("R2", "optional_reason, heading `To serve`", "basil", str(optional_reason("basil", "To serve")))
    for s in ("Oil- 1 tbsp", "Dressing-", "Filling:", "-DOUGH-", "Olive oil"):
        add("R4", "T4n: dash before an amount", s, cap.T4N.sub("", s)); add("R5", "T28: words between dashes or colons", s, "heading" if cap.T28_HEAD.fullmatch(s) else "read on")
    for s in ("1 cup", "2 tbsp", "½", "a", "cup", "1 cup milk"): add("R7", "AMOUNT_ONLY", s, "unknown" if cap.AMOUNT_ONLY.match(s) else "read on")
    for s in ("Ingredients:", "For the sauce", "Sauce", "Salt", "Finely chopped", "Protein: 20g", "Serves 4", "1 pinch", "quartered", "----", "(makes 12)", "Cake Mix - delisted", "Pregnant women should avoid raw eggs", "Toppings (see notes)", "For the best brown butter cake you ever had:"):
        add("R8", "is_heading", s, "heading" if is_heading(s) else "read on")
    for name, fn in (("printed_quantity_start", lambda s: cap.printed_quantity_start(s, {})), ("salt_pepper_line", lambda s: cap.salt_pepper_line(s, M)), ("amount_after_food", cap.amount_after_food),
                     ("count_after_food", lambda s: cap.count_after_food(s, M)), ("approx_quantity_start", cap.approx_quantity_start), ("mid_line_quantity", cap.mid_line_quantity), ("salt_first_comma_list", lambda s: cap.salt_first_comma_list(s, M))):
        for s in ("Olive oil", "few basil leaves", "Freshly ground black pepper and salt, to taste", "Cherry tomatoes 1 cup, halved", "onion 1", "About 24 sage leaves", "Noodles (approx 200)", "Salt, onion, chopped"):
            add("R9", name, s, "exception: read on" if fn(s) else "no")
    for s in ("onion 1", "Eggs x 2", "Onion 1-2"): add("R10", "count_split", s, "count %s, text %s" % cap.count_split(s))
    for s in ("Mix well before use", "This makes 2 cups", "2 recipe pie dough", "Recipe adapted from a book", "For the 2 pans"): add("R11", "LINE_CHROME", s, "heading" if cap.LINE_CHROME.match(s) else "read on")
    for s in ("Preheat oven to 350", "Serve with 2 cups rice", "Serve with a smile 2 u", "Place 2 zzq", "Bake 20 zzq"): add("R12", "line_start_ignore", s, "heading" if cap.line_start_ignore(s, M) else "read on")
    for s in ("salt and pepper", "1/2 cup milk", "red/green pepper", "milk (or cream)", "mac & cheese", "Vitamin C+"): add("R14", "and/or outside brackets", s, "and/or line" if cap.CONN.search(cap.BRACKET.sub(" ", s)) else "one phrase")
    for s in ("milk", ": milk", "Notes: 2 cups milk", "Step 2: 2 cups milk", "Garnish: 2 lemons", "Garnish:", "2 cups: milk", "Milk: ", "Lemon: juice", "Milk: zzq", "Zzq: 2 cups milk"): add("R15", "colon_pick", s, " | ".join(cap.colon_pick(s, ctx, set())))
    for s in ("onions (chopped)", "onions (zzq)", "berries (fresh or frozen)", "coconut (see page 4)", "zzq (see page 4)", "lemon (juiced)", "tomatoes; chopped"): add("R16", "read_phrase", s, phrase(s))
    add("R16", "read_phrase, food of an and/or line", "berries (fresh or frozen)", phrase("berries (fresh or frozen)", stage3=True))
    for s in ("2 cups of milk", "1 x 200g milk", "4 scoops protein", "2 tea spoon sugar", "sprinkle of salt", "1 grains of paradise", "2 leaves basil"): add("R17", "strip_amount", s, pr(cap.strip_amount(toks(s), set())))
    for s, q, u in (("Garlic – 1 clove", "1", "clove"), ("large cloves garlic", "2", "cloves"), ("cloves", "1", "cloves")):
        raw = s if s[0] == "G" else "2 " + s if s[0] == "l" else "1 cloves"
        add("R18", "drop_loader_amount, amount %s %s" % (q, u), s, pr(cap.drop_loader_amount(toks(s), {"raw": raw, "quantity": q, "unit": u})))
    for s, q, u in (("4 lime leaves", "4", "leaves"), ("1 cinnamon stick", "1", "stick"), ("2 cloves garlic", "2", "cloves")):
        ln = {"raw": s, "quantity": q, "unit": u}; w = {q, u, "~" + (cap.std_unit(u) or u)}
        add("R19", "keep_unit_food, amount %s %s" % (q, u), s, str(cap.keep_unit_food(cap.strip_quantity(toks(s), w), cap.drop_loader_amount(cap.strip_amount(toks(s), w), ln), ln, w, M)))
    add("R20", "drop_after_food_unit", "Butter - tea spoon", pr(cap.drop_after_food_unit(toks("Butter - tea spoon"))))
    for s in ("shredded mozzarella cheese 1/4 cup grated Parmesan cheese", "mozzarella cheese 1/4 cup"):
        r = cap.two_amounts(toks(s), M); add("R21", "two_amounts", s, "unknown, two foods" if r else "read on")
    for s in ("Garlic 2 cloves", "Garlic 7 to 8 cloves", "butter 1 stick"): add("R22", "drop_after_food_amount", s, pr(cap.drop_after_food_amount(toks(s))))
    for s in ("Lemon 1/2 uni", "Garlic 2 cloves", "Penne 250g", "Lemon 1", "Sour Cream 14%", "Lemon x 2", "Zzq 1830"): add("D4", "drop_trailing_amount", s, pr(cap.drop_trailing_amount(toks(s))))
    for s in ("boneless, skinless chicken breasts", "onion, chopped, washed", "no added salt, chopped tomatoes", "zzq, black pepper", "black, pepper"): add("R23", "comma_split", s, "head: %s | tails: %s" % (lambda r: (r[0], " / ".join(r[1])))(cap.comma_split(s, set(), M)))
    for s in ("chopped", "juiced", "to taste", "any variety"): add("R24", "clause_role", s, cap.clause_role(s))
    for s in ("salt, black pepper", "onion, black pepper", "lemon, juiced", "zest of 1 lemon", "pickle juice from the jar", "butter, unsalted"): add("R25", "read_phrase", s, phrase(s))
    for s, q, u in (("cloves", "1/4", "teaspoon"), ("cloves", "3", "cloves")): add("R27", "read_phrase, amount %s %s" % (q, u), s, phrase(s, q, u))
    for s in ("flour**", "m*lk", "no-salt-added black beans", "low-sodium soy sauce", "fat garlic cloves", "cloves of garlic", "salt pepper", "sea salt from the mill", "salt cod", "sugar blah blah", "your milk", "use tuna",
              "butter for the pan", "butter plus 2 tbsp", "ready to roll pastry", "HEWITT'S - milk", "milk - zzq", "zzq - abc", "flour plus more for dusting", "zzq for the pan", "Olive Oil For Frying"):
        add("R28", "read_phrase", s, phrase(s))
    for s in ("민트시럽", "g0SXA12 milk", "suiker", "Solanum lycopersicum", "milk"): add("R29", "non_latin_reason", s, cap.non_latin_reason(s) or "read on")
    for s in ("whole milk", "zzq milk", "milk butter", "milk zzq milk", "chopped"): add("R30", "longest_run", s, run(s))
    for s in ("Lipton® Recipe Secrets® Onion Soup Mix", "Tyson® Crispy Chicken Strip", "Zzq® milk", "milk", "milk butter", "ice milk", "ground ginger garlic", "frosting sprinkles", "dried milk fresh cream", "fresh milk", "vodka gin", "zzq"): add("R31", "match_food", s, match(s))
    for s in ("lemon", "limes"):
        r = cap.yield_master(toks(s), "juice", M, ctx.t); add("R33", "yield_master, part juice", s, r["food"] if r else "(no row)")
    for k, s in (("coriander", "1 tsp ground coriander"), ("coriander", "1 bunch coriander"), ("coriander", "1 tsp coriander"), ("coriander", "coriander"), ("fenugreek", "1 tsp fenugreek seeds"), ("fenugreek", "1 cup fenugreek leaves"), ("fenugreek", "2 fenugreek")):
        add("R34", "t30_verdict", s, cap.t30_verdict(k, s))
    for rule, s, q, u in (("R13", "***Icing***", "1", None), ("R23", "1 cup no added salt, chopped tomatoes", "1", "cup"), ("R23", "1 cup low fat, plain yogurt", "1", "cup"), ("R32", "1 cup chopped", "1", "cup"),
                          ("R35", "1 cup dressing", "1", "cup"), ("R36", "dressing 2", None, None), ("R37", "2 cups fresh blueberries", "2", "cups"), ("R37", "1 cup chopped fresh spinach", "1", "cup"),
                          ("R40", "1 cup dairy-free yogurt", "1", "cup"), ("R40", "1 cup dairy-free cream cheese", "1", "cup"), ("R42", "200 g beef mince 5% fat", "200", "g"), ("R42", "100 g dark chocolate 70% cocoa", "100", "g"),
                          ("R43", "Oil- 1 tbsp", None, None), ("R43", "Dressing- 2:", "2", None)):
        add(rule, "build, amount %s %s" % (q or "none", u or ""), s, built(s, q, u))
    both = next(k for k in sorted(ctx.s3) if re.fullmatch(r"2 cups [a-z]+ and [a-z]+", k))       # a printed line of AND-OR-PHRASES.csv, whole and with `;` behind it
    for s in (both, both + ";"): add("D5", "build, and/or line of AND-OR-PHRASES.csv", s, built(s, "2", "cups"))
    for s in ("no added salt", "low fat"): add("R23", "qualifier_phrase", s, "a qualifier" if cap.qualifier_phrase(s) else "not a qualifier")
    for st, n in (("1 AND (2 OR 3)", 3), ("1 OR 2", 3), ("(1 OR 2", 2), ("", 2)): add("E6", "structure_ok, %d foods" % n, st or "(empty)", "readable" if cap.structure_ok(st, n) else "not readable")
    return rows


def sample(run, ctx):
    unclear = {r["food"].strip().lower() for r in csv.DictReader(open(ROOT / "input/masters/not-main/UNCLEAR.csv", encoding="utf-8", newline="")) if (r.get("food") or "").strip()}
    rows, count, wrong, several = [], collections.Counter(), 0, []
    switch(LEFTOVER)
    for part in sorted(run.glob("p*")):
        ctx.t = cap.Tally(); ctx.dom = None
        lists = {}
        for name in ("MIXED", "UNCLEAR-LINES"):
            with open(part / f"capture/{name}.csv", encoding="utf-8", newline="") as fh:
                lists[name] = {left.csv_key(r) for r in csv.DictReader(fh)}
        with open(part / "leftover/changes.csv", encoding="utf-8", newline="") as fh:
            want = {(r["printed line"], r["rule"], r["state"]) for r in csv.DictReader(fh)}
        have = set()
        for line in open(part / "capture/lines.jsonl", encoding="utf-8"):
            j = json.loads(line)
            if j["state"] != "unknown": continue
            k, kind = left.record_key(j), "several foods" if j.get("foods") else "one food"
            rule, state, result = "", "unknown", ""
            on = next((n for n, keys in lists.items() if k in keys), "")
            if on: rule = f"not read again: on {on}.csv"
            elif cap.line_optional(j["raw"], j.get("group")) != bool(j.get("optional")): rule = "not read again: optional mark would change"
            elif kind == "one food" and (j.get("phrase") or "").strip().lower() in unclear: rule = "not read again: food on UNCLEAR.csv"
            else:
                if kind == "several foods": several.append(j)
                got = (left.several_foods if j.get("foods") else left.one_food)(j, ctx, unclear)
                if got and got[2] != "unknown":
                    rule, state, result = got[0], got[2], shown(got[1]); have.add((j["raw"], rule, state))
                else: rule = "read again, stays unknown"
            count[(kind, rule, state)] += 1
            rows.append((part.name, kind, j["raw"], " | ".join(i.get("phrase") or "" for i in (j.get("foods") or [j])), rule, state, result))
        wrong += len(want ^ have)
    print(f"{len(rows)} unknown lines replayed; {wrong} differences with changes.csv", flush=True)
    for k, n in sorted(count.items()): print(f"  {n:5d}  {' | '.join(k)}", flush=True)
    return rows, several, unclear


def carry_over(ctx, several, unclear):
    """The same and/or line, read again after a line without an amount and after `1 cup milk`: the reading takes the amount of the previous line."""
    switch(LEFTOVER)
    empty = {"phrase": "dressing", "food": "dressing", "qualifiers": [], "master_food": "", "classification": ""}
    bread = {"phrase": "bread", "food": "bread", "qualifiers": [], "master_food": "bread", "classification": "WHEAT"}
    made = {"raw": "1 cup dressing and bread", "quantity": "1", "unit": "cup", "optional": False, "food_relation": "and", "foods": [bread, empty]}
    rows = []
    for source, j in [("written", made)] + [("sample", j) for j in several]:
        res = []
        for raw, q, u in (("Milk", None, None), ("1 cup milk", "1", "cup"), (j["raw"], j.get("quantity"), j.get("unit"))):
            ctx.t.raw, ctx.t.ln = raw, {"raw": raw, "quantity": q, "unit": u}
            got = left.several_foods(j, ctx, unclear)
            res.append("%s, %s: %s" % (got[0], got[2], shown(got[1])) if got else "stays unknown")
        rows.append((source, j["raw"], *res, "yes" if len(set(res)) > 1 else "no"))
    print(f"{len(rows) - 1} and/or lines of the sample read again after two previous lines; result differs on {sum(r[-1] == 'yes' for r in rows[1:])}; written example differs: {rows[0][-1]}", flush=True)
    return rows


def main():
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "work/v0.1-check-line-writer"
    print("switches of the capture that the leftover step does not set:", sorted((CAPTURE | P0) - LEFTOVER - left.RUN_P0),
          "| set only here:", sorted((LEFTOVER | left.RUN_P0) - CAPTURE - P0), flush=True)
    ctx = cap.make_ctx(); ctx.junkcheck = {}; ctx.dom = None
    out = [("leftover-detail-cases.csv", ("rule", "printed line", "quantity", "unit", "site", "state after the capture", "capture: reason for no food", "phrase left by the capture, or relation",
            "would be read again", "leftover rule", "state", "reason for no food", "phrase", "food -> master food"), cases(ctx)),
           ("leftover-detail-checks.csv", ("rule", "function", "input", "result"), checks(ctx))]
    rows, several, unclear = sample(run, ctx)
    out += [("leftover-detail-lines.csv", ("part", "kind", "printed line", "phrase left by the capture", "where the line leaves the step", "state", "food -> master food"), rows),
            ("leftover-detail-carry-over.csv", ("source", "printed line", "after a line without amount", "after 1 cup milk", "with its own amount", "result differs"), carry_over(ctx, several, unclear))]
    for name, head, data in out:
        with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([head, *data])
        print(f"{len(data)} rows in docs/flow-map/{name}", flush=True)


if __name__ == "__main__":
    main()
