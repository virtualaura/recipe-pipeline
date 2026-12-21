"""B43: push `state/phase5.db` rows into Supabase `public.recipes` and `public.recipe_processing` (C.6 step 4; P5-R60).

Run by the PO. One psql session:
1. B24 export, cut to `--limit` recipes (spread evenly across the domains) and their `recipe_processing` rows.
2. Both files into session-only temp tables (nothing extra is created in Supabase).
3. Row by row: a recipe whose `url` is already in `public.recipes` is skipped; otherwise the recipe and its
   processing row are inserted together, or neither (the Postgres error is logged). `date_added` / `updated_at`
   are set to the insert time. Reruns and later batches are safe: loaded URLs are skipped.
4. Log and per-domain counts written to `reports/phase5/push-<date>-<time>/`. Accepted and skipped URLs go to
   `state/phase5.db` `pushed`, rejected ones to `push_dead` (B65); neither is picked again.

Connection: the Supabase CLI link of this repository (`supabase/.temp/pooler-url`, session pooler, port 5432) with
the password from `secrets/catalogue-loop.env`, read here: no setup in the terminal (PO 19 Dec). A SUPABASE_DB_PASSWORD
or a full URL (variable named by `--url-env`, default SUPABASE_DB_URL) set in the terminal wins over the file.
Neither is printed. Temp tables need a session, so not the transaction pooler (port 6543).

    supabase link --project-ref <ref>                   # once
    venv/bin/python -m phase5.push_supabase --limit 20     # test batch
    venv/bin/python -m phase5.push_supabase                # every recipe that passes, not yet loaded

Only clean recipes are pushed (PO 20-OCT, "we dont load what is not clean"): every ingredient line approved by Stage 7
(`lines_approved` = `lines_total`; PO 18 Dec, CURSOR-SUPABASE-PUSH-v2-18DEC2026.md P3, P5). A missing amount does not hold
a recipe back (P5-R61), and neither does an empty `is_raw` (C4). Letters of a non-Latin script
(`OTHER_SCRIPT` in `phase5/word_decisions.py`) are stripped from every pushed value (PO 21-OCT: "we want to have the
recipes but stripped of non latin characters"; PO 20-OCT: "no non latin characters ... pushed to supabase
eg.हींग"); `state/phase5.db` keeps the text as scraped. A recipe whose name, an ingredient line or a food would be
empty after the strip is held back. The rest are listed in `held-back-for-cleaning.csv` in the report folder.
Domains can be given as a filter.
"""
import argparse
import csv
import datetime
import json
import os
import shlex
import re
import subprocess
import sys
from collections import Counter, defaultdict

from phase5 import export
from phase5.common import ROOT
import sqlite3

from phase5.line_state_v15 import heading_lines, heading_overload
from phase5.loader import OUT
from phase5.word_decisions import OTHER_SCRIPT

csv.field_size_limit(sys.maxsize)

