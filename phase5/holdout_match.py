"""B53: every ingredient line of the held-back recipes against one food list. Read-only on `state/phase5.db` and
`state/recipes.db`.

Food list: `recipes.db` `ingredients` + `recipe_ingredients`, approved rows (no B50 compounds). Each line is scanned
longest approved phrase first, left to right (`phase3/ingredient_dict.py` `match_all`, copied as B46
`phase5/phrase_scan.py`). Held back = a recipe with at least one unread line in `state/phase5.db`.

Each line falls in one group:
- ok:          a food matched; every word left over is a quantity, unit, count, preparation, state, size or
               qualifier word (lists in `reports/phase5/food-lists/parser-word-lists.csv`) or a non-food word
- partial:     a food matched; other words are left over (the food may be missing from the list)
- no match:    no food on the list matched

Writes `reports/phase5/holdout-no-match-<date>.csv` and `holdout-partial-<date>.csv`, grouped by the words, and
`holdout-leftover-words-<date>.csv`, one row per leftover word (both groups), ranked by
recipes, with example lines; and `holdout-match-<date>.json` with the counts.

    venv/bin/python -m phase5.holdout_match
"""
import csv
import datetime
import json
import pathlib
import re
import sqlite3
from collections import Counter, defaultdict

from phase5 import line_rules, phrase_scan, word_decisions
from phase5.common import ROOT
from phase5.ingredient_lines import COUNT_WORDS
from phase5.lines import IGNORE, UNITS
from phase5.loader import OUT

UNIT = re.compile(rf"^(?:{UNITS})\.?$", re.I)
OK_WORDS = (IGNORE | word_decisions.PREP_STATE_SIZE | word_decisions.CHANGES_PRODUCT | COUNT_WORDS
            | word_decisions.COUNT)
STOP_DOT = re.compile(r"(?<=[A-Za-z])\.(?=\s|$)")        # "1 teaspoon ground cumin." - full stop ends the word


def main():
    phrase_scan.ROOT = pathlib.Path("/nonexistent")       # approved lists only, no B50 compounds
    idx = phrase_scan.index.__wrapped__()
    phrase_scan.index = lambda: idx
    db = sqlite3.connect(f"file:{OUT}?mode=ro", uri=True)
    memo, res = {}, Counter()
    words = defaultdict(lambda: [0, 0, set(), Counter()])          # [lines no match, lines partial, recipes, examples]
    none, part = defaultdict(lambda: [0, set(), Counter()]), defaultdict(lambda: [0, set(), Counter(), Counter()])
    for rid, dom, ing in db.execute(
            "SELECT r.id, r.domain, r.ingredients FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id "
            "WHERE coalesce(json_extract(p.template_fields, '$.ingredients.unread'), 0) > 0"):
        res["held-back recipes"] += 1
        groups = set()
        for e in json.loads(ing):
            raw = e["raw"]
            k = (dom, raw)
            if k not in memo:
                hits, left = phrase_scan.match_all(STOP_DOT.sub("", line_rules.apply(dom, raw)[0]))
                left = [w for w in left if not UNIT.match(w) and w not in OK_WORDS]
                memo[k] = ("no match" if not hits else "partial" if left else "ok", hits, left)
            g, hits, left = memo[k]
            res[f"lines: {g}"] += 1
            groups.add(g)
            if g == "no match":
                t = none[" ".join(left) or "(no words)"]
            elif g == "partial":
                t = part[" ".join(left)]
                t[3][" | ".join(hits)] += 1
            else:
                continue
            for wd in set(left):
                words[wd][0 if g == "no match" else 1] += 1
                words[wd][2].add(rid)
                words[wd][3][raw] += 1
            t[0] += 1
            t[1].add(rid)
            t[2][raw] += 1
        res["recipes: every line ok"] += groups == {"ok"}
        res["recipes: a line with no match"] += "no match" in groups
        res["recipes: partial, no line without a match"] += "partial" in groups and "no match" not in groups
    date = datetime.date.today().strftime("%d%b%Y").upper()
    out = ROOT / "reports/phase5"
    with open(out / f"holdout-no-match-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["words_on_the_line", "recipes", "lines", "example_lines", "decision"])
        for s in sorted(none, key=lambda x: -len(none[x][1])):
            w.writerow([s, len(none[s][1]), none[s][0], " | ".join(r for r, _ in none[s][2].most_common(3)), ""])
    with open(out / f"holdout-partial-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["words_left_over", "matched_food", "recipes", "lines", "example_lines", "decision"])
        for s in sorted(part, key=lambda x: -len(part[x][1])):
            w.writerow([s, part[s][3].most_common(1)[0][0], len(part[s][1]), part[s][0],
                        " | ".join(r for r, _ in part[s][2].most_common(3)), ""])
    with open(out / f"holdout-leftover-words-{date}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["word", "recipes", "lines_no_match", "lines_partial", "example_lines", "decision"])
        for wd in sorted(words, key=lambda x: -len(words[x][2])):
            t = words[wd]
            w.writerow([wd, len(t[2]), t[0], t[1], " | ".join(r for r, _ in t[3].most_common(3)), ""])
    res["distinct leftover words"] = len(words)
    res["distinct no-match strings"], res["distinct leftover strings"] = len(none), len(part)
    (out / f"holdout-match-{date}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
