"""`fold(text)`: lower case, no accents, hyphen as a space, straight apostrophe.

Moved unchanged from phase5/food_search.py (25 Nov 2026, PO: "the files need to be clean") so phase5/recipe_language.py
and phase5/loader_v2.py do not import the old food reader. No file reads. phase5/food_search.py imports it from here.
"""
import re
import unicodedata

WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")


def fold(text: str) -> str:
    """Lower case, no accents, hyphen as a space, straight apostrophe."""
    text = unicodedata.normalize("NFKD", text.lower().replace("’", "'").replace("-", " "))
    return " ".join(WORD.findall("".join(c for c in text if not unicodedata.combining(c))))
