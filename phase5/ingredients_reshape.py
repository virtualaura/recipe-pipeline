"""The new JSON shape for one stored ingredient line. The report mode reads state/phase5.db and writes nothing to it.

reshape_line removes `phrase` and `phrases`, adds `raw_clean`, `quantity_min`, `quantity_max`, `no_food_reason` and any missing `alt2_*`,
recomputes the three `*_standard` units with `std_unit`, turns an empty `word` or `food` into null, and fixes the key order.
A line with a pack count and a pack size holds the total in the main amount and the count in `alt_*`: `2 (15-ounce) cans` is 30 ounce, alt 2 cans.
Plan: INGREDIENT-CLEANUP-PLAN-04NOV2026.md, step 1.

output/reshape-report-<stamp>.csv  lines per action, every quantity shape with its result, unit changes, unknown keys, size
output/reshape-check-<stamp>.csv   each check of --check, passed or failed, and 50 random recipes to read

    venv/bin/python -m phase5.ingredients_reshape --report
    venv/bin/python -m phase5.ingredients_reshape --backup state/phase5-reshape-test.db
    venv/bin/python -m phase5.ingredients_reshape --apply --db state/phase5-reshape-test.db
    venv/bin/python -m phase5.ingredients_reshape --check state/phase5-reshape-test.db

--language en limits --report and --apply to recipes with that language. Writing to state/phase5.db needs --real as well.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from functools import lru_cache

from phase5.common import ROOT
from phase5.food_po_rulings import clean_raw, needs_clean_raw
from phase5.lines import FRAC, std_unit

DB = ROOT / "state" / "phase5.db"
OUT_DIR = ROOT / "output"
BATCH = 10_000

KEYS = ("raw", "raw_clean", "quantity", "quantity_min", "quantity_max", "unit", "unit_standard",
        "alt_quantity", "alt_unit", "alt_unit_standard", "alt2_quantity", "alt2_unit", "alt2_unit_standard",
        "prep", "group", "optional", "word", "food", "foods", "food_relation", "no_food_reason",
        "pile", "value", "decided_by")
VALUE_KEYS = ("pile", "value", "decided_by")   # plan v6 step 7: the step 0 line values
REMOVED = ("phrase", "phrases")
UNCHANGED = ("raw", "quantity", "unit", "alt_quantity", "alt_unit", "alt2_quantity", "alt2_unit", "prep", "group", "optional", "foods", "food_relation")
ALLOWED = frozenset(KEYS) | frozenset(REMOVED)

from phase5.quantities import (WORDS, THOUSANDS, PLAIN, FRACTION, MIXED, MIXED_GLYPH, RANGE,  # noqa: E402,F401  moved (25 Nov)
                               _fraction, _number, _tidy, parse_quantity)

PACK = r"cans?|tins?|jars?|bottles?|packages?|pkgs?|packs?|packets?|bags?|box(?:es)?|cartons?|containers?|tubs?|pouch(?:es)?|blocks?|logs?|sachets?|envelopes?"
SIZE = r"oz|ozs|ounces?|g|gr|grm|grams?|gm|ml|mls|milliliters?|millilitres?|l|lit(?:er|re)s?|lbs?|pounds?|fl\.? ?oz|fluid ounces?|kg|cl"
PACK_UNIT = re.compile(rf"(?:{PACK})\.?", re.I)
SIZE_UNIT = re.compile(rf"(?:{SIZE})\.?", re.I)
NUMBER = rf"\d+(?:\.\d+)?(?:[\s-]+\d+/\d+|\s*[{FRAC}])?|\d+/\d+|[{FRAC}]"
# In brackets, straight after the pack, or closing the line: `1 can chickpeas (400g)`, `1 can 10.5 oz, soup`, `1 box cake mix 15.25 ounces`.
SIZE_ON_LINE = re.compile(rf"\(\s*(?:about\s+|approx\.?\s+|approximately\s+|around\s+|~\s*|\+/-\s*)?({NUMBER})\s*-?\s*({SIZE})\b\.?"
                          rf"|\b(?:{PACK})\b[.,]?\s+({NUMBER})\s*-?\s*({SIZE})\b\.?"
                          rf"|\s({NUMBER})\s*-?\s*({SIZE})\.?\s*(?:each\s*)?(?:,[^,]*)?$", re.I)
RANGE_BEFORE = re.compile(r"\d\s*-?\s*[a-z]*\s*(?:to|or|-|–|—)\s*$", re.I)
RANGE_AFTER = re.compile(r"^\s*(?:to|or|-|–|—)\s*[\d.]+\s*-?\s*([a-z]+)", re.I)
POUNDS_AND_OUNCES = re.compile(r"\d\s*-?\s*(?:lbs?|pounds?)\b[.,\s]*\d+\s*-?\s*(?:oz|ounces?)\b", re.I)
SECOND_PACK = re.compile(rf"(?:\bplus\b|\band\b|\+|&)\s*(?:\d|one\b|two\b|three\b)[^,]*\b(?:{PACK})\b", re.I)
SIZE_WORD = re.compile(rf"(?<![^\W\d_])(?:{SIZE}|0z|once)\b", re.I)
EACH_IN_BRACKET = re.compile(rf"\b(?:{PACK})\b\.?\s*[(/][^)]*\b(?:each|per|ea)\b", re.I)
EACH_SIZE = re.compile(r"\b(?:each|per|size|ea)\b", re.I)
NO_UNIT_TAIL = rf"[\s,]*(?:x\s*)?(?:each\s+)?\(?\s*({NUMBER})\s*[-–]?\s*({SIZE}|0z|once)\b\.?(?:\s*/\s*[^()]*?)?\s*\)?\s*(?:\([^)]*\)\.?\s*)?\.?-?\s*({PACK})\b"
DASH_TAIL = rf"(?:\s*(?:to|or|-|–)\s*(\d+(?:\.\d+)?))?\s*[-.]?\s*({SIZE}|0z|once)\b\.?"
LENGTH_UNIT = re.compile(r"(?:inch(?:es)?|in|cm|mm)\.?", re.I)
# `2 cans (800 g)`: per can or the total, the line does not say. `2 envelopes (14g) gelatin` is the total, `2 cans (15 oz)` is per can.
SIZE_AFTER_PACK = re.compile(rf"\b(?:{PACK})\b\.?\s*[(/]\s*(?:about\s*)?(?:[\d{FRAC}.,/\s–-]|to\b)+(?:{SIZE})\b", re.I)
PACK_AFTER_SIZE = re.compile(rf"(?<![^\W\d_])(?:{SIZE}|0z|once)\b\.?\s*(?:\([^)]*\)|/[^,]*?)?\s*\.?-?\s*({PACK})\b", re.I)
DASH = re.compile(r"\d.*[-–—]\s*\d|[{0}]\s*[-–—]".format(FRAC))
GRAMS_OVER_OUNCES = re.compile(r"\d{3}/\d+")
SECOND_MEASURE = re.compile(rf"^\W*\d{{2,4}}\s*/\s*(\d+(?:\.\d+)?\s*[{FRAC}]?|[{FRAC}])\s*({SIZE}|cups?)?\b", re.I)


class UnknownKey(ValueError):
    pass


def _pack_word(raw: str):
    """The pack word straight after the first size on the line. `3-4 pounds tomatoes or 2 13-ounce cans` has none."""
    first, m = SIZE_WORD.search(raw), PACK_AFTER_SIZE.search(raw)
    return m if m and first and first.start() == m.start() else None


def _text(low: float, high: float) -> str:
    low, high = _tidy(low), _tidy(high)
    return str(low) if low == high else f"{low} to {high}"


def _scaled(line: dict, low: float, high: float) -> dict:
    """The third printed measure of one pack, for all the packs: `2 (14 oz/400 g) cans` is 800 g."""
    alt2_low, alt2_high = parse_quantity(line.get("alt2_quantity"))
    return {"alt2_quantity": _text(low * alt2_low, high * alt2_high)} if alt2_low is not None else {}


def _two_sizes(size) -> bool:
    """`14/15 ounces`, `8/9-ounce`, `400/454g`: two sizes joined by a slash, not a fraction."""
    m = FRACTION.fullmatch(str(size).strip())
    return bool(m) and int(m[2]) not in (2, 3, 4, 8)


def _pack_with_size(line: dict, raw: str, quantity, unit: str, alt_unit: str) -> tuple:
    low, high = parse_quantity(quantity)
    size_low, size_high = parse_quantity(line.get("alt_quantity"))
    if size_low is None or _two_sizes(line.get("alt_quantity")):
        return None, {}
    if quantity is None and re.search(rf"(?<!\d)\.{re.escape(str(line.get('alt_quantity')))}", raw):   # `.75 ounce container`: stored without its dot
        return None, {}
    if quantity is None:                                 # `14-ounce can beans` is 14 ounce, like `15 ounce can beans`
        mixed = MIXED.fullmatch(str(line.get("alt_quantity"))) or MIXED_GLYPH.fullmatch(str(line.get("alt_quantity")))
        if mixed or unit.lower().endswith("s"):          # `1 1/4-ounce package`, `15-oz. cans`: how many packs is not stored
            return None, {}
        return "pack no count", {"quantity": line.get("alt_quantity"), "unit": alt_unit, "alt_quantity": None, "alt_unit": None}
    if low is None or (low != 1 and SIZE_AFTER_PACK.search(raw) and not EACH_IN_BRACKET.search(raw)):
        return None, {}
    return "pack total", {"quantity": _text(low * size_low, high * size_high), "unit": alt_unit,
                          "alt_quantity": _text(low, high), "alt_unit": line.get("unit"), **_scaled(line, low, high)}


def _pack_size_on_line(line: dict, raw: str, quantity) -> tuple:
    """`1 can chickpeas (400g)`: the size is on the line but not in the amount keys."""
    low, high = parse_quantity(quantity)
    m = SIZE_ON_LINE.search(raw)
    if low is None or m is None or low < 1 or (low > 1 and not EACH_SIZE.search(raw)):   # `½ block tofu (~5oz)`: the size may already be the half
        return None, {}
    number, size_unit = (m[1], m[2]) if m[1] else (m[3], m[4]) if m[3] else (m[5], m[6])
    start = m.start(1) if m[1] else m.start(3) if m[3] else m.start(5)
    after = RANGE_AFTER.match(raw[m.end():])
    if RANGE_BEFORE.search(raw[:start]) or (after and after[1].lower() == size_unit.rstrip(".").lower()) or _two_sizes(number):
        return None, {}                                  # `14 to 16 ounces`, `450g – 550g`: left as stored; `14 ounces or 400 grams` is one size
    size = _number(" ".join(number.lower().replace("-", " ").split()))
    if not size:
        return None, {}
    return "pack size on line", {"quantity": _text(low * size, high * size), "unit": size_unit.rstrip("."),
                                 "alt_quantity": _text(low, high), "alt_unit": line.get("unit")}


def _pack_no_stored_unit(line: dict, raw: str, quantity) -> tuple:
    """`1 8oz pack strawberries`, `1 (500 g) tub ricotta`, `1 pouch (8.5 ounces) pasta`: a count, a size and a pack, with no stored unit."""
    if quantity is None:                                 # `1 (14 oz.) can milk`, `16- ounce can refried beans`: nothing stored at all
        m = re.match(rf"\W*(?:(\d+|one|two|three|four|a|an)\b(?![./]))?{NO_UNIT_TAIL}", raw, re.I)
        if m is None or re.match(r"\W*\.\d", raw) or _two_sizes(m[2]) or (m[1] is None and m[4].lower().endswith("s")):
            return None, {}
        count, top = (m[1] or "1"), m[2]
        size_unit, pack = m[3], m[4]
    else:
        m = re.match(rf"\W*{re.escape(quantity)}(?![\d./]){NO_UNIT_TAIL}", raw, re.I)   # the count opens the line, so `1` is never the start of `15`
        if m is None:
            first = re.match(rf"\W*{re.escape(quantity)}\s+(?:of\s+)?({PACK})\b", raw, re.I)
            return _pack_size_on_line({**line, "unit": first[1]}, raw, quantity) if first else (None, {})
        count, top, size_unit, pack = quantity, m[1], m[2], m[3]
        if _two_sizes(top):
            return None, {}
    low, high = parse_quantity(count)
    size = _number(" ".join(top.lower().replace("-", " ").split()))
    if low is None or low != high or not size:
        return None, {}
    size_unit = {"0z": "oz", "once": "ounce"}.get(size_unit.lower(), size_unit)
    new = {"quantity": _text(low * size, low * size), "unit": size_unit, "alt_quantity": _text(low, low), "alt_unit": pack}
    return "pack no stored unit", new


def _dash_numbers(quantity: str) -> tuple:
    m = RANGE.fullmatch(" ".join(quantity.lower().split()))
    return (_number(m[1]), _number(m[2])) if m else (None, None)


def _dash(line: dict, raw: str, quantity: str, unit: str) -> tuple:
    low, high = parse_quantity(quantity)
    first, second = _dash_numbers(quantity)
    if first and second and (low is None or low == high) and first == int(first) and SIZE_UNIT.fullmatch(unit) and _pack_word(raw):
        low, high = first, second                        # `2 – 1 oz. packets`, `2- 2oz packages`
    elif low is None or low == high:
        return None, {}
    if LENGTH_UNIT.fullmatch(unit) and high >= 10 * low:   # `1 - 12-inch shell`: a size, not an amount
        return "no amount", {"quantity": None, "unit": None}
    if PACK_UNIT.fullmatch(unit) and high >= 10 * low:     # `2 – 28 can`, `3-750 bottles`: the size has no unit, the count stays
        return "no amount", {"quantity": None, "unit": None, "alt_quantity": _text(low, low), "alt_unit": line.get("unit")}
    extra = {}
    if not unit:
        after = re.search(re.escape(quantity) + DASH_TAIL, raw, re.I)
        if after is None:
            if high >= 10 * low and re.search(re.escape(quantity) + r"\s*(?:\"|″|-?in\b|-?inch|x\s*\d|×)", raw, re.I):   # `1-14" crust`, `1- 13x9 box`
                return "no amount", {"quantity": None}
            return None, {}
        unit = {"0z": "oz", "once": "ounce"}.get(after[2].lower(), after[2])
        extra = {"unit": unit}
        if after[1]:                                     # `1 - 12 to 16 ounce container` is one pack of 12 to 16 ounces
            top = _number(after[1].lower())
            if top is None or low != 1 or top <= high:
                return None, {}
            pack = _pack_word(raw)
            return "pack dash", {"quantity": _text(high, top), "alt_quantity": _text(low, low), "alt_unit": pack[1] if pack else None, **extra}
    if not SIZE_UNIT.fullmatch(unit):
        return None, {}
    m = _pack_word(raw)
    if m is None and low >= 3 and high % 50 == 0 and low * 100 <= high <= (low + 1) * 100:   # `4-500 g pork belly` is 400 to 500 g
        return "hundreds", {"quantity": _text(low * 100, high)}
    if m:
        plural = m[1].lower().endswith("s") and low == int(low)
        is_pack = (low == 1 and high >= 3) or (low == 1 and "litre" in unit.lower()) or (plural and (low <= 6 or (low <= 12 and high >= 3 * low))) or (low <= 4 and high >= 3 * low)
    else:
        is_pack = low <= 4 and high >= 10 * low
    if not is_pack or low < 0.25:                        # `1/5-2 lbs` is a typing error
        return None, {}
    new = {"quantity": _text(low * high, low * high), "alt_quantity": _text(low, low), "alt_unit": m[1] if m else None, **extra}
    alt_low, _ = parse_quantity(line.get("alt_quantity"))
    if alt_low is not None and not line.get("alt2_quantity"):    # `2 – 19 oz (796 mL) cans`: the second measure of all the packs
        new |= {"alt2_quantity": _text(low * alt_low, low * alt_low), "alt2_unit": line.get("alt_unit")}
    return "pack dash", new


def rewrite(line: dict) -> tuple:
    """(kind, new values) when the stored amount keys are wrong for nutrition, else (None, {}). `raw` always keeps the printed line."""
    raw, quantity, unit = line.get("raw") or "", line.get("quantity"), (line.get("unit") or "").strip()
    alt_unit = line.get("alt_unit") or ""
    if POUNDS_AND_OUNCES.search(raw) or SECOND_PACK.search(raw):   # `1 jar (1 lb. 8 oz.)`, `1 28-ounce can plus 1 15-ounce can`: left as stored
        return None, {}
    if PACK_UNIT.fullmatch(unit) and SIZE_UNIT.fullmatch(alt_unit):
        return _pack_with_size(line, raw, quantity, unit, alt_unit)
    if PACK_UNIT.fullmatch(unit) and not alt_unit and not (isinstance(quantity, str) and DASH.search(quantity)):
        return _pack_size_on_line(line, raw, quantity)
    if quantity is None and not unit:
        return _pack_no_stored_unit(line, raw, None)
    if not isinstance(quantity, str):
        return None, {}
    if GRAMS_OVER_OUNCES.fullmatch(quantity) and parse_quantity(quantity)[0] is None and "minute" not in raw.lower():
        m = SECOND_MEASURE.match(raw)
        if m is None:
            return None, {}
        return "second measure", {"quantity": " ".join(m[1].split()), **({"unit": m[2].rstrip(".")} if m[2] else {})}
    if not unit and not DASH.search(quantity):
        return _pack_no_stored_unit(line, raw, quantity)
    if not DASH.search(quantity) or re.search(r"\bto\b", quantity, re.I):
        return None, {}
    return _dash(line, raw, quantity, unit)


def _standard(unit: str | None) -> str | None:
    """`std_unit`, with its `boxes` to `boxe` and `pouches` to `pouche` put right."""
    standard = std_unit(unit)
    return {"boxe": "box", "pouche": "pouch"}.get(standard, standard)


def reshape_line(line: dict, *, valued: dict | None = None, amounts: bool = True) -> dict:
    """The line in the new shape. Reshaping a reshaped line gives the same line.

    Plan v6 step 7: `valued` carries the step 0 values (`pile`, `value`, `decided_by`) and, for an accepted line, the
    step 6 `food`; without it the line keeps the values it has. `amounts=False` leaves the stored amounts as they are:
    the amount rewrites of `rewrite()` (pack totals and the rest) are a known debt for macros and portion sizes."""
    unknown = set(line) - ALLOWED
    if unknown:
        raise UnknownKey(", ".join(sorted(unknown)))
    raw = line.get("raw")
    src = valued or line
    if amounts:
        line = {**line, **rewrite(line)[1]}
    low, high = parse_quantity(line.get("quantity"))
    new = {
        "raw": raw,
        "raw_clean": clean_raw(raw) if needs_clean_raw(raw) else None,
        "quantity": line.get("quantity"),
        "quantity_min": low,
        "quantity_max": high,
        "unit": line.get("unit"),
        "unit_standard": _standard(line.get("unit")),
        "alt_quantity": line.get("alt_quantity"),
        "alt_unit": line.get("alt_unit"),
        "alt_unit_standard": _standard(line.get("alt_unit")),
        "alt2_quantity": line.get("alt2_quantity"),
        "alt2_unit": line.get("alt2_unit"),
        "alt2_unit_standard": _standard(line.get("alt2_unit")),
        "prep": line.get("prep"),
        "group": line.get("group"),
        "optional": line.get("optional"),
        "word": line.get("word") or None,
        "food": line.get("food") or None,
        "foods": line.get("foods"),
        "food_relation": line.get("food_relation"),
        "no_food_reason": line.get("no_food_reason"),
        "pile": src.get("pile"),
        "value": src.get("value"),
        "decided_by": src.get("decided_by"),
    }
    if valued and ("foods" in valued or valued.get("food")):     # step 6 / a PO case (plan v7 5.9 item 2)
        for k in ("food", "foods", "food_relation"):
            if k in valued:
                new[k] = valued[k]
    return new


def reshape_recipe(lines: list) -> list:
    return [reshape_line(line) for line in lines]


def shape_of(text: str) -> str:
    return re.sub(r"\d", "9", text)


def report(language: str | None = None) -> None:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    actions, unknown, units, kinds = Counter(), Counter(), Counter(), {}
    suspect, seen_n = Counter(), Counter()
    suspect_example = {}
    rng = random.Random(5)
    shapes, shape_null, shape_example, null_example = Counter(), Counter(), {}, {}
    bytes_before = bytes_after = 0
    for url, stored_language, stored in con.execute("SELECT url, language, ingredients FROM recipes"):
        actions["recipes language en" if stored_language == "en" else "recipes language other"] += 1
        if language and stored_language != language:
            continue
        actions["recipes"] += 1
        if not stored:
            actions["recipes no ingredients value"] += 1
            continue
        lines = json.loads(stored)
        bytes_before += len(stored.encode())
        if not lines:
            actions["recipes empty list"] += 1
        new_lines = []
        for line in lines:
            actions["lines"] += 1
            if not isinstance(line, dict):
                actions["lines not an object"] += 1
                continue
            extra = set(line) - ALLOWED
            if extra:
                unknown.update(extra)
                actions["lines with an unknown key"] += 1
                continue
            new = reshape_line(line)
            new_lines.append(new)
            if reshape_line(new) != new:
                actions["lines not stable when reshaped twice"] += 1
            kind = rewrite(line)[0]
            if kind:
                actions[f"rewritten: {kind}"] += 1
                seen = kinds.setdefault(kind, [])
                seen_n[kind] += 1
                row = (line.get("raw"), new["quantity"], new["unit"], new["alt_quantity"], new["alt_unit"], url)
                if len(seen) < 300:
                    seen.append(row)
                elif rng.random() < 300 / seen_n[kind]:
                    seen[rng.randrange(300)] = row
            changing = ("quantity", "unit", "alt_quantity", "alt_unit", "alt2_quantity", "alt2_unit") if kind else ()
            if any(new[k] != line.get(k) for k in UNCHANGED if k not in changing):
                actions["lines where an unchanged key differs"] += 1
            low, high = new["quantity_min"], new["quantity_max"]
            if low and high >= 10 * low and low != high:
                suspect["range, max 10 times min or more", new["quantity"], new["unit"]] += 1
                suspect_example.setdefault(("range, max 10 times min or more", new["quantity"], new["unit"]), (line.get("raw"), url))
            m = FRACTION.fullmatch(str(new["quantity"] or ""))
            if m and low and low >= 1 and low == _tidy(int(m[1]) / int(m[2])):
                suspect["fraction 1 or above", new["quantity"], new["unit"]] += 1
                suspect_example.setdefault(("fraction 1 or above", new["quantity"], new["unit"]), (line.get("raw"), url))
            for key in REMOVED:
                actions[f"{key} removed"] += key in line
            actions["raw_clean set"] += new["raw_clean"] is not None
            actions["alt2 keys added"] += "alt2_unit" not in line
            for key in ("word", "food"):
                actions[f"{key} empty string to null"] += line.get(key) == ""
            for key, unit in (("unit_standard", "unit"), ("alt_unit_standard", "alt_unit"), ("alt2_unit_standard", "alt2_unit")):
                if not kind and new[key] != line.get(key):
                    units[key, line.get(unit), line.get(key), new[key]] += 1
            quantity = new["quantity"]
            if quantity is None:
                actions["quantity null"] += 1
                continue
            shape = shape_of(str(quantity))
            shapes[shape] += 1
            shape_example.setdefault(shape, (quantity, new["quantity_min"], new["quantity_max"], line.get("raw"), url))
            if new["quantity_min"] is None:
                shape_null[shape] += 1
                null_example.setdefault(shape, quantity)
                actions["quantity present, min and max null"] += 1
            else:
                actions["quantity parsed"] += 1
                actions["quantity parsed as a range"] += new["quantity_min"] != new["quantity_max"]
        bytes_after += len(json.dumps(new_lines, ensure_ascii=False).encode())
    path = OUT_DIR / f"reshape-report-{stamp}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["section", "item", "lines", "lines_null", "example", "example_min", "example_max", "example_left_null", "example_raw", "example_url"])
        for item, n in actions.items():
            w.writerow(["action", item, n])
        w.writerow(["size", "ingredients bytes before", bytes_before])
        w.writerow(["size", "ingredients bytes after", bytes_after])
        for item, n in unknown.most_common():
            w.writerow(["unknown key", item, n])
        for (key, unit, old, new), n in units.most_common():
            w.writerow(["unit change", f"{key}: {unit!r} from {old!r} to {new!r}", n])
        for kind, seen in kinds.items():
            for raw, quantity, unit, alt_quantity, alt_unit, url in seen:
                w.writerow(["rewritten", kind, "", "", quantity, unit, alt_quantity, alt_unit, raw, url])
        for (kind, quantity, unit), n in suspect.most_common():
            w.writerow(["still suspect", kind, n, "", quantity, unit, "", "", *suspect_example[kind, quantity, unit]])
        for shape, n in sorted(shapes.items(), key=lambda x: (-shape_null[x[0]], -x[1])):
            q, low, high, raw, url = shape_example[shape]
            w.writerow(["quantity shape", shape, n, shape_null[shape], q, low, high, null_example.get(shape, ""), raw, url])
    for item, n in actions.items():
        print(item, n)
    print("bytes before", bytes_before, "after", bytes_after)
    print("unknown keys", dict(unknown))
    print("quantity shapes", len(shapes), "with a null result", sum(1 for s in shapes if shape_null[s]))
    print("largest left null", sorted(shape_null.items(), key=lambda x: -x[1])[:40])
    print("unit changes", sum(units.values()), units.most_common(25))
    print("still suspect", sum(suspect.values()), [(k[1], k[2], n, suspect_example[k][0][:60]) for k, n in suspect.most_common()])
    print("report", path)


def backup(target: str) -> None:
    """A full copy through SQLite's backup, which is safe in WAL mode. Refuses to overwrite."""
    path = ROOT / target
    if path.exists():
        sys.exit(f"{path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    copy = sqlite3.connect(path)
    with copy:
        source.backup(copy, pages=100_000, sleep=0.05, progress=lambda _s, left, total: print("pages left", left, "of", total, flush=True) if left % 500_000 < 100_000 else None)
    copy.close()
    print("copied to", path)


def apply(target: str, language: str | None, real: bool) -> None:
    """Rewrite `recipes.ingredients` only, committed every BATCH recipes. A stop and a second run finish the rest; an unknown key stops the run."""
    path = (ROOT / target).resolve()
    if path == DB.resolve() and not real:
        sys.exit("state/phase5.db needs --real")
    con = sqlite3.connect(path, timeout=600)
    if "valued_at" in {r[1] for r in con.execute("PRAGMA table_info(recipes)")}:   # plan v7 5.8.2 row 12: retired
        sys.exit("NOT RUN: this database has the 8c columns (valued_at); --apply is superseded by phase5/cleanup_write.py")
    last, changed, seen = 0, 0, 0
    where = "AND language = ?" if language else ""
    while True:
        rows = con.execute(f"SELECT id, ingredients FROM recipes WHERE id > ? {where} ORDER BY id LIMIT ?",
                           (last, *([language] if language else []), BATCH)).fetchall()
        if not rows:
            break
        updates = []
        for rid, stored in rows:
            new = json.dumps(reshape_recipe(json.loads(stored)), ensure_ascii=False)
            if new != stored:
                updates.append((new, rid))
        con.executemany("UPDATE recipes SET ingredients = ? WHERE id = ?", updates)
        con.commit()
        last, seen, changed = rows[-1][0], seen + len(rows), changed + len(updates)
        print("recipes", seen, "changed", changed, flush=True)
    print("done, recipes", seen, "changed", changed)


def check(target: str, against: str | None = None, amounts: bool = True) -> bool:
    """Compare a reshaped database with its source, read-only on both. Every failed check is listed; returns True when none failed."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    source = sqlite3.connect(f"file:{ROOT / against if against else DB}?mode=ro", uri=True)
    new = sqlite3.connect(f"file:{ROOT / target}?mode=ro", uri=True)
    columns = [row[1] for row in new.execute("PRAGMA table_info(recipes)")]
    others = [c for c in columns if c != "ingredients"]
    select = "SELECT " + ", ".join(f'"{c}"' for c in ["id", "ingredients", *others]) + " FROM recipes ORDER BY id"
    fails, counts, sample, n = Counter(), Counter(), [], 0
    example, rng = {}, random.Random(7)

    def fail(name: str, url: str, detail: str) -> None:
        fails[name] += 1
        example.setdefault(name, (url, detail[:300]))

    source_rows, new_rows = source.execute(select), new.execute(select)
    for a, b in zip(source_rows, new_rows):
        counts["recipes"] += 1
        url = a[2 + others.index("url")]
        if a[0] != b[0] or a[2:] != b[2:]:
            fail("another column differs", url, str(a[0]))
        old_lines, new_lines = json.loads(a[1]), json.loads(b[1])
        if len(old_lines) != len(new_lines):
            fail("line count differs", url, f"{len(old_lines)} {len(new_lines)}")
            continue
        for old, line in zip(old_lines, new_lines):
            counts["lines"] += 1
            if tuple(line) != KEYS:
                fail(f"keys differ from the {len(KEYS)}", url, str(list(line)))
            if line["raw"] != old["raw"]:
                fail("raw differs", url, old["raw"])
            valued = {**{k: line.get(k) for k in VALUE_KEYS}, "food": line.get("food")}
            if "phrase" in old and line != reshape_line(old, valued=valued, amounts=amounts):   # source in the old shape
                fail("not what reshape_line gives", url, old["raw"])
            if reshape_line(line, amounts=amounts) != line:
                fail("not stable when reshaped again", url, old["raw"])
            kind = rewrite(old)[0] if "phrase" in old and amounts else None
            counts[f"rewritten: {kind}"] += bool(kind)
            for key in ("prep", "group", "optional", "foods", "food_relation"):
                if line[key] != old.get(key):
                    fail(f"{key} differs", url, old["raw"])
            if not kind:
                for key in ("quantity", "unit", "alt_quantity", "alt_unit", "alt2_quantity", "alt2_unit"):
                    if line[key] != old.get(key):
                        fail(f"{key} differs on a line not rewritten", url, old["raw"])
            if (line["word"] or None) != (old.get("word") or None):
                fail("word differs", url, old["raw"])
            if (line["food"] or None) != (old.get("food") or None) and line.get("value") != "accepted":
                fail("food differs on a line that is not accepted", url, old["raw"])   # step 6 changes accepted lines only
        if len(sample) < 50:
            sample.append((url, new_lines))
        elif rng.random() < 50 / counts["recipes"]:
            sample[rng.randrange(50)] = (url, new_lines)
    if next(source_rows, None) is not None or next(new_rows, None) is not None:
        fail("recipe count differs", "", "")
    tables = [r[0] for r in new.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'recipes'")]
    for table in tables:
        left, right = (x.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] for x in (source, new))
        if left != right:
            fail("another table differs", table, f"{left} {right}")
    path = OUT_DIR / f"reshape-check-{stamp}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["section", "item", "count", "url", "detail"])
        for item, c in counts.items():
            w.writerow(["count", item, c])
        for item, c in fails.items():
            w.writerow(["FAILED", item, c, *example[item]])
        for url, lines in sample:
            for line in lines:
                w.writerow(["read", line["raw"], "", url, json.dumps({k: line[k] for k in KEYS if k != "raw"}, ensure_ascii=False)])
    print(dict(counts))
    print("FAILED" if fails else "ALL CHECKS PASSED", dict(fails), {k: example[k] for k in list(example)[:8]})
    print("check", path)
    return not fails


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--backup", metavar="COPY")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--db", metavar="PATH")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--check", metavar="RESHAPED")
    parser.add_argument("--against", metavar="SOURCE", help="with --check: the copy made before --apply; default state/phase5.db")
    parser.add_argument("--keep-amounts", action="store_true", help="with --check: the reshape kept the stored amounts (plan v6 step 7)")
    parser.add_argument("--language")
    args = parser.parse_args()
    if args.report:
        report(args.language)
    elif args.backup:
        backup(args.backup)
    elif args.apply:
        if not args.db:
            sys.exit("--apply needs --db")
        apply(args.db, args.language, args.real)
    elif args.check:
        sys.exit(0 if check(args.check, args.against, amounts=not args.keep_amounts) else 1)
    else:
        parser.error("give --report, --backup, --apply or --check")


if __name__ == "__main__":
    main()
