"""One real printed line for each way the capture treats a comma, read by the functions of the pipeline: the loader's amount
reader, then the capture. Pure reading: no recipe, no database, no master list is written.

    venv/bin/python tools/flow_map_commas.py      -> docs/flow-map/comma-cases.csv

The loader takes its known foods from the databases; here they come from the master lists, so a unit can be read differently on some lines
(`1 thyme sprig, leaves picked`, left out for that reason). The lines come from the files of
docs/results and docs/flow-map, except the celery line, which is named in CC-HANDOVER-INGREDIENT-WORK-19-22DEC2026.md of
recipe-global-database. `unit emptied` = the same line as capture saw it on 19 and 20 December, when it read finished recipes.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ingredient-cleanup/capture-v3")]
OUT = ROOT / "docs/flow-map/comma-cases.csv"
HEAD = ("case", "printed line", "unit given to the capture", "quantity", "unit", "food", "master food", "qualifiers",
        "later parts left out of the food", "reason without food", "state")
CASES = (
    ("later part on the qualifier list", "1 brown onion, diced"),
    ("later part not on the qualifier list", "1/2 small onion, finely chopped"),
    ("several later parts", "1 sweet pepper, any variety, chopped"),
    ("later part names the juice or zest", "1 lemon, juiced"),
    ("only qualifiers before the comma", "4 boneless, skinless chicken breasts"),
    ("food found only with both parts joined", "7-to-8-pound bone-in, skin-on pork shoulder"),
    ("a whole qualifier phrase first", "One 10-lb bone-in, fully cooked, spiral-sliced ham"),
    ("salt first, then foods", "Salt, freshly ground pepper"),
    ("a second food after the comma, not after salt", "1 lime, juiced, plus 2 limes cut into wedges"),
    ("and/or on the line, known", "2 cloves of garlic, peeled and chopped"),
    ("and/or on the line, not known", "1 block firm tofu, drained and pressed between paper towels"),
    ("unit word before the comma", "1 lemongrass stalk, white part only, sliced"),
    ("unit word before the comma", "1 small garlic clove, minced"),
    ("unit word before the comma", "2 celery stalks, finely chopped"),
    ("unit word before the comma, unit emptied", "2 celery stalks, finely chopped"),
    ("such as after the comma", "Tbsp. neutral cooking oil, such as canola or grapeseed oil"),
    ("comma inside brackets", "3 tbsp Fresh cilantro (chopped, for garnish)"),
    ("amount after the comma", "Smoked paprika, 1 teaspoon"),
    ("comma inside a number", "1,5kg beef brisket"),
    ("comma right after the amount", "75, ml, Coconut Milk"),
    ("no amount on the line", "garlic cloves, crushed"),
)


def reader():
    """One function: (printed line, empty the unit) -> the values of HEAD after the first two."""
    import CC__capture_body_v3_15 as cap
    from phase5 import ingredient_json_write_v15 as writer
    from phase5.loader_v2 import read_line
    from pipeline.records import CAPTURE_TESTS
    tests = set(CAPTURE_TESTS)
    cap.TESTS.update(tests - cap.P0_TESTS | cap.PO_ON)
    cap.P0_ON.update(tests & cap.P0_TESTS)
    ctx, known = cap.make_ctx(cap.MASTERS), writer.setup()

    def read(raw, empty_unit=False):
        line, _ = read_line("", raw, None, known, {})
        if empty_unit:
            line.update(unit=None, unit_standard=None)
        ctx.t.ignored.clear()
        got, state = cap.build(raw, line, ctx)
        foods = got.get("foods") or [got]
        words = [q["word"] if isinstance(q, dict) else q for f in foods for q in f.get("qualifiers") or []]
        return ("emptied" if empty_unit else "as read", line["quantity"] or "", line["unit"] or "",
                " | ".join(f.get("food") or "" for f in foods), " | ".join(f.get("master_food") or "" for f in foods),
                " | ".join(words), " | ".join(ctx.t.ignored), got.get("no_food_reason") or "", state)
    return read


def main(out=OUT):
    read = reader()
    rows = [(case, line, *read(line, case.endswith("unit emptied"))) for case, line in CASES]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([HEAD, *rows])
    print(f"{len(rows)} lines in {Path(out).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
