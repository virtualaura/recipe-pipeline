"""Reject a domain as not a recipe source and remove it from every store (PO 29-SEP).

Flow: add a domain to the rejected list (`input/rejected-domains.csv`, status `pending`) ->
preview what would go (rows per database and table, the URLs) -> apply. Apply, per domain:

  1. archive every affected row to `state/rejected/<domain>-<stamp>.sqlite` (restorable);
  2. keep a memory row so the domain never comes back: crawl.db `domains.status='rejected'` plus
     an `events` row; discovery.db `evidence.is_recipe_site='no'`; the list itself is read by
     `phase3.s1_route_urls.PO_NOT_RECIPE_DOMAINS`;
  3. delete every other row: crawl.db `urls`, discovery.db `cc_sample_urls`, pages.db `pages`,
     recipes.db `recipe`, join.db `recipe`/`rgd_overlap_diff`/`domain`,
     phase4.db page and result tables, the `-new` crawl and pages stores, and state/phase5.db
     `recipes`/`recipe_processing`/`url_check`, so a rejected recipe cannot be pushed (PO 5-NOV);
  4. optionally delete the saved HTML: the local mirror files and, separately, the cloud copies.

A domain matches its exact host, `www.` and any subdomain. PO 21-DEC: a rejected site goes from ALL databases, so
cc-templates.db (template versions, runs, read values), legacy-verify.db, legacy-hygiene.db `verify_seed_unharvested` and
seed-bar.db are included, and the files of pages in crawl.db and crawl-new.db (`new/`). This replaces "verify.db is not
touched" (PO 29-SEP). Kept on purpose: the marks that keep the site out (crawl `domains`, discovery `evidence`, this list) and
legacy-hygiene.db `do_not_chase_url`, the addresses never to visit again. A template file in git is not removed.
"""
from __future__ import annotations

import csv
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from common.config import ROOT, load

LIST = ROOT / "input" / "rejected-domains.csv"
ARCHIVE = ROOT / "state" / "rejected"
FIELDS = ["domain", "reason", "status", "added_at", "deleted_at"]


def _paths() -> dict[str, Path]:
    cfg = load()
    join_db = Path(cfg["phase4"]["join_db"])
    return {"crawl": ROOT / "state" / "crawl.db", "discovery": ROOT / "state" / "discovery.db",
            "pages": ROOT / "state" / "pages.db", "recipes": ROOT / "state" / "recipes.db",
            "join": join_db, "phase4": ROOT / "state" / "phase4.db", "phase5": ROOT / "state" / "phase5.db",
            "crawl_new": ROOT / "state" / "crawl-new.db", "pages_new": ROOT / "state" / "pages-new.db",
            "cc": ROOT / "state" / "cc-templates.db", "verify": ROOT / "state" / "legacy-verify.db",
            "hygiene": ROOT / "state" / "legacy-hygiene.db", "seed_bar": ROOT / "state" / "seed-bar.db"}


@dataclass
class Target:
    db: str
    table: str
    by: str          # "domain": match the domain column; "url": match the domain's URLs; "recipe": rows of the domain's recipes; "run": rows of the domain's template runs
    action: str      # "delete" or "mark"


