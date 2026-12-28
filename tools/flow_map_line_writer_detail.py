"""Examples and checks for docs/flow-map/07-line-writer-CC.md, read by the functions of the line writer itself.

    venv/bin/python tools/flow_map_line_writer_detail.py [RUN]      RUN: a sample run folder with p0, p1 ... (default work/v0.1-check-line-writer)

Writes to docs/flow-map/:
- line-writer-detail-cases.csv: one written example per rule of the second amount reading: the text after each stage, the reader that gave the
  result, the amount of the second reading, and the amount of the load. The lines are made for one rule each; they are not taken from recipes.
- line-writer-detail-lines.csv: whole stored lines, built by `build_line`. The food record is typed in here as the leftover pass would give it.
- line-writer-detail-checks.csv: the smaller functions, one call per row.
- line-writer-detail-sample.csv: every line of the sample run built again from the lines the load stored (table stage7_before_image) and the food
  records of the leftover pass: how many lines each rule changed, with up to three real lines, and how many equal the stored line.
Pure reading: no recipe, database, master list or run folder is written.
"""
import collections
import csv
import json
import multiprocessing
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from phase5 import helper_lists as HL, ingredient_lines_v15 as il, line_rules_v15, lines_v15 as lines, masters_io_v15 as MIO  # noqa: E402
from phase5.item_amounts_v15 import item_amounts  # noqa: E402
from phase5.line_optional_v15 import optional_reason  # noqa: E402
from phase5.line_state_v15 import heading_overload  # noqa: E402
from phase5.quantities_v15 import parse_quantity  # noqa: E402
from phase5.raw_clean_v15 import clean_raw  # noqa: E402
from phase5.rule_score_v15 import brand_whole_food, foods_on_line  # noqa: E402
from recipes import ingredient_json_write as writer, loader  # noqa: E402
from tools.flow_map_load_detail import CASES as LOAD_CASES, filled, known_foods, visible  # noqa: E402

OUT = ROOT / "docs/flow-map"
SHIFT = dict(zip("CDEFGHIJKLMN", "CEFGHIJKLMNO"))                     # part letter of the load document -> part letter of this one
MORE = (                                                             # rule, line, group, site
    ("D1", "Butter \x96 2 tbsp", None, ""), ("D2", "111° C water", None, ""), ("D3", "✔️ 1 cup milk", None, ""), ("D3", "1\u200b cup milk", None, ""),
    ("D4", '"1 can or carton of tomato sauce"', None, ""), ("D4", "– 2 cups flour", None, ""), ("D4", '1 cup ""milk"" --', None, ""),
    ("D5", "Water-3/4 cup", None, ""), ("D6", "Sugar – 1cup", None, ""), ("D4", "◦ 2 cups flour", None, ""),
    ("I5", "2 balls mozzarella", None, ""), ("I5", "1 bowl rice", None, ""), ("I5", "1 serving rice", None, ""), ("I5", "2 parts gin", None, ""), ("I5", "1 dozen eggs", None, ""),
    ("I5", "1 rounded tsp salt", None, ""), ("I5", "2 cl gin", None, ""), ("I5", "1 dl milk", None, ""), ("I5", "1 pouch tuna", None, ""), ("I5", "1 p salt", None, ""), ("I5", "1 P salt", None, ""),
    ("K7", "1 round of brie", None, ""), ("K7", "1 round steak", None, ""), ("K7", "1 cob corn", None, ""), ("K9", "1 cup refrigerated pasta", None, ""),
    ("M5", "1 cup tomato and horseradish sauce", None, ""), ("M5", "1 cup cream or milk", None, ""), ("M5", "1 cup corn or peanut oil", None, ""), ("M5", "1 cup vanilla or almond extract", None, ""),
    ("M8", "2 rosemary sprigs", None, ""), ("M9", "1 cup part-skim ricotta", None, ""), ("M9", "1 cup lime Lime juice", None, ""), ("M9", "1 cup rice: cooked", None, ""),
    ("M11", "1 cup sugar and 2 tbsp butter or oil", None, ""), ("M11", "2 cups pasta, chicken or beef stock", None, ""), ("M12", "Serves 4 people", None, ""), ("M12", "Makes about 1 cup", None, ""), ("M12", "Topping", None, ""),
    ("M12", "3 tablespoons (or more) ice water", None, ""), ("M12", "1/2 cup mayonaisse", None, ""), ("L1", "salt 1 & 1/2 tsp", None, ""), ("F3", "egg 1", None, ""), ("I1", ".5 oz lime juice", None, ""),
    ("O2", "2 balls to 3 balls mozzarella", None, ""), ("O2", "1 heaping cup to 2 cups flour", None, ""),
)
CASES = [(SHIFT[r[0]] + r[1:], *rest) for r, *rest in LOAD_CASES if r[0] in SHIFT] + list(MORE)
CASE_HEAD = ("rule", "printed line", "site", "after the site rule", "after the cleaning", "after list marks and reorder", "part that is read", "part set aside", "split: quantity", "split: unit",
             "split: food words", "reader", "amounts of the second reading", "amounts of the load", "amounts taken from")

