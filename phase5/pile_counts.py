"""S1 of the ingredient scoring plan: count the piles. Read-only.

Reads the newest output/food-cleanup-*.jsonl.gz (or --run) and output/final-food-per-line-09NOV2026.csv.gz.
Puts every ingredient line in exactly one pile (plan 5.3, R69, R75-R77) and writes
ingredient-cleanup/piles-<stamp>/: summary.md and one CSV per pile.

Open choices are counted at several settings, never applied:
  brand cut-off N (3, 5, 10, 20); plain lines for P8 (1, 2, 5); brands printed without a mark (both ways).

Run: python3 -m phase5.pile_counts [--run PATH] [--stamp 10NOV2026]
"""
import argparse
import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from phase5.common import ROOT
from phase5.food_search import AMP_SLASH_LINES
from phase5.loader import is_heading

OUT = ROOT / "output"
D = ROOT / "ingredient-cleanup"
MARK = re.compile(r"[®™]")
POINTER = re.compile(r"see page|\(\s*page\s*\d|previous lesson|see recipe|recipe follows|recipe below|recipe above"
                     r"|^\s*1\s+recipe\b", re.I)
NAME_POINTER = re.compile(r"\b(?:page|recipes?|see|lesson)\b", re.I)
FOREIGN_REASONS = {"foreign", "latin_name", "not_latin_script"}
BRAND_N = (3, 5, 10, 20)
PLAIN_T = (1, 2, 5)
PILES = ["P1_heading", "P2_pointer", "P4_amp_slash", "P3_and_or", "P5_P6_brand", "P7_foreign", "P8_plain", "P9_other"]


def whole(food: str, text: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(food.lower()) + r"(?!\w)", text.lower()))


