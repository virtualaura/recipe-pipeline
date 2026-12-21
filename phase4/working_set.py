"""The Phase 4 working set, seed domains and mirror paths.

The working set is the 2,106,316 pages in the handover of 24-SEP, defined by the
two queries in `supabase-recipe-processing/join/pull_mirror.py`:

  serving  join rows with `srp_gcs_html` set
  crawl    join rows with `in_rgd = 1`, no serving path, and a path in
           `pages.db.gcs_html`

Serving rows flagged `srp_validation_status = non_recipe` are excluded (PO 24-SEP).
A file existing in the mirror is not the criterion.
"""
from __future__ import annotations

import pathlib
import sqlite3
from dataclasses import dataclass

from common.config import ROOT, load


def cfg() -> dict:
    return load()["phase4"]


def _path(value: str) -> pathlib.Path:
    p = pathlib.Path(value)
    return p if p.is_absolute() else ROOT / p


def mirror_dir() -> pathlib.Path:
    return _path(load()["paths"]["mirror_dir"])


def dev_set_dir() -> pathlib.Path:
    return _path(cfg()["dev_set_dir"])


def recipes_db() -> pathlib.Path:
    return _path(cfg()["recipes_db"])


@dataclass(frozen=True)
class Seed:
    entry: str        # the line as the PO wrote it
    domain: str       # join `domain` value
    url_prefix: str   # host + path for path-scoped entries, else ""


def parse_seed_line(line: str) -> Seed | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    bare = line.split("://", 1)[-1]
    if bare.startswith("www."):
        bare = bare[4:]
    host, _, path = bare.partition("/")
    path = path.strip()
    prefix = f"{host}/{path}" if path else ""
    return Seed(entry=line, domain=host.lower(), url_prefix=prefix.lower())


def load_seeds(path: pathlib.Path | None = None) -> list[Seed]:
    path = path or _path(cfg()["seed_domains"])
    seeds = [parse_seed_line(l) for l in path.read_text().splitlines()]
    return [s for s in seeds if s]


def url_in_seed(url: str, seed: Seed) -> bool:
    """A path-scoped seed keeps only URLs under its path."""
    if not seed.url_prefix:
        return True
    bare = url.split("://", 1)[-1].lower()
    if bare.startswith("www."):
        bare = bare[4:]
    return bare.startswith(seed.url_prefix)


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{cfg()['join_db']}?mode=ro", uri=True)
    con.execute("ATTACH ? AS pg", (f"file:{_path(cfg()['pages_db'])}?mode=ro",))
    return con


# One row per working-set page: url, store, stored ingredient text, object path.
WORKING_SET_SQL = """
SELECT r.url, 'srp', r.srp_ingredients_orig, r.srp_gcs_html
  FROM recipe r
 WHERE r.domain = :domain
   AND r.srp_gcs_html IS NOT NULL AND r.srp_gcs_html != ''
   AND COALESCE(r.srp_validation_status, '') != 'non_recipe'
   AND r.language = 'en'
UNION ALL
SELECT r.url, 'rgd', r.rgd_ingredients, p.gcs_html
  FROM recipe r JOIN pg.pages p ON p.url = r.url
 WHERE r.domain = :domain
   AND r.in_rgd = 1
   AND COALESCE(r.srp_gcs_html, '') = ''
   AND p.gcs_html IS NOT NULL AND p.gcs_html != ''
   AND r.language = 'en'
"""


@dataclass(frozen=True)
class Page:
    url: str
    store: str            # srp = serving store, rgd = crawl store
    ingredients: str      # stored ingredient text, "" when empty
    object_path: str      # e.g. verify/bbc.co.uk/<sha>.html.gz

    @property
    def ingredients_empty(self) -> bool:
        return self.ingredients.strip() in ("", "[]")

    def local_path(self) -> pathlib.Path:
        return mirror_dir() / self.object_path


def pages_for(con: sqlite3.Connection, seed: Seed) -> list[Page]:
    rows = con.execute(WORKING_SET_SQL, {"domain": seed.domain}).fetchall()
    pages = [Page(u, s, i or "", o) for u, s, i, o in rows]
    return [p for p in pages if url_in_seed(p.url, seed)]


# ---------- copied unchanged (task 0.4): `lines.DB`; `run2.MODEL`, `OUT`, `PAGE_BUDGET`, `MAX_SHOWN` ----------

DB = ROOT / "state" / "phase4.db"
MODEL = "qwen/qwen3.6-35b-a3b"
OUT = ROOT / "reports" / "phase4" / "run2"
PAGE_BUDGET = 600
MAX_SHOWN = 80


# ---------- the Phase 1 work list (task T-1.3) ----------
#
# A-P1 "Work list": in-scope pages with usable saved HTML not yet processed, and the sites-run piles for re-check.
# Each page's state is the task 0.5 funnel state (`phase4.status.first_match`, first match wins), computed now from
# join.db, phase4.db, pages.db, the PO lists and the capture CSV, all read-only. The run-2 TSV
# (`reports/phase4/run2/worklist-ingredients.tsv`, 6-OCT) is a cached file: the manifest shows its count beside the
# current one; no page is taken from it.

UNPROCESSED = "unprocessed"
RECHECK = ("template-agrees", "template-differs", "qwen-agrees", "qwen-differs")
ELIGIBLE = (UNPROCESSED, *RECHECK)
CACHED_TSV = OUT / "worklist-ingredients.tsv"
MANIFEST = ROOT / "tasks" / "T-1.3" / "scope-manifest"
MIN_TRIAL_PAGES = 4         # 1 qwen page + sites_run.VALIDATE pages for the 3-page check


