"""What the inventory fix of v0.1 phase 0 changed, and the "reached" claims of the build plan read against the new files.

    venv/bin/python tools/inventory_changes.py BEFORE_COMMIT OUT.csv
Before: docs/results/version-chains.csv, runtime-patches.csv and chain-function-diffs.csv as committed in BEFORE_COMMIT (read with
git show). After: the same files on disk (tools/chain_inventory.py, then tools/chain_functions.py). Rows:
  count       : a headline figure, before and after;
  file        : a file whose reached mark, or list of imported modules, changed, or that is new in the inventory;
  plan claim  : a file or folder claim of CC-v0.1-BUILD-PLAN-25DEC2026.md about what is reached, with the new reading.
"""
import csv
import io
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAP = "ingredient-cleanup/capture-v3/"
REACHED = "reached by a pipeline command"
# build plan phase 2: files named as leftovers, or as callers of leftovers that no command reaches
LEFTOVER = [CAP + f"CC__capture_body_{v}.py" for v in ("v3_8", "v3_12", "v3_14a", "v3_14c")] + [CAP + "helpers_ship.py"] + \
    [f"phase5/ingredient_json_write_v{n}.py" for n in (4, 5, 6, 7, 8, 9, 11, 12, 13)] + \
    [f"phase5/{n}.py" for n in ("item_amounts_v3", "item_amounts_v4", "line_state_v14", "masters_io_v14", "paths_v14", "line_optional_v14",
                                "lines_v14", "ingredient_lines_v3", "line_rules_v3", "optional_line_key", "line_optional")] + \
    ["recipe-language/lexicon.py", "recipe-language/lexicon_v14.py", "recipe-language/recipe_language_id.py",
     CAP + "optional_align_report_v3_12.py", "ingredient-cleanup/CC-shared-cleanup-v14/headings_caught_v14a.py"]
# files the plan treats as in use today
IN_USE = ["phase5/loader.py", "phase5/loader_v2.py", CAP + "CC__capture_v3_15.py", CAP + "CC__capture_body_v3_15.py", CAP + "leftover_pass_v15.py",
          CAP + "build_to_classify_v15.py", CAP + "write_headings_csv_v15.py", CAP + "helpers_ship_v15.py", "phase5/ingredient_json_write_v15.py",
          "pipeline/raw_flag.py", "phase5/helper_lists.py", "phase5/push_supabase.py", "phase5/push_loop.py", "fetch/overnight_capture_v2.py",
          *(f"phase5/{n}.py" for n in ("ingredient_lines_v4", "lines_v3", "lines_v4", "rule_score_v4", "word_sets_v4", "phrase_scan_v3", "line_heading_v3")),
          *(f"is-raw-cleanup-16DEC2026/{n}.py" for n in ("is_raw_final", "is_raw_v4_score", "is_raw_v5_cascade", "is_raw_v4_extract",
                                                         "is_raw_v4_methods", "is_raw_v2_measure", "is_raw_v4_words")),
          "is-raw-cleanup-24NOV2026/is_raw_full.py", "phase4/tests/count-ingredients-lines/count_ingredients_lines.py", "phase4/working_set.py",
          "phase4/cc-headless/cc_loop.py", "phase4/cc-headless/cc_loop_v2.py", "phase4/cc-headless/fix_round.py", "pipeline/templates_probe.py",
          "phase5/holdout_match.py", "phase5/catalogue_loop.py",
          *(f"phase4/{n}.py" for n in ("sites_run", "gold_exam", "gold_set", "qwen_examples", "qwen_tools", "title_heads", "line_rows", "compare"))]


def counts(rows, patches, diffs):
    fam = Counter(r["family"] for r in rows)
    multi = [r for r in rows if fam[r["family"]] > 1]
    yes, no = [r for r in rows if r[REACHED] == "yes"], [r for r in rows if r[REACHED] != "yes"]
    test = lambda f: Path(f).name.startswith(("test_", "conftest")) or "/tests/" in "/" + f
    return {"files": len(rows), "reached files": len(yes), "unreached files": len(no),
            "families with more than one file": sum(n > 1 for n in fam.values()),
            "reached files in those families": sum(r[REACHED] == "yes" for r in multi),
            "lines in them": sum(int(r["lines"]) for r in multi if r[REACHED] == "yes"),
            "leftover files (family with more than one file, not reached, not a test)": sum(r[REACHED] != "yes" and not test(r["file"]) for r in multi),
            "lines in the leftover files": sum(int(r["lines"]) for r in multi if r[REACHED] != "yes" and not test(r["file"])),
            "families with more than one reached file": sum(n > 1 for n in Counter(r["family"] for r in yes).values()),
            "patches in reached files": sum(p["file " + REACHED] == "yes" for p in patches),
            "same-named functions that differ": sum(d["same code in all"] == "no" for d in diffs),
            "same-named functions with the same code": sum(d["same code in all"] == "yes" for d in diffs),
            "unreached files that are not tests": sum(not test(r["file"]) for r in no),
            "of those, under tools/": sum(not test(r["file"]) and r["file"].startswith("tools/") for r in no)}


def main(commit, out):
    def old(name):
        text = subprocess.run(["git", "show", f"{commit}:docs/results/{name}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return list(csv.DictReader(io.StringIO(text)))

    def new(name):
        return list(csv.DictReader(open(ROOT / "docs/results" / name, newline="")))
    names = ("version-chains.csv", "runtime-patches.csv", "chain-function-diffs.csv")
    a, b = [old(n) for n in names], [new(n) for n in names]
    x, y = counts(*a), counts(*b)
    rows = [("count", k, x[k], y[k], "" if x[k] == y[k] else "changed") for k in x]
    before, after = {r["file"]: r for r in a[0]}, {r["file"]: r for r in b[0]}
    imp = "project modules it imports"
    for f in sorted(set(before) | set(after)):
        p, q = before.get(f), after.get(f)
        if not p or not q:
            rows.append(("file", f, "in the inventory" if p else "not in the inventory", "in the inventory" if q else "gone", "changed"))
            continue
        if p[REACHED] != q[REACHED]:
            rows.append(("file", f, "reached: " + p[REACHED], "reached: " + q[REACHED], "changed"))
        gone, more = set(p[imp].split()) - set(q[imp].split()), set(q[imp].split()) - set(p[imp].split())
        if gone or more:
            rows.append(("file", f, "imports counted: " + " ".join(sorted(gone)), "now: " + (" ".join(sorted(more)) or "not counted"), "changed"))
    state = lambda t, f: t[f][REACHED] if f in t else "no such file"
    for want, files in (("no", LEFTOVER), ("yes", IN_USE)):
        for f in files:
            rows.append(("plan claim", f"{f} reached: {want}", state(before, f), state(after, f), "holds" if state(after, f) == want else "does not hold"))
    listed = set(LEFTOVER)
    fam = Counter(r["family"] for r in b[0])
    for r in b[0]:
        if fam[r["family"]] > 1 and r[REACHED] != "yes" and r["file"] not in listed and not Path(r["file"]).name.startswith("test_"):
            rows.append(("plan claim", f"{r['file']}: leftover not named in phase 2 of the plan", "", "not reached", "does not hold"))
    with open(out, "w", newline="") as fh:
        csv.writer(fh).writerows([("kind", "what", "before", "after", "result"), *rows])
    return rows


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    for r in main(sys.argv[1], sys.argv[2]):
        if r[0] != "plan claim" or r[4] != "holds":
            print(*r, sep=" | ")