TARGETS = [
    Target("crawl", "domains", "domain", "mark"), Target("crawl", "urls", "domain", "delete"),
    Target("discovery", "evidence", "domain", "mark"), Target("discovery", "cc_sample_urls", "domain", "delete"),
    Target("pages", "pages", "domain", "delete"), Target("recipes", "recipe", "domain", "delete"),
    Target("join", "recipe", "domain", "delete"), Target("join", "rgd_overlap_diff", "url", "delete"),
    Target("join", "domain", "domain", "delete"),
    Target("phase4", "page", "domain", "delete"), Target("phase4", "recipe_out", "domain", "delete"),
    Target("phase4", "ingredient_status", "url", "delete"), Target("phase4", "details_status", "url", "delete"),
    Target("phase4", "details_recipe", "url", "delete"), Target("phase4", "details_final", "url", "delete"),
    Target("phase4", "servings_split_recipe", "url", "delete"),
    Target("crawl_new", "domains", "domain", "mark"), Target("crawl_new", "urls", "domain", "delete"),
    Target("pages_new", "pages", "domain", "delete"),
    Target("phase5", "recipe_processing", "recipe", "delete"), Target("phase5", "url_check", "url", "delete"),
    Target("phase5", "recipes", "domain", "delete"),
    # cc-templates.db: the rows found through `run` go before `run` itself (PO 21-DEC)
    Target("cc", "field", "run", "delete"), Target("cc", "spot_check", "run", "delete"), Target("cc", "page", "run", "delete"),
    Target("cc", "run", "domain", "delete"), Target("cc", "template_version", "domain", "delete"),
    Target("cc", "fixture", "domain", "delete"), Target("cc", "learning_note", "domain", "delete"),
    Target("cc", "domain_platform", "domain", "delete"), Target("cc", "domain", "domain", "delete"),
    Target("verify", "recipe", "domain", "delete"), Target("hygiene", "verify_seed_unharvested", "domain", "delete"),
    Target("seed_bar", "loc", "domain", "delete"), Target("seed_bar", "seed", "domain", "delete"),
]


def norm_domain(d: str) -> str:
    d = d.strip().lower()
    d = d.split("://", 1)[-1].split("/", 1)[0]
    return d.removeprefix("www.")


def matches(value: str | None, d: str) -> bool:
    v = (value or "").lower()
    return v == d or v == "www." + d or v.endswith("." + d)


def _domain_where(con: sqlite3.Connection, table: str, d: str) -> tuple[str, list]:
    """`domain IN (...)` over the table's own spellings of the domain (exact, www., subdomains):
    a distinct scan of the domain column, then an indexed lookup."""
    vals = [v for (v,) in con.execute(f"SELECT DISTINCT domain FROM {table}") if matches(v, d)]
    return (f"domain IN ({','.join('?' * len(vals))})", vals) if vals else ("0", [])


# ---------- the rejected list ----------

def read_list(path: Path = LIST) -> list[dict]:
    if not path.exists():
        return []
    return list(csv.DictReader(path.open(encoding="utf-8")))


def write_list(rows: list[dict], path: Path = LIST) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in FIELDS} for r in rows)
    tmp.replace(path)


def add(domain: str, reason: str, path: Path = LIST) -> dict:
    d = norm_domain(domain)
    rows = read_list(path)
    if any(r["domain"] == d for r in rows):
        return next(r for r in rows if r["domain"] == d)
    row = {"domain": d, "reason": reason.strip(), "status": "pending",
           "added_at": time.strftime("%Y-%m-%d %H:%M"), "deleted_at": ""}
    write_list(rows + [row], path)
    return row


def remove_pending(domain: str, path: Path = LIST) -> bool:
    """Take a domain off the list while it is still pending (nothing deleted yet)."""
    d = norm_domain(domain)
    rows = read_list(path)
    keep = [r for r in rows if not (r["domain"] == d and r["status"] == "pending")]
    write_list(keep, path)
    return len(keep) < len(rows)


def rejected_domains(path: Path = LIST) -> set[str]:
    return {r["domain"] for r in read_list(path)}


# ---------- preview and apply ----------

def _tables(con: sqlite3.Connection) -> set[str]:
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _urls(cons: dict[str, sqlite3.Connection], d: str) -> list[str]:
    urls: set[str] = set()
    for t in TARGETS:
        con = cons.get(t.db)
        if con is None or t.by != "domain" or t.table not in _tables(con):
            continue
        cols = {r[1] for r in con.execute(f"PRAGMA table_info({t.table})")}
        if "url" in cols:
            where, params = _domain_where(con, t.table, d)
            urls |= {r[0] for r in con.execute(f"SELECT url FROM {t.table} WHERE {where}", params)}
    return sorted(urls)