def domain_dropped(site: str, rejected: set[str]) -> bool:
    """A site on the PO's rejected list (exact host, `www.` and subdomains, as `common.reject_domains` matches them),
    or pantryvault.com (always skipped, PO 8-OCT: the pages stay, the domain is not deleted here)."""
    from common import reject_domains
    if reject_domains.matches(site, "pantryvault.com"):
        return True
    return any(reject_domains.matches(site, d) for d in rejected)


@dataclass(frozen=True)
class ScopePage:
    url: str
    store: str
    object_path: str
    state: str          # funnel state (`phase4.status.STATES`)
    local: bool         # the saved page is in the mirror

    @property
    def eligible(self) -> bool:
        return self.state in ELIGIBLE and self.local


JOIN_COLS = ("url, source_store, language, srp_url_status, srp_url_http_code, srp_redirect_to_url, "
             "rgd_validation_status, srp_validation_status, recipe_name")


class Scope:
    """The funnel state of each page of one domain, as `phase4.status.funnel` gives it, without the full-corpus scan.
    Sets are loaded once; join.db and phase4.db `page` are read per domain. Everything is opened read-only."""

    def __init__(self, root: pathlib.Path = ROOT, join_db=None, phase4_db=None, pages_db=None, mirror=None):
        import csv as _csv
        from phase4 import status as st
        self.st = st
        self.root = root
        self.mirror = pathlib.Path(mirror) if mirror else mirror_dir()
        self.p4 = st._ro(phase4_db or DB)
        self.j = st._ro(join_db or cfg()["join_db"])
        pg = st._ro(pages_db or _path(cfg()["pages_db"]))
        self.validated = {u for (u,) in self.p4.execute(
            "SELECT url FROM ingredient_status WHERE status = 'ingredients validated'")}
        self.r35 = {u for (u,) in self.p4.execute(
            "SELECT url FROM field_value INDEXED BY field_value_field WHERE field = 'ingredients' AND status = "
            "'candidate' AND rules_version = ?", (st.R35_RV,))}
        self.sites, order = {}, list(st.SITES_STATE)
        for u, status in self.p4.execute(
                f"SELECT url, status FROM field_value INDEXED BY field_value_rule WHERE rule_id IN "
                f"({','.join('?' * len(st.SITES_RULES))}) AND rules_version = ? AND field = 'ingredients'",
                (*st.SITES_RULES, st.SITES_RV)):
            if status in st.SITES_STATE and (u not in self.sites or order.index(status) < order.index(self.sites[u])):
                self.sites[u] = status
        self.not_recipe = st._csv_urls(root, st.NOT_RECIPE_CSVS)
        self.listing = st._csv_urls(root, st.LISTING_CSVS)
        for u, route in pg.execute("SELECT url, route FROM pages WHERE route IN ('NOT RECIPE', 'LISTING')"):
            (self.not_recipe if route == "NOT RECIPE" else self.listing).add(u)
        pg.close()
        cap = root / st.CAPTURE_CSV
        self.capture = {r["domain"]: r["capture_state"] for r in _csv.DictReader(open(cap))} if cap.exists() else {}

    def _page(self, url: str, store: str):
        r = self.p4.execute("SELECT missing, title, visible_chars, jsonld_recipes, microdata, plugin, "
                            "ingredients_heading, ld_name, domain, object_path FROM page WHERE url = ? AND store = ?",
                            (url, store)).fetchone()
        if r is None:
            return None, None
        miss, title, vis, ld, md, pl, ih, ldname, d, path = r
        return (miss, title or "", vis or 0, bool(ld or md or pl or ih), ldname or title or "", d), path

    def pages(self, seed: Seed) -> list[ScopePage]:
        """In-scope pages of the seed (path scope kept), in URL order, with their state and mirror presence."""
        st, out = self.st, []
        for u, src, lang, ust, code, rd, rgdv, srpv, name in self.j.execute(
                f"SELECT {JOIN_COLS} FROM recipe WHERE domain = ? ORDER BY url", (seed.domain,)):
            if lang != "en" or st._host(u) == st.OUT_OF_SCOPE_HOST or not url_in_seed(u, seed):
                continue
            key = "rgd" if src == "rgd" else "srp"
            pg, path = self._page(u, key)
            if src == "both" and pg is None:
                key = "rgd"
                pg, path = self._page(u, key)
            srp = pg if key == "srp" else self._page(u, "srp")[0] if src != "rgd" else None
            b3 = st.url_state(u, src, ust, code, rd, srpv, rgdv, name, srp)
            s = st.first_match(validated=u in self.validated, r35=u in self.r35, sites=self.sites.get(u),
                               not_recipe=u in self.not_recipe or srpv == "non_recipe" or rgdv == "non_recipe",
                               listing=u in self.listing, block3=b3,
                               usable=st.page_usable(pg, self.capture.get(pg[5]) if pg else None))
            out.append(ScopePage(u, key, path or "", s, bool(path) and (self.mirror / path).exists()))
        return out


def cached_counts(path: pathlib.Path = CACHED_TSV) -> dict[str, int]:
    """Pages per domain in the cached run-2 TSV (for the manifest only; nothing is selected from it)."""
    from collections import Counter
    c = Counter()
    if path.exists():
        for line in open(path):
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 4:
                c[parts[2]] += 1
    return dict(c)


