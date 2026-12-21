"""Tests for phase5/raw_clean_v15.py (19 Dec 2026, cc-prompt-u0096-glued-dash-19DEC2026.md 8.2) and the one-cleaner rule.
Run: venv/bin/python -m pytest -q phase5/test_raw_clean_v15.py"""
import pytest

from phase5 import raw_clean, raw_clean_v15
from phase5.raw_clean_v15 import clean_raw, needs_clean_raw


@pytest.mark.parametrize("raw,want", [
    ("Water \x963/4 cup", "Water – 3/4 cup"), ("Cornflour \x961 tbsp", "Cornflour – 1 tbsp"),
    ("Sugar \x96 1cup", "Sugar – 1 cup"), ("Water–3/4 cup", "Water – 3/4 cup"), ("Water-3/4 cup", "Water - 3/4 cup"),
    ("Water -3/4 cup", "Water - 3/4 cup"), ("Water\x96 3/4 cup", "Water – 3/4 cup"), ("Eggs\x962", "Eggs – 2"),
    ("Flour-1 1/2 cups", "Flour - 1 1/2 cups"), ("Flour-1-1/2 cups", "Flour - 1-1/2 cups"),
    ("Butter (melted)\x962 tbsp", "Butter (melted) – 2 tbsp"), ("Cinnamon stick\x961", "Cinnamon stick – 1"),
    ("Cardamom pods \x96 2-3", "Cardamom pods – 2-3"), ("Ghee \x96 for deep frying", "Ghee – for deep frying"),
    ("Baking soda (to be added in the end) \x961 tsp", "Baking soda (to be added in the end) – 1 tsp"),
    ("Turmeric powder-1/4 tsp", "Turmeric powder - 1/4 tsp"), ("Cumin seeds-1 tsp", "Cumin seeds - 1 tsp"),
    ("Butter -1 stick or 1/4 lb.", "Butter - 1 stick or 1/4 lb."),
    ("8 tablespoons unsalted butter -1 stick", "8 tablespoons unsalted butter - 1 stick"),
    ("Butter, melted-7 tbsp", "Butter, melted - 7 tbsp"), ("Garlic chopped -½ tsp", "Garlic chopped - ½ tsp"),
    ("Optional-1 cup chopped walnuts or chocolate chips", "Optional - 1 cup chopped walnuts or chocolate chips"),
    ("Zxqfood-1 cup", "Zxqfood - 1 cup"),
    ("Powdered Jaggery/Brown Sugar-1/2 cup", "Powdered Jaggery/Brown Sugar - 1/2 cup"),
    ("Flour \x96 1cup", "Flour – 1 cup"), ("\x93Ready Rice\x94 mix", "\u201cReady Rice\u201d mix"), ("baker\x92s sugar", "baker\u2019s sugar"),
    ("\x95 2 eggs", "2 eggs"), ("sugar \x97 1 cup", "sugar — 1 cup"),
    ("▢ 1 tablespoon Shaoxing wine", "1 tablespoon Shaoxing wine")])
def test_mapped_and_split(raw, want):
    assert clean_raw(raw) == want and needs_clean_raw(raw)
    assert clean_raw(want) == want                                      # a second pass changes nothing


@pytest.mark.parametrize("raw,want", [                                   # #632 point 2
    ("Sugar – 1cup", "Sugar – 1 cup"), ("Sugar - 1cup", "Sugar - 1 cup"), ("Sugar–1cup", "Sugar – 1 cup"),
    ("Sugar –1cup", "Sugar – 1 cup"), ("Sugar– 1cup", "Sugar – 1 cup"), ("Curd \x96 2tbsp", "Curd – 2 tbsp"),
    ("Sugar – 1 1/2cups", "Sugar – 1 1/2 cups"), ("Sugar – 2-3tbsp.", "Sugar – 2-3 tbsp."), ("Rice — ½cup", "Rice — ½ cup"),
    ("Sugar – 1cup (200g), sifted", "Sugar – 1cup (200g), sifted"), ("Sugar – 1cup (200g, sifted)", "Sugar – 1 cup (200g, sifted)"),
    ("2% milk – 1cup", "2% milk – 1 cup"), ("K&N's Combo Wings - 425g", "K&N's Combo Wings - 425 g")])
def test_glued_unit_after_dash(raw, want):
    assert clean_raw(raw) == want and clean_raw(want) == want


@pytest.mark.parametrize("raw", [                                        # #632 point 2: not changed
    "1cup Rava/Suji", "Flour 1cup", "Masoor dal – 30gms/2.5tbsp", "Cumin – 1tbsp/ 12 gms", "fresh ginger – 2cm piece",
    "Salt – 1tsp, sugar", "Butter – 100g, sugar – 50g", "Potato - Chorizo – 1cup", "1 cup – 200g flour", "100g - 120g flour",
    "Water – 40C", "Eggs-2", "Cinnamon stick-1", "7-Up", "vitamin B-12", "5-spice powder", "Oakdell Omega-3 Brown Eggs",
    "Egg-Lands Best Hard Cooked Peeled Eggs", "one-540 mL can of chickpeas"])
def test_glued_unit_not_split(raw):
    assert clean_raw(raw) == raw


@pytest.mark.parametrize("raw", [
    "semi-sweet chocolate", "Flour 1-1/2 cups", "2-3 onions", "1–2 cups milk", "½-1 cup milk", "Lemon juice – 1 tsp",
    "V-8 juice", "8 oz V-8 juice", "A-1 sauce", "U-15 shrimp", "omega-3 eggs", "Omega–3 eggs", "Level-1 or Phormula-1 mix",
    "whole-30 mayonnaise", "1-to-1 baking flour", "about-1-inch piece ginger", "2-inch-by-1/4-inch wedges",
    "1 lb-2 lb beef", "250g-300g of salmon", "1 tsp–1 tbsp chili", "2 cups (480 ml)-3 cups milk",
    "one-14 oz can tomatoes", "Oil- 1 tbsp", "Spaccatella n° 171", "1 \xe2\x80\x93 19 oz. can beans"])
def test_unchanged(raw):
    assert clean_raw(raw) == raw and not needs_clean_raw(raw)


GEWURZHAUS = ("Gewurzhaus Gingerbread Spice can be purchased online at https://gewurzhaus.com.au/product/"
              "gingerbread-spice-50g-m/ or in Gewurzhaus stores.")


@pytest.mark.parametrize("raw", [GEWURZHAUS, "www.a.com/spice-50g-m", "see https://a.com/eggs–2"])
def test_dash_in_url_not_split(raw):
    assert clean_raw(raw) == raw and not needs_clean_raw(raw)


def test_dash_after_a_url_is_split():
    assert clean_raw("Sugar (https://a.com/x) -1 cup") == "Sugar (https://a.com/x) - 1 cup"


def test_degree_dropped_unless_kept():
    assert clean_raw("reduced to 111° C") == "reduced to 111 C"
    assert clean_raw("reduced to 111° C", keep="°") == "reduced to 111° C"


def test_one_cleaner():
    from phase5 import food_po_rulings, ingredient_json_write_v15
    assert (raw_clean.clean_raw is raw_clean_v15.clean_raw is food_po_rulings.clean_raw
            is ingredient_json_write_v15.clean_raw)
    assert raw_clean.needs_clean_raw is raw_clean_v15.needs_clean_raw
    import CC__capture_body_v3_15 as C                                  # on sys.path through the writer
    assert C.clean_raw is raw_clean_v15.clean_raw