SQL = r"""
\set ON_ERROR_STOP on
set statement_timeout = 0;  -- this session only: the hosted limit is 2 minutes, and one upload is one statement
create temp table stg_recipes (n int, rec jsonb);
create temp table stg_processing (n int, rec jsonb);
create temp table push_log (n int, url text, domain text, outcome text, error text);
\copy stg_recipes (n, rec) from '{recipes}' with (format csv, header true)
\copy stg_processing (n, rec) from '{processing}' with (format csv, header true)
create index on stg_processing ((rec->>'recipe_id'));
do $$
declare r record; rec jsonb; rcols text; pcols text;
begin
  -- only the columns the export carries, so Supabase defaults apply to the rest (a column missing from the export,
  -- such as not_recipe, would otherwise be inserted as null and fail its NOT NULL constraint)
  select string_agg(quote_ident(c.column_name), ', ') into rcols from information_schema.columns c
   where c.table_schema = 'public' and c.table_name = 'recipes'
     and c.column_name in (select jsonb_object_keys((select s.rec from stg_recipes s limit 1))
                           union select 'date_added' union select 'updated_at');
  select string_agg(quote_ident(c.column_name), ', ') into pcols from information_schema.columns c
   where c.table_schema = 'public' and c.table_name = 'recipe_processing'
     and c.column_name in (select jsonb_object_keys((select s.rec from stg_processing s limit 1))
                           union select 'processed_at');
  for r in select * from stg_recipes order by n loop
    if exists (select 1 from public.recipes where url = r.rec->>'url') then
      insert into push_log values (r.n, r.rec->>'url', r.rec->>'domain', 'skipped: url already loaded', null);
      continue;
    end if;
    rec := r.rec || jsonb_build_object('date_added', now(), 'updated_at', now());
    begin
      execute format('insert into public.recipes (%s) select %s from jsonb_populate_record(null::public.recipes, $1)',
                     rcols, rcols) using rec;
      execute format('insert into public.recipe_processing (%s) select %s from stg_processing p, '
                     'jsonb_populate_record(null::public.recipe_processing, p.rec || jsonb_build_object(''processed_at'', now())) '
                     'where p.rec->>''recipe_id'' = $1', pcols, pcols) using r.rec->>'id';
      insert into push_log values (r.n, r.rec->>'url', r.rec->>'domain', 'inserted', null);
    exception when others then
      insert into push_log values (r.n, r.rec->>'url', r.rec->>'domain', 'rejected', sqlerrm);
    end;
  end loop;
end $$;
\copy (select * from push_log order by n) to '{log}' with (format csv, header true)
\copy (select domain, count(*) from public.recipes group by domain order by domain) to '{counts}' with (format csv, header true)
\copy (select count(*) from public.recipe_processing p left join public.recipes r on r.id = p.recipe_id where r.id is null) to '{orphans}' with (format csv, header true)
"""


def non_latin(db):
    """{recipe id: columns holding letters of a non-Latin script}, over `recipes` and `recipe_processing`."""
    out = defaultdict(list)
    for table, key in (("recipes", "id"), ("recipe_processing", "recipe_id")):
        cols = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
        for row in db.execute(f"SELECT {', '.join(cols)} FROM {table}"):
            rid = row[cols.index(key)]
            out[rid] += [f"{table}.{c}" for c, v in zip(cols, row) if isinstance(v, str) and OTHER_SCRIPT.search(v)]
    return {k: v for k, v in out.items() if v}


STRIP = re.compile(OTHER_SCRIPT.pattern[:-1] + "\u3000-\u303F\uFF00-\uFFEF]+")   # with CJK punctuation, full width
BRACKET = re.compile(r"[(\[（]([^()\[\]（）]*)[)\]）]")


def strip(v):
    """A value with non-Latin letters removed: "Mapo Tofu (麻婆豆腐)" -> "Mapo Tofu"; "(芝麻酱, zhīmajiàng)" ->
    "(zhīmajiàng)"; "Свинско с ябълкови крухи — Pork with Apple Rings" -> "Pork with Apple Rings"; "2½౼2¾" -> "2½-2¾".
    Applied to strings inside dicts and lists too."""
    if isinstance(v, dict):
        return {k: strip(x) for k, x in v.items()}
    if isinstance(v, list):
        return [strip(x) for x in v]
    if not isinstance(v, str) or not STRIP.search(v):
        return v

    def inside(m):
        t = re.sub(r"^[\s,;:/·・—–-]+|[\s,;:/·・—–-]+$", "", STRIP.sub(" ", m.group(1)))
        t = re.sub(r"\s*([,;/])\s*(?=[,;/]|$)", "", t)
        return f"({' '.join(t.split())})" if t else ""
    v = BRACKET.sub(lambda m: inside(m) if STRIP.search(m.group(1)) else m.group(0), v)
    v = re.sub(r"(?<=[\d½⅓⅔¼¾⅛])" + STRIP.pattern + r"(?=[\d½⅓⅔¼¾⅛])", "-", v)
    v = STRIP.sub(" ", v)
    v = re.sub(r"\s+([,;:.)])", r"\1", " ".join(v.split()))
    return re.sub(r"^[\s,;:/·—–-]+|[\s,;:/·—–(-]+$", "", v)


