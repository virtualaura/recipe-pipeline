"""`_only_amount_and_prep`: `cloves` is a food, so no row with it counts as having lost its food (PO 04-NOV, P5-R69)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checks import _only_amount_and_prep  # noqa: E402


@pytest.mark.parametrize("row,lost_food", [
    ("1 teaspoon whole cloves", False),
    ("1/4 tsp ground cloves", False),
    ("1 tsp cloves", False),
    ("6 whole cloves", False),
    ("3 cloves garlic", False),
    ("2 cloves, minced", False),
    ("1 clove, minced", False),
    ("2 large cloves, crushed", False),
    ("2 cups, chopped", True),
    ("1 tablespoon minced", True),
])
def test_cloves(row, lost_food):
    assert _only_amount_and_prep(row) is lost_food