F = lambda phrase, master="", cl="", cl2="", quals=(): {"phrase": phrase, "food": phrase, "master_food": master, "classification": cl, "classification_2": cl2, "qualifiers": [{"word": q} for q in quals]}
FOODS = (                                                            # rule, line, group, food record of the leftover pass
    ("Q2", "3 bay leaves", None, dict(F("bay leaves", "bay leaves", "HERBS"), state="approved")), ("Q2", "2 cloves garlic", None, dict(F("garlic", "garlic", "VEGGIES"), state="approved")),
    ("Q3", "2 cloves cloves", None, dict(F("cloves", "cloves", "SPICES"), state="approved")),
    ("Q4", "2 zzqfood sprigs", None, dict(F("zzqfood", "", ""), state="unknown")), ("Q4", "2 thyme sprigs", None, dict(F("thyme", "thyme", "HERBS"), state="approved")),
    ("Q1", "3 bay leaves or 1 tsp thyme", None, dict(state="approved", food_relation="or", structure=None, foods=[F("bay leaves", "bay leaves", "HERBS"), F("thyme", "thyme", "HERBS")])),
    ("S1", "* 1 cup milk", "", dict(F("milk", "milk", "DAIRY"), state="approved")), ("S1", "1 cup  milk", None, dict(F("milk", "milk", "DAIRY"), state="approved")),
    ("T1", "2 cloves garlic, minced", None, dict(F("garlic", "garlic", "VEGGIES:ROOT:GARLIC", quals=("minced",)), state="approved")),
    ("T2", "2 cups zzqfood", None, dict(F("zzqfood"), state="unknown")), ("T2", "2 paper cups", None, dict(F("paper cups", "paper cups", "NOT FOOD"), state="reject")),
    ("T2", "2 cups milk", None, dict(F("milk", "milk", "DAIRY"), state="pending")),
    ("T3", "Serves 4 people", None, dict(F("Serves 4 people"), no_food_reason="heading", state="approved")), ("T3", "Glaze 2", None, dict(F("Glaze", "glaze", "SWEETS"), no_food_reason="heading", state="approved")),
    ("T3", "1 batch pie dough (see recipe)", None, dict(F("pie dough", "pie dough", "BAKERY"), no_food_reason="pointer", state="approved")),
    ("U5", "1 tablespoon minced fresh basil or 1 teaspoon dried basil", None, dict(state="approved", food_relation="or", foods=[F("fresh basil", "basil", "HERBS"), F("dried basil", "basil", "HERBS")])),
    ("U5", "2 cups chicken or vegetable stock", None, dict(state="approved", food_relation="or", foods=[F("chicken stock", "chicken stock", "STOCK"), F("vegetable stock", "vegetable stock", "STOCK")])),
    ("U5", "1 cup milk and cream", None, dict(state="approved", food_relation="and", foods=[F("milk", "milk", "DAIRY"), F("cream", "cream", "DAIRY")])),
    ("U7", "1 cup (240 ml) milk and 2 tbsp sugar", None, dict(state="approved", food_relation="and", foods=[F("milk", "milk", "DAIRY"), F("sugar", "sugar", "SWEET")])),
)
SPLITS = (                                                           # line, phrases as captured
    ("1 tablespoon minced fresh basil or 1 teaspoon dried basil", ["fresh basil", "dried basil"]), ("2 cups chicken or vegetable stock", ["chicken stock", "vegetable stock"]), ("2 cups chicken or vegetable stock", ["chicken", "vegetable stock"]),
    ("1 egg and a banana", ["egg", "banana"]), ("1 egg and a cup milk", ["egg", "milk"]), ("1 cup half & half or 1 cup milk", ["half and half", "milk"]), ("* 1 cup milk or 1 cup cream", ["milk", "cream"]),
    ("1 cup (240 ml) milk and 2 tbsp sugar", ["milk", "sugar"]), ("1 stick 113 gr butter or 1 cup oil", ["butter", "oil"]), ("1-1/2 cups milk or 2 cups cream", ["milk", "cream"]), ("1 lemon, zested and juiced", ["lemon zest", "lemon juice"]),
    ("2 cups boiled rice and 1 tbsp oil", ["rice", "oil"]), ("1 cup sugar or 2 cups boiled rice, 1 tbsp oil", ["sugar", "oil"]), ("Zest and 2 tbsp juice", ["zest", "juice"]), ("1 cup milk", ["milk"]), ("1 cup milk and 1 cup cream", ["milk", ""]),
)
NUMBERS = ("1", "1 1/2", "1-1/2", "1½", "1 ½", "½", "⅙", "1,000", "1,5", "1.5", ".5", "2-3", "2 to 3", "2–3", "1/2 to 3/4", "1/3 to 1/2", "a", "half a", "a few", "one", "11/2", "3/2", "2/12 to 3", "8/12", "225/8", "50/50", "3 to 2", "0", "2-inch", "1 inch", "5cm", "0.3333", "1 14/2")
UNITS = ("cups", "C", "T", "T.", "t", "tbsp.", "cloves", "leaves", "tins", "packet", "pkg", "inches", "cobs", "side", "scoop", "dozen", "EL", "el", "P", "p", "heaping", "zzq")
CLEAN = ("Butter\x96 2 tbsp", "Spaccatella n° 171", "111° C water", "✔️ 1 cup milk", "1 cup Tyson® milk", "- 1 cup milk", '"1 cup milk"', "1 cup milk --", "1 cup milk -- cold", "''1 cup milk", "1. milk",
         "Water-3/4 cup", "Water –3/4 cup", "Water– 3/4 cup", "semi-sweet", "V-8 juice", "omega-3 oil", "Level-1", "1 lb-2 lb beef", "2 cups (480 ml)-3 cups milk", "https://a.example/spice-50g-m/", "twelve-2 cups", "Sugar – 1cup", "1cup flour",
         "1 cup – 200g flour", "Salt – 1tsp, sugar", "Bake – 40C", "Potato - Chorizo – 1cup", "\x02\x02 1 cup milk")
