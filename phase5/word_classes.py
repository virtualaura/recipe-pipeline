"""B58: the unlisted words on unread lines of held-back recipes, each put in one class. Read-only on `state/phase5.db`
and `state/recipes.db`.

Classes (PO 21-OCT: "separate typos from real, missing foods, from foods we have but that the filter isnt picking up"):
- on the list, missed:    the word (or its singular) is an approved food on its own ("cloves"), yet the scan did not
                          take it - it is a count word, on `line_drops`, or in `NOT_TERM`; the filter is wrong
- likely typo:            not approved; an approved food word is at most 2 letters away ("ladyfiners" ->
                          "ladyfingers"; words of 5+ letters; 1 letter for 5-6 letters). A misspelling rejects the
                          recipe (PO ruling)
- missing food candidate: the rest

Words are taken from B56 `phase5/rule_score.py` `scan` (leftover words that are not in `OK_WORDS` or a unit), on
lines the loader left unread. Writes `reports/phase5/word-classes-<date>.csv` (class, word, recipes, lines, closest
approved, example lines) and `word-classes-<date>.json` (counts).

    venv/bin/python -m phase5.word_classes
"""
import csv
import datetime
import json
import sqlite3
from collections import Counter, defaultdict

from phase5 import line_rules, phrase_scan
from phase5.common import ROOT
from phase5.holdout_match import OK_WORDS, STOP_DOT, UNIT
from phase5.loader import OUT
from phase5.rule_score import scan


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


def main():
    idx = phrase_scan.index(compounds=False)
    single = set(idx[0].get(1, {}))
    vocab = {w for d in idx[0].values() for k in d for w in k.split() if len(w) >= 4}
    by_len = defaultdict(list)
    for w in vocab:
        by_len[len(w)].append(w)
    db = sqlite3.connect(f"file:{OUT}?mode=ro", uri=True)
    memo, words = {}, defaultdict(lambda: [set(), 0, Counter()])
    for rid, dom, ing in db.execute(
            "SELECT r.id, r.domain, r.ingredients FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id "
            "WHERE coalesce(json_extract(p.template_fields, '$.ingredients.unread'), 0) > 0"):
        for e in json.loads(ing):
            if e.get("food") or e.get("foods"):
                continue
            k = (dom, e["raw"])
            if k not in memo:
                line = STOP_DOT.sub("", line_rules.apply(dom, e["raw"])[0])
                toks = [w for w, _ in phrase_scan.tokenise(line)]
                _, left, _ = scan(line, *idx)
                left = {w for w in left if not UNIT.match(w) and w not in OK_WORDS}
                # an approved single food the scan treats as a count / drop word ("cloves", "half")
                memo[k] = left | {w for w in toks if phrase_scan.norm(w) in single and (w in OK_WORDS or w in idx[2]
                                                                                    or phrase_scan.fold(w) in idx[2])}
            for w in memo[k]:
                t = words[w]
                t[0].add(rid)
                t[1] += 1
                t[2][e["raw"]] += 1
    rows, res = [], Counter()
    for w, (rids, n, ex) in words.items():
        near = ""
        if phrase_scan.norm(w) in single:
            cls = "on the list, missed"
        else:
            cls = "missing food candidate"
            if len(w) >= 5 and w not in vocab:
                cap = 1 if len(w) <= 6 else 2
                best = min(((distance(w, v, cap), v) for L in range(len(w) - cap, len(w) + cap + 1)
                            for v in by_len.get(L, ())), default=(cap + 1, ""))
                if best[0] <= cap and phrase_scan.fold(w) != phrase_scan.fold(best[1]):
                    cls, near = "likely typo", best[1]
        res[f"words: {cls}"] += 1
        res[f"recipes touched: {cls}"] += len(rids)
        rows.append((cls, w, len(rids), n, near, " | ".join(x for x, _ in ex.most_common(3))))
    date = datetime.date.today().strftime("%d%b%Y").upper()
    out = ROOT / "reports/phase5"
    with open(out / f"word-classes-{date}.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["class", "word", "recipes", "lines", "closest_approved", "example_lines", "decision"])
        for r in sorted(rows, key=lambda r: (r[0], -r[2])):
            wr.writerow([*r, ""])
    (out / f"word-classes-{date}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
