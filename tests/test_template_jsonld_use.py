"""tools/template_jsonld_use.py: which fields of a template count as taken from JSON-LD."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import template_jsonld_use as use  # noqa: E402


def test_first_place_later_place_and_none():
    t = {"fields": {"servings": {"css": ["ld:recipeYield", ".y"]}, "cook_time": {"css": [".t", "ld:cookTime"]}, "author_name": {"css": [".a"]},
                    "image_alt": None}, "ingredients": {"scope": [".i"]}}
    assert use.uses(t) == {"servings": True, "cook_time": False}


def test_ingredient_fallback():
    assert use.uses({"ingredients": {"ld_fallback": True}}) == {"ingredients (only when no line was found)": False}