OPTIONAL = (("1 cup nuts (optional)", None), ("1 tsp thyme, plus more for garnish (optional)", None), ("Suggested: lime wedges", None), ("Optionally basil", None), ("Basil, can optionally be omitted", None), ("To serve: basil", None), ("Garnish: 2 lemons", None),
            ("For the sauce: basil", None), ("basil", "To serve"), ("basil", "Garnish:"), ("basil", "For the sauce"), ("basil", "Toppings"), ("basil", None))
PAIRS = (("sugar", "sugar syrup", "or"), ("milk", "milk", "or"), ("half-and-half", "heavy cream", "or"), ("corn", "peanut oil", "or"), ("chicken", "vegetable stock", "or"), ("garlic", "onion powder", "and"), ("butter", "olive oil", "or"), ("cranberry", "raspberry gelatin", "or"),
         ("vanilla bean paste", "extract", "or"), ("cream", "milk", "or"), ("milk", "zzqfood", "or"), ("zzqfood", "olive oil", "or"), ("salt", "black pepper", "and"))
FOOD_LINES = ("salt and pepper and sugar", "2 cups pasta, chicken or beef stock", "1 cup sugar and 2 tbsp butter or oil", "1 lemon, zest and juice", "zest and juice", "1 cup butter and/or oil", "1 cup chickpeas, rinsed and drained", "2 tbsp cornstarch mixed with water", "1 cup milk or other liquid", "Garlic (minced) 4 Clove")
BRANDS = ("Olive oil", "olive oil", "Red Wine", "2 cups Stock", "1 cup Heinz tomato soup", "1 cup zzq Mix of the day and more", "Tyson® chicken", "Rice")
BAD = ("quantity ''", "line_state 'done'", "key prep added", "unit_standard 'x'", "qualifier `unsalted` not in the food")


