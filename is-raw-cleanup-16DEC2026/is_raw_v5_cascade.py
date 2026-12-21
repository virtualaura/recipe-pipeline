"""is_raw v5: the PO 17 Dec cascade, counted over the in-scope recipes. Read-only. The first step that fires decides.
Word lists: masters/helper-files/IS-RAW-WORDS.csv (via is_raw_v4_words).

  1 out    ALCOHOL or JUNK food: already outside the 550,498 in-scope recipes (is_raw_v4_extract.py, SKIP_CLASS)
  2 null   title head (title_head) ends in a component word, not a dish (NOT_DISH_TITLE: dressing, sauce, dip ...)
  3 true   raw-dish title: title code R (masters/helper-files/IS-RAW-TITLE-CODES.csv) (ceviche, sushi, tartare, crudo ...),
           or the title head (title_head) ends in RAW_DISH_TITLE_END (salsa)
  4 true   smoothie (SMOOTHIE_TITLE)
  5 false  other drink: title head ends in DRINK_TITLE
  6 false  the method has a heating step (v4-score.csv method = heat; is_raw_v4_heat.has_heat)
  7 false  cooked main: lines whose first food has a COOKED_MAIN_CLASS prefix (pasta, grains, rice, beans, lentils,
           potatoes, meat, eggs, cheese) or is FISH&SEAFOOD with a PRESERVED_FISH word (canned, smoked ...) weigh
           >= 1 cup and >= the raw produce cups (cups_B); a whole count with no unit = 0.5 cup
  8 false  added sugar >= 10% of all cups (first food SUGAR* / SWEET*; proposal, PO 17 Dec: "anything with SUGAR is
           not likley raw", measured in review-v4/sugar-test.csv)
  9 true   no heating step and raw produce is the bulk (cups_B >= 1 and >= 25% of all cups; is_raw_v4_score rule)
  left     none fired (no method text / no heating without raw produce bulk)
Bread (PO 17 Dec: unclear, more data): recipes with a non-optional line whose first food is WHEAT:BREAD, by the step
that decides them, with 20 random titles per step (seed 1).
Writes review-v4/cascade-counts.csv, cascade-vs-key2.csv, cascade-bread.csv, cascade-bread-examples.csv.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v5_cascade.py
"""
import collections, csv, json, random, re, sys, time
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import is_raw_v4_score as S
import is_raw_v4_main_title as M
from is_raw_v4_words import alt, items

csv.field_size_limit(10 ** 9)
MAIN = tuple(items("COOKED_MAIN_CLASS"))
PRESERVED = re.compile(r"(?i)\b(" + alt("PRESERVED_FISH") + r")\b")
NOT_DISH = re.compile(r"(?i)\b(" + alt("NOT_DISH_TITLE") + r")\W*$")
SMOOTHIE = re.compile(r"(?i)\b(" + alt("SMOOTHIE_TITLE") + r")\b")
DRINK = re.compile(r"(?i)\b(" + alt("DRINK_TITLE") + r")\W*$")
RAW_END = re.compile(r"(?i)\b(" + alt("RAW_DISH_TITLE_END") + r")\W*$")


def first_classes(l):
    return [k for f in l["foods"][:1] for k in f[2]]


def main_cups(r):
    c = 0.0
    for l in r["lines"]:
        cl = first_classes(l)
        if not cl or l["optional"]:
            continue
        if cl[0].startswith(MAIN) or (cl[0].startswith("FISH&SEAFOOD") and PRESERVED.search(l["raw"])):
            c += S.cups(l, 0.5)
    return c


def sugar_cups(r):
    return sum(S.cups(l, 0.0625) for l in r["lines"]
               if first_classes(l) and first_classes(l)[0].split(":")[0] in ("SUGAR", "SWEET") and not l["optional"])


def has_bread(r):
    return any(first_classes(l) and first_classes(l)[0].startswith("WHEAT:BREAD") and not l["optional"] for l in r["lines"])


