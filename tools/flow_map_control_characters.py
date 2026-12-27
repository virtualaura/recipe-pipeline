"""The example lines that start with the control character U+0002, read with and without it, by the two functions of the pipeline
that read a line: the line writer's amount reader and the capture. Pure reading: no recipe, no database, no master list is written.

    venv/bin/python tools/flow_map_control_characters.py      -> docs/flow-map/control-characters.csv
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ingredient-cleanup/capture-v3")]
MAP = ROOT / "docs/flow-map"
MARK = "\x02\x02"
HEAD = ("line without the characters", "characters in front", "quantity", "unit", "food", "master food", "reason without food", "state")


def example_lines(path=MAP / "trace-calls.csv"):
    csv.field_size_limit(10 ** 9)
    with open(path, newline="", encoding="utf-8") as fh:
        found = dict.fromkeys(r["line"] for r in csv.DictReader(fh))
    return [x.lstrip("\x02 ") for x in found if x.startswith(MARK)]


def reader():
    """One function: printed line -> the values of HEAD after the first two."""
    import CC__capture_body_v3_15 as cap
    from phase5 import ingredient_json_write_v15 as writer
    from pipeline.records import CAPTURE_TESTS
    tests = set(CAPTURE_TESTS)
    cap.TESTS.update(tests - cap.P0_TESTS | cap.PO_ON)
    cap.P0_ON.update(tests & cap.P0_TESTS)
    ctx = cap.make_ctx(cap.MASTERS)
    writer.setup()
    amounts = writer.AmountReader()

    def read(raw):
        amount = amounts("", raw, None)
        got, state = cap.build(raw, {"raw": raw, **{k: amount.get(k) for k in cap.LOADER if k in amount}}, ctx)
        foods = got.get("foods") or [got]
        return (amount["quantity"] or "", amount["unit"] or "", " | ".join(f.get("food") or "" for f in foods),
                " | ".join(f.get("master_food") or "" for f in foods), got.get("no_food_reason") or "", state)
    return read


def main(out=MAP / "control-characters.csv"):
    read = reader()
    rows = [(line, mark, *read(front + line)) for line in example_lines() for mark, front in (("yes", MARK + " "), ("no", ""))]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([HEAD, *rows])
    print(f"{len(rows) // 2} lines, each with and without the characters, in {Path(out).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
