"""Plan v6 step 6, for the accepted foods: the food an accepted line carries. Python, no LLM.

An accepted plain line (plan v6 5.5.4) carries:
  - the PO-approved own food it prints (`all-purpose flour` under `flour`, R86-R91; phase5/plain_rulings.py),
    with the capitals of the ruling text (`Cool Whip Free`, R78);
  - otherwise the food the batch review accepted for its stored food: the same food (KEEP), a SHORTEN, a capitals-only
    rename (R78, `Capri Sun`), a rename printed on every line, or a PO-decided rename (`yolk` -> `egg`, R91).

A lower-case food takes the capitals recipes print most for it (R93, phase5/food_capitals.py).

Used by the read-only cleanup run and the step 8 rewrite. Not wired into phase5/loader.py: new loads change only in
step 9, with its own go.
"""
import csv

from phase5.brand_split import product_key, split_brand, strip_units
from phase5.printed_pieces import printed_pieces

from phase5.common import ROOT
from phase5.food_capitals import latest
from phase5.plain_release_list import released_foods
from phase5.plain_rulings import has_phrase, own_food_line, own_food_phrases


def load_accepted(d):
    """(ok, own): ok maps a stored food to the accepted food; own maps a stored food to its own-food phrases."""
    ok, _checked = released_foods(d)
    return ok, own_food_phrases()


CAPITALS = latest()   # R93: names inside an ordinary food keep their capitals, as recipes print them most

TYPE = {"and_or": "AND/OR", "amp_slash": "& or /", "plain": "plain food", "brand": "brand", "other": "everything else",
        "pointer": "pointer", "foreign": "foreign", "heading": "heading"}
DECISIONS = ROOT / "ingredient-cleanup" / "decisions-10NOV2026" / "accepted-decisions.csv"


def item_of(pile: str, x: dict) -> tuple:
    """The decision item of a pending line: (type, food cell / food / printed line)."""
    foods = [f.get("food") or "" for f in (x.get("foods") or [])]
    if pile in ("and_or", "amp_slash") and foods:
        return TYPE[pile], " | ".join(foods)
    if pile in ("plain", "brand", "other") and x.get("food"):
        return TYPE[pile], x["food"]
    return TYPE[pile], (x.get("raw") or "").strip()


def load_decisions() -> dict:
    """(type, item) -> (final_food, own_foods, decided_by) for the accepted decisions (R94); HOLD rows left out."""
    out = {}
    from phase5.po_marks import passed_outputs
    for path in (DECISIONS, DECISIONS.with_name("brand-decisions.csv"),        # R94; R95 brand marks
                 *passed_outputs("decisions")):                 # machine: only after its spot check passed (5.9 item 8)
        if not path.exists():
            continue
        with open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["verdict"] in ("ACCEPT", "RENAME", "PRINTED"):   # PRINTED (R95): only lines printing an own food
                    out[(r["type"], r["item"])] = (None if r["verdict"] == "PRINTED" else r["final_food"],
                                                   [p for p in r["own_foods"].split(" | ") if p], r["decided_by"])
    return out


def _key(raw: str) -> str:
    """A printed line as matched to a PO case: zero-width characters and outer spaces removed."""
    import re
    return re.sub(r"[\u200b\u200c\u200d\ufeff]", "", raw or "").strip()


