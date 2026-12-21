"""Stored ingredient lines: `join_lines` reads them from join.db, `line_check` lists a line's problems.

Copied unchanged in task 0.4 (plan v5 §8) from retired modules, so the production path imports none of them:
  agent_ingredients  join_lines, line_check, _TERMS, FOODS, ANY_AMOUNT, HEADING
  field_rules        line_problems, METHOD_SENTENCE, STEP_LINE, STEP_VERBS, STEP_VERB, QTY, JSON_ARTIFACT, UNIT_LINE,
                     NUMBER_LINE, IMPERATIVE
  field_site         MAX_LINE
  extract_all        AMOUNT
  lines              FRAC, UNITS (not retired; copied so `lines`, which imports retired `foodname`, is not reached)
Equal output against the originals: `phase4/tests/test_t04_copies.py`.
"""
from __future__ import annotations

import csv as _csv
import json
import re

from phase4.working_set import ROOT

# ---------- lines ----------

FRAC = "½⅓⅔¼¾⅛⅜⅝⅞"
UNITS = ("teaspoons?|tsps?|tablespoons?|tbsps?|tbs|cups?|c|ounces?|oz|pounds?|lbs?|"
         "grams?|g|kilograms?|kg|millilit(?:er|re)s?|ml|lit(?:er|re)s?|l|pints?|quarts?|qt|"
         "gallons?|pinch(?:es)?|dash(?:es)?|cloves?|cans?|tins?|jars?|packages?|pkgs?|"
         "packets?|sticks?|slices?|sprigs?|bunch(?:es)?|handfuls?|heads?|pieces?|"
         "fillets?|stalks?|leaves|leaf|knobs?|drops?|bottles?|boxes|box|bags?|sheets?|cubes?|"
         "tubes?|containers?|envelopes?|cartons?|loaf|loaves|ears?|"
         "fl\\.?\\s?oz|floz|fluid\\s+ounces?|pcs?|tbls|tblsp|tbl|tb|ltrs?|gr|ozs|"
         "punnets?|packs?|pkts?|sachets?|inch(?:es)?|cm|t|c")

# ---------- extract_all ----------

AMOUNT = re.compile(rf"^(?:[\d{FRAC}]|(?:{UNITS})\b)", re.I)

# ---------- field_site ----------

MAX_LINE = 250

# ---------- field_rules ----------

METHOD_SENTENCE = re.compile(r"[a-z]{2}\.\s+[A-Z][a-z]+\s")
STEP_LINE = re.compile(r"^\s*(step\s*)?\d+[.)]\s+[A-Z]", re.I)
# a method step in an ingredient list: a cooking verb (not `Sprinkle of`) or `In a …`, ending in a full stop
# (netmums.com `Wash the spinach leaves.`, boarshead.com, stylenest.co.uk; r25 learn 3-OCT)
STEP_VERBS = ("wash|spread|layer|toast|top|mix|garnish|serve|season|replace|combine|whisk|bake|heat|preheat|roast|"
              "remove|transfer|pour|sprinkle|slice|cut|chop|fry|boil|simmer|bring|let|put|beat|fold|roll|knead|"
              "drizzle|arrange|spoon|brush|squeeze|blend|grill|warm|melt|line|grease|divide|repeat|refrigerate|"
              "chill|cool|store|enjoy|assemble|stir|add|cook|place|cover|drain|marinate|soak|rinse|peel|mash|whip|"
              "spray|microwave|freeze|wrap|fill|press|dip|coat|scoop|shape|form|process|blend|shake|strain|muddle|whizz")   # cocktaildudes.com, sweetfreedom.co.uk