def _open(paths: dict[str, Path], write: bool) -> dict[str, sqlite3.Connection]:
    cons = {}
    for name, p in paths.items():
        if p.exists():
            cons[name] = (sqlite3.connect(p, timeout=120) if write
                          else sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=120))
    return cons


def _where(con, t: Target, d: str, urls: list[str]) -> tuple[str, dict]:
    if t.by == "domain":
        return _domain_where(con, t.table, d)
    if t.by == "recipe":
        where, params = _domain_where(con, "recipes", d)
        return f"recipe_id IN (SELECT id FROM recipes WHERE {where})", params
    if t.by == "run":
        where, params = _domain_where(con, "run", d)
        return f"run_id IN (SELECT run_id FROM run WHERE {where})", params
    con.execute("CREATE TEMP TABLE IF NOT EXISTS rej_urls (url TEXT PRIMARY KEY)")
    con.execute("DELETE FROM rej_urls")
    con.executemany("INSERT OR IGNORE INTO rej_urls VALUES (?)", [(u,) for u in urls])
    return "url IN (SELECT url FROM rej_urls)", {}


def preview(domain: str, paths: dict[str, Path] | None = None) -> dict:
    d = norm_domain(domain)
    cons = _open(paths or _paths(), write=False)
    urls = _urls(cons, d)
    counts = []
    for t in TARGETS:
        con = cons.get(t.db)
        if con is None or t.table not in _tables(con):
            continue
        where, params = _where(con, t, d, urls) if t.by in ("domain", "recipe", "run") else (None, None)
        if where:
            n = con.execute(f"SELECT count(*) FROM {t.table} WHERE {where}", params).fetchone()[0]
        else:
            n = sum(con.execute(f"SELECT count(*) FROM {t.table} WHERE url IN ({','.join('?' * len(chunk))})",
                                chunk).fetchone()[0] for chunk in _chunks(urls, 900))
        counts.append({"db": t.db, "table": t.table, "action": t.action, "rows": n})
    files = _files(cons, d)
    for c in cons.values():
        c.close()
    return {"domain": d, "urls": urls, "counts": counts, "mirror_files": len(files["mirror"]),
            "cloud_objects": len(files["cloud"])}


def _chunks(xs: list, n: int):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def _files(cons, d: str) -> dict[str, list[str]]:
    mirror, cloud = [], []
    if "phase4" in cons and "page" in _tables(cons["phase4"]):
        where, params = _domain_where(cons["phase4"], "page", d)
        mirror = [r[0] for r in cons["phase4"].execute(
            f"SELECT object_path FROM page WHERE {where} AND object_path IS NOT NULL", params)]
    for db, table in (("pages", "pages"), ("crawl", "urls"), ("crawl_new", "urls")):     # crawl-new.db: bucket folder new/
        if db not in cons or table not in _tables(cons[db]):
            continue
        if "gcs_html" not in {r[1] for r in cons[db].execute(f"PRAGMA table_info({table})")}:
            continue
        where, params = _domain_where(cons[db], table, d)
        found = [r[0] for r in cons[db].execute(
            f"SELECT gcs_html FROM {table} WHERE {where} AND gcs_html IS NOT NULL AND gcs_html != ''", params)]
        cloud += found
        if db == "crawl_new":
            mirror += found                              # same path below mirror/, also before the page is registered
    mirror, cloud = sorted(set(mirror)), sorted(set(cloud))
    return {"mirror": mirror, "cloud": cloud}