def select(scope: Scope, seeds: list[Seed], *, only: str = "", rejected: set[str] = frozenset(),
           skip: set[str] = frozenset()) -> list[tuple[Seed, list[ScopePage]]]:
    """Seed-first selection: the seeds in the PO's file order, each with its eligible local pages (path scope kept),
    rejected and skipped domains left out. `only`: that seed alone (a seed entry or its domain)."""
    out = []
    for s in seeds:
        if only and only not in (s.entry, s.domain):
            continue
        if s.domain in skip or domain_dropped(s.domain, rejected):
            continue
        out.append((s, [p for p in scope.pages(s) if p.eligible]))
    return out


def other_sites(scope: Scope, seeds: list[Seed], rejected: set[str], skip: set[str]
                ) -> list[tuple[Seed, list[ScopePage]]]:
    """After the seeds: every other host with saved pages (phase4.db `page`), by eligible local pages, most first
    (ties by name); hosts with none are left out. A path-scoped seed's host is a seed host: its other paths are not
    added."""
    hosts = {s.domain for s in seeds}
    out = []
    for (d,) in scope.p4.execute("SELECT DISTINCT domain FROM page WHERE domain IS NOT NULL ORDER BY domain"):
        if d in hosts or d in skip or domain_dropped(d, rejected):
            continue
        s = Seed(d, d, "")
        ps = [p for p in scope.pages(s) if p.eligible]
        if ps:
            out.append((s, ps))
    return sorted(out, key=lambda x: (-len(x[1]), x[0].domain))


def manifest(scope: Scope, seeds: list[Seed], rejected: set[str], skip: set[str], cached: dict[str, int],
             history: dict[str, dict]) -> dict:
    """The readiness manifest: per seed, the source counts and eligible pages; the chosen trial seed is the first seed
    in file order, not rejected or skipped, with at least MIN_TRIAL_PAGES eligible local pages. history: domain ->
    the last sites.jsonl record (any output database)."""
    from collections import Counter
    rows, trial = [], None
    for s in seeds:
        ps = scope.pages(s)
        by = Counter(p.state for p in ps)
        dropped = "rejected (PO list)" if domain_dropped(s.domain, rejected) else "skipped" if s.domain in skip else ""
        eligible = [p for p in ps if p.state in ELIGIBLE]
        local = [p for p in eligible if p.local]
        h = history.get(s.domain) or {}
        row = {"entry": s.entry, "domain": s.domain, "path_scope": s.url_prefix, "in_scope_rows": len(ps),
               "states": dict(sorted(by.items())), "unprocessed": by[UNPROCESSED],
               "recheck": sum(by[k] for k in RECHECK), "eligible": len(eligible), "eligible_local": len(local),
               "cached_tsv_pages": cached.get(s.domain, 0), "excluded": dropped,
               "history": {"outcome": h.get("outcome") or ("accepted" if h.get("ingredients_accepted") else
                                                           "not accepted" if h else ""),
                           "templates": len(h.get("templates") or ([h["template"]] if h.get("template") else [])),
                           "db": h.get("db", "state/phase4.db" if h else ""), "run": h.get("run", "")}}
        if trial is None and not dropped and len(local) >= MIN_TRIAL_PAGES:
            trial = s.entry
        rows.append(row)
    return {"seeds": rows, "trial_seed": trial, "min_trial_pages": MIN_TRIAL_PAGES}


def manifest_md(m: dict, sources: list[str]) -> str:
    md = ["# T-1.3 scope and seed manifest\n",
          "Generated by `python -m phase4.working_set --manifest` (code, read-only). Seed order is the PO's file "
          "order. Eligible = funnel state `unprocessed` or a sites-run pile for re-check (A-P1 work list); local = "
          "the saved page is in the mirror. `cached TSV` is the 6-OCT run-2 file, per host (no path scope), shown for "
          "comparison only.\n",
          "Sources:\n", *[f"- {s}" for s in sources], "",
          f"Trial seed (first seed in order, not excluded, ≥ {m['min_trial_pages']} eligible local pages): "
          f"**{m['trial_seed'] or 'none'}**\n",
          "| # | Seed | Path scope | In-scope rows | Unprocessed | Re-check piles | Eligible | Eligible local | "
          "Cached TSV | Excluded | Earlier sites run |",
          "| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |"]
    for i, r in enumerate(m["seeds"], 1):
        h = r["history"]
        hist = f"{h['outcome']}, {h['templates']} templates, {h['db']}" if h["outcome"] else "-"
        md.append(f"| {i} | {r['entry']} | {r['path_scope'] or '-'} | {r['in_scope_rows']:,} | {r['unprocessed']:,} | "
                  f"{r['recheck']:,} | {r['eligible']:,} | {r['eligible_local']:,} | {r['cached_tsv_pages']:,} | "
                  f"{r['excluded'] or '-'} | {hist} |")
    t = {k: sum(r[k] for r in m["seeds"]) for k in ("in_scope_rows", "unprocessed", "recheck", "eligible",
                                                    "eligible_local", "cached_tsv_pages")}
    md.append(f"| | **total** | | {t['in_scope_rows']:,} | {t['unprocessed']:,} | {t['recheck']:,} | "
              f"{t['eligible']:,} | {t['eligible_local']:,} | {t['cached_tsv_pages']:,} | | |")
    return "\n".join(md) + "\n"


