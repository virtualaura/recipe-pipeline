"""Records lane: template results -> recipe rows in state/phase5.db, in one command.

    python -m pipeline records --new [--limit N]        pushable pages that have no recipe row and no skip row yet
    python -m pipeline records --domains D [D ...]      every pushable page of these sites
    python -m pipeline records --urls FILE              one address per line
    python -m pipeline records --all                    the whole load list
      --parts N      parallel parts (default: 1 per 3,500 pages, at most 8)
      --dry          stop before the merge: nothing is written to state/phase5.db
      --keep         keep the work folder of the run (otherwise its large files are removed after the merge)
      --trace DIR    record the files each step opens, in DIR/<part>/<step> (tools/trace/run_traced.py)
      --calls CSV    with --trace: also record the function calls that hold a line of this file (column "line")
      --coverage CSV with --trace: also record a compact row when a call holds a line of this file

Steps per part, each an unchanged v15 program: phase5.loader_v2 -> reviewed languages -> CC__capture_v3_15 ->
leftover_pass_v15 -> ingredient_json_write_v15 (dry run with its checks, then write) -> raw flag (pipeline/raw_flag.py).
A part works only in work/records-<stamp>/pN. The merge is one transaction: a new address is inserted; an existing
address keeps its id and date_added, and is updated only when a product value differs. A failed check stops the run
before the merge.
"""
from __future__ import annotations

import csv
import json
import shutil
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "state/phase5.db"
WORK = ROOT / "work"
MASTERS = ROOT / "input/masters"
PUSHABLE = ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv"
CAPTURE = ROOT / "ingredient-cleanup/capture-v3"
CAPTURE_TESTS = "T3 T10 T11 T12 T13 T14 T14b T15 T16 T17 T18 T19 T19b T20 T21 T22 T23 T24 T25 T26 T5 T4n T28 T34".split()
PER_PART, MAX_PARTS = 3500, 8
TRACE = CALLS = COVERAGE = None                      # folder and line lists of --trace, --calls and --coverage; None: steps start as always
# set at every load or write, so they are not a product difference
RUN_COLS = {"id", "date_added", "updated_at", "validated_at", "valued_at"}


def ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def select(args):
    """Addresses to load, from the load list the category report writes."""
    if args.urls:
        return [u for u in Path(args.urls).read_text().split("\n") if u.strip()]
    with open(PUSHABLE, newline="") as fh:
        rows = [(r["url"], r["domain"]) for r in csv.DictReader(fh) if r["pushable"] == "1"]
    if args.domains:
        want = set(args.domains)
        return [u for u, d in rows if d in want]
    if args.new:
        con = ro(DB)
        have = {u for (u,) in con.execute("SELECT url FROM recipes")} | {u for (u,) in con.execute("SELECT url FROM load_skip")}
        from phase5.loader_v2 import variants
        keep = {u: k for u, (outcome, k) in variants().items() if outcome == "import"}     # stored under another spelling
        rows = [(u, d) for u, d in rows if u not in have and keep.get(u, u) not in have]
    urls = [u for u, _ in rows]
    return urls[:args.limit] if args.limit else urls


def groups(urls, spellings=None):
    """The addresses grouped by the recipe address they are stored under (phase5.loader_v2.variants), other spellings of the same
    recipe added, each group in load-list order: the loader keeps the first spelling and skips the rest, so a group stays in one part."""
    if spellings is None:
        from phase5.loader_v2 import variants
        spellings = {u: keep for u, (outcome, keep) in variants().items() if outcome == "import"}
    want, out = {spellings.get(u, u) for u in urls}, {}
    with open(PUSHABLE, newline="") as fh:
        for r in csv.DictReader(fh):
            keep = spellings.get(r["url"], r["url"])
            if keep in want and (r["pushable"] == "1" or r["url"] in urls):
                out.setdefault(keep, []).append(r["url"])
    return [out[k] for k in sorted(out)]