def failures():
    """Names of the checks that a good line fails after one change."""
    good = lambda: writer.build_line({"raw": "1 cup milk", "group": None}, dict(F("milk", "milk", "DAIRY"), state="approved"), {"quantity": "1", "unit": "cup"})
    changes = (lambda d: d.update(quantity=""), lambda d: d.update(line_state="done"), lambda d: d.update(prep="x"), lambda d: d.update(unit_standard="x"), lambda d: d.update(qualifiers=[{"word": "unsalted"}]))
    rows = []
    for name, change in zip(BAD, changes):
        line = good()
        change(line)
        rows.append(("W", "check_line and check_line_v14, one change", name, "; ".join(writer.check_line(line) + writer.check_line_v14(line, {})) or "none failed"))
    return rows


def changed_masters():
    """The check run on one made-up recipe whose masters-files.csv names another hash for one file: the rows of summary.csv that are not 0."""
    row, rows = writer.capture_map()["milk"], []
    with tempfile.TemporaryDirectory() as t:
        run, db = Path(t) / "leftover", Path(t) / "a.db"
        run.mkdir()
        labels = {k: row.get(k) for k in ("classification", "classification_2", "classification_3")}
        (run / "lines.jsonl").write_text(json.dumps(dict(F("milk", "milk"), **labels, raw="1 cup milk", optional=False, state="approved")) + "\n")
        (run / "recipes.tsv").write_text("id,lines_total,lines_approved,lines_unknown,lines_reject,lines_pending\n1,1,1,0,0,0\n")
        MIO.write_file_hashes(str(run))
        listed = (run / MIO.MASTERS_FILES_CSV).read_text().splitlines()
        (run / MIO.MASTERS_FILES_CSV).write_text("\n".join([listed[0], listed[1][:-4] + "0000", *listed[2:]]) + "\n")
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE recipes (id TEXT, url TEXT, domain TEXT, ingredients TEXT, language TEXT)")
        con.execute("INSERT INTO recipes VALUES ('1', 'u', 'd', ?, 'en')", (json.dumps([{"raw": "1 cup milk", "group": None}]),))
        con.commit()
        con.close()
        writer.dry_run(str(run), str(Path(t) / "dry"), str(db))
        with open(Path(t) / "dry/summary.csv", newline="") as fh:
            rows = [r for r in csv.reader(fh) if r[0].startswith(("FAILED", "master files")) and r[1] != "0"]
    return [("W", "dry_run, one master file with another hash", "summary.csv, rows that are not 0", "; ".join(" = ".join(r) for r in rows))]


def ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def case(rule, printed, group, site, known, first, reader):
    raw = printed
    ruled, _ = line_rules_v15.apply(site, raw)
    text = clean_raw(ruled, keep="°")
    tidy = il.HALF_AND_HALF.sub("half-and-half", il.reorder(il._furniture(text)))
    head, kept = il.gate(tidy)
    sx = (lines.split(head) if head else None) or {}
    e = il.extract(text, group, known)
    food = e.get("foods") or e.get("food")
    fresh, (got, _) = reader(site, raw, group), loader.read_line(site, raw, group, first, {})
    taken = writer.amounts_of(got, fresh)
    has = lambda d: any(d.get(k) for k in (*writer.AMOUNT_KEYS, "amounts"))
    return (rule, visible(raw), site, visible(ruled) if ruled != raw else "", visible(text), visible(tidy), "(line not read)" if head is None else visible(head), visible(kept), sx.get("q") or "", sx.get("u") or "",
            " + ".join(sx.get("phrases") or [sx.get("phrase") or ""]) if sx else "(no split)", e.get("_via") or ("food list or parse" if food else "none"),
            filled({k: v for k, v in fresh.items()}), filled({k: got.get(k) for k in (*writer.AMOUNT_KEYS, "amounts")}), "second reading" if has(fresh) else "load" if has(taken) else "no amount in either")


def built(rule, raw, group, cap, first, reader):
    got, _ = loader.read_line("", raw, group, first, {})
    line = writer.build_line(got, cap, reader("", raw, group))
    before = writer.amounts_of(got, reader("", raw, group))
    show = {k: v for k, v in line.items() if v not in (None, False, []) and k != "foods"}
    foods = [{k: v for k, v in f.items() if v not in (None, [])} for f in line["foods"] or []]
    return (rule, raw, "; ".join(f["phrase"] for f in cap.get("foods") or [cap]), before["quantity"] or "", before["unit"] or "", json.dumps(show, ensure_ascii=False), json.dumps(foods, ensure_ascii=False) if foods else "",
            "; ".join(writer.check_line(line)) or "none failed")