def load_score():
    sc = {}  # title_code in v4-score.csv already holds IS-RAW-TITLE-CODES.csv, overrides merged (PO 18 Dec)
    for x in csv.DictReader(open(S.BIG / "v4-score.csv")):
        for k in list(x):
            if k.startswith(("cups_", "herb_")):
                x[k] = float(x[k] or 0)
        sc[x["id"]] = x
    return sc


HEAD_CUT = re.compile(r"(?i)\s+(?:" + alt("TITLE_HEAD_CUT") + r")\s+|\s*[(\[:|]|\s+[-\u2013\u2014]\s+")
HEAD_TAIL = re.compile(r"(?i)(?:\s+(?:" + alt("TITLE_HEAD_TAIL") + r"))+\W*$")


def title_head(name):
    """The dish named by the title: text before ' with ' / ' for ' / a bracket / a colon / a spaced dash, with a
    trailing 'recipe' (and similar) dropped. NOT_DISH_TITLE, DRINK_TITLE and RAW_DISH_TITLE_END match its last word."""
    return HEAD_TAIL.sub("", HEAD_CUT.split(" ".join(name.split()))[0]).strip()


def step(r, x):
    name = " ".join(r["name"].split())
    head = title_head(name)
    if NOT_DISH.search(head):
        return "2 null: not a dish (dressing, sauce, dip ...)"
    if x["title_code"] == "R" or RAW_END.search(head):
        return "3 true: raw-dish title"
    if SMOOTHIE.search(name):
        return "4 true: smoothie"
    if DRINK.search(head):
        return "5 false: other drink"
    if x["method"] == "heat":
        return "6 false: heating step"
    mc = main_cups(r)
    if mc >= 1 and mc >= x["cups_B"]:
        return "7 false: cooked main"
    if sugar_cups(r) / (x["cups_total"] or 1e9) >= 0.10:
        return "8 false: sugar >= 10%"
    if S.qualifies(x, "B"):
        return "9 true: no heating, raw produce bulk"
    if x["method"] == "none":
        return "left: no method text"
    return "left: no heating, no raw produce bulk"


def main():
    t = time.time()
    sc = load_score()
    key = {k["id"]: k for k in csv.DictReader(open(S.OUT / "llm/key2.csv"))}
    c = collections.Counter(); kc = collections.Counter(); bc = collections.Counter(); bex = collections.defaultdict(list)
    n = 0
    for s in open(S.BIG / "v4-scope.jsonl"):
        r = json.loads(s); x = sc[r["id"]]; n += 1
        st = step(r, x)
        c[st] += 1
        if M.is_true(x):
            c[f"current rule true -> {st}"] += 1
        if has_bread(r):
            bc[st] += 1; bex[st].append(r["name"][:60])
        if r["id"] in key:
            k = key[r["id"]]
            kc[(k["split"], st, k["key"])] += 1
        if n % 100000 == 0:
            print(f"{n}/550498 done, {time.time() - t:.0f}s elapsed", flush=True)
    with open(S.OUT / "cascade-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "recipes"])
        w.writerow(["in scope (step 1, ALCOHOL / JUNK already out: 227,918)", n])
        for k in sorted(c):
            w.writerow([k, c[k]])
    with open(S.OUT / "cascade-vs-key2.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["split", "cascade_step", "key2", "recipes"])
        for k in sorted(kc):
            w.writerow([*k, kc[k]])
    random.seed(1)
    with open(S.OUT / "cascade-bread.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["cascade_step", "recipes_with_bread_line"])
        for k in sorted(bc):
            w.writerow([k, bc[k]])
    with open(S.OUT / "cascade-bread-examples.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["cascade_step", "title"])
        for k in sorted(bex):
            for e in random.sample(bex[k], min(20, len(bex[k]))):
                w.writerow([k, e])
    print(open(S.OUT / "cascade-counts.csv").read())
    print(open(S.OUT / "cascade-bread.csv").read())


if __name__ == "__main__":
    sys.exit(main())
