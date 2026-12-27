"""Writes docs/flow-map/examples.md: each example line, step by step, from the traced example run. Reads only.

    venv/bin/python tools/flow_map_examples.py

Reads docs/flow-map/trace-calls.csv (tools/line_trace.py merge), docs/flow-map/trace-lines.csv and the recipes of the
run, work/flow-map/examples/p0/load/recipes.db (read only). A step shows, in run order, each named operation (TEXT, TEST, FIELDS) that
changed the text or the fields, or whose test answered yes; the result of the step comes last. The check run of the
writer (`dry`) is not repeated. Helper lookups (unit words, singular forms, list loading) are left out, and so is the
food the amount reader guesses on its way, because the loader and the writer drop it: both are in trace-calls.csv.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "docs/flow-map"
DB = ROOT / "work/flow-map/examples/p0/load/recipes.db"
STEPS = (("load", "Load (amount reading)"), ("capture", "Capture (food reading)"), ("leftover", "Leftover pass"),
         ("write", "Line writer"), ("raw", "Raw flag"))
AMOUNTS = ("quantity", "unit", "unit_standard", "alt_quantity", "alt_unit", "alt2_quantity", "alt2_unit", "amounts",
           "q", "u", "aq", "au", "aq2", "au2")
# function -> plain sentence. Kinds: text (shown when the text changed), test (shown when yes), fields (shown when read)
TEXT = {
    "apply": "site rule changed the text",
    "_furniture": "list marks and page leftovers removed",
    "reorder": "amount moved to the front",
    "clean": "characters tidied for the amount reader",
    "gate": "part of the line set aside before the amount is read",
    "clean_raw": "line cleaned for reading",
    "strip_such_as": "`such as` examples dropped",
    "colon_pick": "text around the colon chosen",
    "strip_amount": "amount and unit removed from the front",
    "strip_quantity": "only the number removed, the unit word kept, for comparison",
    "drop_loader_amount": "amount found by the loader removed where it stands",
    "drop_after_food_amount": "amount after the food removed",
    "drop_after_food_unit": "split unit word after the food removed",
    "comma_split": "cut at the comma",
    "count_split": "count after the food taken out",
}
TEST = {
    "is_heading": "the line is a heading",
    "no_amount": "the loader read no quantity and no unit",
    "printed_quantity_start": "the printed line starts with a quantity",
    "salt_pepper_line": "the line holds only salt or pepper",
    "salt_first_comma_list": "the line is a comma list that starts with salt",
    "amount_after_food": "an amount with a unit stands after the first word",
    "count_after_food": "a count stands after the food",
    "mid_line_quantity": "a number stands after the first word",
    "approx_quantity_start": "the line starts with about / around and a quantity",
    "line_start_ignore": "the line starts with a text on the line-start list",
    "garlic_clove_line": "garlic with clove(s): clove stays a unit",
    "spice_clove_after_amount": "cloves is the spice, not a unit",
    "site_heading_match": "a site rule calls the line a heading",
    "line_optional": "the line is optional",
}
FIELDS = {
    "split": "amount, unit and the other words split",
    "line_amount": "amount read by the line pattern",
    "amount_shape": "a sum, or a range with the unit printed twice, was read",
    "read_line": "result, the fields the loader passes on",
    "read_phrase": "phrase read",
    "match_food": "longest master food in the phrase",
    "yield_master": "zest / juice / rind / peel gives its own master food",
    "take_clause": "part after a comma, `;` or in brackets kept as a qualifier",
    "non_latin_reason": "phrase refused as not English",
    "build": "result",
    "extract": "amount read again by the writer's own copy, result",
    "unit_from_capture_food": "unit corrected against the food",
    "item_amounts": "an amount read for each food",
    "cups": "weight of the line in cups",
    "form_of": "the printed words show a form that is not fresh",
}


def load(value):
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return value


def args(row):
    return {k: load(v) for k, v in (load(row["arguments before"]) or {}).items()}


def show(v):
    """A text, a list of words or a food row as one readable text."""
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        v = " ".join(v).replace(" ,", ",")
    if isinstance(v, str):
        return f"`{visible(v)}`" if v.strip() else "nothing"
    return "nothing" if v in (None, [], {}) else f"`{json.dumps(v, ensure_ascii=False)}`"


def visible(s):
    """Control characters are written as [U+0002], so that a printed line shows them. A back quote is a plain quote."""
    return "".join(f"[U+{ord(c):04X}]" if ord(c) < 32 or 127 <= ord(c) < 160 else c for c in s).replace("`", "'")


def words(d):
    """The filled fields of a dict, as `name: value`."""
    out = []
    for k, v in d.items():
        if k in ("raw", "_row", "ld", "file", "_via") or v in (None, "", [], False, {}):
            continue
        if k == "qualifiers":
            v = ", ".join(q["word"] if isinstance(q, dict) else str(q) for q in v)
        elif k in ("foods", "phrases", "amounts"):
            v = " | ".join(x if isinstance(x, str) else "; ".join(str(x[n]) for n in x if x[n] and n in
                           ("quantity", "unit", "food", "word", "master_food")) for x in v)
        out.append(f"{k} `{visible(str(v))}`")
    return ", ".join(out) or "nothing"


def text_line(name, a, back):
    """`before` -> `after` of a text operation, or None when nothing changed."""
    first = next((a[k] for k in ("text", "line", "raw", "toks") if k in a), None)
    if name in ("apply", "gate"):
        head, kept = back
        if head == first or (head is None and not kept):
            return None if head == first else f"{show(first)} → not parsed here"
        return f"{show(first)} → {show(head)}" + (f", set aside: {show(kept)}" if name == "gate" and kept else "")
    if name == "colon_pick":
        return None if back[1] == first else f"{show(first)} → {show(back[1])}"
    if name == "comma_split":
        return f"{show(first)} → food part {show(back[0])}, tails " + ", ".join(show(t) for t in back[1]) if back[1] else None
    if name == "count_split":
        return f"{show(first)} → {show(back[1])}, count {show(back[0])}"
    same = (" ".join(first) if isinstance(first, list) else str(first)) == (" ".join(back) if isinstance(back, list) else str(back))
    return None if same else f"{show(first)} → {show(back)}"


def field_line(name, a, back, row):
    if back in (None, "", [], {}, [None, None]) and name != "take_clause":
        return None
    if name == "take_clause":
        if not a["c"].strip():
            return None
        changed = load(load(row["arguments changed"] or "{}").get("quals", "null"))
        return f"{show(a['c'])} → qualifier" if changed else f"{show(a['c'])} → not on the list, dropped"
    if name == "read_line":
        return words(back[0])
    if name in ("split", "line_amount", "extract"):
        if name == "line_amount" and not any(back.values()):
            return None
        plain = {"q": "quantity", "u": "unit", "aq": "second quantity", "au": "second unit", "phrase": "words", "phrases": "words",
                 "prep": "rest", "relation": "joined by"}
        if name == "extract":
            return words({k: back.get(k) for k in AMOUNTS})
        return words({plain[k]: " | ".join(v) if isinstance(v, list) else v for k, v in back.items() if k in plain and v})
    if name == "read_phrase":
        if back[0] != "items":
            return f"{show(a['text'])} → no food, reason `{back[1]}`"
        return f"{show(a['text'])}, a phrase from AND-OR-PHRASES.csv" if a.get("stage3") else None
    if name == "match_food":
        food, master, _, note = back
        note = f", note `{note}`" if note else ""
        return f"{show(a['toks'])} → food {show(food)}, " + (f"master `{master['food']}` ({master['file']})" if master else "no master food") + note
    if name == "yield_master":
        return f"{show(a['food_toks'])} and `{a['part']}` → master `{back['food']}`"
    if name == "build":
        return words({k: v for k, v in back[0].items() if k not in AMOUNTS}) + f"; state `{back[1]}`"
    if name == "unit_from_capture_food":
        return None if back == a["amt"] else words(back)
    if name in ("cups",):
        return f"{back:g}"
    if name == "non_latin_reason":
        return f"{show(a['phrase'])} → {back}"
    return words(back) if isinstance(back, dict) else show(back)


LAST = {"read_line", "build", "extract"}      # the outer call of a step: it starts first and gives the result
INNER = {"clean", "reorder"}                  # these run inside `split`


def in_order(step, rows):
    """The calls with a result after the calls that made it: `split` after its tidying, the outer call at the end."""
    out, last, held = [], [], None
    for r in rows:
        name = r["function"]
        if name in TEXT or name in TEST or name in FIELDS:
            if held and name not in INNER:
                out.append(held)
                held = None
            if name in LAST:
                last += [r] if (step, name) != ("load", "extract") else []
            elif name == "split":
                held = r
            else:
                out.append(r)
    return out + ([held] if held else []) + last


def step_items(step, rows):
    out, seen = [], set()
    for r in in_order(step, rows):
        name = r["function"]
        a, back = args(r), load(r["value given back"])
        if name in TEXT:
            line = text_line(name, a, back)
            say = TEXT[name]
        elif name in TEST:
            line, say = ("yes" if back is True else None), TEST[name]
        elif name in FIELDS:
            line, say = field_line(name, a, back, r), FIELDS[name]
        else:
            continue
        item = f"{say} (`{name}`)" + ("" if line in (None, "yes") else f": {line}")
        if line and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def stored(con, url, raw):
    found = con.execute("SELECT recipe_name, is_raw, ingredients FROM recipes WHERE url = ?", (url,)).fetchone()
    line = next(x for x in json.loads(found[2]) if x["raw"].strip() == raw.strip())
    return found[0], found[1], line


def stored_items(line):
    keep = ("raw_clean", "quantity", "quantity_min", "quantity_max", "unit", "unit_standard", "alt_quantity", "alt_unit", "amounts",
            "group", "optional", "food", "phrase", "qualifiers", "master_food", "classification", "classification_2",
            "classification_3", "food_relation", "structure", "no_food_reason", "line_state")
    out = [f"{k}: {words({k: line[k]}).split(' ', 1)[1]}" for k in keep if line.get(k) not in (None, "", [], False)]
    if not line.get("quantity") and not line.get("amounts"):
        out.insert(0, "quantity: none")
    for n, f in enumerate(line.get("foods") or [], 1):
        out.append(f"food {n}: " + words({k: f[k] for k in f if k in ("quantity", "unit", "food", "phrase", "qualifiers", "master_food",
                                                                      "classification", "classification_2", "food_state")}))
    return out


def main():
    csv.field_size_limit(sys.maxsize)
    rows = {}
    for r in csv.DictReader(open(MAP / "trace-calls.csv", newline="")):
        rows.setdefault(r["line"].strip(), {}).setdefault(r["step"].split("/")[1], []).append(r)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    text = ["# Example lines, step by step", "",
            "Each line below was printed by a recipe page and went through the traced example run. For every step, the operations that "
            "changed the text or the fields are listed in the order they ran, and the tests that answered yes. The last block is what the "
            "run stored. The question for each line: is that an accurate processing of the printed line by the pipeline flow?", "",
            "- `[U+0002]` stands for an invisible control character that is part of the printed line on that page.",
            "- A step that lists nothing left the line as it was.",
            "- Written by `tools/flow_map_examples.py` from `docs/flow-map/trace-calls.csv`. Every call is in that file.", ""]
    case = None
    for t in csv.DictReader(open(MAP / "trace-lines.csv", newline="")):
        if t["case"] != case:
            case = t["case"]
            text += [f"## {case[0].upper()}{case[1:]}", ""]
        name, raw_flag, line = stored(con, t["address"], t["line"])
        text += [f"### `{visible(line['raw'])}`", "", f"- Recipe: {visible(name)}, {t['address']}"]
        for step, title in STEPS:
            got = step_items(step, rows[t["line"].strip()].get(step, []))
            none = "nothing changed"
            if step == "leftover":
                got, none = [], "not read again, because the capture did not leave it unknown"
            elif step == "raw" and step not in rows[t["line"].strip()]:
                none = "set to not raw without scoring, because the recipe holds an alcohol or junk food"
            elif step == "load":
                loaded = got
            elif step == "write" and got[:-1] == loaded[:-1]:
                got = ["amount read again by the writer's own copy, same result"]
            text += [f"- {title}" + ("" if got else f": {none}")]
            text += [f"  - {x}" for x in got]
        text += ["- Stored"] + [f"  - {x}" for x in stored_items(line)]
        text += [f"  - raw flag of the recipe: {dict([('1', 'raw'), ('0', 'not raw')]).get(raw_flag, 'empty')}", ""]
    (MAP / "examples.md").write_text("\n".join(text), encoding="utf-8")
    print(f"{sum(x.startswith('### ') for x in text)} lines in docs/flow-map/examples.md")


if __name__ == "__main__":
    main()