def empty_after_strip(name, ingredients):
    """The part that would be empty after `strip`: name, an ingredient line or a food; else None."""
    if not strip(name or ""):
        return "recipe_name"
    for e in json.loads(ingredients or "[]"):
        e = strip(e)
        foods = [f.get("food") for f in e["foods"]] if e.get("foods") else [e.get("food")] if e.get("food") is not None else []
        if not e.get("raw") or any(not f for f in foods):
            return "ingredient line"
    return None


def strip_stage(path):
    """Rewrite a B24 stage file with every value passed through `strip`."""
    rows = list(csv.reader(open(path, newline="")))
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(rows[0])
        for n, rec in rows[1:]:
            w.writerow([n, json.dumps(strip(json.loads(rec)), ensure_ascii=False)])


def ledger(db):
    """`pushed`: the target accepted or skipped this url. `push_dead`: the target rejected it (P5-Def-30); a row
    stays until a person clears it (§10 lock, `RECIPE-PIPELINE-FLOW-22OCT2026.md`)."""
    db.execute("CREATE TABLE IF NOT EXISTS pushed (url TEXT, target TEXT, outcome TEXT, at TEXT, PRIMARY KEY (url, target))")
    db.execute("CREATE TABLE IF NOT EXISTS push_dead (url TEXT, target TEXT, error TEXT, at TEXT, PRIMARY KEY (url, target))")


def target_of(conninfo):
    """host/database of a connection string, no user or password; the `target` column of `pushed`."""
    return conninfo.split("@")[-1]


NOT_APPROVED = "not every ingredient line approved"


