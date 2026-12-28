"""Tests for recipes/loader.py, the load step.

    venv/bin/python -m pytest -q tests/test_recipes_loader.py
"""
import subprocess
import sys
from pathlib import Path

import pytest

from recipes import loader
from recipes.loader import LINE_KEYS, open_out, read_line

ROOT = Path(__file__).resolve().parents[1]
OLD_FLOW = ("phase5.loader", "phase5.loader_v2", "phase5.ingredient_lines", "phase5.line_rules", "phase5.food_search",
            "phase5.food_po_rulings", "phase5.cleanup_transform", "phase5.plain_rulings")


def test_import_does_not_load_the_old_flow():
    code = ("import sys; import recipes.loader; "
            f"print(sorted(m for m in {OLD_FLOW!r} if m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]", out.stdout


@pytest.mark.parametrize("domain, printed, expect", [
    ("any.com", "1 cup (240 ml) heavy cream",
     {"quantity": "1", "unit": "cup", "unit_standard": "cup", "alt_quantity": "240", "alt_unit": "ml", "amounts": None}),
    ("any.com", "¼ cup plus 2 Tbsp. (packed; 75 g) light brown sugar",
     {"quantity": None, "unit": None, "alt_quantity": "75", "alt_unit": "g",
      "amounts": [{"quantity": "¼", "unit": "cup", "unit_standard": "cup"},
                  {"quantity": "2", "unit": "Tbsp", "unit_standard": "tbsp"}]}),
    ("any.com", "1/4 cup to 1/2 cup pistachios", {"quantity": "1/4 to 1/2", "unit": "cup", "amounts": None}),
    ("vivachefs.com", "Carrot 4 Count", {"quantity": "4", "unit": None}),
    ("any.com", "Garnish: fresh basil, optional", {"quantity": None, "optional": True}),
])
def test_read_line_gives_the_loader_keys_only(domain, printed, expect):
    line, _ = read_line(domain, printed, None, {}, {})
    assert tuple(line) == LINE_KEYS                       # no food, word, prep, phrase, pile or value keys
    assert line["raw"] == printed                         # raw is the printed row, before the site rules
    for k, v in expect.items():
        assert line[k] == v, (k, line[k])


def test_read_line_keeps_the_group():
    line, _ = read_line("any.com", "2 tablespoons butter", "Sauce", {}, {})
    assert line["group"] == "Sauce"


@pytest.mark.parametrize("text, minutes, kind", [
    ("PT1H30M", 90, "iso"), ("About 30 minutes", 30, "single"), ("1 hour 15 mins", 75, "single"), ("15-20 minutes", None, "range"),
    ("20 or 30 min", None, "choice"), ("1,440 mins", 1440, "single"), ("15 minutes mins", 15, "single"),
    ("10 minutes plus chilling", 10, "plus"), (None, None, None), ("", None, None)])
def test_times(text, minutes, kind):
    assert loader.to_minutes(text) == (minutes, kind)


@pytest.mark.parametrize("text, low, high", [("Serves 4", 4, 4), ("4-6", 4, 6), ("makes 12 to 16", 12, 16), ("0", None, None), (None, None, None)])
def test_servings(text, low, high):
    assert loader.servings(text) == (low, high)


def test_output_never_inside_state(tmp_path):
    with pytest.raises(SystemExit):
        open_out(ROOT / "state" / "loader-test")
    db = open_out(tmp_path / "run")
    cols = [r[1] for r in db.execute("PRAGMA table_info(recipes)")]
    assert cols == loader.RECIPES                      # the 37 columns
    with pytest.raises(SystemExit):
        open_out(tmp_path / "run")                        # an existing output is never overwritten
