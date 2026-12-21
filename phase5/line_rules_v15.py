"""line_rules_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of line_rules_v14.py; imports point at the v15 copies.
v14 copy of phase5/line_rules_v3.py (fix round 12 Dec; CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2, 4.3). catalogue() reads lines_v14 / phrase_scan_v14.
Nothing assigns into this module: values it held from writer v13 setup patches are read here from the helper files
and the masters. Changes are marked `v14`.

Loader v2 copy of phase5/line_rules.py (PO 22 Nov: loader changes as v2 only). Change: #97 `count_after` for
vivachefs.com.

B39: per-domain ingredient-line rules, applied before B7 `extract` (P5-O26 option 1; PO 20-OCT "ok for nyt and
recipecialist.com"). A rule changes only the text B7 reads; `raw` keeps the line as printed, and the loader records
the rules used in `recipe_processing.template_fields.ingredients.line_rules`.

Each rule is switched on per domain only after a test on that domain's lines and a hand-checked sample (P5-R32).

v3_10 (9 Dec): which domains get which rules comes from masters/helper-files/SITE-RULES.csv via helper_lists
(not a hardcoded DOMAINS dict). `catalogue` stays in the file but is not applied (PO parked).

- `catalogue`: performancefoodservice.com (parked).
- `label_prefix`: "Self Raising Flour: 275g self-raising flour" -> "275g self-raising flour".
- `count_after`: "Onion 1 Count" -> "1 Onion".
"""
import re

from phase5.helper_lists import site_line_rule_domains
from phase5.helper_lists import read_rows, UNITS_CSV   # #619: COUNT_AFTER word

LABEL = re.compile(r"^\s*[A-Z][\w'’&\- ]{0,40}?\s*:\s+(?=\S)")

BRAND = re.compile(r"(?:^|(?<=\s))(?:[A-Z][^\s®™,]*\s+){0,3}?[A-Z][^\s®™,]*\s*[®™]\s*:?\s*")   # capitalised words up to ®
PREP_WORD = re.compile(r"^(?:zested|minced|sliced|diced|chopped|peeled|cooked|grated|trimmed|halved|quartered|beaten|"
                       r"softened|melted|scrambled|washed|drained|rinsed|cubed|julienned|shredded|crushed|thawed|"
                       r"prepared|divided|optional|cut .*|to taste|cloves?|stems?|leaves|sprigs?|stalks?|heads?|"
                       r"slices?|pieces?|kernels?)$", re.I)
EA = re.compile(r"^(\s*[\d./½⅓⅔¼¾⅛ -]+?)\s+(?:ea\.?|each)\s+", re.I)
PLURAL = re.compile(r"(?<![sS])\((e?s)\)", re.I)                 # "egg(s)" -> "eggs"; "Cups(s)" -> "Cups"
EXTRA_S = re.compile(r"(?<=[sS])\(s\)", re.I)
INVERTED = re.compile(r"^(?P<amount>[^A-Za-z]*(?:\b(?:oz|lbs?|lb\(s\)|cups?|tbsp|tsp|g|kg|ml)\b\.?\s*)?)"
                      r"(?P<a>[A-Za-z][A-Za-z' -]*?)\s*,\s*(?P<b>[A-Za-z][A-Za-z' -]*?)(?P<rest>(?:\s*,.*)?)$", re.I)


def catalogue(t):
    """performancefoodservice.com catalogue lines (PO 20-OCT): "1 oz. Peak Fresh Produce® Onion(s), Red, sliced" ->
    "1 oz. Red Onions, sliced". After the amount and unit: brands up to a ® / ™ mark go; "N ea." is a count; "(s)" is a
    plural; "A, B" becomes "B A" or "A B" when that is a PO-approved phrase (not a learned one). A line whose food
    still holds "and" ("Black Bean and Corn Salsa", one product) is left as it is."""
    from phase5.lines_v15 import QTY, UNITS                                  # v14
    from phase5.phrase_scan_v15 import index, norm                           # v14
    t0 = t
    t = EXTRA_S.sub("", PLURAL.sub(lambda m: m.group(1), t))
    t = re.sub(r"^\s*\.(\d)", r"0.\1", t)                       # ".33 cup" -> "0.33 cup"
    t = EA.sub(lambda m: m.group(1) + " ", t)
    lead = re.match(rf"^\s*(?:\(\d+\)\s*)?(?:{QTY})?\s*(?:(?:{UNITS})\.?(?=\s))?\s*", t, re.I)
    head = t[:lead.end()]
    rest = re.sub(r"^(?:ea\.?|each)\s+", "", BRAND.sub("", t[lead.end():]), flags=re.I)   # "4 sprigs ea Cilantro"
    if re.search(r"\band\b|&", rest.split(",")[0], re.I):
        return t0
    m = INVERTED.match(rest)
    if m:
        a, b = m.group("a").strip(), m.group("b").strip()
        approved = {k for v in index()[0].values() for k in v}
        for cand in (() if PREP_WORD.match(b) or re.search(r"\band\b|&", b, re.I) else (f"{b} {a}", f"{a} {b}")):
            if norm(cand.lower()) in approved:
                return f"{head}{m.group('amount')}{cand}{m.group('rest')}"
        if not PREP_WORD.match(b):               # "Cheese Shredded, Mozzarella": no approved order, so "Cheese"
            return t0                            # alone would be incomplete; the line is left as printed
    return head + rest


# #619 (PO 14 Dec): the word reads the UNITS.csv row `count` (language en, kind=quantity word); the shape stays in code.
COUNT_WORD = [r['word'].strip().lower() for r in read_rows(UNITS_CSV) if r.get('language') == 'en'
              and r.get('kind') == 'quantity word' and r.get('word', '').strip().lower() == 'count']
if not COUNT_WORD:
    raise ValueError('#619: UNITS.csv has no en quantity word row count')
COUNT_AFTER = re.compile(r"^\s*(?P<food>\S.*?)\s+(?P<n>\d+(?:\.\d+)?|[½¼¾⅓⅔])\s+" + re.escape(COUNT_WORD[0]) + r"\s*$", re.I)


def count_after(t):
    """#97 (vivachefs.com, 2,556 English lines): "Onion 1 Count" -> "1 Onion", so the loader reads the count as the
    quantity (as for "1 onion"); `raw` keeps the line as printed."""
    m = COUNT_AFTER.match(t)
    return f"{m.group('n')} {m.group('food')}" if m else t


RULES = {
    "label_prefix": lambda t: LABEL.sub("", t, count=1),
    "catalogue": catalogue,
    "count_after": count_after,
}


def domains():
    """Active per-domain rules from SITE-RULES.csv (cached inside helper_lists)."""
    return site_line_rule_domains()


# Back-compat name for imports that still read DOMAINS as a dict
DOMAINS = domains()


def apply(domain: str, text: str) -> tuple[str, tuple[str, ...]]:
    """Text for B7 to read, and the names of the rules that changed it."""
    used = []
    for name in domains().get((domain or "").strip().lower(), ()):
        new = RULES[name](text)
        if new != text:
            used.append(name)
            text = new
    return text, tuple(used)
