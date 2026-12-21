"""is_raw by qualification, cooked-produce fix (PO 16 Dec "do that"). Read-only on state/phase5.db, state/phase4.db and
mirror/ (saved pages).

For every recipe that qualifies in review-v3/qualify-signals.csv through the produce test (not a title word) and whose
method has a cooking verb: re-read the method from the saved page (same selection as checks.py run()), split it into
sentences, and stop counting a produce food whose name (last word of food or master food, singular or plural) sits in the same
clause (split at . ! ? ; , : and then) as an active cooking verb (COOK_VERB), skipping clauses about something else
cooking (OTHER_COOKING). The recipe then qualifies again only if the remaining raw produce is >= 1 cup and >= 25%.
Recipes whose method cannot be re-read keep their first result and are counted apart.
Writes review-v3/qualify-fix.csv (per recipe: kept / dropped, the dropped foods and the sentence) and
review-v3/qualify-final-counts.csv. Prints progress.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v3_qualify_fix.py [--workers 10]
"""
import argparse, collections, csv, json, re, sqlite3, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parent
OUT = H / "review-v3"
sys.path.insert(0, str(H))
sys.path.insert(0, str(ROOT))


def produce_lines(lines, name):
    """The produce lines the measure script counted for a recipe with a cooking verb: [(food, head words, cups)]."""
    from is_raw_v3_qualify_measure import ALWAYS, SKIP, RAWCUT, SALAD, TITLE, cups
    from is_raw_v2_review_units import COOKED_FORM
    salad = bool(SALAD.search(name) or re.search(r"(?i)slaw", name)) or bool(TITLE.search(name))
    out, tot = [], 0.0
    for l in lines:
        c = cups(l); tot += c
        raw = l.get("raw") or ""
        if COOKED_FORM.search(raw) or l.get("optional") or re.search(r"(?i)garnish", raw):
            continue
        for f in (l.get("foods") or [l]):
            fd = f"{f.get('food') or ''} {f.get('master_food') or ''}"
            cls = {x.split(":")[0] for x in (f.get("classification"), f.get("classification_2")) if x}
            if ALWAYS.search(fd) or (cls & {"VEGGIES", "FRUIT"} and not SKIP.search(fd) and (RAWCUT.search(raw) or salad)):
                heads = {w for w in ((f.get("food") or "").split()[-1:] + (f.get("master_food") or "").split()[-1:]) if len(w) > 2}
                out.append((f.get("food") or "", heads, c)); break
    return out, tot


# An active cooking verb (imperative or -ing), not a past participle used as an adjective ("cooked bacon",
# "roasted chickpeas") and not preheat. The produce counts as cooked only when it follows such a verb in a sentence.
COOK_VERB = re.compile(r"(?i)(?<![\w-])(bak(?:e|es|ing)|fry(?:ing)?|fries|saut[eé]{1,2}(?:s|ing)?|simmer(?:s|ing)?|"
                       r"boil(?:s|ing)?|roast(?:s|ing)?|grill(?:s|ing)?|broil(?:s|ing)?|toast(?:ing)?|cook(?:s|ing)?|"
                       r"(?<!pre)(?<!pre-)heat(?:s|ing)?|steam(?:s|ing)?|poach(?:es|ing)?|sear(?:s|ing)?|"
                       r"brais(?:e|es|ing)|carameli[sz](?:e|es|ing)|blanch(?:es|ing)?|microwav(?:e|es|ing)|wilt(?:s|ing)?|"
                       r"char(?:s|ring)?)(?![\w-])")


# A clause about something else cooking, or about taking it off the heat.
OTHER_COOKING = re.compile(r"(?i)\b(while|once|after|when|as soon as)\b|\b(from|off) (the )?heat\b|\btoast(s)?\b(?! the)")


# Title of a cooked dish: the produce test does not apply (raw-dish title words qualify before this).
DISH_TITLE = re.compile(r"(?i)\b(soups?|stews?|curry|curries|casseroles?|risottos?|stir[- ]?fr(y|ies)|chili|chilli|"
                        r"braised?|bisque|chowder|gratin|bake|pie|tart|lasagna|lasagne|frittata|quiche|fritters?)\b")
TITLE_COOK = re.compile(r"(?i)\b(roast(ed)?|grill(ed)?|bak(ed|e)|fried|sauteed|sautéed|braised|charred|steamed|"
                        r"blistered|caramelized|caramelised|smashed|stuffed|wilted|seared|smoked)\b")


def word_re(w):
    stem = re.sub(r"(ies|es|s)$", "", w.lower())
    return re.compile(r"(?i)(?<![\w-])" + re.escape(stem) + r"\w{0,3}(?![\w-])")


