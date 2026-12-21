"""is_raw check 1 (PO 24-25 Nov 2026): extract_all.raw_flag. Run: venv/bin/python -m pytest phase4/cc-templates/test_is_raw.py"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from phase4.extract_all import raw_flag  # noqa: E402

COOKED = [
    "Bake for 20 minutes.", "Fry the onions.", "Stir-fry the beef.", "Deep-fry until golden.", "Saute the garlic.",
    "Sautee the onions.", "Sautéed mushrooms go on top.", "Simmer for an hour.", "Bring to a boil.", "Roast the beets.",
    "Grill the corn.", "Broil for 2 minutes.", "Toast the bread.", "Preheat the oven.", "Pre-heat the oven.",
    "Cook the pasta.", "Heat the oil.", "Reheat before serving.", "Steam the broccoli.", "Poach the eggs.",
    "Sear the steak.", "Braise the short ribs.", "Caramelize the onions.", "Melt the butter.", "Scald the milk.",
    "Blanch the beans.", "Smoke the brisket.", "Microwave for 1 minute.", "Pressure-cook for 10 minutes.",
    "Melt the chocolate in a double boiler.", "Add everything to the Instant Pot.", "Close the pressure cooker.",
    "Place on the steamer tray.", "Put in the oven for 10 minutes.", "Put in an oven.",
    "Set the slow cooker to Low for 8 hours.", "Top with a hard-boiled egg.", "Parbake the crust.",
    "Sheet-Bake the vegetables.",
]
NOT_A_COOKING_WORD = [
    "Crumble the cookies over the cream.", "Layer the smoked salmon on the bread.", "Remove the broiler pan.",
    "Mix in a bowl. This is a no-bake dessert.", "Release the pressure.", "Use an oven mitt.", "Pour over ice.",
    "Top with caramel sauce.", "Stir in the chopped tomatoes.", "Use a cookie cutter.",
    "Serve with hard-cooked eggs.", "The Steam-Fry Method",
]


@pytest.mark.parametrize("method", COOKED)
def test_cooked(method):
    value, basis = raw_flag(method, None)
    assert value is False and basis.startswith("method: ")


@pytest.mark.parametrize("method", NOT_A_COOKING_WORD)
def test_no_cooking_word_is_blank(method):
    assert raw_flag(method, None) == (None, "method has no cooking word")


def test_no_cooking_word_is_blank_even_with_a_raw_title():
    assert raw_flag("Mix and serve.", "Classic Coleslaw") == (None, "method has no cooking word")


def test_no_method_uses_the_title_rule_unchanged():
    assert raw_flag("", "Tomato Gazpacho") == (True, "title: Gazpacho")
    assert raw_flag("", "Roast Chicken") == (None, "no method text")
    assert raw_flag("", None) == (None, "no method text")


def test_return_types_unchanged():
    for method in ("Bake it.", "Mix it.", ""):
        value, basis = raw_flag(method, "x")
        assert value in (True, False, None) and isinstance(basis, str)