def apply(domain: str, reason: str = "", delete_mirror: bool = False, cloud_backend=None,
          paths: dict[str, Path] | None = None, list_path: Path = LIST, mirror_root: Path | None = None) -> dict:
    """Archive, mark and delete one domain. `cloud_backend` (an object with `.delete(name)`) is
    passed only when the cloud copies are to be deleted too."""
    d = norm_domain(domain)
    if any(r["domain"] == d and r["status"] == "deleted" for r in read_list(list_path)):
        return {"domain": d, "skipped": "already deleted", "archive": "", "tables": [], "urls": 0,
                "mirror_files_deleted": 0, "cloud_deleted": 0, "cloud_failed": 0}
    paths = paths or _paths()
    cons = _open(paths, write=True)
    urls = _urls(cons, d)
    files = _files(cons, d)
    stamp = time.strftime("%d%m%Y-%H%M%S")
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    archive = ARCHIVE / f"{d}-{stamp}.sqlite"
    note = f"rejected {time.strftime('%Y-%m-%d')}: {reason or 'not a recipe source'}"
    done = []
    for t in TARGETS:
        con = cons.get(t.db)
        if con is None or t.table not in _tables(con):
            continue
        con.execute("ATTACH ? AS arc", (str(archive),))
        where, params = _where(con, t, d, urls)
        name = f"{t.db}__{t.table}"
        con.execute(f"CREATE TABLE IF NOT EXISTS arc.{name} AS SELECT * FROM main.{t.table} WHERE 0")
        n = con.execute(f"INSERT INTO arc.{name} SELECT * FROM main.{t.table} WHERE {where}", params).rowcount
        if t.action == "delete":
            con.execute(f"DELETE FROM main.{t.table} WHERE {where}", params)
        elif t.db in ("crawl", "crawl_new") and t.table == "domains":
            con.execute(f"UPDATE domains SET status='rejected', notes=coalesce(notes||' | ','')||? WHERE {where}",
                        [note, *params])
            con.execute("INSERT INTO events(ts, domain, kind, detail) VALUES (datetime('now'), ?, 'rejected_domain', ?)",
                        (d, note))
        elif t.db == "discovery" and t.table == "evidence":
            con.execute(f"UPDATE evidence SET is_recipe_site='no', recipe_content_confirmed=0 WHERE {where}", params)
        con.commit()
        con.execute("DETACH arc")
        done.append({"db": t.db, "table": t.table, "action": t.action, "rows": n})
    for c in cons.values():
        c.close()
    removed_files, removed_cloud, cloud_failed = 0, 0, 0
    if delete_mirror:
        root = mirror_root or Path(load()["paths"]["mirror_dir"])
        root = root if root.is_absolute() else ROOT / root
        for op in files["mirror"]:
            f = root / op
            if f.exists():
                f.unlink()
                removed_files += 1
    if cloud_backend is not None:
        for obj in files["cloud"]:
            try:
                cloud_backend.delete(obj)
                removed_cloud += 1
            except Exception as exc:
                if "404" in str(exc) or "Not Found" in str(exc):
                    removed_cloud += 1
                else:
                    cloud_failed += 1
    rows = read_list(list_path)
    for r in rows:
        if r["domain"] == d:
            r["status"], r["deleted_at"] = "deleted", time.strftime("%Y-%m-%d %H:%M")
    if not any(r["domain"] == d for r in rows):
        rows.append({"domain": d, "reason": reason, "status": "deleted",
                     "added_at": time.strftime("%Y-%m-%d %H:%M"), "deleted_at": time.strftime("%Y-%m-%d %H:%M")})
    write_list(rows, list_path)
    return {"domain": d, "archive": str(archive), "tables": done, "urls": len(urls),
            "mirror_files_deleted": removed_files, "cloud_deleted": removed_cloud, "cloud_failed": cloud_failed}


# ---------- single URLs: classified not a recipe, nothing deleted ----------

URL_LIST = ROOT / "input" / "not-recipe-urls.csv"
URL_FIELDS = ["url", "key", "reason", "marked_at"]


def url_key(url: str) -> str:
    """Same key as `phase3.s1_route_urls.classify`: no scheme, query or trailing slash, no www."""
    k = url.strip().lower().split("://", 1)[-1].split("?", 1)[0].split("#", 1)[0].rstrip("/")
    return k.removeprefix("www.")


def read_urls(path: Path = URL_LIST) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8"))) if path.exists() else []


