#!/usr/bin/env python3
"""Promote classified TO-CLASSIFY rows into masters. Food strings unchanged.

Multi-class → one row per matching master file (Pâte Sucrée → WHEAT, DAIRY, SUGAR).
PO 15-DEC-2026.
"""
from __future__ import annotations

import csv
import unicodedata
from pathlib import Path

MASTERS = Path("/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters")
TO_CLASSIFY = MASTERS / "not-main" / "TO-CLASSIFY.csv"
REVIEW = "PO 15DEC2026 TO-CLASSIFY → masters"
VALIDATED = "yes"

FILE_FOR_TOP = {
    "WHEAT": ("WHEAT.csv", None),
    "SUGAR": ("SUGAR.csv", None),
    "DAIRY": ("DAIRY.csv", None),
    "SPICES": ("SPICES.csv", "mapped/SPICES.csv"),
    "VEGGIES": ("VEGGIES.csv", "mapped/VEGGIES.csv"),
    "HERBS": ("HERBS.csv", "mapped/HERBS.csv"),
    "MEAT": ("MEAT.csv", "mapped/MEAT.csv"),
    "FISH&SEAFOOD": ("FISH&SEAFOOD.csv", "mapped/FISH&SEAFOOD.csv"),
    "SEEDS&NUTS": ("SEEDS&NUTS.csv", "mapped/SEEDS&NUTS.csv"),
    "BEANS&PULSES": ("BEANS&PULSES.csv", "mapped/BEANS&PULSES.csv"),
    "BEANS&GRAINS": ("BEANS&PULSES.csv", "mapped/BEANS&PULSES.csv"),
    "FRUIT": ("FRUIT.csv", "mapped/FRUIT.csv"),
    "GRAINS&RICE": ("GRAINS&RICE.csv", "mapped/GRAINS&RICE.csv"),
    "TOFU": ("TOFU.csv", "mapped/TOFU.csv"),
    "TEA": ("TEA.csv", "mapped/TEA.csv"),
    "JUNK": ("JUNK.csv", None),
    "ALCOHOL": ("ALCOHOL.csv", None),
    "CONDIMENTS": ("CONDIMENTS.csv", None),
    "FATTY&GREASY": ("FATTY&GREASY.csv", None),
    "COFFEE": ("COFFEE.csv", None),
    "EGGS": ("EGGS.csv", None),
    "OILS": ("OILS.csv", None),
    "VINEGAR": ("VINEGAR.csv", None),
    "FERMENTED": ("FERMENTED.csv", None),
    "SWEET": ("SWEET.csv", None),
    "NON-INGREDIENT": ("NON-INGREDIENT.csv", None),
    "NON-FOOD": ("NON-FOOD.csv", None),
    "STAPLE-PO": ("STAPLE-PO.csv", None),
    "STAPLES-PO": ("STAPLE-PO.csv", None),
    "IGNORE": ("IGNORE.csv", None),
}

CLASS_FIX = {
    "STAPLES-PO": "STAPLE-PO",
    "BEANS&GRAINS:BEANS": "BEANS&PULSES:BEANS",
}


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def fold(s: str) -> str:
    return nfc(s).casefold().strip()


def top_of(label: str) -> str:
    label = CLASS_FIX.get(label, label)
    if label in FILE_FOR_TOP:
        return label
    return label.split(":", 1)[0]


def looks_like_class(token: str) -> bool:
    if not token:
        return False
    fixed = CLASS_FIX.get(token, token)
    top = fixed.split(":", 1)[0]
    return top in FILE_FOR_TOP


def file_family(path: Path) -> str:
    name = path.name.replace(".csv", "")
    if name == "STAPLE-PO":
        return "STAPLE-PO"
    return name


def paths_for_label(label: str) -> list[Path]:
    top = top_of(label)
    if top not in FILE_FOR_TOP:
        raise SystemExit(f"no master mapping for {label!r}")
    root, mapped = FILE_FOR_TOP[top]
    out = [MASTERS / root]
    if mapped:
        out.append(MASTERS / mapped)
    return out


