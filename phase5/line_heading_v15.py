"""line_heading_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of line_heading_v3.py; imports point at the v15 copies.
Heading and non-ingredient line test for the ingredient pipeline: `is_heading(text)`.

Moved unchanged from phase5/loader.py (25 Nov 2026, PO: "the files need to be clean") so the capture and loader v2
do not import the old loader. Reads no file: equipment lines are master rows (NON-INGREDIENT:NOT-FOOD, PO 6 Dec).
phase5/loader.py imports it from here.
"""
import re


HEADING = re.compile(r"^\s*(?:ingredients?|method|directions|instructions|equipment|for (?:the )?[^:\d]{1,40}|to serve|"
                     r"garnish(?:es)?|toppings?|filling|sauce|dressing|marinade|glaze|frosting|icing|crust|dough|batter|"
                     r"[a-z][a-z '&()-]{0,40}:)\s*:?\s*$", re.I)


# Site advisory pasted into the ingredient list (PO 21-OCT: not an ingredient — separate bad category).
SITE_WARNING = re.compile(
    r"^\s*\*+\s*when\s+eating\b|\bpregnant\s+women\b.*\beggs?\b|\bbritish\s+lion\s+stamp\b|"
    r"\blaid\s+in\s+britain\b|\bwhen\s+eating\s+raw\b",
    re.I,
)
# "*available at …" / see-notes subheads — strip for Supabase (PO 22-OCT); not a recipe block.
AVAILABLE_AT = re.compile(
    r"^\s*\*+\s*available\s+at\b|"
    r"^\s*(?:toppings?|additional\s+add-?ins?/toppings?)\b.*\bsee\s+notes?\b|"
    r"^\s*additional\s+add-?ins?/toppings?\b",
    re.I,
)
# Catalog noise in the ingredient slot (PO 21-OCT empty-segment: "… Mix - delisted").
DELISTED_LINE = re.compile(r"\bdelisted\b", re.I)
# Yield / UI / separator junk in the ingredient list (PO overnight — not foods).
YIELD_NOTE = re.compile(r"^\s*\([^)]*\b(?:makes|serves|yield|about)\b[^)]*\)\s*$", re.I)
UI_NEED = re.compile(
    r"^\s*(?:you.?ll need|ingredients?|to taste|garnish(?:\s*\([^)]*\))?\.?|"
    r"coating|accompaniments?|for\s+\d+\s+(?:people|persons?))\s*:?\s*$|"
    r"^\s*(?:toppings?|garnish(?:es)?)\s+of\s+(?:your\s+)?choice\s*$|"
    r"^\s*\d+\s+servings?\s*$|"
    r"^\s*\(optional\)\s*$|"
    r"^\s*to serve(?:\s*\(optional\))?\s*$|"
    r"^\s*sweetener\b.*:\s*$|"
    r"^\s*for the .+\(.*(?:makes|serves).*\):\s*$|"
    r"^\s*\*?for canned\b",
    re.I,
)
SEPARATOR_LINE = re.compile(r"^[\s=_\-—–:·•​‍]+$")
AMOUNT_ONLY = re.compile(
    r"^\s*(?:\d+\s*/\s*\d+|\d+[.,]?\d*|[½⅓⅔¼¾⅛]|one|two|a)\s*"
    r"(?:tsp|tbsp|teaspoons?|tablespoons?|cups?|g|kg|ml|l|oz)?\.?\s*$|"
    r"^\s*\d+[.,]\s*[-–]?\s*$|"
    r"^\s*\d+\s*grams?\s*\([^)]*metric[^)]*\)\s*$|"
    r"^\s*cup\s*$",
    re.I,
)
# Orphan prep / yield / nutrition / equipment lines — not foods (PO 22-OCT: not backlog blockers).
PREP_ONLY = re.compile(
    r"^\s*(?:finely|thinly|roughly|freshly)?\s*"
    r"(?:chopped|sliced|grated|diced|minced|crushed|peeled|halved|drained|thawed|pieces|slices)\s*"
    r"(?:\(optional\))?\s*\.?$",
    re.I,
)
YIELD_BARE = re.compile(r"^\s*serves?\s+\d+", re.I)
OPTIONAL_BARE = re.compile(r"^\s*optional(?:\s+toppings?)?\s*\.?$", re.I)
NUTRITION_LINE = re.compile(r"^\s*(?:protein|calories?|fat|carbs?|kcal|sodium)\s*:", re.I)


def is_heading(text):
    """A heading line, not an ingredient ("Ingredients:", "For the sauce:", "For the Marinade", "Topping:").

    Also site warnings, delisted rows, yield notes, UI chrome, separators, amount-only lines,
    orphan prep, and bare optional/yield/nutrition (PO overnight + 22-OCT).
    """
    t = (text or "").strip().replace("\u200b", "").replace("\ufeff", "").replace("\u00a0", " ")
    if not t:
        return True
    if SITE_WARNING.search(t) or DELISTED_LINE.search(t) or AVAILABLE_AT.search(t):
        return True
    if (YIELD_NOTE.match(t) or UI_NEED.match(t) or SEPARATOR_LINE.match(t) or AMOUNT_ONLY.match(t)
            or PREP_ONLY.match(t) or YIELD_BARE.match(t) or OPTIONAL_BARE.match(t)
            or NUTRITION_LINE.match(t)):
        return True
    # Size/temp / amount crumbs / bare section labels — same class as headings (PO 22-OCT).
    if re.match(
            r"^\s*(?:room temperature|1 large|1 small|\d+\s*ml\s*\(metric\)|"
            r"\d+\s*milliliters?\s*\(metric\)|"
            r"stew/?sauce|sauce/?stew|\d+g\s+tin|"
            r"\d+g\s+each\)?|"
            r"1\s+topping:?|toppings?\s*\([^)]*\)|"
            r"garnish\s+to\s+decorate|additional\s+ingredients|"
            r"for\s+a\s+\d+[\w-]*\s+\w+,?\s+use:?|"
            r"1\s+pinch|quartered)\s*$",
            t, re.I):
        return True
    return not re.search(r"\d|[½⅓⅔¼¾⅛]", t) and bool(HEADING.match(t)) and len(t.split()) <= 7