def not_recipe_url_keys(path: Path = URL_LIST) -> set[str]:
    return {r["key"] for r in read_urls(path)}


def mark_url(url: str, reason: str = "", paths: dict[str, Path] | None = None,
             list_path: Path = URL_LIST, listing_path: Path | None = None) -> dict:
    """Classify one page as not a recipe in every store that routes or flags pages. Rows are
    kept: the crawl.db row (status `rejected`) stops a re-fetch; the list stops re-routing."""
    paths = paths or _paths()
    key = url_key(url)
    note = f"PO-marked non-recipe page {time.strftime('%Y-%m-%d')}" + (f": {reason}" if reason else "")
    like = ["http://" + key, "https://" + key, "http://www." + key, "https://www." + key]
    variants = like + [u + "/" for u in like]
    q = ",".join("?" * len(variants))
    steps = [
        ("crawl", f"UPDATE urls SET status='rejected', last_error='not_recipe_url' WHERE url IN ({q})"),
        ("pages", f"UPDATE pages SET route='NOT RECIPE', route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url IN ({q})"),
        ("recipes", f"UPDATE recipe SET validation_status='non_recipe', validation_notes=? WHERE url IN ({q})"),
        ("join", f"UPDATE recipe SET srp_validation_status=CASE WHEN source_store IN ('srp','both') THEN 'non_recipe' ELSE srp_validation_status END, "
                 f"rgd_validation_status=CASE WHEN source_store IN ('rgd','both') THEN 'non_recipe' ELSE rgd_validation_status END WHERE url IN ({q})"),
        ("phase4", f"UPDATE recipe_out SET route='not-recipe' WHERE url IN ({q})"),
        ("crawl_new", f"UPDATE urls SET status='rejected', last_error='not_recipe_url' WHERE url IN ({q})"),
        ("pages_new", f"UPDATE pages SET route='NOT RECIPE', route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url IN ({q})"),
    ]
    done = {}
    for db, sql in steps:
        if not paths.get(db) or not paths[db].exists():
            continue
        con = sqlite3.connect(paths[db], timeout=120)
        params = ([note] if "?, routed_at" in sql or "validation_notes=?" in sql else []) + variants
        try:
            done[db] = con.execute(sql, params).rowcount
            con.commit()
        except sqlite3.OperationalError as exc:
            done[db] = f"skipped: {exc}"
        con.close()
    if paths.get("phase5") and paths["phase5"].exists():
        done["phase5"] = _remove_from_phase5(variants, paths["phase5"])
    _record(url, key, reason, list_path, other=listing_path or LISTING_LIST)
    return {"url": url, "key": key, "rows_marked": done}