def work(items):
    from is_raw_v2_measure import method_for
    from phase4.extract_all import COOK_WORD
    res = []
    for rid, name, url, dom, path, lines in items:
        try:
            meth, src = method_for(url, path, dom)
        except Exception as e:
            meth, src = "", f"error: {type(e).__name__}"
        prod, tot = produce_lines(lines, name)
        if DISH_TITLE.search(name):
            res.append([rid, name, "drops", "title", "all produce", "cooked-dish title", 0, 0, round(tot, 2)]); continue
        if TITLE_COOK.search(name):
            tw = name.lower()
            prod = [(f, h, c) if not any(word_re(x).search(tw) for x in h) else (f + " [title]", set(), -c) for f, h, c in prod]
        if not meth.strip():
            res.append([rid, name, "method not re-read", src, "", "", 0, 0, tot]); continue
        sents = [s for s in re.split(r"[.!?;,:()\n]|\s(?=\d+[.)]\s)|\bthen\b|\bin a\b", meth)
                 if COOK_VERB.search(s) and not OTHER_COOKING.search(s)]
        kept, dropped, ev = 0.0, [], ""
        for food, heads, c in prod:
            if c < 0:
                dropped.append(food); ev = ev or "cooking word and produce in title"; continue
            hit = next((s for s in sents for h in heads if word_re(h).search(s)), None)
            if hit:
                dropped.append(food); ev = ev or " ".join(hit.split())[:200]
            else:
                kept += c
        ok = kept >= 1 and tot and kept / tot >= 0.25
        res.append([rid, name, "qualifies" if ok else "drops", src, "; ".join(dropped), ev, round(kept, 2),
                    round(kept / tot, 3) if tot else 0, round(tot, 2)])
    return res


def main():
    a = argparse.ArgumentParser(); a.add_argument("--workers", type=int, default=10); args = a.parse_args()
    t = time.time()
    sig = list(csv.DictReader(open(OUT / "qualify-signals.csv")))
    qual = lambda r: r["title_word"] == "1" or (float(r["cups_always"]) + float(r["cups_other"]) >= 1 and float(r["raw_share"]) >= 0.25)
    target = {r["id"] for r in sig if qual(r) and r["title_word"] == "0" and r["cooking_verb"] == "1"}
    con = sqlite3.connect(f"file:{ROOT / 'state/phase5.db'}?mode=ro", uri=True)
    by_dom = collections.defaultdict(list)
    for rid, name, url, dom, ing, path in con.execute(
            "select r.id, r.recipe_name, r.url, r.domain, r.ingredients, json_extract(p.page,'$.object_path') "
            "from recipes r join recipe_processing p on p.recipe_id=r.id where r.language='en' and r.lines_total is not null"):
        if rid in target:
            by_dom[dom].append((rid, name or "", url, dom, path, json.loads(ing or "[]")))
    tasks = [x[i:i + 100] for x in by_dom.values() for i in range(0, len(x), 100)]
    print(f"targets {len(target)}; tasks {len(tasks)}", flush=True)
    rows, n = [], 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for fut in as_completed([pool.submit(work, x) for x in tasks]):
            r = fut.result(); rows += r; n += len(r)
            print(f"fix: {n} / {len(target)}, {time.time() - t:.0f}s", flush=True)
    with open(OUT / "qualify-fix.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "recipe_name", "result", "method_source", "dropped_foods", "cooking_sentence", "raw_cups_kept",
                    "raw_share_kept", "cups_total"])
        w.writerows(rows)
    res = collections.Counter(r[2] for r in rows)
    c = collections.Counter()
    c["english recipes"] = len(sig)
    c["qualify, title word"] = sum(1 for r in sig if r["title_word"] == "1")
    nv = [r for r in sig if qual(r) and r["title_word"] == "0" and r["cooking_verb"] == "0"]
    c["qualify, produce test, no cooking verb"] = sum(1 for r in nv if not DISH_TITLE.search(r["recipe_name"]))
    c["no cooking verb: drops (cooked-dish title)"] = sum(1 for r in nv if DISH_TITLE.search(r["recipe_name"]))
    c["cooking verb: checked"] = len(rows)
    c["cooking verb: still qualifies"] = res["qualifies"]
    c["cooking verb: drops (produce cooked)"] = res["drops"]
    c["cooking verb: method not re-read (kept)"] = res["method not re-read"]
    c["QUALIFIES (is_raw true)"] = c["qualify, title word"] + c["qualify, produce test, no cooking verb"] + res["qualifies"] + res["method not re-read"]
    with open(OUT / "qualify-final-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "recipes"]); w.writerows(c.items())
    for k, v in c.items():
        print(k, v)


if __name__ == "__main__":
    sys.exit(main())
