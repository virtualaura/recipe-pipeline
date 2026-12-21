"""A raw-dish title decided by words only, no reader: measured against the 5,598 titles already decided (IS-RAW-TITLE-CODES.csv), then
applied to the titles without a decision (docs/results/raw-titles-undecided.csv). Read-only on the databases and masters.
Rule: the dish part of the title (title_head: before `with`, `for`, a bracket ...) ends in or starts with a raw-dish word (RAW_TITLE), or holds a
word that is a raw dish wherever it stands (STRONG); and no cooking word (TITLE_COOK) and no other-dish word (OTHER) in the title.
A title the rule does not call raw is not decided by it: the amount of raw produce decides, as for every other recipe.
    venv/bin/python tools/raw_title_rule.py"""
import collections, csv, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "is-raw-cleanup-16DEC2026")]
from is_raw_v4_words import alt
from is_raw_v5_cascade import title_head
STRONG = re.compile(r"(?i)\b(ceviches?|cebiche|sashimi|nigiri|sushi|tartare|crudo|carpaccio|tataki|tiradito|aguachile|kinilaw|poisson cru|yukhoe|"
                    r"kibbeh nayy?eh|gravlax|gravad ?lax|gazpacho|poke bowls?)\b")
END = re.compile(r"(?i)\b((?<!of )tartar|maki|pok[eé]|crudit[eé]s?|slaws?|coleslaws?|salads?)$")
RAWWORD = re.compile(r"(?i)\braw\b.*\b(slaws?|coleslaws?|salads?)$")
COOK = re.compile(r"(?i)\b(" + alt("TITLE_COOK") + r"|warm|hot|grilled|toast|crispy rice)\b")
OTHER = re.compile(r"(?i)\b(sauces?|cakes?|bakes?|rice|dips?|dressings?|prosciutto|kits?|tacos?|burgers?|sliders?|sandwich(?:es)?|wraps?|rolls? ups?|"
                   r"pizza|pasta|noodles?|blinis?|crostini|pancakes?|chicken|pork|beef brisket|pok[eé] cakes?|hot dogs?|bun|buns|pitas?|quesadillas?)\b")


def raw_title(name):
    head = title_head(" ".join(name.split()))
    if COOK.search(name):
        return False
    if STRONG.search(head):
        return not re.search(r"(?i)\b(sauces?|cakes?|bakes?|rice|prosciutto|kits?|pizza|blinis?|crostini|pancakes?|dressings?|dips?)\b", head)
    if RAWWORD.search(head):
        return True
    m = END.search(head)
    return bool(m) and not m.group(0).lower().startswith("salad") and not OTHER.search(head)


if __name__ == "__main__":
    codes = list(csv.DictReader(open(ROOT / "input/masters/helper-files/IS-RAW-TITLE-CODES.csv")))
    k = collections.Counter((r["code"], raw_title(r["recipe_name"])) for r in codes)
    tp, fp, fn = k["R", True], k["N", True] + k["Q", True], k["R", False]
    print(dict(k)); print(f"rule says raw: {tp + fp}; reader agrees {tp} = {tp / (tp + fp):.1%}; of the reader's raw titles found {tp / (tp + fn):.1%}")
    out = list(csv.DictReader(open(ROOT / "docs/results/raw-titles-undecided.csv")))
    for r in out:
        r["rule on the title"] = "raw" if raw_title(r["title"]) else "not decided by title"
    with open(ROOT / "docs/results/raw-titles-by-rule.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, list(out[0])); w.writeheader(); w.writerows(out)
    print(collections.Counter((r["rule on the title"], r["raw flag now"], r["ready to push"]) for r in out))
    if "-v" in sys.argv:
        import random; random.seed(1)
        f = [r["recipe_name"] + " [" + r["code"] + "]" for r in codes if r["code"] != "R" and raw_title(r["recipe_name"])]
        g = [r["recipe_name"] for r in codes if r["code"] == "R" and not raw_title(r["recipe_name"])]
        print("RAW BY RULE, NOT BY READER", len(f), random.sample(f, min(45, len(f)))); print("MISSED", len(g), random.sample(g, 45))
        print("NEW RAW", [r["title"] for r in random.sample([r for r in out if r["rule on the title"] == "raw"], 40)])