def last_records(path: pathlib.Path) -> dict[str, dict]:
    """domain -> the last sites.jsonl record (any output database)."""
    import json
    out = {}
    if path.exists():
        for line in open(path):
            if line.strip():
                r = json.loads(line)
                out[r["domain"]] = r
    return out


def last_records_all(path: pathlib.Path):
    """Every sites.jsonl record in file order (read-only), for `sites_run.prior_templates`."""
    import json
    if path.exists():
        for line in open(path):
            if line.strip():
                yield json.loads(line)


# ---------- read-only seed preflight (task T-1.3, 10-OCT) ----------
#
# Per approved seed: the eligible local pages `select` gives `sites_run`, in the unchanged `sites_run.learn_order`, the
# first QWEN_PAGES marked as the pages `learn_site` looks at, and per page the saved HTML's <title>, first <h1> and
# ingredient-list evidence. The evidence is the page's own JSON-LD `recipeIngredient` and the smallest element holding
# >= 60% of those lines as leaf texts (its tag/class signature and how many elements on the page share it). It is
# evidence for a person to review only: nothing here accepts a template, chooses an element or changes selection.
# No model, runner, join.db ingredient answers or gold; printed to stdout, nothing written.

def _norm(s: str) -> str:
    import re
    return re.sub(r"\s+", " ", s or "").strip().casefold()


def ld_ingredients(raw: bytes) -> list[str] | None:
    """The `recipeIngredient` lines of the page's JSON-LD Recipe (last one found), normalised; None when there is none."""
    import json
    import re
    out = None
    for m in re.finditer(rb"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", raw, re.S | re.I):
        try:
            d = json.loads(m.group(1).decode("utf-8", "replace"))
        except ValueError:
            continue
        stack = [d]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                t = x.get("@type")
                if (t == "Recipe" or (isinstance(t, list) and "Recipe" in t)) and x.get("recipeIngredient"):
                    out = [_norm(i) for i in x["recipeIngredient"] if isinstance(i, str)]
                stack += [v for v in x.values() if isinstance(v, (list, dict))]
    return out


def ld_box(page, ings: list[str]) -> dict | None:
    """The deepest element holding >= 60% (at least 2) of the JSON-LD lines as leaf texts: its signature, how many
    elements on the page share it, the lines inside it and the first three of them."""
    from phase4 import sites_run as sr
    want = {i for i in ings if len(i) > 2}
    leaves = [e for e in page.els if _norm(sr.text_of(e)) in want and not any(
        isinstance(c.tag, str) and _norm(sr.text_of(c)) == _norm(sr.text_of(e)) for c in e)]
    if not leaves:
        return None
    need = max(2, int(0.6 * len(want)))
    leaf_ids = {id(e) for e in leaves}
    best = None
    for e in page.els:
        k = sum(1 for d in e.iter() if id(d) in leaf_ids)
        if k >= need:
            depth = len(list(e.iterancestors()))
            if best is None or depth > best[0]:
                best = (depth, e, k)
    if best is None:
        return None
    _d, box, k = best
    s = sr.sig(box)
    inside = [sr.text_of(e) for e in box.iter() if id(e) in leaf_ids]
    return {"sig": s, "hits": len(sr.sig_hits(page, s)), "lines_in_box": k, "first": inside[:3]}