def plain_counts() -> Counter:
    """Lines (times seen) on which a single food is printed as whole words with no ® or ™."""
    plain = Counter()
    with gzip.open(OUT / "final-food-per-line-09NOV2026.csv.gz", "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            f, p = r["food"], r["printed_line"]
            if f and " | " not in f and not MARK.search(p) and whole(f, p):
                plain[f] += int(r["times_seen"])
    return plain


def flagged_names() -> set:
    """The 615 NOT_FOOD names and the printed names of the 479 open rows (name checks, plan 2)."""
    out = set()
    with open(D / "final-review-NOT_FOOD-examples-10NOV2026.csv", encoding="utf-8", newline="") as fh:
        out |= {r["food"].lower() for r in csv.DictReader(fh)}
    with open(D / "final-open-for-PO-09NOV2026.csv", encoding="utf-8", newline="") as fh:
        out |= {(r["other"] if r["verdict"] == "SHORTEN" else r["food"]).lower() for r in csv.DictReader(fh)}
    return out


def foreign_lines() -> set:
    with open(D / "no-match-foreign-10NOV2026.csv", encoding="utf-8", newline="") as fh:
        return {r["ingredient_line"] for r in csv.DictReader(fh)}


def unmarked_brand_names() -> list:
    """Printed names given a brand verdict by the CC reading of the diff names, printed with no mark."""
    out = []
    with open(D / "master-view-diff-read-09NOV2026.csv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["verdict"] in ("BRAND_FOOD", "BRAND_DROPPED") and not MARK.search(r["food"]) and r["food"].strip():
                out.append((r["food"].lower(), r["verdict"]))
    return out


def name_ok(food: str, flagged: set) -> bool:
    return (not re.search(r"[®™\d]", food) and food == food.lower() and not NAME_POINTER.search(food)
            and food.lower() not in flagged)


def pile_of(x: dict, plain: Counter, flagged: set, foreign: set):
    """Return (pile, detail). detail carries what the counts at several settings need."""
    raw = x.get("raw") or ""
    food = x.get("food") or ""
    foods = x.get("foods") or []
    reason = x.get("no_food_reason")
    if reason == "not_a_food" or is_heading(raw):
        return "P1_heading", {}
    if POINTER.search(raw):
        unit = (x.get("unit") or "").lower()
        if not x.get("quantity") or "recipe" in unit or re.match(r"\s*1\s+recipe\b", raw, re.I):
            return "P2_pointer", {}
    if raw in AMP_SLASH_LINES:
        return "P4_amp_slash", {}
    if x.get("food_relation") in ("and", "or") or len(foods) > 1:
        return "P3_and_or", {}
    if MARK.search(raw):
        i = raw.lower().find(food.lower()) if food else -1
        last = max(m.start() for m in MARK.finditer(raw))
        if i < 0 or last > i:
            return "P5_P6_brand", {"test1": "kept whole" if i >= 0 else "food not printed", "plain": plain[food]}
        return "P5_P6_brand", {"test1": "go to test 2", "plain": plain[food]}
    if reason in FOREIGN_REASONS or raw in foreign:
        return "P7_foreign", {}
    if food and whole(food, raw) and name_ok(food, flagged):
        return "P8_plain", {"plain": plain[food]}
    return "P9_other", {"why": reason or ("no food" if not food else
                                          "food not printed as words" if not whole(food, raw) else "fails name checks")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None)
    ap.add_argument("--stamp", default="10NOV2026")
    a = ap.parse_args()
    run = Path(a.run) if a.run else max(OUT.glob("food-cleanup-*.jsonl.gz"))
    dest = D / f"piles-{a.stamp}"
    dest.mkdir(exist_ok=True)

    plain, flagged, foreign = plain_counts(), flagged_names(), foreign_lines()
    ub = unmarked_brand_names()
    ub_re = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n, _ in sorted(ub, key=lambda t: -len(t[0]))) + r")(?!\w)")
    ub_verdict = dict(ub)

    lines = Counter(); distinct = defaultdict(set); recs = defaultdict(set)
    rows = defaultdict(lambda: {"lines": 0, "raws": Counter(), "urls": {}, "recs": set(), "extra": {}})
    brand_n = Counter(); brand_t1 = Counter(); plain_t = Counter(); plain_t_foods = defaultdict(set)
    why9 = Counter(); combos = Counter(); only = Counter()
    ub_lines = Counter(); ub_recs = defaultdict(set); ub_rows = defaultdict(lambda: [0, "", "", ""])
    total = 0; nrec = 0
    ex = defaultdict(Counter)   # summary row -> printed lines seen
    combo_ex = defaultdict(list)
    BANDS = [(0, 3)] + [(BRAND_N[i], BRAND_N[i + 1]) for i in range(len(BRAND_N) - 1)] + [(BRAND_N[-1], 10 ** 12)]
    with gzip.open(run, "rt", encoding="utf-8") as fh:
        for rid, l in enumerate(fh):
            d = json.loads(l)
            url = d.get("url") or ""
            nrec += 1
            piles = set(); seen_lines = []
            for x in d.get("ingredients") or []:
                total += 1
                pile, det = pile_of(x, plain, flagged, foreign)
                raw = x.get("raw") or ""
                food = x.get("food") or (" | ".join(f.get("food") or "" for f in (x.get("foods") or [])))
                lines[pile] += 1; distinct[pile].add(raw); recs[pile].add(rid); piles.add(pile)
                ex[("pile", pile)][raw] += 1
                if pile not in ("P1_heading", "P8_plain"):
                    seen_lines.append((pile, raw))
                key = raw if pile in ("P5_P6_brand", "P1_heading", "P2_pointer") or not food else food
                r = rows[(pile, key)]
                r["lines"] += 1; r["raws"][raw] += 1; r["urls"].setdefault(raw, url); r["recs"].add(rid)
                r["extra"].setdefault("food", food); r["extra"].update(det)
                if pile == "P5_P6_brand":
                    brand_t1[det["test1"]] += 1
                    ex[("t1", det["test1"])][raw] += 1
                    if det["test1"] == "go to test 2":
                        b = next(bd for bd in BANDS if bd[0] <= det["plain"] < bd[1])
                        ex[("band", b)][raw] += 1
                    for n in BRAND_N:
                        dropped = det["test1"] == "go to test 2" and det["plain"] >= n
                        brand_n[(n, "brand dropped" if dropped else "kept whole")] += 1
                if pile == "P8_plain":
                    for t in PLAIN_T:
                        if det["plain"] >= t:
                            plain_t[t] += 1; plain_t_foods[t].add(food)
                        else:
                            ex[("below", t)][raw] += 1
                if pile == "P9_other":
                    why9[det["why"]] += 1
                    ex[("why", det["why"])][raw] += 1
                if pile in ("P8_plain", "P9_other") and not MARK.search(raw):
                    m = ub_re.search(raw.lower()) if ub else None
                    if m:
                        v = ub_verdict[m.group(0)]
                        ub_lines[(pile, v)] += 1; ub_recs[v].add(rid)
                        ex[("ub", pile, v)][raw] += 1
                        u = ub_rows[raw]; u[0] += 1; u[1] = v; u[2] = food; u[3] = pile
            rest = piles - {"P1_heading"}
            ck = " + ".join(sorted(rest)) or "(only P1)"
            combos[ck] += 1
            if len(combo_ex[ck]) < 2:
                combo_ex[ck].append((url, seen_lines[:3]))
            if len(rest) == 1:
                only[next(iter(rest))] += 1

    assert sum(lines.values()) == total, "a line is in no pile or in two"

    for pile in PILES:
        with open(dest / f"{pile}.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            extra = {"P5_P6_brand": ["test1", "plain_lines"], "P8_plain": ["plain_lines"], "P9_other": ["why"]}.get(pile, [])
            w.writerow(["food", "key", "lines", "distinct_lines", "recipes", *extra,
                        "example_line_1", "url_1", "example_line_2", "url_2", "example_line_3", "url_3"])
            items = sorted(((k, r) for (p, k), r in rows.items() if p == pile), key=lambda t: -t[1]["lines"])
            for k, r in items:
                top3 = r["raws"].most_common(3)
                cells = []
                for raw, _ in top3:
                    cells += [raw, r["urls"][raw]]
                cells += [""] * (6 - len(cells))
                e = r["extra"]
                ev = {"test1": e.get("test1", ""), "plain_lines": e.get("plain", ""), "why": e.get("why", "")}
                w.writerow([e.get("food", ""), k, r["lines"], len(r["raws"]), len(r["recs"]),
                            *[ev[c] for c in extra], *cells])
    with open(dest / "unmarked-brand-lines.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["printed_line", "lines", "cc_name_verdict", "food_now", "pile_now"])
        for raw, (n, v, f, p) in sorted(ub_rows.items(), key=lambda t: -t[1][0]):
            w.writerow([raw, n, v, f, p])

    fmt = lambda n: f"{n:,}"

    def cell(t):
        return "`" + t.replace("`", "'").replace("|", "\\|").strip() + "`"

    def ex3(key):
        return " · ".join(f"{cell(r)} ({n})" for r, n in ex[key].most_common(3))
    s = [f"# S1 pile counts, {a.stamp}", "",
         f"Source: `{run.relative_to(ROOT) if run.is_relative_to(ROOT) else run.name}`; plain counts from `output/final-food-per-line-09NOV2026.csv.gz`.",
         f"Built by `phase5/pile_counts.py` (read-only). Recipes: {fmt(nrec)}. Lines: {fmt(total)}.", "",
         "No pile is accepted (R75). The counts say how big each pile is, nothing more.", "",
         "## Piles", "", "| Pile | Lines | Distinct lines | Recipes | Recipes with only this pile (headings aside) | Most-seen printed lines (times) |",
         "|---|---|---|---|---|---|"]
    for p in PILES:
        s.append(f"| {p} | {fmt(lines[p])} | {fmt(len(distinct[p]))} | {fmt(len(recs[p]))} | {fmt(only[p])} | {ex3(('pile', p))} |")
    s += ["", f"Check: every line in exactly one pile; {fmt(sum(lines.values()))} = {fmt(total)}.", "",
          "## Brand lines (P5 + P6) at each cut-off N", "",
          "Test 1, where the mark sits:", "", "| Test 1 | Lines | Most-seen printed lines (times) |", "|---|---|---|"]
    s += [f"| {k} | {fmt(v)} | {ex3(('t1', k))} |" for k, v in brand_t1.most_common()]
    s += ["", "Test 2, for lines where the mark sits before the food words. A brand is dropped when the food is printed without a brand on at least N lines.", "",
          "| N | Brand dropped (P6) | Kept whole (P5) |", "|---|---|---|"]
    for n in BRAND_N:
        s.append(f"| {n} | {fmt(brand_n[(n, 'brand dropped')])} | {fmt(brand_n[(n, 'kept whole')])} |")
    s += ["", "Which lines change between cut-offs: lines whose food is printed without a brand on this many lines.", "",
          "| Food printed unbranded on | Lines | Most-seen printed lines (times) |", "|---|---|---|"]
    for b in BANDS:
        lab = f"{b[0]}–{b[1] - 1} lines" if b[1] < 10 ** 12 else f"{b[0]}+ lines"
        s.append(f"| {lab} | {fmt(sum(ex[('band', b)].values()))} | {ex3(('band', b))} |")
    s += ["", "## Plain lines (P8) at each count", "",
          "The food must be printed, as whole words, on at least this many lines with no ® or ™.", "",
          "| At least | P8 lines | Foods | Lines that would go to P9 | Most-seen of those lines (times) |", "|---|---|---|---|---|"]
    for t in PLAIN_T:
        s.append(f"| {t} | {fmt(plain_t[t])} | {fmt(len(plain_t_foods[t]))} | {fmt(lines['P8_plain'] - plain_t[t])} | {ex3(('below', t))} |")
    s += ["", "## Brands printed without ® or ™", "",
          "Lines in P8 or P9 whose text holds a printed name the CC reading of the diff names (not checked by the PO) "
          "gave a brand verdict. If those verdicts were used, these lines would move to the brand piles.", "",
          "| Now in | Verdict | Lines | Most-seen printed lines (times) |", "|---|---|---|---|"]
    for (p, v), n in sorted(ub_lines.items()):
        s.append(f"| {p} | {v} | {fmt(n)} | {ex3(('ub', p, v))} |")
    s += ["", "Recipes holding such a line: " + ", ".join(f"{v} {fmt(len(r))}" for v, r in ub_recs.items()) + ".",
          "", "## Why lines are in P9", "", "| Why | Lines | Most-seen printed lines (times) |", "|---|---|---|"]
    s += [f"| {k} | {fmt(v)} | {ex3(('why', k))} |" for k, v in why9.most_common()]
    s += ["", "## Recipes by the piles they wait on (headings aside), top 25", "", "| Piles | Recipes | Example recipe: its lines outside P1 and P8 |", "|---|---|---|"]
    for k, v in combos.most_common(25):
        u, ls = combo_ex[k][0]
        s.append(f"| {k} | {fmt(v)} | {u} " + " · ".join(f"{p[:2]} {cell(r)}" for p, r in ls) + " |")
    s += ["", "## How each pile is found here", "",
          "- P1: `no_food_reason` `not_a_food`, or `is_heading` (`phase5/loader.py`). Some `not_a_food` lines come from the NOT_FOOD names, which the run still applied (R73, R76).",
          "- P2: a text search (`see page`, `(page` + number, `previous lesson`, `see recipe`, `recipe follows/below/above`, `1 recipe` at the start), and no quantity, or a quantity in recipes (R77). A search, not a reading.",
          "- P4: the line is a key of `AMP_SLASH_LINES`. P3: `food_relation` and/or, or several foods.",
          "- P5/P6: the line has ® or ™. Test 1 on the line as a whole; per OR part is not run here (OR lines are in P3/P4).",
          "- P7: `no_food_reason` `foreign`, `latin_name`, `not_latin_script`, or the line is in `no-match-foreign-10NOV2026.csv`.",
          "- P8: one food, printed as whole words on the line, passing the name checks (plan 2).",
          "- P9: everything else. Lines emptied by a NOT_FOOD name have no food in this run (R76 not yet built), so they are here."]
    (dest / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s[:40]))


if __name__ == "__main__":
    main()
