"""apply.ld_ingredients: JSON-LD ingredient rows for templates with ingredients.ld_fallback (G-v2-8, nytimes.com)."""
import json
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'phase4/cc-templates'))
import apply  # noqa: E402


def page(lines):
    ld = {'@context': 'https://schema.org', '@type': 'Recipe', 'name': 'Sunday Beans', 'recipeIngredient': lines}
    return BeautifulSoup(f'<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body></body></html>',
                         'html.parser')


def test_rows_marked_and_mixed_fractions_repaired():
    rows = apply.ld_ingredients(page(['3 (151/2-ounce) cans red kidney beans, drained', '1/2 cup sugar',
                                      '1 1⁄2 pounds pork belly', '2 cups water']))
    assert [r['text'] for r in rows] == ['3 (15 1/2-ounce) cans red kidney beans, drained', '1/2 cup sugar',
                                         '1 1⁄2 pounds pork belly', '2 cups water']
    assert all(r['source'] == 'jsonld' and r['group'] is None for r in rows)


def test_no_jsonld_no_rows():
    assert apply.ld_ingredients(BeautifulSoup('<html><body><h1>x</h1></body></html>', 'html.parser')) == []
