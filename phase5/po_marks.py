"""Plan v7 5.9 item 1: every PO mark in a returned file is acted on, or listed open with a CC answer. Python, no LLM.

Reads every returned file `ingredient-cleanup/**/*-PO.csv` and sorts each row:
  OK             po_ok = OK and nothing else written;
  correction     a food named by the PO: `should_be`, `PO food`, a `PO_classification` naming a food, or an in-place
                 change of `final_food` / `food` / `reason` against the file the PO was sent (same name without `-PO`);
  UNREVIEWED     po_ok = UNREVIEWED (back in the queue, PO 11-NOV);
  classification PO_classification = reject (the new food strings pile; becomes store rows, plan 5.2);
  blank          nothing written: OK in a spot check of 60 rows or fewer, not reviewed in a longer file (R100);
  open           any other text: MAYBE, `?`, OR, "check", a note, a mark beside a correction.
A correction in a file no code reads is also open (it is not acted on until a CC answer says where it goes).

Open rows go to ingredient-cleanup/po-annotations-open.csv (status, printed_line, PO_mark, what_was_done, why_listed,
file, line), written for the PO to read: `status` is done / waits for step 2 / needs PO.
CC answers stay across runs while the PO words of the row are unchanged. `require_answered()` stops every merge and
step 0 while an open row has no CC answer.

`spot_result(paths)` is the pass rule of a spot check (R100): one sample of 60 rows (its bands taken together),
every row OK or blank, none corrected, open or unreviewed.

Run: python3 -m phase5.po_marks            (writes the open file, prints counts per returned file)
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

from phase5.common import ROOT

OPEN_FILE = "ingredient-cleanup/po-annotations-open.csv"
OPEN_COLS = ["status", "printed_line", "PO_mark", "what_was_done", "why_listed", "file", "line"]
WHY = {"open": "PO question or note (not a food name)",
       "correction, no code reads it": "PO food in a file that no step reads by itself"}
MARK, FOOD_COLS, NOTE_COLS = "po_ok", ("should_be", "PO food", "PO_classification"), ("po_note", "PO_comment",
                                                                                      "po_choice (file / review / other)")
EDIT_FOOD, EDIT_NOTE = ("final_food", "food"), ("reason",)
SPOT_ROWS = 60
NOT_A_NAME = re.compile(r"\?|\s/\s|\s-\s|:|\b(or|maybe|check|remove|enough|if|just|because|not sure|should|ignore|header|why|"
                        r"these|different cases|separate food)\b", re.I)                # run diff 11 Nov: notes, not names
CASES = ("ingredient-cleanup/decisions-10NOV2026/brand-po-cases.csv",
         "ingredient-cleanup/decisions-10NOV2026/decision-po-cases.csv")
# Which code acts on a returned file's corrections. "cases": a correction counts as acted on when its printed line
# is in a PO case file (phase5.accepted_foods reads both). A file not listed here is read by no code.
APPLIED = {
    "ingredient-cleanup/brand-check-10NOV2026/spot-check-PO.csv": "code",          # phase5.brand_check_merge.po_marks
    "ingredient-cleanup/brand-check-10NOV2026/spot-check-v2-PO.csv": "cases",
    "ingredient-cleanup/decision-check-10NOV2026/spot-check-v2-PO.csv": "cases",
    "ingredient-cleanup/decision-check-10NOV2026/decision-items-spotcheck-v3-PO.csv": "cases",
    "ingredient-cleanup/decision-check-10NOV2026/spot-check-v4-PO.csv": "cases",
    "ingredient-cleanup/or-po-file-differences-PO.csv": "cases",
    "ingredient-cleanup/run-diff-20261109-230652-20261111-162740/food-changes-PO-v1.csv": "code",   # R104, plain_rulings
    "ingredient-cleanup/run-diff-20261109-230652-20261111-171418/food-changes-not-shown-before-PO.csv": "code",   # R106
    "ingredient-cleanup/spot-check-validated-11NOV2026-PO.csv": "cases",      # R110: PO line cases
    "ingredient-cleanup/spot-check-r112-and-or-11NOV2026-PO.csv": "cases",   # R112 spot check: PO line cases          # 5.9 item 10: 31 lines in decision-po-cases.csv
}


def printed(r: dict) -> str:
    for k in ("printed_line", "example_line_1", "line", "item", "food"):
        if (r.get(k) or "").strip():
            return r[k].strip()
    return ""


def edits(r: dict, orig: dict | None) -> dict:
    """Cells the PO changed in place: column -> new text (only columns that are not PO mark columns)."""
    if orig is None:
        return {}
    skip = {MARK, *FOOD_COLS, *NOTE_COLS}
    return {k: norm(v) for k, v in r.items() if k not in skip and k in orig and norm(v) != norm(orig[k])}


def sort_row(r: dict, orig: dict | None = None) -> tuple:
    """(kind, po_words, food) for one returned row."""
    mark = (r.get(MARK) or "").strip()
    foods = [(r.get(k) or "").strip() for k in FOOD_COLS if (r.get(k) or "").strip()]
    notes = [(r.get(k) or "").strip() for k in NOTE_COLS if (r.get(k) or "").strip()]
    ed = edits(r, orig)
    words = " ; ".join([f"{MARK}: {mark}"] * bool(mark) + [f"{k}: {(r.get(k) or '').strip()}" for k in (*FOOD_COLS, *NOTE_COLS)
                                                            if (r.get(k) or "").strip()]
                       + [f"{k} edited: {v}" for k, v in ed.items()])
    if not (mark or foods or notes or ed):
        return "blank", "", ""
    if not (foods or notes or ed):
        if mark.upper() in ("OK", "UNREVIEWED"):
            return mark.upper(), words, ""
        return "open", words, ""
    cls = (r.get("PO_classification") or "").strip()
    if cls.lower() == "reject" and not (mark or notes or ed) and len(foods) == 1:
        return "classification", words, ""
    if ed and set(ed) - set(EDIT_FOOD) - set(EDIT_NOTE):
        return "open", words, ""
    food = next((ed[k] for k in EDIT_FOOD if ed.get(k)), None) or (foods[0] if len(foods) == 1 else None)
    if food and mark.upper() in ("", "NO", "WRONG") and not notes and not NOT_A_NAME.search(food) \
            and not (foods and ed) and food.lower() != "reject":
        return "correction", words, food
    return "open", words, ""


def returned_files(root: Path = ROOT) -> list:
    """Every returned PO file: `*-PO.csv` and `*-PO-v<n>.csv` (run diff 11 Nov: `food-changes-PO-v1.csv` was missed)."""
    return sorted(p for p in (root / "ingredient-cleanup").glob("**/*-PO*.csv") if PO_NAME.search(p.name))


def read(p: Path) -> list:
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


PO_NAME = re.compile(r"-PO(?:-v\d+)?\.csv$")
KEYS = ("rank", "printed_line", "item", "line", "example_line_1")


def norm(s: str) -> str:
    """Cell text as compared: zero-width characters and outer spaces removed (a spreadsheet drops them on save)."""
    return re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s or "").strip()


def original(p: Path) -> tuple:
    """(key column, {key: row}) of the file the PO was sent (same name without -PO), or (None, None). Rows are
    matched by key, not position: the PO may sort the file."""
    o = p.with_name(PO_NAME.sub(".csv", p.name))
    if not o.exists():
        return None, None
    rows = read(o)
    key = next((k for k in KEYS if rows and k in rows[0]), None)
    return (key, {norm(r[key]): r for r in rows}) if key else (None, None)


def orig_row(r: dict, key, orig):
    return orig.get(norm(r.get(key, ""))) if orig else None


def is_spot(p: Path, n: int) -> bool:
    return "spot" in p.name.lower() and n <= SPOT_ROWS


def scan(root: Path = ROOT, applied: dict = APPLIED) -> tuple:
    """(rows, counts): rows = [(file, line, printed, kind, po_words, food)] for every row of every returned file."""
    cases = "\n".join((root / c).read_text(encoding="utf-8") for c in CASES if (root / c).exists())
    out, counts = [], {}
    for p in returned_files(root):
        rel = str(p.relative_to(root))
        rows, (key, orig) = read(p), original(p)
        c = Counter()
        for i, r in enumerate(rows):
            kind, words, food = sort_row(r, orig_row(r, key, orig))
            if kind == "blank":
                kind = "blank (OK, spot check)" if is_spot(p, len(rows)) else "blank (not reviewed)"
            pr = printed(r)
            if kind == "correction":
                how = applied.get(rel)
                if how is None or (how == "cases" and pr not in cases):
                    kind = "correction, no code reads it"
            c[kind] += 1
            out.append((rel, i + 2, pr, kind, words, food))
        counts[rel] = c
    return out, counts


def is_open(kind: str) -> bool:
    return kind in ("open", "correction, no code reads it")


def write_open(rows: list, root: Path = ROOT) -> Path:
    """Write the open rows, keeping each CC answer whose file, line and PO words are unchanged."""
    dest = root / OPEN_FILE
    old = {}
    if dest.exists():
        old = {(r["file"], r["line"], r.get("PO_mark", r.get("po_words"))):
               (r.get("status", ""), r.get("what_was_done", r.get("cc_answer", ""))) for r in read(dest)}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(OPEN_COLS)
        for f, line, pr, kind, words, _ in rows:
            if is_open(kind):
                st, ans = old.get((f, str(line), words), ("", ""))
                w.writerow([st, pr, words, ans, WHY.get(kind, kind), f, line])
    return dest


def unanswered(root: Path = ROOT) -> list:
    """Open rows of the returned files with no CC answer in the open file (files read now, not a stored list)."""
    rows, _ = scan(root)
    dest = root / OPEN_FILE
    ans = {}
    if dest.exists():
        ans = {(r["file"], r["line"], r["PO_mark"]): r["what_was_done"].strip() for r in read(dest)}
    return [x for x in rows if is_open(x[3]) and not ans.get((x[0], str(x[1]), x[4]))]


def require_answered(root: Path = ROOT) -> None:
    """Stop the calling merge or step 0 while a PO mark is open with no CC answer."""
    miss = unanswered(root)
    if miss:
        lines = "\n".join(f"  {f}:{line}  {pr[:60]!r}  {words[:80]}" for f, line, pr, _, words, _ in miss[:20])
        raise SystemExit(f"{len(miss)} PO mark(s) open with no CC answer in {OPEN_FILE} "
                         f"(run python3 -m phase5.po_marks, then answer):\n{lines}")


def spot_result(paths: list) -> tuple:
    """(passed, counts) for one spot-check sample, its band files taken together (R100): passed when the sample has
    60 rows, each OK or blank, none corrected, open or unreviewed."""
    c, n = Counter(), 0
    for p in map(Path, paths):
        rows, (key, orig) = read(p), original(p)
        n += len(rows)
        for r in rows:
            c[sort_row(r, orig_row(r, key, orig))[0]] += 1
    return n == SPOT_ROWS and set(c) <= {"OK", "blank"}, c


PASSES = "ingredient-cleanup/spot-check-passes.csv"


def passes(root: Path = ROOT) -> list:
    """The table of machine passes and their PO spot-check files (plan v7 5.9 item 8): kind, pass, machine_output,
    spot_files (`;`-separated, the bands of one sample). A new round changes a row here, never the code."""
    p = root / PASSES
    return read(p) if p.exists() else []


def passed(row: dict, root: Path = ROOT) -> bool:
    """True when every spot file of the pass is returned and the sample passes (R100, `spot_result`), or when the PO
    gave the result in chat (`po_result` starting with PASS, the PO's words quoted)."""
    if (row.get("po_result") or "").startswith("PASS"):
        return True
    files = [root / f.strip() for f in row["spot_files"].split(";") if f.strip()]
    return bool(files) and all(f.exists() for f in files) and spot_result(files)[0]


def passed_outputs(kind: str, root: Path = ROOT) -> list:
    """machine_output paths of the passes of this kind whose spot check passed."""
    return [root / r["machine_output"] for r in passes(root) if r["kind"] == kind and passed(r, root)]


def main() -> None:
    rows, counts = scan()
    for f, c in counts.items():
        print(f, dict(c))
    dest = write_open(rows)
    miss = unanswered()
    print(f"open rows: {sum(is_open(x[3]) for x in rows)} -> {dest.relative_to(ROOT)}; with no CC answer: {len(miss)}")
    sys.exit(1 if miss else 0)


if __name__ == "__main__":
    main()
