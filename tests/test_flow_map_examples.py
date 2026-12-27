"""tools/flow_map_examples.py (order and wording of the example steps) and tools/flow_map_control_characters.py (which lines are read)."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import flow_map_control_characters as control  # noqa: E402
import flow_map_examples as examples  # noqa: E402


def calls(*names):
    return [{"function": n} for n in names]


class Order(unittest.TestCase):
    def names(self, step, *found):
        return [r["function"] for r in examples.in_order(step, calls(*found))]

    def test_outer_call_comes_last(self):
        self.assertEqual(self.names("capture", "build", "strip_amount", "match_food"), ["strip_amount", "match_food", "build"])

    def test_split_comes_after_its_tidying(self):
        self.assertEqual(self.names("write", "extract", "split", "clean", "line_amount"), ["clean", "split", "line_amount", "extract"])

    def test_load_shows_the_loader_result_only(self):
        self.assertEqual(self.names("load", "read_line", "extract", "split"), ["split", "read_line"])

    def test_helper_lookups_are_left_out(self):
        self.assertEqual(self.names("capture", "key", "run_key"), [])


class ControlCharacters(unittest.TestCase):
    def test_only_marked_lines_once_without_the_mark(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "trace-calls.csv"
            with open(path, "w", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerows([["line"], ["\x02\x02 1 onion"], ["2 eggs"], ["\x02\x02 1 onion"]])
            self.assertEqual(control.example_lines(path), ["1 onion"])


if __name__ == "__main__":
    unittest.main()