def checks():
    rows = [("R", "parse_quantity", t, "%s | %s" % parse_quantity(t)) for t in NUMBERS]
    rows += [("V", "UNITS.csv standard", u, HL.unit_standard(u) or "(none)") for u in UNITS]
    rows += [("D", "clean_raw, ° kept", visible(t), visible(clean_raw(t, keep="°"))) for t in CLEAN]
    rows += [("S1", "clean_raw, as raw_clean", visible(t), visible(clean_raw(t)) if writer.needs_clean_raw(t) else "(raw_clean empty)") for t in CLEAN]
    rows += [("B", "optional_reason, heading %s" % (g or "none"), t, optional_reason(t, g) or "(required)") for t, g in OPTIONAL]
    rows += [("B", "stored_key", f"{t} | {d}", str(writer.stored_key({"raw": t, "group": None}, d)[0])) for t, d in (("1 cup  milk", "a.example"), ("Header, 2 waffles", "boarshead.com"), ("Header, 2 waffles", "a.example"))]
    rows += [("U", "item_amounts, foods %s" % " / ".join(p), t, "none: amount stays on the line" if (r := item_amounts(t, p)) is None else str(r)) for t, p in SPLITS]
    rows += [("Y", "heading_overload", f"{h} of {n}", "held" if heading_overload(h, n) else "not held") for h, n in ((3, 10), (4, 10), (1, 1), (0, 0))]
    app = lines.app_foods()
    rows += [("M5", "two_foods", f"{a} {rel} {b}", " + ".join(il.two_foods(a, b, rel, app, {}, app) or ["(refused)"])) for a, b, rel in PAIRS]
    rows += [("M11", "foods_on_line", t, "%s [%s]" % (" + ".join(r[0]), r[1] or "one food") if (r := foods_on_line(t)) else "(nothing)") for t in FOOD_LINES]
    rows += [("M1", "brand_whole_food", t, brand_whole_food(t) or "no") for t in BRANDS]
    return rows + failures() + changed_masters()


EFFECTS = ("lines", "built line equals the stored line", "built line differs from the stored line", "C site rule changed the text", "D cleaning changed the text", "P second reading used", "P load used: second reading empty", "P no amount in either reading",
           "P second reading used, load had no amount", "P second reading used, other quantity or unit than the load", "Q unit removed: last word of the food", "Q unit added: count word behind the food",
           "R quantity stored, no number", "S raw_clean stored", "T no-food line", "T no-food line that keeps an amount", "U several foods", "U several foods, amount for every food", "U several foods, amount on the line", "U several foods, no amount",
           "U amount for every food, second measure or sum still on the line", "V unit stored, no standard", "V standard unit that ends in a full stop", "no amount stored, a digit or fraction on the line, food line", "no amount stored, line starts with a control character")