def ready(db, target, domains=None):
    """({domain: [recipe id]} ready to push, [held rows]) — the one test for "waiting" (P5-Def-33), used by `pick`
    and `push_loop.waiting_count`. Read-only on `db`. Skipped: a url in `pushed` or `push_dead` for `target`.
    Held, first reason that applies:
    - empty ingredient list (Supabase `recipes_ingredients_check`, `phase5/sql/03-create-new-tables.sql:12`; P5-Def-30);
    - name, an ingredient line or a food empty after the non-Latin strip;
    - `language` is not `en`, when that column exists;
    - `lines_total` NULL: not yet valued by Stage 7 (`valued_at` is also set by phase5/loader.py, so it does not mark a
      Stage 7 write);
    - `lines_heading` / `lines_total` over 0.30 (`lines_heading` recounted from the ingredient JSON when the column is
      missing or NULL);
    - `lines_approved` not equal to `lines_total` (PO 18 Dec, CURSOR-SUPABASE-PUSH-v2-18DEC2026.md P3).
    `template_fields.ingredients.unread` is not a gate for a Stage 7 DB (P5), and an empty `is_raw` does not hold (C4).
    A DB without the `lines_total` column (before Stage 7) keeps the unread test: every ingredient line read."""
    tables = {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    done = set()
    for t in ("pushed", "push_dead"):
        if t in tables:
            done |= {u for (u,) in db.execute(f"SELECT url FROM {t} WHERE target = ?", (target,))}
    where, args = "", []
    if domains is not None:
        where, args = f"WHERE r.domain IN ({','.join('?' * len(domains))})", list(domains)
    by, held = defaultdict(list), []
    script = non_latin(db)
    cols = {row[1] for row in db.execute("PRAGMA table_info(recipes)")}
    has_language, has_stage7 = "language" in cols, "lines_total" in cols
    head_col = "r.lines_heading" if "lines_heading" in cols else "NULL"
    ok_col = "r.lines_approved" if "lines_approved" in cols else "NULL"
    for rid, dom, url, unread, lines, lang, total, head, approved in db.execute(
            "SELECT r.id, r.domain, r.url, json_extract(p.template_fields, '$.ingredients.unread'), "
            f"json_array_length(r.ingredients), {'r.language' if has_language else 'NULL'}, "
            f"{'r.lines_total' if has_stage7 else 'NULL'}, {head_col if has_stage7 else 'NULL'}, {ok_col} "
            f"FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id "
            f"{where} ORDER BY r.domain, r.url", args):
        if url in done:
            continue
        if not lines:
            held.append((dom, url, unread, lines, "empty ingredient list"))
        elif rid in script and (gone := empty_after_strip(*db.execute(
                "SELECT recipe_name, ingredients FROM recipes WHERE id = ?", (rid,)).fetchone())):
            held.append((dom, url, unread, lines, f"non-Latin letters: {gone} empty after the strip"))
        elif has_language and (lang or "") != "en":
            held.append((dom, url, unread, lines, "language is not en"))
        elif has_stage7 and total is None:
            held.append((dom, url, unread, lines, "not yet valued (Stage 7 lines_total empty)"))
        elif has_stage7 and heading_overload(head if head is not None else heading_lines(json.loads(
                db.execute("SELECT ingredients FROM recipes WHERE id = ?", (rid,)).fetchone()[0] or "[]")), total):
            held.append((dom, url, unread, lines, "heading share > 0.30"))
        elif has_stage7 and approved != total:
            held.append((dom, url, unread, lines, NOT_APPROVED))
        elif not has_stage7 and (unread or 0) != 0:
            held.append((dom, url, unread, lines, "unread ingredient lines"))
        else:
            by[dom].append(rid)
    return by, held


def pick(domains, limit, held_csv, target, path=None):
    """Recipe ids to push: `ready`, cut to `limit` taken in turn from each domain. Chosen in `state/phase5.db`
    before anything is exported. Held-back recipes go to `held_csv` for cleaning."""
    db = sqlite3.connect(path or OUT)
    ledger(db)
    db.commit()
    by, held = ready(db, target, domains)
    total = sum(len(v) for v in by.values())
    keep, i = [], 0
    while len(keep) < (min(limit, total) if limit else total):
        for d in sorted(by):
            if i < len(by[d]) and (not limit or len(keep) < limit):
                keep.append(by[d][i])
        i += 1
    with open(held_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["domain", "url", "unread_lines", "lines", "reason"])
        w.writerows(held)
    return keep, total, len(held), Counter(h[0] for h in held)


LINK = ROOT / "supabase/.temp/pooler-url"     # written by `supabase link` (no password in it)


SECRETS = ROOT / "secrets/catalogue-loop.env"     # gitignored; the file tools/catalogue-loop-launch.sh loads


def stored():
    """NAME=value lines of SECRETS, with or without `export` and quotes. Empty when the file is missing."""
    out = {}
    for line in SECRETS.read_text().splitlines() if SECRETS.exists() else []:
        name, eq, value = line.strip().removeprefix("export ").partition("=")
        if eq and not name.startswith("#"):
            out[name.strip()] = "".join(shlex.split(value))
    return out


def connection(url_env):
    """(conninfo, env for psql). A full URL in `url_env` wins; else the CLI link plus SUPABASE_DB_PASSWORD. Each is taken
    from the terminal when set there, else from SECRETS."""
    env = dict(os.environ)
    if os.environ.get(url_env):
        return os.environ[url_env], env
    have = stored()
    if have.get(url_env):
        return have[url_env], env
    if not LINK.exists():
        sys.exit("run `supabase link --project-ref <ref>` in the repository first, or set " + url_env)
    password = os.environ.get("SUPABASE_DB_PASSWORD") or have.get("SUPABASE_DB_PASSWORD")
    if not password:
        sys.exit(f"no SUPABASE_DB_PASSWORD in {SECRETS}")
    env["PGPASSWORD"] = password   # never on the command line
    return LINK.read_text().strip(), env


REPORTS = ROOT / "reports/phase5"


def record(db, log, target):
    """Write one push log into the ledger: `rejected` rows into `push_dead`, the rest into `pushed`.
    INSERT OR IGNORE, so a log written twice adds nothing (P5-Def-31)."""
    ledger(db)
    db.executemany("INSERT OR IGNORE INTO pushed VALUES (?, ?, ?, datetime('now'))",
                   [(x["url"], target, x["outcome"]) for x in log if x["outcome"] != "rejected"])
    db.executemany("INSERT OR IGNORE INTO push_dead VALUES (?, ?, ?, datetime('now'))",
                   [(x["url"], target, x["error"]) for x in log if x["outcome"] == "rejected"])
    db.commit()


def repair_ledger(target, reports=None, path=None):
    """Every `push-*` folder with `push-log.csv` and no `summary.json` is a run that stopped after psql and before
    the ledger write (P5-Def-31; `push-21OCT2026-220054`). Record its log. Every such folder, not only the newest.
    Returns {folder name: log rows}."""
    db, done = sqlite3.connect(path or OUT), {}
    for d in sorted((reports or REPORTS).glob("push-*")):
        if (d / "push-log.csv").exists() and not (d / "summary.json").exists():
            log = list(csv.DictReader(open(d / "push-log.csv", newline="")))
            record(db, log, target)
            done[d.name] = len(log)
    return done


class PsqlFailed(Exception):
    pass


def main(limit, domains, url_env):
    """One batch. Returns (report folder, summary). Raises PsqlFailed when psql exits non-zero."""
    url, env = connection(url_env)
    stamp = datetime.datetime.now().strftime("%d%b%Y-%H%M%S").upper()
    out = REPORTS / f"push-{stamp}"
    files = out / "batch"
    files.mkdir(parents=True)
    target = target_of(url)
    keep, passed, held, held_by = pick(domains, limit, out / "held-back-for-cleaning.csv", target)
    print(f"ready: {passed} recipes pass, {held} held back for cleaning; this batch: {len(keep)}")
    export.main(files, domains, ids=keep)
    for f in files.glob("*.stage.csv"):
        strip_stage(f)
    sql = SQL.format(recipes=files / "recipes.stage.csv", processing=files / "recipe_processing.stage.csv",
                     log=out / "push-log.csv", counts=out / "recipes-per-domain-after.csv", orphans=out / "orphans.csv")
    (out / "push.sql").write_text(sql)
    r = subprocess.run(["psql", "-X", "-q", url, "-f", str(out / "push.sql")], capture_output=True, text=True, env=env)
    if r.returncode:
        raise PsqlFailed(f"psql failed:\n{r.stderr.replace(url, '<url>')}")
    log = list(csv.DictReader(open(out / "push-log.csv", newline="")))
    record(sqlite3.connect(OUT), log, target)    # remember what is in the target, so later batches move on
    res = {"passed_ingredient_check": passed, "held_back_for_cleaning": held, "held_back_by_domain": held_by,
           "batch": len(log), "outcomes": Counter(x["outcome"] for x in log),
           "rejected_errors": Counter(x["error"] for x in log if x["outcome"] == "rejected").most_common(10),
           "by_domain": {d: dict(c) for d, c in sorted(
               {d: Counter(x["outcome"] for x in log if x["domain"] == d) for d in {x["domain"] for x in log}}.items())},
           "orphan_processing_rows": open(out / "orphans.csv").read().split()[-1]}
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=dict))
    for f in files.glob("*.stage.csv"):           # the load files are rebuilt from state/phase5.db
        f.unlink()
    print(json.dumps(res, indent=1, default=dict))
    print(f"report: {out.relative_to(ROOT)}")
    return out, res


def every_domain():
    return sorted(d for (d,) in sqlite3.connect(f"file:{OUT}?mode=ro", uri=True).execute(
        "SELECT DISTINCT domain FROM recipes"))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--limit", type=int, default=0, help="recipes in this batch, spread across domains (0 = all)")
    a.add_argument("--url-env", default="SUPABASE_DB_URL")
    a.add_argument("domains", nargs="*", help="optional filter; default: every domain in state/phase5.db")
    x = a.parse_args()
    try:
        main(x.limit, x.domains or every_domain(), x.url_env)
    except PsqlFailed as e:
        sys.exit(str(e))
