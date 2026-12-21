"""is_raw v2 measurement (16 Dec 2026, PO: "the purpose is to be measuring"). Read-only on state/phase5.db,
state/phase4.db, mirror/ (saved pages) and the RAW helper list.

Scope (PO 16 Dec): English, Stage 7 written, is_raw empty (check 1 found no cooking verb), and no food classed ALCOHOL
or JUNK (those recipes do not show in the main app, where is_raw matters).
Strict exclusions (PO 16 Dec: a cooked-form word is a catch; BLT Pasta Salad / Thai Chicken Salad are not raw): a
cooked-form word in a food or qualifier, a MEAT / FISH&SEAFOOD / EGGS food, a WHEAT / GRAINS&RICE / BEANS&PULSES food.
Rules: VEG = a food or master food holds a RAW-list term; FRUIT = a food classed FRUIT; UNION = either.

Writes coverage counts, and three random samples with the method text re-read from the saved page (same selection
as phase4/cc-templates/checks.py run(), via is-raw-cleanup-24NOV2026/is_raw_full.py method_of) for a case-by-case read:
  A  matched by VEG                       (n=50)
  B  matched by FRUIT and not by VEG      (n=50)
  C  in scope, matched by neither         (n=40)

    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v2_measure.py
"""
import collections, csv, gzip, json, random, re, sqlite3, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "phase4/cc-templates"))
sys.path.insert(0, str(ROOT / "is-raw-cleanup-24NOV2026"))
csv.field_size_limit(sys.maxsize)

RAW_CSV = ROOT / "input/masters/helper-files/RAW.csv"
SAMPLE = {"A": 50, "B": 50, "C": 40}
COOKED_FORM = re.compile(r"(?i)(?<![\w-])(toasted|roasted|cooked|baked|fried|grilled|smoked|boiled|steamed|poached|"
                         r"sauteed|sautéed|braised|caramelized|caramelised|charred|seared|broiled|blanched|"
                         r"precooked|pre-cooked|hard-boiled)(?![\w-])")
EXCL = {"MEAT", "FISH&SEAFOOD", "EGGS", "WHEAT", "GRAINS&RICE", "BEANS&PULSES"}


def raw_terms():
    rows = list(csv.DictReader(open(RAW_CSV, newline="")))
    if rows and "food_hidden" in rows[0]:          # original one-row export
        cells = rows[0]["food"] + "," + rows[0]["food_hidden"]
        return sorted({t.strip().lower() for t in cells.split(",") if t.strip()}, key=len, reverse=True)
    return sorted({r["food"].strip().lower() for r in rows if r["food"].strip()}, key=len, reverse=True)


def foods_of(lines):
    for l in lines:
        for f in (l.get("foods") or [l]):
            yield f


def tops(f):
    return {c.split(":")[0] for c in (f.get("classification"), f.get("classification_2"), f.get("classification_3")) if c}


def method_for(url, path, domain):
    import apply as ap
    import checks as ck
    import domain_run as dr
    from is_raw_full import method_of, p4
    store = {"raw": "rgd", "verify": "srp", "new": "new"}.get((path or "").split("/")[0])
    r = p4().execute("SELECT * FROM page WHERE url=? AND store=?", (url, store)).fetchone() or \
        p4().execute("SELECT * FROM page WHERE domain IN (?,?) AND object_path=?", (domain, "www." + domain, path)).fetchone()
    if r is None:
        return "", "page row not found"
    page = dict(r)
    page.update(path=str((ROOT / "mirror" / page["object_path"]).resolve()), split="full", stored={}, stored_rows=[],
                html_sha256=None)
    page["ingredient_evidence"] = [{"stored_n": 0}]
    rec = ap.apply(page, json.load(open(dr.template_for(domain))))
    raw = gzip.open(page["path"]).read().decode("utf-8", "replace")
    return method_of(page, rec, raw)


def main():
    t = time.time()
    terms = raw_terms()
    raw_re = re.compile(r"(?<![\w-])(" + "|".join(re.escape(x) for x in terms) + r")(?:e?s)?(?![\w-])", re.I)
    con = sqlite3.connect(f"file:{ROOT / 'state/phase5.db'}?mode=ro", uri=True)
    cnt = collections.Counter()
    groups = collections.defaultdict(list)
    q = ("select r.id, r.url, r.domain, r.recipe_name, r.ingredients, json_extract(p.page,'$.object_path') "
         "from recipes r join recipe_processing p on p.recipe_id = r.id "
         "where r.language = 'en' and r.is_raw is null and r.lines_total is not null")
    for rid, url, dom, name, ing, path in con.execute(q):
        cnt["undecided English written"] += 1
        lines = json.loads(ing or "[]")
        T, veg, fruit, cw = set(), False, False, False
        for f in foods_of(lines):
            tt = tops(f)
            T |= tt
            fruit = fruit or "FRUIT" in tt
            veg = veg or any(raw_re.search(s or "") for s in (f.get("food"), f.get("master_food")))
            cw = cw or bool(COOKED_FORM.search(f.get("food") or "")) or \
                any(COOKED_FORM.search(x.get("word") or "") for x in (f.get("qualifiers") or []))
        if T & {"ALCOHOL", "JUNK"}:
            cnt["skipped: ALCOHOL or JUNK food"] += 1
            continue
        cnt["in scope"] += 1
        excl = sorted(T & EXCL) + (["cooked-form word"] if cw else [])
        if excl:
            cnt["in scope, strict exclusion"] += 1
        ok = not excl
        v, fr = ok and veg, ok and fruit
        cnt["rule VEG"] += v
        cnt["rule FRUIT"] += fr
        cnt["rule FRUIT not VEG (added by fruit)"] += fr and not v
        cnt["rule UNION"] += v or fr
        g = "A" if v else ("B" if fr else "C")
        reason = "" if g != "C" else ("excluded: " + ", ".join(excl) if excl else "no RAW-list or FRUIT food")
        groups[g].append((rid, url, dom, name, path, reason,
                          " ; ".join(l.get("raw") or "" for l in lines)))
    cnt["in scope, matched by neither"] = len(groups["C"])
    with open(HERE / "measure-coverage.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "recipes"]); w.writerows(cnt.items())
    print(dict(cnt), f"{time.time() - t:.0f}s", flush=True)
    rnd = random.Random(1612)
    out = []
    for g, n in SAMPLE.items():
        for rid, url, dom, name, path, reason, ings in rnd.sample(groups[g], n):
            try:
                meth, src = method_for(url, path, dom)
            except Exception as e:                          # a template or page that cannot be read
                meth, src = "", f"error: {type(e).__name__}"
            out.append([g, rid, url, name, reason, ings[:900], " ".join((meth or "").split())[:1200], src])
    with open(HERE / "measure-sample-for-reading.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["group", "id", "url", "recipe_name", "group_reason", "ingredient_lines", "method_text", "method_source"])
        w.writerows(out)
    print(f"sample {len(out)} written, {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