def page_evidence(raw: bytes) -> dict:
    """<title>, first <h1>, JSON-LD ingredient count and box of one saved page. `list_key`: the box signature when one
    element alone has it, else "" (no JSON-LD list, no box, or several elements share the signature)."""
    import json
    import re
    from phase4.qwen_tools import Page
    from phase4.title_heads import title_text
    m = re.search(rb"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    title = re.sub(r"\s+", " ", m.group(1).decode("utf-8", "replace")).strip() if m else ""
    page = Page(raw)
    h1 = next((title_text(e) for e in page.els if e.tag == "h1" and title_text(e)), "")
    ings = ld_ingredients(raw)
    box = ld_box(page, ings) if ings else None
    key = json.dumps(box["sig"], sort_keys=True) if box and box["hits"] == 1 else ""
    return {"title": title[:120], "h1": h1[:120], "ld_lines": len(ings or []), "box": box, "list_key": key}


def seed_preflight(scope: Scope, seeds: list[Seed], *, only: str = "", rejected: set[str] = frozenset(),
                   skip: set[str] = frozenset(), history: list[dict] | None = None) -> list[dict]:
    """Per approved seed (file order; `only`: that seed alone), the learner's view of its pages. Seeds `select` leaves
    out are listed with the reason. Pages come from `select` (the same list `sites_run.main` uses), ordered by
    `sites_run.learn_order`; eligible pages without a saved file are listed apart, not in the learner's order."""
    import gzip
    from phase4 import sites_run as sr
    if only and not any(only in (s.entry, s.domain) for s in seeds):
        raise ValueError(f"{only!r} is not an approved seed entry or domain")
    chosen = {s.entry: ps for s, ps in select(scope, seeds, only=only, rejected=rejected, skip=skip)}
    out = []
    for s in seeds:
        if only and only not in (s.entry, s.domain):
            continue
        row = {"entry": s.entry, "domain": s.domain, "path_scope": s.url_prefix}
        if s.entry not in chosen:
            row["excluded"] = "skipped (sites_run.SKIP_SITES)" if s.domain in skip else "rejected (PO list)"
            out.append(row)
            continue
        ps = chosen[s.entry]
        row["missing"] = [(p.url, p.store, p.object_path) for p in scope.pages(s) if p.state in ELIGIBLE and not p.local]
        row["prior_templates"] = len(sr.prior_templates(history or [], s.domain))
        pages = []
        for i, (u, st, path) in enumerate(sr.learn_order([(p.url, p.store, p.object_path) for p in ps])):
            pg = {"i": i, "learn": i < sr.QWEN_PAGES, "recipe_path": sr.recipe_path(u), "url": u, "store": st,
                  "object_path": path}
            try:
                pg.update(page_evidence(gzip.open(scope.mirror / path).read()))
            except Exception as e:  # noqa: BLE001 — an unreadable page is reported, the preflight goes on
                pg["error"] = f"{type(e).__name__}: {e}"[:200]
            pages.append(pg)
        row["pages"] = pages
        out.append(row)
    return out


def preflight_summary(row: dict) -> dict:
    """Counts over one seed's pages: the most common unique list box among the learning pages, how many learning and
    remaining pages have it, and the first learning position where three pages in a row show no unique list box (the
    learner stops a site after 3 qwen failures in a row; a page without that evidence may still be read by qwen)."""
    from collections import Counter
    pages = row.get("pages") or []
    learn = [p for p in pages if p["learn"]]
    c = Counter(p["list_key"] for p in learn if p.get("list_key"))
    key, n = c.most_common(1)[0] if c else ("", 0)
    run, stop = 0, None
    for p in learn:
        run = 0 if p.get("list_key") else run + 1
        if run == 3 and stop is None:
            stop = p["i"]
    return {"eligible_local": len(pages), "learn_pages": len(learn), "best_box": key, "best_box_learn": n,
            "best_box_rest": sum(1 for p in pages if not p["learn"] and key and p.get("list_key") == key),
            "no_box_run_of_3_at": stop, "errors": sum(1 for p in pages if "error" in p)}


def preflight_text(rows: list[dict]) -> str:
    from phase4.sites_run import QWEN_PAGES, VALIDATE
    out = [f"# seed preflight (read-only): learn_order, first QWEN_PAGES={QWEN_PAGES} looked at, VALIDATE={VALIDATE}"]
    for r in rows:
        out.append(f"\n## {r['entry']} | path scope {r['path_scope'] or '-'}")
        if "excluded" in r:
            out.append(f"excluded: {r['excluded']}")
            continue
        sm = preflight_summary(r)
        out.append(f"eligible local {sm['eligible_local']} | eligible not in mirror {len(r['missing'])} | earlier "
                   f"accepted templates {r['prior_templates']} (re-checked before learn_site) | unreadable {sm['errors']}")
        for p in r["pages"]:
            tag = "LEARN" if p["learn"] else "rest "
            head = f"{tag} {p['i']:3d} rp={int(p['recipe_path'])} {p['url']} | {p['store']} | {p['object_path']}"
            if "error" in p:
                out.append(f"{head} | UNREADABLE {p['error']}")
                continue
            b = p["box"]
            ev = (f"ld={p['ld_lines']} box={b['sig']} hits={b['hits']} in_box={b['lines_in_box']} first={b['first']}"
                  if b else f"ld={p['ld_lines']} box=none")
            out.append(f"{head} | title={p['title']!r} | h1={p['h1']!r} | {ev}")
        for u, st, path in r["missing"]:
            out.append(f"MISSING {u} | {st} | {path or '-'}")
        out.append(f"SUMMARY {r['entry']}: best unique box in learning pages {sm['best_box_learn']} "
                   f"{sm['best_box'] or '-'}; same box in remaining pages {sm['best_box_rest']}; 3 learning pages in a "
                   f"row without a unique box at position {sm['no_box_run_of_3_at']}")
    return "\n".join(out) + "\n"


# ---------- read-only line-signature diagnosis (task T-1.3, 10-OCT) ----------
#
# For the pages qwen read in one sites run (`failures.jsonl` records of kind `check_failed`: url, saved path, qwen's box
# signature and ingredient lines), the box's lines as `Page.lines_of` gives them, each with its `sites_run.sig`, its
# ancestry from the line element up to the box, and whether it is one of qwen's lines. qwen's line ids are not saved by
# `sites_run.qwen_read`; they are found again here as the box lines printing qwen's text (`qwen_ids`; a text printed by
# several box lines is reported, not chosen). The stored `line_sigs` are rebuilt from those ids as `qwen_read` builds
# them (`repeated_lines`, `join_rows`), and the run's template rule (`sites_run.apply_template`) is applied with the
# page's own `line_sigs` so the lines it adds beside qwen's are listed. Evidence only: no model, runner, join.db or
# gold; printed to stdout, nothing written.

def _sig_s(s: dict) -> str:
    return f"{s['tag']}.{s['cls'] or '-'} < {s['ptag']}.{s['pcls'] or '-'}"


def _path_to(el, box) -> list[str]:
    """tag.class of each element from `el`'s parent up to (not including) `box`, nearest first, with the element's
    position among its parent's element children (`[k/n]`)."""
    out, e = [], el
    while e is not None and e is not box:
        p = e.getparent()
        kids = [c for c in p if isinstance(c.tag, str)] if p is not None else [e]
        out.append(f"{e.tag}.{(e.get('class') or '').strip() or '-'}[{kids.index(e) + 1}/{len(kids)}]")
        e = p
    return out


def qwen_ids(page, box: int, texts: list[str]) -> tuple[list[str], list[str]]:
    """The box line ids printing qwen's texts, in qwen's order: a text printed by exactly one unused box line gives that
    line; a text printed by several gives the first unused one in page order (reported in `notes`); a text printed by
    none is reported and left out. Read after `lines_of` on the box."""
    import re
    from phase4.sites_run import norm
    inside = {id(d) for d in page.els[box].iter()}

    def key(lid):
        n = lid.lstrip("e").split(".")
        return int(n[0]), int(n[1]) if len(n) > 1 else 0
    lines = sorted((l for l in page.line_text if re.fullmatch(r"e\d+(\.\d+)?", l)
                    and id(page.els[page._el(l.split(".")[0])]) in inside), key=key)
    used, ids, notes = set(), [], []
    for t in texts:
        hit = [l for l in lines if norm(page.line_text[l]) == norm(t) and l not in used]
        if not hit:
            # a line join_rows made from several elements: consecutive box lines whose texts join to t
            for i, l in enumerate(lines):
                acc = []
                for m in lines[i:i + 6]:
                    acc.append(m)
                    joined = norm(" ".join(page.line_text[x] for x in acc))
                    if joined == norm(t) and not used & set(acc):
                        hit = ["+".join(acc)]
                        break
                    if not norm(t).startswith(joined):
                        break
                if hit:
                    break
        if not hit:
            notes.append(f"qwen text not printed by a box line: {t[:60]!r}")
            continue
        if len(hit) > 1:
            notes.append(f"qwen text printed by {len(hit)} box lines {hit}: took {hit[0]}")
        ids.append(hit[0])
        used |= set(hit[0].split("+"))
    return ids, notes


def line_sig_diagnosis(failures: pathlib.Path, mirror: pathlib.Path | None = None) -> list[dict]:
    """Per qwen-read page of the run (`check_failed` records, file order), the box lines and their structure."""
    import gzip
    import json
    from phase4 import sites_run as sr
    from phase4.line_rows import join_rows
    from phase4.qwen_tools import Page, repeated_lines
    mirror = mirror or mirror_dir()
    recs = [json.loads(l) for l in open(failures) if l.strip()]
    out = []
    for r in recs:
        if r.get("kind") != "check_failed" or r.get("field") != "ingredients":
            continue
        q = r.get("qwen") or {}
        row = {"url": r["url"], "path": r["path"], "qwen_box": q.get("box"), "qwen_lines": q.get("ingredients") or []}
        try:
            raw = gzip.open(mirror / r["path"]).read()
        except Exception as e:  # noqa: BLE001 — an unreadable page is reported, the diagnosis goes on
            row["error"] = f"{type(e).__name__}: {e}"[:200]
            out.append(row)
            continue
        page = Page(raw)
        hits = sr.sig_hits(page, q["box"]) if q.get("box") else []
        row["box_hits"] = len(hits)
        if len(hits) != 1:
            out.append(row)
            continue
        b = page.idx[id(hits[0])]
        page.lines_of(f"e{b}")
        for k in range(1, 6):
            page.lines_of(f"e{b}", k)
        ids, notes = qwen_ids(page, b, row["qwen_lines"])
        ids = join_rows(page, repeated_lines(page, b, ids))
        row["notes"] = notes
        row["qwen_ids"] = ids
        picked = {p for x in ids for p in x.split("+")}
        line_sigs = sorted({json.dumps(sr.sig(page.els[page._el(p.split(".")[0])]), sort_keys=True)
                            for x in ids for p in x.split("+")})
        row["line_sigs"] = [_sig_s(json.loads(s)) for s in line_sigs]
        got = sr.apply_template(raw, {"box": q["box"], "line_sigs": line_sigs}).get("ingredients") or []
        row["template_lines"] = got
        row["template_extra"] = [x for x in got if sr.norm(x) not in {sr.norm(t) for t in row["qwen_lines"]}]
        lines = []
        for lid, txt in page.line_text.items():
            k = page._el(lid.split(".")[0])
            if k is None or not any(d is page.els[k] for d in hits[0].iter()):
                continue
            e = page.els[k]
            lines.append({"lid": lid, "text": txt, "picked": lid in picked, "sig": _sig_s(sr.sig(e)),
                          "in_template": json.dumps(sr.sig(e), sort_keys=True) in line_sigs,
                          "path": _path_to(e, hits[0])})
        row["lines"] = sorted(lines, key=lambda x: tuple(int(n) for n in x["lid"].lstrip("e").split(".")))
        # every element inside the box, text or not, with its attributes other than class (a structural difference
        # between ingredient and note elements that `sig` does not store would show here)
        row["elements"] = [{"e": page.idx.get(id(d)), "tag": d.tag, "cls": (d.get("class") or "").strip(),
                            "depth": len(list(d.iterancestors())) - len(list(hits[0].iterancestors())),
                            "attrs": {k: v[:60] for k, v in d.attrib.items() if k != "class"},
                            "text": " ".join((d.text or "").split())[:50]}
                           for d in hits[0].iter() if isinstance(d.tag, str)]
        out.append(row)
    return out


def line_sig_text(rows: list[dict]) -> str:
    out = ["# line-signature diagnosis (read-only): box lines per qwen-read page; Q = qwen line (text found again in "
           "the box), T = taken by the page's own unique-set line_sigs, path = line element's ancestors up to the box"]
    for r in rows:
        out.append(f"\n## {r['url']} | {r['path']}")
        if "error" in r:
            out.append(f"UNREADABLE {r['error']}")
            continue
        out.append(f"qwen box {_sig_s(r['qwen_box'])} | elements with that signature: {r['box_hits']} | qwen lines "
                   f"{len(r['qwen_lines'])}")
        if r["box_hits"] != 1:
            continue
        out.append(f"qwen ids (found again) {r['qwen_ids']}")
        for n in r["notes"]:
            out.append(f"NOTE {n}")
        out.append(f"line_sigs (rebuilt) {r['line_sigs']}")
        out.append(f"template lines {len(r['template_lines'])}; extra beside qwen's {len(r['template_extra'])}")
        for x in r["lines"]:
            mark = ("Q" if x["picked"] else "-") + ("T" if x["in_template"] else "-")
            out.append(f"{mark} {x['lid']:>10} | {x['sig']} | path {' < '.join(x['path']) or '(box)'} | "
                       f"{x['text'][:90]!r}")
        for d in r["elements"]:
            out.append(f"EL {'  ' * d['depth']}e{d['e']} {d['tag']}.{d['cls'] or '-'} {d['attrs'] or ''} "
                       f"{d['text']!r}")
    return "\n".join(out) + "\n"


# ---------- read-only saved-page inspection (task T-1.3, 10-OCT) ----------
#
# For saved-page records named in a task evidence file (JSON list, {"pages": [...]}, or JSONL; each with url, store,
# object_path), the printed content of each saved page in document order: headings, list elements (tag, classes,
# ancestry, item texts) and paragraph text, then every retained body text node and tail (div/span text included).
# No text is cut. Script/style text is dropped. It does not look at JSON-LD, stored ingredient
# answers, gold or qwen, and it does not classify, filter or pick anything. Printed to stdout, nothing written.

INSPECT_DROP = ("script", "style", "noscript", "template", "svg")
INSPECT_LIST = ("ul", "ol", "dl")


def inspect_records(path: pathlib.Path) -> list[dict]:
    """The saved-page records of a JSON or JSONL evidence file, in file order. A record without url, store and
    object_path is a ValueError."""
    import json
    text = path.read_text()
    try:
        data = json.loads(text)
        recs = (data["pages"] if "pages" in data else [data]) if isinstance(data, dict) else data   # [data]: 1-line JSONL
    except ValueError:
        recs = [json.loads(l) for l in text.splitlines() if l.strip()]
    if not isinstance(recs, list):
        raise ValueError(f"{path}: expected a list of page records")
    for i, r in enumerate(recs, 1):
        if not isinstance(r, dict) or not all(isinstance(r.get(k), str) and r.get(k) for k in
                                              ("url", "store", "object_path")):
            raise ValueError(f"{path}: record {i} needs url, store and object_path")
    return recs


def inspect_path(mirror: pathlib.Path, object_path: str) -> pathlib.Path:
    """The record's file under the mirror; a path resolving outside the mirror is a ValueError."""
    root = mirror.resolve()
    p = (root / object_path).resolve()
    if not p.is_relative_to(root):
        raise ValueError(f"object_path {object_path!r} is outside the mirror {root}")
    return p


def _inspect_text(e) -> str:
    import re
    return re.sub(r"\s+", " ", e.text_content()).strip()


def _tc(e) -> str:
    return f"{e.tag}.{'.'.join((e.get('class') or '').split()) or '-'}"


def _ancestry(e, n: int = 4) -> str:
    return " < ".join(_tc(a) for a in list(e.iterancestors())[:n] if isinstance(a.tag, str))


def inspect_content(raw: bytes) -> list[str]:
    """Headings (H), list elements (L, with items I) and paragraphs (P) of one saved page, in document order (a
    paragraph or list inside a list already printed is not printed again); then every retained body text node and
    element tail (T), each once. No text is cut."""
    import re
    from lxml import html as lxml_html
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        s = raw.decode("cp1252", "replace")
    s = re.sub(r"^\s*<\?xml[^>]*>", "", s)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
    doc = lxml_html.fromstring(s)
    for bad in doc.xpath("|".join(f"//{t}" for t in INSPECT_DROP)):
        bad.drop_tree()
    title = doc.findtext(".//title") or ""
    out = [f"TITLE {' '.join(title.split())!r}", "### STRUCTURE (headings, lists, paragraphs; texts not cut)"]
    for e in doc.iter():
        if not isinstance(e.tag, str):
            continue
        in_list = any(a.tag in INSPECT_LIST for a in e.iterancestors())
        if re.fullmatch(r"h[1-6]", e.tag):
            out.append(f"H {e.tag} {_tc(e)} | {_inspect_text(e)!r}")
        elif e.tag in INSPECT_LIST and not in_list:
            items = [c for c in e.iter("li", "dt", "dd") if c is not e]
            out.append(f"L {_tc(e)} items={len(items)} | ancestry {_ancestry(e)}")
            for c in items:
                out.append(f"  I {_tc(c)} | {_inspect_text(c)!r}")
        elif e.tag == "p" and not in_list:
            t = _inspect_text(e)
            if t:
                out.append(f"P {_tc(e)} | ancestry {_ancestry(e, 2)} | {t!r}")
    out.append("### BODY TEXT (complete: every retained text node once, document order; repeats STRUCTURE texts)")
    from lxml import etree
    body = doc.find(".//body")
    top = body if body is not None else doc
    for ev, e in etree.iterwalk(top, events=("start", "end")):   # a tail follows the element's own content
        if ev == "start":
            if isinstance(e.tag, str) and e.text and e.text.strip():
                out.append(f"T {_tc(e)} | {' '.join(e.text.split())!r}")
        elif e.tail and e.tail.strip() and e is not top:
            parent = e.getparent()
            out.append(f"T {_tc(parent)} tail-of {_tc(e) if isinstance(e.tag, str) else 'comment'} | "
                       f"{' '.join(e.tail.split())!r}")
    return out


def inspect_pages(records: list[dict], mirror: pathlib.Path | None = None) -> str:
    """The printed content of each record's saved page; a missing, unreadable or out-of-mirror file is reported and
    the next record is read."""
    import gzip
    import zlib
    mirror = mirror or mirror_dir()
    out = [f"# saved-page inspection (read-only): mirror {mirror}; H heading, L list (I item), P paragraph, T body text node"]
    for r in records:
        out.append(f"\n## {r['url']} | {r['store']} | {r['object_path']}")
        try:
            p = inspect_path(mirror, r["object_path"])
        except ValueError as e:
            out.append(f"REFUSED {e}")
            continue
        if not p.exists():
            out.append(f"MISSING {p}")
            continue
        try:
            raw = gzip.open(p).read()
        except (OSError, EOFError, zlib.error) as e:
            out.append(f"CORRUPT {type(e).__name__}: {e}"[:200])
            continue
        try:
            out += inspect_content(raw)
        except Exception as e:  # noqa: BLE001 — an unparsable page is reported, the inspection goes on
            out.append(f"UNPARSABLE {type(e).__name__}: {e}"[:200])
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    import argparse
    import json
    from common import reject_domains
    ap = argparse.ArgumentParser(description="Phase 1 scope and seed manifest (task T-1.3), read-only.")
    ap.add_argument("--manifest", action="store_true", help=f"write {MANIFEST.relative_to(ROOT)}.md and .json")
    ap.add_argument("--seed-preflight", action="store_true",
                    help="print each approved seed's eligible pages in learn_order with saved-HTML evidence; writes "
                         "nothing")
    ap.add_argument("--only", default="", help="with --seed-preflight: one approved seed (entry or domain)")
    ap.add_argument("--line-sig-diagnosis", default="", metavar="FAILURES_JSONL",
                    help="print the box lines and their structure for the pages qwen read in a sites run "
                         "(its failures.jsonl); writes nothing")
    ap.add_argument("--inspect-pages", default="", metavar="RECORDS_JSON",
                    help="print the headings, lists, paragraphs and full body text of the saved pages named in a JSON/JSONL file "
                         "(url, store, object_path); writes nothing")
    a = ap.parse_args(argv)
    if sum(map(bool, (a.manifest, a.seed_preflight, a.line_sig_diagnosis, a.inspect_pages))) != 1:
        ap.error("pass one of --manifest, --seed-preflight, --line-sig-diagnosis or --inspect-pages")
    if a.only and not a.seed_preflight:
        ap.error("--only goes with --seed-preflight")
    if a.inspect_pages:
        p = pathlib.Path(a.inspect_pages)
        print(inspect_pages(inspect_records(p if p.is_absolute() else ROOT / p)), end="")
        return
    if a.line_sig_diagnosis:
        p = pathlib.Path(a.line_sig_diagnosis)
        print(line_sig_text(line_sig_diagnosis(p if p.is_absolute() else ROOT / p)), end="")
        return
    from phase4.sites_run import REP, SKIP_SITES
    if a.seed_preflight:
        seeds = load_seeds()
        if a.only and not any(a.only in (s.entry, s.domain) for s in seeds):
            ap.error(f"--only {a.only!r} is not an approved seed entry or domain")
        recs = list(last_records_all(REP / "sites.jsonl"))
        print(preflight_text(seed_preflight(Scope(), seeds, only=a.only, rejected=reject_domains.rejected_domains(),
                                            skip=SKIP_SITES, history=recs)), end="")
        return
    seeds = load_seeds()
    m = manifest(Scope(), seeds, reject_domains.rejected_domains(), SKIP_SITES, cached_counts(),
                 last_records(REP / "sites.jsonl"))
    sources = [f"seeds: `{cfg()['seed_domains']}` ({len(seeds)} entries, `working_set.load_seeds`)",
               f"in-scope rows: join.db `recipe` (`{cfg()['join_db']}`), language en, by seed domain, path scope kept",
               "states: `phase4.status.first_match` over phase4.db `ingredient_status`, `field_value` (r35, "
               "sites-06OCT2026), `page`; pages.db `pages.route`; " + ", ".join(f"`{x}`" for x in csv_sources()),
               "exclusions: `input/rejected-domains.csv` (`common.reject_domains`), pantryvault.com, "
               "`sites_run.SKIP_SITES`; not-recipe and listing via the funnel states",
               f"local: `{mirror_dir()}`/<object_path> exists",
               f"cached: `{CACHED_TSV.relative_to(ROOT)}` (comparison only)",
               "earlier sites runs: `reports/phase4/sites/sites.jsonl` (last record per domain)"]
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.with_suffix(".json").write_text(json.dumps({**m, "sources": sources}, indent=1) + "\n")
    MANIFEST.with_suffix(".md").write_text(manifest_md(m, sources))
    print(MANIFEST.with_suffix(".md").relative_to(ROOT), "trial seed:", m["trial_seed"])


def csv_sources() -> tuple[str, ...]:
    from phase4 import status as st
    return (*st.NOT_RECIPE_CSVS, *st.LISTING_CSVS, st.CAPTURE_CSV)


if __name__ == "__main__":
    main()
