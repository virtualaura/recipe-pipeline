"""Example lines for docs/flow-map/05-load-detail-CC.md, read by the functions of the capture step itself.

    venv/bin/python tools/flow_map_capture_detail.py  -> docs/flow-map/capture-detail-cases.csv, docs/flow-map/capture-detail-checks.csv

capture-detail-cases.csv: one row per example line: the loader's quantity and unit, the reading copy, and what the capture gives.
capture-detail-checks.csv: the smaller functions (cleaning, heading test, line starts, clause role and others) and the word lists in use.
The lines are written for the test of one rule each, or quoted from the code; they are not a count of anything in the recipes. Pure
reading: no recipe, no database and no master list is written. The amounts come from the load step, with the known foods of
tools/flow_map_load_detail.py (read-only connections). "unit emptied" = the loader's unit is
taken away before the capture reads the line.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from phase5.helper_lists import optional_word_texts  # noqa: E402
from phase5.line_heading_v15 import is_heading  # noqa: E402
from phase5.line_optional_v15 import optional_reason  # noqa: E402
from phase5.raw_clean_v15 import clean_raw  # noqa: E402
from pipeline.records import CAPTURE_TESTS  # noqa: E402
from recipes import capture as cap  # noqa: E402
from recipes.loader import read_line  # noqa: E402
from tools.flow_map_load_detail import known_foods  # noqa: E402

OUT = ROOT / "docs/flow-map"
HEAD = ("rule", "printed line", "heading of the group", "site", "loader quantity", "loader unit", "stored quantity", "reading copy", "optional", "state", "reason without food",
        "relation", "phrase", "food", "master food", "labels", "qualifiers", "parts left out", "note", "review list")
CASES = (                                                           # rule, line, [group, site, "unit emptied"]
    ("B2", "Salt (optional)"), ("B2", "1 cup sugar, plus more for dusting (optional)"), ("B3", "Suggested: 1 cup rice"), ("B4", "1 tsp salt, can optionally be omitted"),
    ("B5", "Garnish: 1 lemon"), ("B6", "1/2 cup powdered sugar", "Glaze: (Optional)"), ("B7", "1/2 cup powdered sugar", "Glaze"),
    ("C2", "1 cup \u0093sugar\u0094"), ("C4", "[U+0002][U+0002] 1 small onion, minced"), ("C8", "2 cups [plain] yogurt"), ("C9", "1 cup oil (such as canola or grapeseed)"),
    ("C9", "1 cup neutral oil, such as canola or grapeseed oil"), ("C9", "1 cup neutral oil like canola or grapeseed oil"),
    ("D1", "Header, For the 2 pies", None, "boarshead.com"), ("D1", "Header, 2 onions", None, "boarshead.com"), ("D1", "Header, 2 onions", None, "example.com"), ("D2", "1 cup"), ("D2", "2"), ("D3", "For the sauce:"),
    ("D4", "Olive oil"), ("D4", "2 eggs"), ("D4a", "Two eggs"), ("D4b", "Salt"), ("D4b", "Freshly ground black pepper to taste"), ("D4b", "Cayenne, salt & pepper to taste"), ("D4b", "Salt and pepper to season"),
    ("D4c", "Cherry tomatoes 1 cup, halved"), ("D4c", "Bread mix 15kg"), ("D4d", "Onion 1"), ("D4d", "Eggs x 2"), ("D4e", "About 24 sage leaves"), ("D4f", "Butter for a 9 inch pan"),
    ("D4g", "Salt, freshly ground pepper"), ("D4g", "Paprika, salt"), ("D5", "Onion 1-2"),
    ("D6", "Mix well 2 eggs"), ("D6", "This makes 12 rolls"), ("D6", "To make 2 pies"), ("D6", "For the salad: 2 tomatoes"), ("D6", "1 recipe pie crust"), ("D6", "1 recipe filling (recipe below)"), ("D6", "Recipe makes 12"),
    ("D7", "Preheat 1 oven"), ("D7", "Add 2 cups flour"), ("D7", "Step 1: 2 eggs"), ("D7", "Serve with 2 cups rice"), ("D7", "Serve with 2 xyz"), ("D7", "To garnish 2 lemons"), ("D8", "***2 cups flour***"),
    ("E1", "1 tsp Salt (or to taste)"), ("E1", "1/2 cup sugar"), ("E1", "1 cup half & half"), ("E1", "1 cup milk/cream"), ("E2", "Salt and pepper to taste"), ("E2", "SaLt and pepper to taste"),
    ("E3", "1 block firm tofu, drained and pressed between paper towels"), ("E3", "(마리브리자드)민트시럽_700ml*6ea/box 20ml"), ("E4", "Herbs & Spices"), ("E5", '"1 can or carton of tomato sauce"'),
    ("E5", '"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"'),
    ("F2", ": 2 cups flour"), ("F3", "Note: 2 eggs"), ("F4", "Garnish: 1 lemon"), ("F4", "For dressing: 2 tomatoes"), ("F5", "1 cup: sugar"), ("F6", "2 tomatoes:"), ("F7", "1 lemon: juice"), ("F8", "Butter: 100 g melted"),
    ("F9", "Dressing base: 2 tbsp olive oil"),
    ("G1", "1 cup walnuts, optional"), ("G3", "1 cup coconut (see page 9)"), ("G3", "1 cup xyzzy (see page 9)"), ("G4", "1 cup peas (fresh or frozen)"), ("G4", "1 cup peas (fresh, frozen, or canned)"),
    ("G4", "1 cup oil (olive or vegetable)"), ("G5", "1 lemon (juiced)"), ("G5", "1 onion (chopped)"), ("G5", "1 onion (from the garden)"), ("G5", "1 lemon (zest and juice)"), ("G5", "3 tbsp Fresh cilantro (chopped, for garnish)"),
    ("G6", "1 cup flour (sifted"), ("G7", "2 cups flour; sifted, divided"), ("G7", "1 cup milk;cream"),
    ("H1b", "2 cups of flour"), ("H1b", "2 cups 3 flour"), ("H1c", "4 scoops protein powder"), ("H1c", "2 grains of paradise"), ("H1c", "4 Part baked rustic bread rolls"), ("H1d", "1 table spoon sugar"),
    ("H1e", "1 x 200g can tomatoes"), ("H1e", "Tbsp. sugar"), ("H1f", "2 sprinkles of sugar"), ("H2a", "2 large cloves garlic"), ("H2b", "Garlic – 1 clove"), ("H2b", "Smoked paprika, 1 teaspoon"),
    ("H3", "2 celery stalks, finely chopped"), ("H3", "4 cube steak"), ("H3", "1 leaf lettuce"), ("H3", "2 cloves garlic, minced"), ("H4", "Butter - 1 tea spoon"),
    ("H4", "2 celery stalks, finely chopped", None, "", "unit emptied"), ("H4", "[U+0002][U+0002] 1 small garlic clove, minced"),
    ("H5", "1cup finely shredded low-moisture part-skim mozzarella cheese 1/4 cup grated Parmesan cheese"), ("H6", "[U+0002][U+0002] 2 to 3 pounds chicken pieces"),
    ("I2", "4 boneless, skinless chicken breasts"), ("I2", "2 cups organic, unbleached flour"), ("I3", "7-to-8-pound bone-in, skin-on pork shoulder"), ("I4", "One 10-lb bone-in, fully cooked, spiral-sliced ham"),
    ("I4", "1 cup no added salt, chopped tomatoes"), ("I5", "1 brown onion, diced"), ("I6a", "1 tsp salt, black pepper"), ("I6a", "1 onion, black pepper"), ("I6a", "Salt, pepper, paprika"),
    ("I6b", "1 lemon, juiced"), ("I6c", "1 sweet pepper, any variety, chopped"), ("I7", "Zest of 1 lemon"), ("I7", "1 tsp grated zest of lemon"), ("I7", "1 cup pickle juice from the jar"), ("I7", "1 cup lemon juice from concentrate"),
    ("I8", "1/4 teaspoon cloves"), ("J1", "1 cup flour**"), ("J1", "1 cup m*lk"), ("J2", "1 cup no-salt-added black beans"), ("J2", "1 tbsp low-sodium soy sauce"), ("J2", "1 cup Salt Free Butter"),
    ("J3", "2 fat garlic cloves"), ("J3", "3 cloves of garlic"), ("J4", "1 tsp salt pepper"), ("J5", "1 tsp sea salt from the mill"), ("J5", "1 lb salt cod"), ("J6", "1 can Use tuna stored in water"), ("J6", "2 cups your favorite salsa"),
    ("J7", "2 cups oil for frying"), ("J7", "2 tbsp butter to grease the pan"), ("J7", "2 cups Oil For Frying"), ("J7", "1 cup liquid egg substitute"), ("J8", "1 cup butter - cold kind"), ("J8", "1 cup HEWITT'S - milk"),
    ("J8", "Salt (नमक) – to taste"), ("J8", "2 tbsp butter - 30 g"), ("J9", "1 cup 牛奶"), ("J9", "1 tsp sale e pepe"), ("J9", "2 Solanum lycopersicum"),
    ("K2", "2 eggs"), ("K2", "2 Eggs."), ("K3a", "1 cup Success® White Rice"), ("K2", "1 envelope Lipton® Recipe Secrets® Onion Soup Mix"), ("K3b", "1 bunch Broccolini®"), ("K3c", "(1) Tyson® Crispy Chicken Strip"),
    ("K3c", "1/2 cup Blue Plate® Mayonnaise"), ("K4", "1 cup chopped fresh thyme leaves"), ("K4", "1 cup zorbleflax"), ("K5a", "1 cup rice rice"), ("K5b", "1 green apple"), ("K5c", "1 cup dried string pasta"),
    ("K5d", "1 cup frozen corn kernels"), ("K5e", "2 blended Scotch whisky"), ("K5e", "1 packet Vegetable Cream Soup Mix"), ("K5f", "1 cup butter flour"), ("L1", "1 cup chopped"),
    ("L2", "2 oranges, juiced"), ("L2", "1 cup orange zest"), ("L3", "1 tsp coriander"), ("L3", "1 bunch coriander"), ("L3", "2 coriander"), ("L3", "1 tsp fenugreek"), ("L3", "1 bunch fenugreek"),
    ("L4", "1 cup xyzzy sauce"), ("L4", "2 sauce"), ("L5", "About 2 sauce"), ("L6", "2 large eggs"), ("L6", "1 tbsp English Worcestershire sauce"), ("L7", "1 stick of butter (unsalted)"), ("L7", "1 cup butter, unsalted"),
    ("L8", "1 cup dairy-free cheddar cheese"), ("L8", "1 cup dairy-free milk"), ("L8", "1 cup dairy free milk"), ("L8", "1 cup non-dairy cheese"),
    ("M1", "1 large sausage casing"), ("M4", "1/2 teaspoon lemon juice, and rind, or soda, or nutmeg"), ("M4", "1/2 tsp EACH thyme, oregano, basil, rosemary, black pepper OR 1 tsp Italian Seasoning"),
    ("N1", "Oil- 1 tbsp"), ("N1", "Two zorble -"), ("N2", "1 lb ground beef, 80% lean 20% fat"), ("N3", "100 g dark chocolate 70% cocoa"),
)
CLEAN = ("\u0093Salt\u0094", "GIMBER N°1", "110° to 115° water", "▢ 2 cups flour", "🧄 2 cloves garlic", "\u0002 2 eggs", "- 2 cups flour", "- * 2 cups flour", '"2 cups flour"', "2 cups flour --",
         "2 cups -- sifted -- flour", "Water–3/4 cup", "Water-3/4 cup", "Level-1 flour", "semi-sweet", "2-3 carrots", "1 lb-2 lb beef", "omega-3 eggs", "Butter, melted-7 tbsp", "Sugar – 1cup",
         "Flour 1cup", "Salt – 1tsp, sugar", "1 cup – 200g flour", "Lipton® Tea™", "mac &amp; cheese", "2 cups\u00a0flour")
HEADINGS = ("", "*When eating raw eggs", "Cake Mix - delisted", "*Available at Whole Foods", "(makes 12)", "You'll need", "Toppings of your choice", "2 servings", "(optional)", "To serve", "----", "Finely chopped (optional)",
            "Serves 4", "Optional toppings", "Protein: 20g", "1 large", "400g tin", "1 pinch", "For the Marinade", "Garnish", "Olive oil:", "For the sauce: 2 eggs", "Salt")


def visible(text):
    return (text or "").replace("\u0002", "[U+0002]").replace("\u0093", "[U+0093]").replace("\u0094", "[U+0094]").replace("\u00a0", "[U+00A0]")


def setup():
    tests = set(CAPTURE_TESTS)                                       # as recipes/capture.py main() does with the list of pipeline/records.py
    cap.TESTS.update(tests - cap.P0_TESTS | cap.PO_ON)
    cap.P0_ON.update(tests & cap.P0_TESTS)
    return cap.make_ctx(cap.MASTERS), known_foods()


def case(ctx, known, rule, printed, group=None, site="", emptied=""):
    raw = cap.ws(printed.replace("[U+0002]", "\u0002"))
    line, _ = read_line(site, raw, group, known, {})
    if emptied:
        line.update(unit=None, unit_standard=None)
    ctx.t, ctx.dom, ctx.rid, ctx.non_latin = cap.Tally(), site, "", []
    got, state = cap.build(raw, dict(line, group=group), ctx)
    foods, t = got.get("foods") or [got], ctx.t
    join = lambda f: " | ".join(f(x) for x in foods)
    words = join(lambda x: ", ".join(q["word"] if isinstance(q, dict) else q for q in x.get("qualifiers") or []))
    labels = join(lambda x: " + ".join(filter(None, (x.get("classification"), x.get("classification_2"), x.get("classification_3")))))
    note = [k[0] for k in t.brand] + (["tie"] if t.ties else []) + (["no such master: " + k for k in t.part_no_row])
    lists = [n for n, v in (("MIXED: " + "; ".join(v[1] for v in t.mixed.values()), t.mixed), ("UNCLEAR-LINES", t.unclear), ("NON-LATIN", ctx.non_latin)) if v]
    row = (rule, printed + (" (unit emptied)" if emptied else ""), group or "", site, line["quantity"] or "", line["unit"] or "", got.get("quantity") or "", clean_raw(raw), "yes" if got["optional"] else "", state,
            got.get("no_food_reason") or "", got.get("food_relation") or "", join(lambda x: x.get("phrase") or ""), join(lambda x: x.get("food") or ""),
            join(lambda x: x.get("master_food") or ""), labels, words, " | ".join(t.ignored), "; ".join(note), "; ".join(lists))
    return tuple(visible(v) for v in row)


def main():
    ctx, known = setup()
    rows = [case(ctx, known, *c) for c in CASES]
    checks = [("clean_raw", visible(t), visible(clean_raw(t))) for t in CLEAN]
    checks += [("is_heading", t, "heading" if is_heading(t) else "not a heading") for t in HEADINGS]
    checks += [("optional_reason", f"{t} | {g or ''}", optional_reason(t, g) or "required") for t, g in
               (("Salt (optional)", None), ("1 cup sugar, plus more (optional)", None), ("Suggested: rice", None), ("Garnish: lemon", None), ("1 lemon", "To Serve:"), ("1 lemon", "Sauce"))]
    checks += [("clause_role", t, cap.clause_role(t)) for t in ("chopped", "finely chopped", "juiced", "for garnish", "peeled and chopped", "Diced.")]
    lists = {"switches on": sorted(cap.TESTS), "switches for the second reading": sorted(cap.P0_ON), "labels that make a line optional": sorted(optional_word_texts(kinds=("label",))),
             "count words behind the food": sorted(cap.COUNT_UNITS), "container words after a bare number": sorted(cap.MEASURE_WORDS), "two-word measures": sorted(" ".join(p) for p in cap.MEASURE_PHRASES)}
    checks += [("list: " + k, len(v), ", ".join(v)) for k, v in lists.items()]
    for text in ("no added salt", "low fat"):
        checks.append(("qualifier_phrase", text, "yes" if cap.qualifier_phrase(text) else "no; after the amount words are taken off: " + " ".join(cap.strip_amount(text.split(), set()))))
    checks += [("unit word (UNITS.csv capture_strips=yes)", w, "yes" if cap.is_unit(w, "capture_strips") else "no") for w in ("no", "can", "part", "stalk", "leaf", "cube", "large")]
    checks += [("amount_after_food", t, "yes" if cap.amount_after_food(t) else "no") for t in ("Bread mix 15kg", "Cherry tomatoes 1 cup, halved")]
    checks += [("clean_raw then is_heading", t, "heading" if is_heading(clean_raw(t)) else "not a heading") for t in ("*When eating out", "*Available at Whole Foods")]
    second = set(cap.P0_ON)
    for on in (True, False):                                         # N1: the same line with and without the second reading
        cap.P0_ON.clear()
        cap.P0_ON.update(second if on else ())
        checks += [("second reading " + ("on" if on else "off"), t, case(ctx, known, "N1", t)[HEAD.index("state")]) for t in ("Oil- 1 tbsp", "Two zorble -", "1 cup olive oil.")]
    cap.P0_ON.update(second)
    foods = ctx.M.values()
    checks += [("count", "entries in the master lists", len(ctx.M)), ("count", "printed lines in AND-OR-PHRASES.csv", len(ctx.s3)),
               ("count", "entries whose label starts with NOT FOOD or NON-FOOD (state reject)", sum(str(r["classification"]).upper().startswith(("NOT FOOD", "NON-FOOD")) for r in foods)),
               ("count", "relations in AND-OR-PHRASES.csv", "; ".join(f"{r or '(empty)'} {n}" for r, n in cap.collections.Counter(v[1] for v in ctx.s3.values()).most_common()))]
    for name, head, data in (("capture-detail-cases.csv", HEAD, rows), ("capture-detail-checks.csv", ("function", "input", "result"), checks)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([head, *data])
        print(f"{len(data)} rows in docs/flow-map/{name}", flush=True)


if __name__ == "__main__":
    main()
