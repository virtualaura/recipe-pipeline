"""Example lines for docs/flow-map/04-load-detail-CC.md, read by the functions of the load step itself.

    venv/bin/python tools/flow_map_load_detail.py      -> docs/flow-map/load-detail-cases.csv, docs/flow-map/load-detail-checks.csv

load-detail-cases.csv: one row per example line: the text after each stage of the reading, the reader that gave the result, and the amount
fields the loader would store; the last column is the amount after the second reading of recipes/ingredient_json_write.py. load-detail-checks.csv: the smaller functions (heading test, times, servings, address key, language).
The lines are written for the test of one rule each; they are not taken from recipes. Pure reading: no recipe and no database is written.
The known foods are read with the same queries as phase5/lines.py load_phrases, on read-only connections.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from phase5 import ingredient_lines_v2 as lines_v2, line_rules_v2, lines  # noqa: E402
from phase5.common import recipes_db  # noqa: E402
from phase5.line_heading import is_heading  # noqa: E402
from phase5.recipe_language import label_for  # noqa: E402
from recipes import ingredient_json_write as writer, loader  # noqa: E402

OUT = ROOT / "docs/flow-map"
HEAD = ("rule", "printed line", "heading of the group", "site", "heading test", "after the site rule, list marks and reorder", "part that is read",
        "part set aside before the split", "split: quantity", "split: unit", "split: food words", "split: words set aside", "reader", "food guess (dropped)",
        "stored amounts", "amounts after the second reading of the line writer")
CASES = (                                                           # rule, line, group, site
    ("C2", "Self Raising Flour: 275g self-raising flour", None, "recipecialist.com"),
    ("C3", "Onion 1 Count", None, "vivachefs.com"),
    ("D1", "2 cups mac &amp; cheese", None, ""), ("D2", "- 2 cups flour", None, ""), ("D2", "null 2 cups flour", None, ""),
    ("D3", "▢ 2 cups flour", None, ""), ("D4", "2 cups flour Add To Cart", None, ""), ("D6", "1 cup half & half", None, ""),
    ("D6", "1 cup half n half", None, ""),
    ("E1", "1, tbsp, Parsley", None, ""), ("E2", "brown sugar: 1/4 cup", None, ""), ("E2", "pepper - a pinch", None, ""),
    ("E3", "Butter 2 tbsp", None, ""), ("E4", "ham: 1/4 pound, shaved", None, ""), ("E2", "Garnish: 2 lemon wedges", None, ""),
    ("F1", "1/4 cup plus 2 Tbsp. olive oil", None, ""), ("F2", "6 tablespoons olive oil, plus a little for coating", None, ""),
    ("F2", "Parmesan, grated, plus extra for serving 50 g", None, ""),
    ("F3", "2 eggs plus 1 egg yolk", None, ""), ("F3", "1 cup sugar plus 2 tablespoons", None, ""), ("F3", "1 cup sugar plus 2 tablespoons for dusting", None, ""),
    ("F4", "1 teaspoon each: salt, paprika, cumin", None, ""), ("F6", "Optional: fresh basil", None, ""),
    ("F6", "To serve: spinach leaves, burger buns, red onion and tomatoes", None, ""), ("F7", "Zest of 1 lemon", None, ""),
    ("F7", "The juice of 1 lemon", None, ""), ("F7", "juice of lemon", None, ""), ("F8", "Topping:", None, ""),
    ("F9", "1 cup cheese, such as cheddar", None, ""), ("F9", "1 handful berries like blueberries", None, ""),
    ("G3", "1 ⁄ 4 cup sugar", None, ""), ("G4", "2 egg(s)", None, ""), ("G5", "1-1/2 cups all-purpose flour", None, ""),
    ("G6", "30g/1oz butter", None, ""), ("G6", "1 cup / 240 ml milk", None, ""), ("G7", "2 cans (14 1/2 ounces each) black beans", None, ""), ("G8", "1 tsp garam masala [गरम मसाला]", None, ""),
    ("G11", "3-to-4 carrots", None, ""), ("H8", "\u0002\u0002 1 small onion, minced", None, ""),
    ("H1", "1½ cups milk", None, ""), ("H1", "1,5 kg potatoes", None, ""), ("H1", "1,000 g flour", None, ""), ("H1", "a few basil leaves", None, ""),
    ("H1", "⅙ cup sugar", None, ""), ("H1", "⅝ cup sugar", None, ""), ("H2", "2–3 carrots", None, ""), ("H2", "2—3 carrots", None, ""), ("H2", "2 to 3 carrots", None, ""),
    ("H3", "1 heaping cup flour", None, ""), ("H3", "2 large eggs", None, ""), ("H4", "1 (14.5 oz) can diced tomatoes", None, ""),
    ("H5", "pinch of salt", None, ""), ("H5", "2 T butter", None, ""), ("H5", "2 t salt", None, ""), ("H5", "1 C. sugar", None, ""), ("H5", "2 EL sugar", None, ""), ("H5", "2 el sugar", None, ""),
    ("H6", "1 can (about 14 oz) diced tomatoes", None, ""), ("H6", "1 can (14.5 oz; 411 g) diced tomatoes", None, ""),
    ("H8", "About 2 cups flour", None, ""),
    ("I1", "A) Sugar", None, ""), ("I1", "*Beaten egg", None, ""), ("I2", "12-ounce can coconut milk", None, ""), ("I2", "2 14-ounce cans chickpeas", None, ""), ("I2", "2 x 400g tins tomatoes", None, ""),
    ("I3", "16-pound duck", None, ""), ("I3", "1 4- to 5-pound chicken", None, ""), ("I5", "A 2-inch piece of ginger", None, ""), ("I6", "1 inch piece of ginger", None, ""),
    ("I6", "5cm piece pandan", None, ""),
    ("J1", "1 cup heavy (whipping) cream", None, ""), ("J2", "2 cloves garlic, minced", None, ""), ("J3", "salt to taste", None, ""),
    ("J4", "2 tbsp butter cut into small pieces", None, ""), ("J5", "1 can tomatoes with juice", None, ""), ("J6", "2 cups oil for frying", None, ""),
    ("J6", "2 cups oil to deep fry", None, ""), ("J7", "8 cobs of corn", None, ""), ("J7", "1 side of salmon", None, ""), ("J7", "dusting of cocoa powder", None, ""),
    ("J7", "1 scoop ice cream", None, ""), ("J7", "2 wedges lemon", None, ""),
    ("J8", "1 onion peeled roughly chopped", None, ""), ("J9", "2 cups freshly grated parmesan", None, ""), ("K1", "1 cup red/green pepper", None, ""),
    ("K1", "salt and pepper and sugar", None, ""), ("K2", "Salt and pepper to taste", None, ""), ("K3", "salt and ground black pepper", None, ""), ("J10", "1/4 of an onion", None, ""),
    ("L1", "1 envelope Lipton® Recipe Secrets® Onion Soup Mix", None, ""), ("L1", "2 tbsp Roland® Olive Oil", None, ""), ("L1", "Magellan® Black Pepper", None, ""), ("L1", "Olive oil", None, ""), ("L1", "olive oil", None, ""),
    ("L2", "6 cups chicken stock, vegetable stock, or water", None, ""), ("L3", "2 orange, red, or yellow bell peppers", None, ""),
    ("L4", "1 cup whole milk", None, ""), ("L5", "2 cups chicken or vegetable stock", None, ""), ("L5", "3 1/2 cups (about 1 pound) pecan or walnut halves", None, ""),
    ("L5", "1 cup butter or olive oil", None, ""), ("L8", "2 thyme sprigs", None, ""), ("L8", "3 bay leaves", None, ""),
    ("L10", "4 boneless, skinless chicken thighs", None, ""), ("L10", "1 cup blueberries, raspberries or strawberries", None, ""),
    ("L11", "0.00 tsp tsp Salt", None, ""), ("L12", "2 cloves", None, ""), ("L12", "20g (knob of ginger, sliced)", None, ""), ("L12", "1 cup ladyfiners", None, ""),
    ("L12", "2 cups zorbleflax", None, ""), ("L12", "1 cup", None, ""),
    ("M4", "1 and 1/2 cups flour", None, ""), ("M1", "one and a half cups flour", None, ""), ("M4", "⅓ cup/90 gms sugar", None, ""), ("M1", "1 stick 113 gr butter", None, ""),
    ("N1", "½ c. + 1 T. + 1 tsp. butter", None, ""), ("N1", "1 cup plus 2 Tbsp. (225 g) granulated sugar", None, ""),
    ("N1", "▢ 1/4 cup plus 2 Tbsp. olive oil", None, ""), ("N2", "1/3 cup to 1/2 cup agave", None, ""), ("N2", "250g-300g of salmon", None, ""),
    ("N2", "250 g – 1½ cups flour", None, ""), ("N2", "2 tablespoons to 1/4 cup oil", None, ""),
    ("O1", "1 cup nuts (optional)", None, ""), ("O3", "½ cup sugar", "For serving", ""), ("O3", "½ cup sugar", "For the sauce", ""),
)
HEADINGS = ("", "For the sauce:", "For the Marinade", "Topping:", "Garnish", "Salt", "Olive oil:", "Preheat:", "1 cup", "2", "chopped", "Finely chopped (optional)", "Serves 4",
            "(makes 12)", "Optional", "Protein: 20g", "2 servings", "----", "1 pinch", "1 large", "Toppings (see notes)", "Toppings of your choice", "*Available at Whole Foods",
            "Cake Mix - delisted", "Pregnant women should avoid raw eggs", "2 eggs", "For the sauce: 2 eggs", "400g tin")
TIMES = ("PT1H30M", "30", "1,440 mins", "About 30 minutes", "1 hour 15 minutes", "1 1/2 hours", "1½ hours", "10-15 minutes", "30 minutes or longer",
         "20 minutes plus chilling", "15 minutes mins", "half an hour", "overnight", "45 seconds", "20 seconds")
SERVINGS = ("4", "4-6", "Serves 4 to 6 people", "6 to 4", "12 cookies, 2 trays", "0", "a crowd")
KEYS = ("https://www.example.com/a/", "http://example.com/a", "http://example.com/A")
LANGUAGE = (                                                       # address, name, lines, method
    ("https://www.epicurious.com/x", "Tarte", ["200 g farine"], ""),
    ("https://example.com/1", "Pancakes", ["2 cups flour", "1 egg"], ""),
    ("https://example.com/2", "Kuchen", ["200 g Mehl", "100 g Zucker"], ""),
    ("https://example.com/3", "Cake", ["200 g Mehl", "2 cups flour"], ""),
    ("https://example.com/4", "Cake", ["200 g Mehl", "100 g Zucker", "2 cups flour"], ""),
    ("https://example.com/5", "", ["2 xyz"], ""), ("https://example.com/6", "", [], ""), ("https://example.com/7", "", ["Brötchen"], ""),
    ("https://example.com/8", "", ["2 TL xyz"], ""), ("https://example.com/9", "", ["민트시럽 우유 설탕 소금 버터"], ""),
)


def known_foods():
    ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    con, known = ro(recipes_db()), {}
    for (p,) in con.execute("SELECT lower(ingredient) FROM ingredients WHERE status='approved'"):
        known[p] = p
    for (p,) in con.execute("SELECT lower(recipe_ingredient) FROM recipe_ingredients WHERE status='approved'"):
        known.setdefault(p, p)
    for p, f in ro(lines.DB).execute("SELECT phrase, food FROM phrase_memory WHERE is_food = 1"):
        known[p] = f
    return known


def visible(text):
    return (text or "").replace("\u0002", "[U+0002]").replace("\x00", "[second amount] ")


def filled(values):
    return json.dumps({k: v for k, v in values.items() if k not in ("raw", "group") and v not in (None, False)}, ensure_ascii=False)


def case(rule, printed, group, site, known, second):
    text, _ = line_rules_v2.apply(site, printed)
    tidy = lines_v2.HALF_AND_HALF.sub("half-and-half", lines_v2.reorder(lines_v2._furniture(text)))
    head, kept = lines_v2.gate(tidy)
    sx = (lines.split(head) if head else None) or {}
    e = lines_v2.extract(text, group, known)
    got, _ = loader.read_line(site, printed, group, known, {})
    food = [f["food"] for f in e["foods"]] if e.get("foods") else [e["food"]] if e.get("food") else []
    again = writer.amounts_of(got, second(site, printed, group))              # before the unit check against the capture's food
    return (rule, visible(printed), group or "", site, "heading" if is_heading(printed) else "", visible(tidy), "(line not read)" if head is None else visible(head),
            visible(kept), sx.get("q") or "", sx.get("u") or "", " + ".join(sx.get("phrases") or [sx.get("phrase") or ""]) if sx else "(no split)", sx.get("prep") or "",
            e.get("_via") or ("food list or parse" if food else "none"), " + ".join(food), filled(got), filled(again))


def main():
    known, second = known_foods(), writer.AmountReader(writer.setup())
    rows = [case(*c, known, second) for c in CASES]
    checks = [("is_heading", t, "heading" if is_heading(t) else "ingredient line") for t in HEADINGS]
    checks += [("to_minutes", t, " ".join(map(str, loader.to_minutes(t)))) for t in TIMES]
    checks += [("servings", t, " to ".join(map(str, loader.servings(t)))) for t in SERVINGS]
    checks += [("key", t, loader.key(t)) for t in KEYS]
    checks += [("label_for", f"{u} | {n} | {'; '.join(ls)}", " | ".join(label_for(u, n, ls, m)) or "(no label)") for u, n, ls, m in LANGUAGE]
    for name, head, data in (("load-detail-cases.csv", HEAD, rows), ("load-detail-checks.csv", ("function", "input", "result"), checks)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([head, *data])
        print(f"{len(data)} rows in docs/flow-map/{name}", flush=True)


if __name__ == "__main__":
    main()
