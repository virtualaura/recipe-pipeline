"""Tests for recipe_language_id.py. Usage: venv/bin/python -I recipe-language/test_recipe_language_id.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recipe_language_id as R  # noqa: E402

LEX = R.Lexicon()


def fake_ft(answers):
    """fastText stand-in: first answer for ingredient text, second for method text."""
    calls = iter(answers)
    return lambda text: next(calls, ("", 0.0))


LINE_CASES = [
    ("1 tsp lanka guro (red chili powder)", "en"),          # foreign food in an English line (PO 22 Nov)
    ("4 oz Gruyère cheese, grated", "en"),                   # gruyere is eaten in Ohio (PO 22 Nov)
    ("1 tsp ras el hanout", "en"),
    ("1 med onion, chopped", "en"),
    ("2 EL Olivenöl", ""),                                    # EL is German and Dutch; other lines decide
    ("1 Prise Salz und Pfeffer", "de"),
    ("100 g eiwit (eiwit van 3 eieren)", "nl"),
    ("2 eetlepels olijfolie", "nl"),
    ("2 cucharadas de aceite de oliva", "es"),
    ("1 cuillère à soupe de sucre", "fr"),
    ("sale e pepe q.b.", "it"),
    ("醤油 大さじ2", "ja"),
    ("Соль по вкусу", "ru"),
    ("200 g Mehl", "de"),                                     # translated staple (flour) reads as German
    ("200 g Gruyère", ""),                                    # an imported food name alone does not decide a line
    ("Butter", ""),
    ("Paprika 2 c.c.", "fr"),                                 # lescommis.com: c.c. is a French spoon, not cups
    ("30 ml (2 c à table) de moutarde de courge à l’érable", "fr"),
    ("11 kg (2 lb) d’ailes de poulet", "!en"),                # lacourgerie.com: (2 lb) in brackets counts half; fr/ca tie
    ("2 sachets of gelatine", ""),                            # myprotein.ie: sachet is in no list (English and French)
    ("4,5 cl Wodka *", ""),
    ("2 ts dark soy sauce", ""),                              # spicedspoon.com: ts = teaspoon, no longer Norwegian
]


def test_lines():
    bad = []
    for text, want in LINE_CASES:
        got = R.line_evidence(text, LEX)[0]
        if (want == "!en" and got == "en") or (want != "!en" and got != want):
            bad.append((text, want, got))
    return bad


def test_recipes():
    bad = []
    de = ["250 g Mehl", "2 EL Zucker", "1 Prise Salz", "3 Eier", "200 ml Milch und etwas Butter"]
    r = R.assess("Pfannkuchen", de, "Mehl, Zucker und Salz in einer Schüssel mischen.", "en", LEX,
                 fake_ft([("de", 0.97), ("de", 0.99)]))
    if (r["verdict"], r["language"]) != ("non-EN", "de"):
        bad.append(("german recipe", r))
    en = ["1 cup flour", "2 tbsp sugar", "1 tsp lanka guro (red chili powder)", "2 eggs, beaten"]
    r = R.assess("Pancakes", en, "Mix the flour and sugar in a bowl.", "en", LEX,
                 fake_ft([("en", 0.9), ("en", 0.99)]))
    if r["verdict"] != "en":
        bad.append(("english recipe with a foreign food", r))
    plain = ["1 cup flour", "2 tbsp sugar", "2 eggs"]
    r = R.assess("Pancakes", plain, None, "en", LEX, fake_ft([]))
    if (r["verdict"], r["basis"]) != ("en", "no non-English signal"):
        bad.append(("screen", r))
    both = ["1 cup flour", "2 tbsp sugar, divided", "250 g Mehl und Salz", "2 EL Zucker"]
    r = R.assess("x", both, None, "en", LEX, fake_ft([("en", 0.6)]))
    if r["verdict"] != "mixed":
        bad.append(("bilingual list", r))
    r = R.assess("x", ["2 cups flour, sifted", "1 tsp salt", "1 cup milk"], "Mélanger la farine et le sel dans "
                 "un grand bol puis ajouter le lait petit à petit.", "fr", LEX,
                 fake_ft([("en", 0.9), ("fr", 0.98)]))
    if r["verdict"] != "mixed":
        bad.append(("english lines, french method", r))
    mule = ["4,5 cl Wodka *", "1 cl Limettensaft", "12 cl Ginger Beer *", "1 Limettenscheibe, Garnierung"]
    r = R.assess("Moscow Mule", mule, None, "en", LEX, fake_ft([("de", 0.7), ("de", 0.7)]))
    if r["verdict"] == "en":                                  # gartensmutje.de: one English line does not decide
        bad.append(("one english line of four", r))
    punch = ["4 cl Ananassaft", "1 cl Grenadinen Sirup", "4 cl Rum"]   # rezepte-sammlung.net: method decides
    r = R.assess("Planters Punch", punch, "Alle Zutaten mit Eis im Shaker kräftig schütteln und in ein Glas "
                 "abseihen.", "en", LEX, fake_ft([("de", 0.4), ("de", 0.87)]))
    if (r["verdict"], r["language"]) != ("non-EN", "de"):
        bad.append(("no english line, german method", r))
    chips = ["Karotten 2 St.", "Zucchini 1 St.", "Salz", "Olivenöl 2 EL", "Paprikapulver"]  # creatable.de
    r = R.assess("Knusprige Gemüsechips", chips, None, "de", LEX, fake_ft([("de", 0.43), ("de", 0.43)]))
    if (r["verdict"], r["language"]) != ("non-EN", "de"):
        bad.append(("german lines and german name", r))
    return bad


if __name__ == "__main__":
    fails = test_lines() + test_recipes()
    for f in fails:
        print("FAIL", f)
    print("failures", len(fails))
    sys.exit(1 if fails else 0)