def mark_urls(rows: list[tuple[str, str]], paths: dict[str, Path] | None = None,
              list_path: Path = URL_LIST, listing_path: Path | None = None) -> dict:
    """`mark_url` for many (url, reason) pairs: one pass per database rather than one per page."""
    paths = paths or _paths()
    note = f"PO-marked non-recipe page {time.strftime('%Y-%m-%d')}"
    variants = []
    for url, _ in rows:
        key = url_key(url)
        like = ["http://" + key, "https://" + key, "http://www." + key, "https://www." + key]
        variants += like + [u + "/" for u in like]
    variants = sorted(set(variants) | {u for u, _ in rows})
    q = "(SELECT url FROM rej_urls)"
    steps = [
        ("crawl", f"UPDATE urls SET status='rejected', last_error='not_recipe_url' WHERE url IN {q}", False),
        ("pages", f"UPDATE pages SET route='NOT RECIPE', route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url IN {q}", True),
        ("recipes", f"UPDATE recipe SET validation_status='non_recipe', validation_notes=? WHERE url IN {q}", True),
        ("join", "UPDATE recipe SET srp_validation_status=CASE WHEN source_store IN ('srp','both') THEN 'non_recipe' ELSE srp_validation_status END, "
                 f"rgd_validation_status=CASE WHEN source_store IN ('rgd','both') THEN 'non_recipe' ELSE rgd_validation_status END WHERE url IN {q}", False),
        ("phase4", f"UPDATE recipe_out SET route='not-recipe' WHERE url IN {q}", False),
        ("crawl_new", f"UPDATE urls SET status='rejected', last_error='not_recipe_url' WHERE url IN {q}", False),
        ("pages_new", f"UPDATE pages SET route='NOT RECIPE', route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url IN {q}", True),
    ]
    done = {}
    for db, sql, noted in steps:
        if not paths.get(db) or not paths[db].exists():
            continue
        con = sqlite3.connect(paths[db], timeout=120)
        con.execute("CREATE TEMP TABLE rej_urls (url TEXT PRIMARY KEY)")
        con.executemany("INSERT OR IGNORE INTO rej_urls VALUES (?)", [(u,) for u in variants])
        try:
            done[db] = con.execute(sql, [note] if noted else []).rowcount
            con.commit()
        except sqlite3.OperationalError as exc:
            done[db] = f"skipped: {exc}"
        con.close()
    if paths.get("phase5") and paths["phase5"].exists():
        done["phase5"] = _remove_from_phase5_batch(variants, paths["phase5"])
    existing = read_urls(list_path)
    keys = {r["key"] for r in existing}
    stamp = time.strftime("%Y-%m-%d %H:%M")
    for url, reason in rows:
        key = url_key(url)
        if key not in keys:
            keys.add(key)
            existing.append({"url": url.strip(), "key": key, "reason": reason.strip(), "marked_at": stamp})
    _write_urls(existing, list_path)
    others = read_urls(listing_path or LISTING_LIST)
    if any(r["key"] in keys for r in others):
        _write_urls([r for r in others if r["key"] not in keys], listing_path or LISTING_LIST)
    return done


def _archive_rows(con, table: str, where: str, params) -> None:
    """Copy the rows into the day's archive table by column name (plan v7 5.8.2 row 11 a). A column the live table has
    and the archive table lacks (the 8c columns, added after the day's first archive) is added to the archive first."""
    con.execute(f"CREATE TABLE IF NOT EXISTS arc.phase5__{table} AS SELECT * FROM main.{table} WHERE 0")
    live = [r[1] for r in con.execute(f"PRAGMA main.table_info({table})")]
    have = {r[1] for r in con.execute(f"PRAGMA arc.table_info(phase5__{table})")}
    for c in live:
        if c not in have:
            con.execute(f"ALTER TABLE arc.phase5__{table} ADD COLUMN {c}")
    cols = ", ".join(live)
    con.execute(f"INSERT INTO arc.phase5__{table} ({cols}) SELECT {cols} FROM main.{table} WHERE {where}", params)


def _remove_from_phase5_batch(variants: list[str], path: Path) -> int:
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    archive = ARCHIVE / f"not-recipe-urls-{time.strftime('%d%m%Y')}.sqlite"
    con = sqlite3.connect(path, timeout=120)
    con.execute("CREATE TEMP TABLE rej_urls (url TEXT PRIMARY KEY)")
    con.executemany("INSERT OR IGNORE INTO rej_urls VALUES (?)", [(u,) for u in variants])
    con.execute("ATTACH ? AS arc", (str(archive),))
    n = 0
    for table, where in (("recipe_processing", "recipe_id IN (SELECT id FROM recipes WHERE url IN (SELECT url FROM rej_urls))"),
                         ("url_check", "url IN (SELECT url FROM rej_urls)"), ("recipes", "url IN (SELECT url FROM rej_urls)")):
        if table not in _tables(con):
            continue
        _archive_rows(con, table, where, ())
        deleted = con.execute(f"DELETE FROM main.{table} WHERE {where}").rowcount
        n += deleted if table == "recipes" else 0
    con.commit()
    con.execute("DETACH arc")
    con.close()
    return n