def part(folder):
    """Counts, distinct lines and examples of one part of the sample run."""
    known = writer.setup()
    cap, counts, _ = writer.load_capture(str(folder / "leftover"))
    con, reader, seen = ro(folder / "load/recipes.db"), writer.AmountReader(known), collections.defaultdict(collections.Counter)
    via, plain = collections.Counter(), reader.extract
    last = {}

    def recorded(text, group, foods):
        e = plain(text, group, foods)
        last[(text, group)] = "sum" if e.get("amounts") else e.get("_via") or ("food list or parse" if e.get("food") or e.get("foods") else "none")
        return e
    reader.extract = recorded
    for rid, dom, after, before in con.execute("SELECT r.id, r.domain, r.ingredients, b.ingredients FROM recipes r JOIN stage7_before_image b ON b.recipe_id = r.id"):
        if rid not in counts:
            continue
        for stored, want in zip(json.loads(before), json.loads(after)):
            raw, group = stored["raw"], stored.get("group")
            c = cap[writer.stored_key(stored, dom)[0]]
            fresh = reader(dom, raw, group)
            line, amt = writer.build_line(stored, c, fresh), writer.amounts_of(stored, fresh)
            done = writer.unit_from_capture_food(amt, raw, c)
            has = lambda d: any(d.get(k) for k in writer.AMOUNT_KEYS) or bool(d.get("amounts"))
            ruled = line_rules_v15.apply(dom, raw)[0]
            text = clean_raw(ruled, keep="°")
            via[last[(text, group)]] += 1
            several, foods = line["foods"] is not None, line["foods"] or []
            per = several and bool(foods[0]["quantity"])
            kept = has(line) or per
            hit = {"lines": 1, "built line equals the stored line": line == want, "built line differs from the stored line": line != want, "C site rule changed the text": ruled != raw, "D cleaning changed the text": text != " ".join(ruled.split()),
                   "P second reading used": has(fresh), "P load used: second reading empty": not has(fresh) and has(stored), "P no amount in either reading": not has(fresh) and not has(stored), "P second reading used, load had no amount": has(fresh) and not has(stored),
                   "P second reading used, other quantity or unit than the load": has(fresh) and has(stored) and (amt["quantity"], amt["unit"]) != (stored.get("quantity"), stored.get("unit")),
                   "Q unit removed: last word of the food": bool(amt["unit"]) and not done["unit"], "Q unit added: count word behind the food": not amt["unit"] and bool(done["unit"]),
                   "R quantity stored, no number": bool(line["quantity"]) and line["quantity_min"] is None, "S raw_clean stored": line["raw_clean"] is not None, "T no-food line": bool(line["no_food_reason"]), "T no-food line that keeps an amount": bool(line["no_food_reason"]) and has(line),
                   "U several foods": several, "U several foods, amount for every food": per, "U several foods, amount on the line": several and not per and has(line), "U several foods, no amount": several and not kept,
                   "U amount for every food, second measure or sum still on the line": per and has(line), "V unit stored, no standard": bool(line["unit"]) and not line["unit_standard"],
                   "V standard unit that ends in a full stop": any((o.get(k) or "").endswith(".") for o in [line, *foods] for k in ("unit_standard", "alt_unit_standard", "alt2_unit_standard")),
                   "no amount stored, a digit or fraction on the line, food line": not kept and not line["no_food_reason"] and bool(re.search(r"[\d½⅓⅔¼¾⅛⅜⅝⅞⅙⅚]", raw)), "no amount stored, line starts with a control character": not kept and bool(re.match(r"\s*[\x00-\x08\x0e-\x1f\x7f-\x9f]", raw))}
            for k, yes in hit.items():
                if yes:
                    seen[k][raw if k not in ("lines", "built line equals the stored line") else ""] += 1
    return dict(seen), via


def sample(run):
    folders, t = sorted(run.glob("p[0-9]*")), time.time()
    total, via = collections.defaultdict(collections.Counter), collections.Counter()
    with multiprocessing.Pool(min(8, max(1, multiprocessing.cpu_count() - 2))) as pool:
        for i, (seen, v) in enumerate(pool.imap_unordered(part, folders), 1):
            for k, c in seen.items():
                total[k].update(c)
            via.update(v)
            print(f"sample part {i} / {len(folders)}, {time.time() - t:.0f} s", flush=True)
    rows = []
    for k in EFFECTS:
        real = [visible(x) for x, _ in total[k].most_common() if x][:12]
        rows.append((k, sum(total[k].values()), len([x for x in total[k] if x]) or "", *(real + [""] * 12)[:12]))
    return rows + [(f"M reader: {k}", n, "", *[""] * 12) for k, n in via.most_common()]


def main():
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "work/v0.1-check-line-writer"
    known, first = writer.setup(), known_foods()
    reader = writer.AmountReader(known)
    out = (("cases", CASE_HEAD, [case(*c, known, first, reader) for c in CASES]),
           ("lines", ("rule", "printed line", "foods as captured (typed in)", "quantity before the unit check", "unit before the unit check", "stored line (empty keys left out)", "foods of the stored line", "check_line"), [built(*c, first, reader) for c in FOODS]),
           ("checks", ("rule", "function", "input", "result"), checks()),
           ("sample", ("what", "lines", "different printed lines", *(f"example {i}" for i in range(1, 13))), sample(run.resolve())))
    for name, head, data in out:
        with open(OUT / f"line-writer-detail-{name}.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([head, *data])
        print(f"{len(data)} rows in docs/flow-map/line-writer-detail-{name}.csv", flush=True)


if __name__ == "__main__":
    main()
