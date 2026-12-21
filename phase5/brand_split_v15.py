"""brand_split_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of brand_split.py; imports point at the v15 copies.
R95: split a printed brand line at its ® or ™ marks (shared by phase5/brand_review_list.py and step 0). Python."""
import re

MARK = re.compile(r"\s*[®™]\s*")
BRAND_WORD = re.compile(r"^(?:[A-Z0-9][\w'’!.&-]*|&|'s|’s|de|la|of|the|and|n'|o')$")


# Leading unit words dropped from a brand name (plan v7 5.9 item 3): the list of the spec (bag(s) of, oz., can, jar,
# packet, package, box, bottle) plus the unit words found leading brand-product-decisions.csv on 11 Nov (tbsp, tsp,
# cup(s), pkg) and a leading `of` (`1 package of Mrs. T's® Pierogies` -> `of Mrs. T's® Pierogies`).
UNIT_LEAD = re.compile(r"^(?:bags?|oz\.?|ounces?|cans?|jars?|packets?|packages?|pkgs?\.?|box(?:es)?|bottles?|tbsps?\.?|"
                       r"tsps?\.?|cups?|of)\s+", re.I)


def strip_units(name: str) -> str:
    """`name` without its leading unit words (`Bag of Tri-Colored Sweet Bells®` -> `Tri-Colored Sweet Bells®`)."""
    while True:
        new = UNIT_LEAD.sub("", name, count=1)
        if new == name or not new.strip():
            return name
        name = new


def split_brand(raw: str, keep_marks: bool = False):
    """(whole, after_mark) for a printed brand line, or None when it has no ® or ™.
    after_mark follows the last mark (`Lipton® Recipe Secrets® Onion Soup Mix` -> `Onion Soup Mix`).
    keep_marks: `whole` keeps ® and ™ as printed (PO 11-NOV: the marks show a food is packaged or processed)."""
    raw = raw.replace("\ufe0f", "")
    marks = list(MARK.finditer(raw))
    if not marks:
        return None
    seg = re.split(r"[,(\[;]", raw[marks[0].start():], maxsplit=1)[0]      # first mark to a comma or bracket
    end = marks[0].start() + len(seg)
    last = [m for m in marks if m.start() < end][-1]
    after = raw[last.end():end].strip(" .-*")
    before = raw[:marks[0].start()].split()
    words = []
    for i, w in enumerate(reversed(before)):          # the brand: the word before the mark, and capitalised words before it
        if re.match(r"^[\d½¼¾⅓⅔/.-]+$|^\[|^\d+(?:\.\d+)?(?:g|kg|ml|l|oz|lb|lbs|x)$", w, re.I) or (i and not BRAND_WORD.match(w)):
            break
        words.insert(0, w)
    seg_text = raw[marks[0].start():end]
    middle = (re.sub(r"\s*([®™])", r"\1", seg_text) if keep_marks else MARK.sub(" ", seg_text)).strip(" .-*")
    whole = re.sub(r"\s+", " ", " ".join(words + [middle])).strip()
    whole = re.sub(r"\s+([®™])", r"\1", whole)            # the mark sits on the word before it
    return strip_units(whole), after


def product_key(whole: str) -> str:
    """The product a brand line belongs to: its whole name, marks removed, case and spaces folded."""
    return re.sub(r"\s+", " ", MARK.sub(" ", whole)).strip().lower()
