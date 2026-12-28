"""foodname_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of foodname.py; imports point at the v15 copies.
Copied from phase4/foodname.py 20-OCT (P5-R62). Singular form for LOOKUP and SCORING only (PO 25-SEP): never stored as a food.

The last word of a base food is put in singular form so "tomatoes", "tomato",
"egg yolks" and "egg yolk" compare equal. Words that are singular or uncountable
as written stay as they are.
"""
from __future__ import annotations

import re

KEEP = {"molasses", "hummus", "couscous", "asparagus", "swiss", "grits", "oats",
        "greens", "brussels", "sprouts", "peas", "chives", "noodles", "lentils",
        "hops", "series", "species", "citrus", "octopus", "bass", "glass",
        "schnapps", "tapas", "nachos", "jus", "anise", "cress", "watercress",
        "radicchio", "sprinkles", "capers", "grains", "flakes", "leaves",
        "chips", "crumbs", "seeds", "nuts", "beans", "olives", "raisins",
        "walnuts", "pecans", "almonds", "peanuts", "pistachios", "cashews"}
IRREGULAR = {"leaves": "leaf", "loaves": "loaf", "halves": "half", "knives": "knife",
             # -ie nouns (P4-Def-4: "cookies" became "cooky")
             "cookies": "cookie", "brownies": "brownie", "pies": "pie", "smoothies": "smoothie",
             "veggies": "veggie", "calories": "calorie", "hoagies": "hoagie", "boppies": "boppie",
             "birdies": "birdie", "genies": "genie", "rotinies": "rotini"}


def singular(word: str) -> str:  # ‼️ REMOVE IN v1 (#687): cuts plural endings; the masters hold both forms (PO 28 Dec)
    w = word.lower()
    if w in IRREGULAR:
        return IRREGULAR[w]
    if w in KEEP or len(w) <= 3 or w.endswith(("ss", "us", "is")):
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("oes", "ches", "shes", "xes", "zes")):
        return w[:-2]
    if w.endswith("s"):
        return w[:-1]
    return w


def base(food: str) -> str:  # ‼️ REMOVE IN v1 (#687): cuts plural endings; the masters hold both forms (PO 28 Dec)
    words = re.sub(r"\s+", " ", food.strip().lower()).split(" ")
    return " ".join(words[:-1] + [singular(words[-1])]) if words and words[0] else ""