def _remove_from_phase5(variants: list[str], path: Path) -> int:
    """state/phase5.db has no not-recipe flag and the push reads it, so the row goes, archived first (PO 5-NOV)."""
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    archive = ARCHIVE / f"not-recipe-urls-{time.strftime('%d%m%Y')}.sqlite"
    q = ",".join("?" * len(variants))
    con = sqlite3.connect(path, timeout=120)
    con.execute("ATTACH ? AS arc", (str(archive),))
    n = 0
    for table, where in (("recipe_processing", f"recipe_id IN (SELECT id FROM recipes WHERE url IN ({q}))"),
                         ("url_check", f"url IN ({q})"), ("recipes", f"url IN ({q})")):
        if table not in _tables(con):
            continue
        _archive_rows(con, table, where, variants)
        deleted = con.execute(f"DELETE FROM main.{table} WHERE {where}", variants).rowcount
        n += deleted if table == "recipes" else 0
    con.commit()
    con.execute("DETACH arc")
    con.close()
    return n


def _write_urls(rows: list[dict], path: Path) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=URL_FIELDS)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def _record(url: str, key: str, reason: str, path: Path, other: Path) -> None:
    """Add the page to its list and take it off the other list (a page is one or the other)."""
    rows = read_urls(path)
    if not any(r["key"] == key for r in rows):
        rows.append({"url": url.strip(), "key": key, "reason": reason.strip(), "marked_at": time.strftime("%Y-%m-%d %H:%M")})
        _write_urls(rows, path)
    others = read_urls(other)
    if any(r["key"] == key for r in others):
        _write_urls([r for r in others if r["key"] != key], other)


# ---------- single URLs: classified listing pages, nothing deleted ----------

LISTING_LIST = ROOT / "input" / "listing-urls.csv"


def listing_url_keys(path: Path = LISTING_LIST) -> set[str]:
    return {r["key"] for r in read_urls(path)}


def mark_listing_url(url: str, reason: str = "", paths: dict[str, Path] | None = None,
                     list_path: Path = LISTING_LIST, not_recipe_path: Path = URL_LIST) -> dict:
    """Classify one page as a listing page. pages.db `route='LISTING'` puts it on the
    `phase3.listing_harvest.select_listings` list when `gcs_html` is set. The recipe stores flag
    it non-recipe. crawl.db is untouched, so the page stays fetchable. The list feeds
    `phase3.s1_route_urls.PO_LISTING_URLS` so a re-route keeps it LISTING."""
    paths = paths or _paths()
    key = url_key(url)
    note = f"PO-marked listing page {time.strftime('%Y-%m-%d')}" + (f": {reason}" if reason else "")
    like = ["http://" + key, "https://" + key, "http://www." + key, "https://www." + key]
    variants = like + [u + "/" for u in like]
    q = ",".join("?" * len(variants))
    steps = [
        ("pages", f"UPDATE pages SET route='LISTING', route_reason=?, routed_at=datetime('now'), parsed=0 WHERE url IN ({q})", True),
        ("recipes", f"UPDATE recipe SET validation_status='non_recipe', validation_notes=? WHERE url IN ({q})", True),
        ("join", f"UPDATE recipe SET srp_validation_status=CASE WHEN source_store IN ('srp','both') THEN 'non_recipe' ELSE srp_validation_status END, "
                 f"rgd_validation_status=CASE WHEN source_store IN ('rgd','both') THEN 'non_recipe' ELSE rgd_validation_status END WHERE url IN ({q})", False),
        ("phase4", f"UPDATE recipe_out SET route='not-recipe' WHERE url IN ({q})", False),
    ]
    done = {}
    for db, sql, with_note in steps:
        if not paths.get(db) or not paths[db].exists():
            continue
        con = sqlite3.connect(paths[db], timeout=120)
        try:
            done[db] = con.execute(sql, ([note] if with_note else []) + variants).rowcount
            con.commit()
        except sqlite3.OperationalError as exc:
            done[db] = f"skipped: {exc}"
        con.close()
    _record(url, key, reason, list_path, other=not_recipe_path)
    return {"url": url, "key": key, "rows_marked": done}