def parse_row(row: list[str]) -> dict | None:
    if not row or row[0] == "TO-CLASSIFY":
        return None
    labels: list[str] = []
    i = 0
    while i < len(row) and looks_like_class(row[i]):
        labels.append(CLASS_FIX.get(row[i], row[i]))
        i += 1
    while i < len(row) and row[i] == "":
        i += 1
    if i >= len(row) or not labels:
        return None
    food = row[i]  # keep exact spelling
    rest = row[i + 1 :]
    while len(rest) < 10:
        rest.append("")
    rest = rest[:10]
    rank, recipes, path, path2, ex1, ex2, ex3, note, _r, _v = rest
    return {
        "labels": labels,
        "food": food,
        "rank": rank,
        "recipes": recipes,
        "path": path,
        "path2": path2,
        "ex1": ex1,
        "ex2": ex2,
        "ex3": ex3,
        "note": note or "no master row",
    }


def load_foods(path: Path) -> set[str]:
    with path.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if not r.fieldnames or "food" not in r.fieldnames:
            raise SystemExit(f"bad header: {path}")
        return {fold(row.get("food") or "") for row in r}


def append_row(path: Path, fields: list[str]) -> None:
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        path.write_bytes(raw + b"\n")
    with path.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerow(fields)


def primary_for_file(labels: list[str], path: Path) -> str:
    fam = file_family(path)
    aliases = {fam}
    if fam == "STAPLE-PO":
        aliases.add("STAPLES-PO")
    if fam == "BEANS&PULSES":
        aliases.add("BEANS&GRAINS")
    for cand in labels:
        if top_of(cand) in aliases:
            return cand
    for cand in labels:
        if path in paths_for_label(cand):
            return cand
    raise SystemExit(f"no primary for {path} labels={labels}")


def main() -> None:
    with TO_CLASSIFY.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]

    keep: list[list[str]] = []
    promoted: list[dict] = []
    for row in body:
        parsed = parse_row(row)
        if parsed is None:
            keep.append(row)
        else:
            promoted.append(parsed)

    cache: dict[Path, set[str]] = {}
    appended = 0
    skipped_dup = 0
    hits: dict[str, int] = {}

    for item in promoted:
        labels = item["labels"]
        food = item["food"]
        dest_paths: list[Path] = []
        seen: set[Path] = set()
        for lab in labels:
            for p in paths_for_label(lab):
                if p not in seen:
                    seen.add(p)
                    dest_paths.append(p)

        for path in dest_paths:
            if path not in cache:
                cache[path] = load_foods(path)
            if fold(food) in cache[path]:
                skipped_dup += 1
                continue
            primary = primary_for_file(labels, path)
            others = [x for x in labels if x != primary]
            class2 = others[0] if others else ""
            fields = [
                primary,
                class2,
                food,
                item["rank"],
                item["recipes"],
                item["path"],
                item["path2"],
                item["ex1"],
                item["ex2"],
                item["ex3"],
                item["note"],
                REVIEW,
                VALIDATED,
            ]
            append_row(path, fields)
            cache[path].add(fold(food))
            appended += 1
            rel = str(path.relative_to(MASTERS))
            hits[rel] = hits.get(rel, 0) + 1

    with TO_CLASSIFY.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(keep)

    print(f"classified_in={len(promoted)}")
    print(f"appended_rows={appended}")
    print(f"skipped_duplicate_food={skipped_dup}")
    print(f"to_classify_remaining={len(keep)}")
    for k in sorted(hits):
        print(f"  {k}: +{hits[k]}")
    for p in promoted:
        if len(p["labels"]) >= 3:
            print(f"three_label_food={p['food']!r} labels={p['labels']}")


if __name__ == "__main__":
    main()
