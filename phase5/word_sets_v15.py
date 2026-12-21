"""word_sets_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of word_sets_v14.py; imports point at the v15 copies.
v14 copy of phase5/word_sets_v4.py (fix round 12 Dec; CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2, 4.3). UNIT built from the UNITS.csv pattern (v13: the code list of lines_v3.py).
Nothing assigns into this module: values it held from writer v13 setup patches are read here from the helper files
and the masters. Changes are marked `v14`.

Word sets the amount reader needs, copied from v1 modules so the writer chain imports no v1 or v2 module
(CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 1).

Copied unchanged, 7 Dec; `phase5/test_ingredient_lines_v4.py` compares each set with its source:
  PREP_STATE_SIZE, CHANGES_PRODUCT, COUNT   <- phase5/word_decisions.py
  OK_WORDS, STOP_DOT, UNIT                  <- phase5/holdout_match.py
  IGNORE                                    <- phase5/lines.py (the file input/food-lists/ignore-words.txt)
  COUNT_WORDS                               <- phase5/ingredient_lines.py (and ingredient_lines_v3.py)
  distance                                  <- phase5/word_classes.py

Still data outside `masters/`: IGNORE reads `input/food-lists/ignore-words.txt` (the v1 `lines.py` read it before; the
v3 copy `lines_v3.py` left it empty). The literal sets below are code, not files. Both move to helper CSVs with a
`language` column in steps 2 to 5; this step changes where they are read from, not what they hold.
"""
import re

from phase5.common import ROOT
from phase5.lines_v15 import UNITS                                      # v14: UNITS.csv pattern

IGNORE_FILE = ROOT / "input" / "food-lists" / "ignore-words.txt"


def _list_file(path) -> list[str]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        term = " ".join(line.split()).lower()
        if term and not term.startswith("#"):
            out.append(term)
    return out


_ignore = _list_file(IGNORE_FILE)
IGNORE = {t for t in _ignore if " " not in t}

PREP_STATE_SIZE = set("""fresh freshly thick thin thinly thick-cut crumbled mashed shelled squeezed sliced chopped diced
minced grated shredded crushed melted softened beaten whisked cubed halved quartered torn picked peeled pitted
seeded deseeded trimmed rinsed drained cooked uncooked prepared leftover packed loosely firmly lightly finely roughly
coarsely julienned sifted chilled cold warm hot room-temperature frozen-thawed thawed defrosted blanched steamed boiled
cooled reserved divided optional assorted regular extra good-quality high-quality good quality natural plain pure
small large medium mini jumbo big huge tiny little medium-sized large-sized small-sized bite-sized
store-bought homemade ready-made bought fine coarse
firm young crispy premium fat-free grain""".split()) | IGNORE
CHANGES_PRODUCT = set("""dried frozen canned tinned bottled jarred smoked roasted toasted salted unsalted sweetened
unsweetened unrefined refined lean boneless skinless bone-in skin-on ground whole raw light dark creamy crunchy chunky
smooth instant quick-cooking low-fat lowfat nonfat skim reduced-fat full-fat low-sodium reduced-sodium
no-salt-added sugar-free gluten-free dairy-free vegan vegetarian organic pickled cured aged seedless toasted
spicy mild hot sweet sour strong extra-virgin virgin""".split())
COUNT = set()  # #619 check run (14 Dec): emptied, 0 effect in rebuild; revert to restore

COUNT_WORDS = set("""leaves leaf sprigs sprig stalks stalk fillets fillet slices slice wedges wedge florets floret pieces
piece halves half cubes cube strips strip sticks stick heads head bulbs bulb pods pod ears ear cloves clove rashers
rasher segments segment rounds round chunks chunk stems stem""".split())   # P5-R63: count words are units, not part of the food

OK_WORDS = IGNORE | PREP_STATE_SIZE | CHANGES_PRODUCT | COUNT_WORDS | COUNT
STOP_DOT = re.compile(r"(?<=[A-Za-z])\.(?=\s|$)")        # "1 teaspoon ground cumin." - full stop ends the word
UNIT = re.compile(rf"^(?:{UNITS})\.?$", re.I)


def distance(a, b, cap):
    """Levenshtein distance, stopped once it passes `cap`."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        if min(cur) > cap:
            return cap + 1
        prev = cur
    return prev[-1]