STEP_VERB = re.compile(rf"^(({STEP_VERBS})\s+(?!of\b)\S+|(in|on|using|once|when|after|while)\s+(a|the|an)\s+).*\.$", re.I)
# a whole list in one line: over 150 characters with 5 or more quantities (microdata, JSON-LD; r25 3-OCT)
QTY = re.compile(r"\d+\s*(g|kg|ml|l|tbsp|tsp|teaspoons?|tablespoons?|cups?|oz|ounces?|lbs?|pounds?|grams?)\b", re.I)
JSON_ARTIFACT = re.compile(r'^\s*\[\s*"|"\s*\]\s*$|\\u[0-9a-f]{4}', re.I)
UNIT_LINE = re.compile(r"^\s*(tbsps?|tsps?|cups?|g|kg|ml|oz|lbs?|tablespoons?|teaspoons?)\.?\s*$", re.I)


def line_problems(raw: str) -> list[str]:
    """Checks on one ingredient line that need no page text (also run by `field_run recheck`)."""
    out = []
    if STEP_LINE.match(raw) and raw.endswith("."):
        out.append("numbered step")   # foodious.com `1. Preheat oven to 375F.`
    if NUMBER_LINE.match(raw):
        out.append("number only")     # foodious.com `0`, `-1`
    if UNIT_LINE.match(raw):
        out.append("unit only")       # boarshead.com `2` / `tbsp` as two lines
    if STEP_VERB.match(raw):
        out.append("method step")
    if len(raw) > 150 and len(QTY.findall(raw)) >= 5:
        out.append("run-on list")
    if JSON_ARTIFACT.search(raw):
        out.append("markup in field")   # plan §3.9 P3-Def-4: flavorgod.com `["1 block of tofu` (walk cross-check 3-OCT)
    return out


NUMBER_LINE = re.compile(r"^\s*[-+]?\d+([.,]\d+)?\s*$")
IMPERATIVE = {"add", "stir", "cook", "place", "cover", "set", "drain", "drop", "tap"}  # Phase 3 B.4a, closed

# ---------- agent_ingredients ----------

_TERMS = [r["term"].lower() for r in _csv.DictReader(open(ROOT / "input" / "food-lists" / "ingredients-master.csv"))
          if r.get("lang") == "en"]
# a term, or its last word (`kosher salt` -> salt, `olive oil` -> oil)
FOODS = re.compile(r"\b(" + "|".join(sorted({re.escape(w) for t in _TERMS for w in (t, t.split()[-1]) if len(w) > 2},
                                             key=len, reverse=True)) + r")(e?s)?\b")
ANY_AMOUNT = re.compile(r"[\d½¼¾⅓⅔⅛]")

HEADING = re.compile(r"^(for\s+(the\s+)?)?[^\d½¼¾⅓⅔⅛]{1,40}:$|^for\s+(the\s+)?[^\d½¼¾⅓⅔⅛]{1,30}$", re.I)


def line_check(raw: str) -> list[str]:
    """The pipeline's own line checks (`field_rules`, `field_site.MAX_LINE`), plus group headings."""
    out = list(line_problems(raw))
    if len(raw) > MAX_LINE:
        out.append("too long")
    if not AMOUNT.match(raw.strip()) and not ANY_AMOUNT.search(raw) and not FOODS.search(raw.lower()):
        out.append("no food or amount")   # plan §3.4 master list (`input/food-lists/ingredients-master.csv`)
    if len(raw) > 60 and METHOD_SENTENCE.search(raw):
        out.append("method sentence")
    if (raw.split() or [""])[0].lower() in IMPERATIVE:
        out.append("instruction line")
    if HEADING.match(raw.strip()):
        out.append("group heading")
    if re.match(r"^\s*step\s*\d+\s*[:.)\-]", raw, re.I):
        out.append("numbered step")
    return out


def join_lines(rgd, srp) -> list[str]:
    for v in (rgd, srp):
        if not v:
            continue
        try:
            d = json.loads(v)
        except ValueError:
            continue
        out = [x.get("raw", "") if isinstance(x, dict) else str(x) for x in d]
        out = [x for x in out if x.strip()]
        if out:
            return out
    return []