def load_po_cases() -> dict:
    """Printed line -> the PO's food(s), as a list (plan v7 5.9 item 2). From decision-po-cases.csv (one row per
    printed line, `foods` separated by ` | `) and brand-po-cases.csv (`printed`, `food`). A PO case is applied to
    its printed line whatever the naming step left (R102: a PO case wins)."""
    out = {}
    p = DECISIONS.with_name("decision-po-cases.csv")
    if p.exists():
        with open(p, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                out[_key(r["printed_line"])] = [f.strip() for f in r["foods"].split(" | ") if f.strip()]
    p = DECISIONS.with_name("brand-po-cases.csv")
    if p.exists():
        with open(p, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["food"].strip() and r["food"].strip() != "NOT_FOOD":   # NOT_FOOD: brand_not_food, no food
                    out[_key(r["printed"])] = [r["food"].strip()]
    return out


PO_CASES = load_po_cases()


def _nofold(t: str) -> str:
    """Lower case, accents removed (`Gruyère` = `gruyere`)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", (t or "").strip().lower()) if not unicodedata.combining(c))


def load_diff_corrections() -> dict:
    """R106: the naming step's food(s), joined with ` | ` and lower case -> the PO's food(s), from the PO's marks on the
    run diff (`decisions-10NOV2026/diff-po-corrections.csv`). Applied to every line of that change."""
    p = DECISIONS.with_name("diff-po-corrections.csv")
    if not p.exists():
        return {}
    with open(p, encoding="utf-8", newline="") as fh:
        out = {}
        for r in csv.DictReader(fh):
            po = [f.strip() for f in r["foods"].split(" | ") if f.strip()]
            out[_nofold(r["new_food"])] = po
            out.setdefault(_nofold(" | ".join(po)), po)      # the naming step may already give the PO's foods
        return out


DIFF_CORRECTIONS = load_diff_corrections()


def _foods_text(x: dict) -> str:
    if x.get("food"):
        return _nofold(x["food"])
    return _nofold(" | ".join((f.get("food") or "") for f in x.get("foods") or [] if isinstance(f, dict)))


def load_validated() -> tuple:
    """R108: (validated foods by printed line, held printed lines) from phase5/validated_foods.py. The validated foods
    are a machine pass: used only after their PO spot check passes (spot-check-passes.csv, kind `validated`)."""
    from phase5.po_marks import passed_outputs
    vf, held = {}, set()
    p = DECISIONS.with_name("validated-foods.csv")
    if p.exists() and any(o.resolve() == p.resolve() for o in passed_outputs("validated")):
        with open(p, encoding="utf-8", newline="") as fh:
            vf = {_key(r["printed_line"]): [f.strip() for f in r["foods"].split(" | ") if f.strip()] for r in csv.DictReader(fh)}
    p = DECISIONS.with_name("held-lines.csv")
    if p.exists():
        with open(p, encoding="utf-8", newline="") as fh:
            held = {_key(r["printed_line"]) for r in csv.DictReader(fh)}
    return vf, held


VALIDATED, HELD = load_validated()


def validated_food(raw: str):
    return VALIDATED.get(_key(raw))


def held_line(raw: str) -> bool:
    """R108: the two readings of this printed line disagree and no ruling settles it: the line stays pending."""
    return _key(raw) in HELD


def po_case(raw: str, x: dict | None = None):
    """The PO's food list for this printed line, or None."""
    pc = PO_CASES.get(_key(raw))
    if pc or x is None:
        return pc
    return DIFF_CORRECTIONS.get(_foods_text(x))           # R106: the PO's food(s) for this change of the run diff


def foods_keys(raw: str, foods: list, relation=None) -> dict:
    """`food`, `foods`, `food_relation` for a line given its food list (plan v7 5.9 item 2): one food -> `food`;
    several -> `foods` with each printed piece as `word`, `food` None, and the naming step's relation kept."""
    if len(foods) == 1:
        return {"food": foods[0], "foods": None, "food_relation": None}
    return {"food": None, "foods": [{"word": w, "food": f} for w, f in zip(printed_pieces(raw, foods), foods)],
            "food_relation": relation}


def load_headings() -> dict:
    """Printed heading lines confirmed as no-food lines -> decided_by: the PO's pass (R92, R96; heading-decisions.csv,
    CONFIRMED) and the heading reader pass (heading-reader-decisions.csv, NO_FOOD). The PO's verdict wins."""
    out = {}
    for name, ok, by in (("heading-reader-decisions.csv", "NO_FOOD", "machine"), ("heading-decisions.csv", "CONFIRMED", "PO")):
        p = DECISIONS.with_name(name)
        if not p.exists():
            continue
        with open(p, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["verdict"] == ok:
                    out[r["item"]] = by
                else:
                    out.pop(r["item"], None)
    return out


HEADINGS = load_headings()


def load_brand_products() -> tuple:
    """R95: (foods, not_food). foods: product key -> (food, decided_by) from the brand reader pass
    (brand-product-decisions.csv) and the PO cases (brand-po-cases.csv, read directly: PO wins, plan v7 5.9 item 3).
    not_food: product key -> decided_by for products the pass found not a food (choice NOT_FOOD: a no-food line,
    heading path, R92). Machine rows count only after a passed spot check."""
    foods, not_food = {}, {}
    p = DECISIONS.with_name("brand-product-decisions.csv")
    if p.exists():
        passed = brand_spot_passed()
        with open(p, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if not (r["decided_by"] == "PO" or passed):
                    continue                               # machine foods only after a passed spot check
                if r["choice"] == "NOT_FOOD":
                    not_food[r["key"]] = r["decided_by"]
                elif r["food"]:
                    foods[r["key"]] = (r["food"], r["decided_by"])
    p = DECISIONS.with_name("brand-po-cases.csv")
    if p.exists():
        with open(p, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                k = product_key(strip_units(r["key"]))
                if r["food"].strip() == "NOT_FOOD":            # a PO not-a-food case (PO 11-NOV)
                    not_food[k] = "PO"; foods.pop(k, None)
                elif r["food"].strip():
                    foods[k] = (r["food"].strip(), "PO"); not_food.pop(k, None)
    return foods, not_food


def brand_spot_passed() -> bool:
    """True when the brand pass of spot-check-passes.csv passed its PO spot check (plan v7 5.9 item 8, R100). Until
    then the readers' brand foods leave their lines pending (PO 10-NOV: nothing is accepted unless the PO has had
    eyes on it)."""
    from phase5.po_marks import passed_outputs
    p = DECISIONS.with_name("brand-product-decisions.csv")
    return any(o.resolve() == p.resolve() for o in passed_outputs("brand"))


BRAND_PRODUCTS, BRAND_NOT_FOOD = load_brand_products()


def brand_not_food(raw: str):
    """decided_by when this printed brand line's product is not a food (NOT_FOOD), else None."""
    sp = split_brand(raw or "")
    return BRAND_NOT_FOOD.get(product_key(sp[0])) if sp else None


def words_printed(food: str, raw: str) -> bool:
    """True when every word of `food` is printed on the line (case and accents folded; `®`/`™` ignored).
    A machine decision never puts a word on a line that the line does not print (PO 11-NOV: "WE CANNOT INVENT TEXT")."""
    import re, unicodedata
    fold = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    line = fold(raw)
    return all(w in line for w in re.findall(r"[a-z0-9]+", fold(food)))


def decided_food(pile: str, x: dict, dec: dict):
    """(food, decided_by) for a line whose item an accepted decision covers, else None. A machine food whose words
    the line does not print is not used (the line stays pending)."""
    r = _decided_food(pile, x, dec)
    if r and r[0] and r[1] != "PO" and not words_printed(r[0], x.get("raw") or ""):
        return None
    return r


def _decided_food(pile: str, x: dict, dec: dict):
    d = dec.get(item_of(pile, x))
    if d is None and pile == "brand":                     # R95: the product's food from the brand reader pass
        sp = split_brand(x.get("raw") or "")
        food, by = BRAND_PRODUCTS.get(product_key(sp[0]), (None, None)) if sp else (None, None)
        prep = (x.get("prep") or "").strip()
        if food and prep and food.lower().endswith(prep.lower()) and len(food) > len(prep):
            food = food[:-len(prep)].rstrip(" ,;-")              # the naming step's prep is not part of the food
        return (food, by) if food else None
    if d is None:
        return None
    final, own, by = d
    raw = x.get("raw") or ""
    for p in sorted(own, key=len, reverse=True):          # R57: the longest printed phrase first
        printed, _, food = p.partition(" => ")            # `printed => food`: the PO's food for a printed phrase (R95)
        if has_phrase(raw, printed):
            return (food or printed), by
    if final is None:                                     # PRINTED (R95): the line prints none of the PO's foods
        return None
    return (final or x.get("food") or None), by


def final_food(x: dict, ok: dict, own: dict) -> str:
    """The food an accepted plain line carries (call only for lines step 0 values as accepted)."""
    food = x.get("food") or ""
    p = own_food_line(food, x.get("raw") or "", x.get("word") or "", own)
    f = p if p else ok.get(food, food)
    return CAPITALS.get(f, f) if f == f.lower() else f