def command(name, cmd, part):
    """The command of a step; with --trace, the same program started through tools/trace/run_traced.py, with -I where the step has it."""
    cmd = [*map(str, cmd)]
    if TRACE is None:
        return [sys.executable, *cmd]
    alone = cmd[:1] == ["-I"]
    return [sys.executable, *cmd[:alone], str(ROOT / "tools/trace/run_traced.py"), str(TRACE / part.name / name),
            *(["--calls", str(CALLS)] if CALLS else []), *(["--coverage", str(COVERAGE)] if COVERAGE else []), *cmd[alone:]]


def step(name, cmd, part, cwd=ROOT):
    t = time.time()
    with open(part / f"{name}.log", "w") as log:
        p = subprocess.run(command(name, cmd, part), cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
    if p.returncode:
        tail = "\n".join((part / f"{name}.log").read_text().splitlines()[-6:])
        raise RuntimeError(f"{part.name} {name} exit {p.returncode}\n{tail}")
    return round(time.time() - t)


def reviewed_languages(db):
    """The language rulings kept in state/phase5.db (9 and 26 Nov): a reviewed non-English recipe keeps its label."""
    con = sqlite3.connect(f"file:{db}", uri=True)      # uri=True so the ATTACH below may be read only
    con.execute("ATTACH ? AS live", (f"file:{DB}?mode=ro",))
    n = con.execute("UPDATE recipes SET language = (SELECT l.language FROM live.recipes l WHERE l.url = recipes.url) "
                    "WHERE EXISTS (SELECT 1 FROM live.recipes l WHERE l.url = recipes.url AND l.language <> 'en' "
                    "AND l.language IS NOT recipes.language)").rowcount
    con.commit()
    con.close()
    return n


def record_dropped(db, asked):
    """Every address asked for must come back as a recipe or a skip row. The loader leaves out an address it does not find in
    the load list without a word (one address ends with a space); such an address gets a skip row here and is printed."""
    from phase5.loader_v2 import variants
    keep, con = variants(), sqlite3.connect(db)
    back = {u for (u,) in con.execute("SELECT url FROM recipes UNION SELECT url FROM load_skip")}
    lost = [u for u in asked if u not in back and keep.get(u, ("", u))[1] not in back]
    for u in lost:
        print(f"left out by the loader, recorded as skipped: {u!r}", flush=True)
        con.execute("INSERT INTO load_skip VALUES (?,?,?,?)",
                    (urlsplit(u).netloc, u, "address not read by the loader", "ends or starts with a space" if u != u.strip() else None))
    con.commit()
    con.close()
    return lost


def one_part(part, unclear):
    db, sec = part / "load/recipes.db", {}
    sec["load"] = step("load", ["-m", "phase5.loader_v2", "--out", part / "load", "--urls", part / "urls.txt"], part)
    record_dropped(db, [u for u in (part / "urls.txt").read_text().split("\n") if u.strip()])
    reviewed_languages(db)
    tests = [x for t in CAPTURE_TESTS for x in ("--test", t)]
    english = ro(db).execute("SELECT count(*) FROM recipes WHERE language = 'en'").fetchone()[0]
    if english:
        sec["capture"] = step("capture", ["-I", "CC__capture_v3_15.py", part / "capture", "--db", db, "--masters", f"{MASTERS}/", *tests], part, CAPTURE)
        sec["leftover"] = step("leftover", ["-I", "leftover_pass_v15.py", part / "capture", MASTERS, unclear, part / "leftover", "--db", db], part, CAPTURE)
        writer = ["-I", "phase5/ingredient_json_write_v15.py", part / "leftover"]
        sec["json check"] = step("dry", [*writer, part / "dry", "--db", db], part)
        with open(part / "dry/summary.csv", newline="") as fh:
            bad = [r for r in csv.reader(fh) if len(r) == 2 and r[0].startswith("FAILED") and r[1] not in ("", "0")]
        if bad:
            raise RuntimeError(f"{part.name}: failed checks {bad}")
        shutil.copy(db, part / "before.db")
        sec["json write"] = step("write", [*writer, part / "write", "--db", db, "--write", "--backup", part / "before.db",
                                           "--hashes", part / "dry/recipe-hashes.csv"], part)
        (part / "before.db").unlink()
        sec["raw flag"] = step("raw", ["-m", "pipeline.raw_flag", "--db", db, "--work", part / "raw"], part)
    return part.name, english, sec


def merge(parts, db=DB):
    """One transaction over every part. Returns counts."""
    con = sqlite3.connect(db, timeout=600, isolation_level=None)
    con.execute("PRAGMA foreign_keys=OFF")
    cols = [r[1] for r in con.execute("PRAGMA table_info(recipes)")]
    pcols = [r[1] for r in con.execute("PRAGMA table_info(recipe_processing)")]
    n = {"inserted": 0, "updated": 0, "unchanged": 0, "skipped pages": 0}
    con.execute("BEGIN IMMEDIATE")
    try:
        for part in parts:
            src = ro(part / "load/recipes.db")
            have = [r[1] for r in src.execute("PRAGMA table_info(recipes)")]
            use = [c for c in cols if c in have]
            compare = [i for i, c in enumerate(use) if c not in RUN_COLS]
            for row in src.execute(f"SELECT {','.join(use)} FROM recipes"):
                r = dict(zip(use, row))
                old = con.execute(f"SELECT {','.join(use)} FROM recipes WHERE url = ?", (r["url"],)).fetchone()
                proc = src.execute(f"SELECT {','.join(pcols)} FROM recipe_processing WHERE recipe_id = ?", (r["id"],)).fetchone()
                if old is None:
                    con.execute(f"INSERT INTO recipes ({','.join(use)}) VALUES ({','.join('?' * len(use))})", row)
                    con.execute(f"INSERT INTO recipe_processing VALUES ({','.join('?' * len(pcols))})", proc)
                    n["inserted"] += 1
                elif any(old[i] != row[i] for i in compare):
                    rid = old[use.index("id")]
                    up = [c for c in use if c not in ("id", "date_added")]
                    con.execute(f"UPDATE recipes SET {','.join(c + '=?' for c in up)} WHERE id = ?", [r[c] for c in up] + [rid])
                    con.execute("DELETE FROM recipe_processing WHERE recipe_id = ?", (rid,))
                    con.execute(f"INSERT INTO recipe_processing VALUES ({','.join('?' * len(pcols))})", (rid, *proc[1:]))
                    n["updated"] += 1
                else:
                    n["unchanged"] += 1
            for skip in src.execute("SELECT domain, url, reason, detail FROM load_skip"):
                con.execute("DELETE FROM load_skip WHERE url = ?", (skip[1],))
                con.execute("INSERT INTO load_skip VALUES (?,?,?,?)", skip)
                n["skipped pages"] += 1
        twice = con.execute("SELECT count(*) FROM (SELECT url FROM recipes GROUP BY url HAVING count(*) > 1)").fetchone()[0]
        lost = con.execute("SELECT count(*) FROM recipes r WHERE NOT EXISTS (SELECT 1 FROM recipe_processing p WHERE p.recipe_id = r.id)").fetchone()[0]
        if twice or lost:
            raise RuntimeError(f"merge check failed: {twice} addresses twice, {lost} recipes without a processing row")
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return n


def review_files(parts, masters=MASTERS, db=DB):
    """As run_step6_v15.sh after the leftover pass: rewrite masters/not-main/{TIES,TO-CLASSIFY,LEFTOVERS,UNCLEAR,HEADINGS}.csv
    from the leftover output of every part. The files hold this run's lines only, so this belongs to a run on all recipes."""
    out = parts[0].parent / "leftover-all"
    out.mkdir(exist_ok=True)
    with open(out / "lines.jsonl", "wb") as fh:
        for p in parts:
            with open(p / "leftover/lines.jsonl", "rb") as src:
                shutil.copyfileobj(src, fh)
    for name in ("MIXED.csv", "UNCLEAR-LINES.csv"):
        with open(out / name, "wb") as fh:
            for i, p in enumerate(parts):
                rows = (p / "leftover" / name).read_bytes().splitlines(keepends=True)
                fh.writelines(rows if i == 0 else rows[1:])
    cap = ROOT / "ingredient-cleanup/capture-v3"
    for script, more in (("build_to_classify_v15.py", []), ("write_headings_csv_v15.py", ["--db", db])):
        step(script[:-3], ["-I", cap / script, out, "--masters", f"{masters}/", *more], out)


def cmd(args):
    global TRACE, CALLS, COVERAGE
    t = time.time()
    if args.calls and not args.trace:
        sys.exit("records: --calls needs --trace")
    if args.coverage and not args.trace:
        sys.exit("records: --coverage needs --trace")
    TRACE = Path(args.trace).resolve() if args.trace else None
    CALLS = Path(args.calls).resolve() if args.calls else None
    COVERAGE = Path(args.coverage).resolve() if args.coverage else None
    if CALLS and not CALLS.is_file():
        sys.exit(f"records: no file {CALLS}")
    if COVERAGE and not COVERAGE.is_file():
        sys.exit(f"records: no file {COVERAGE}")
    together = groups(set(select(args)))
    urls = [u for g in together for u in g]
    if not urls:
        print("records: nothing to load")
        return 0
    k = args.parts or min(MAX_PARTS, -(-len(urls) // PER_PART))
    run = Path(args.work).resolve() if args.work else WORK / time.strftime("records-%Y%m%d-%H%M%S")
    unclear = Path(args.unclear).resolve() if args.unclear else MASTERS / "not-main/UNCLEAR.csv"
    parts = [run / f"p{i}" for i in range(k)]
    for i, p in enumerate(parts):
        p.mkdir(parents=True)
        (p / "urls.txt").write_text("\n".join(u for g in together[i::k] for u in g) + "\n")
    print(f"records: {len(urls)} addresses in {k} parts, {run}", flush=True)
    with ThreadPoolExecutor(k) as pool:
        for name, english, sec in pool.map(lambda p: one_part(p, unclear), parts):
            print(f"records: {name} done, {english} English recipes, seconds {json.dumps(sec)}", flush=True)
    if args.dry:
        print(f"records: dry run, nothing merged ({time.time() - t:.0f}s)")
        return 0
    print(f"records: merged {json.dumps(merge(parts))} ({time.time() - t:.0f}s)", flush=True)
    if args.review_files:
        review_files(parts)
        print(f"records: review files written in {MASTERS / 'not-main'} ({time.time() - t:.0f}s)", flush=True)
    if not args.keep:
        for p in parts:
            for big in ("load", "capture", "raw"):
                shutil.rmtree(p / big, ignore_errors=True)
    return 0


def add_parser(sub):
    p = sub.add_parser("records", help="template results -> recipe rows with line JSON and raw flag in state/phase5.db")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--new", action="store_true")
    g.add_argument("--domains", nargs="+")
    g.add_argument("--urls")
    g.add_argument("--all", action="store_true")
    p.add_argument("--limit", type=int)
    p.add_argument("--parts", type=int)
    p.add_argument("--work", help="work folder (default work/records-<stamp>)")
    p.add_argument("--unclear", help="list of unclear foods the leftover pass leaves alone (default: masters/not-main/UNCLEAR.csv)")
    p.add_argument("--dry", action="store_true")
    p.add_argument("--keep", action="store_true")
    p.add_argument("--trace", metavar="DIR", help="record the files each step opens, in DIR (tools/trace/run_traced.py)")
    p.add_argument("--calls", metavar="CSV", help="with --trace: also record the function calls that hold a line of this file")
    p.add_argument("--coverage", metavar="CSV", help="with --trace: also record a compact row when a call holds a line of this file")
    p.add_argument("--review-files", action="store_true", help="also rewrite masters/not-main/{TIES,TO-CLASSIFY,LEFTOVERS,UNCLEAR,HEADINGS}.csv; "
                   "for a run on all recipes")
    p.set_defaults(func=cmd)
