"""is_raw v4: the one reader for the is_raw word lists (PO 17 Dec: every word in master helper CSVs, not in scripts).
masters/helper-files/IS-RAW-WORDS.csv: list, word, pattern, language, note. File order is match order. `pattern` is the
regex form of the word; the scripts keep only regex syntax and join a list with alt().
masters/helper-files/IS-RAW-CUP-WEIGHTS.csv: unit, cups (fraction), cups_when_no_quantity.
"""
import csv, functools, re
from fractions import Fraction

HELPER = str(__import__("pathlib").Path(__file__).resolve().parents[1]) + "/input/masters/helper-files/"


@functools.lru_cache(None)
def _rows():
    with open(HELPER + "IS-RAW-WORDS.csv", encoding="utf-8", newline="") as fh:
        return tuple(csv.DictReader(fh))


def items(name):
    out = [r["pattern"] for r in _rows() if r["list"] == name]
    if not out:
        raise KeyError(f"IS-RAW-WORDS.csv has no list {name}")
    return out


def alt(name):
    return "|".join(items(name))


def words(name):
    return set(items(name))


def form_groups():
    """FORM kinds in file order: {kind: alternation}."""
    g = {}
    for r in _rows():
        if r["list"] == "FORM":
            g.setdefault(re.search(r"; kind (\w+)$", r["note"]).group(1), []).append(r["pattern"])
    return {k: "|".join(v) for k, v in g.items()}


@functools.lru_cache(None)
def cup_weights():
    """(UNIT, NOQTY): cups per unit, and cups for a unit with no quantity."""
    unit, noqty = {}, {}
    with open(HELPER + "IS-RAW-CUP-WEIGHTS.csv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            c = float(Fraction(r["cups"]))
            unit[r["unit"]] = int(c) if c == int(c) and "/" not in r["cups"] and "." not in r["cups"] else c
            if r["cups_when_no_quantity"]:
                noqty[r["unit"]] = int(r["cups_when_no_quantity"])
    return unit, noqty
