"""Ship 6: `python -m pipeline refresh …`, the URL-supply lane (site freshness, sitemap refresh). PO 09-DEC.

A third lane beside `pipeline run` (capture) and `pipeline templates`. It reads the sitemaps of due sites, queues
addresses not held anywhere as `pending` in the crawl DB, and keeps four freshness columns on `domains`. It
downloads no page: `pipeline run` (plain pass, then the headless and PO steps) takes the pending rows.

  refresh --hours H [--db PATH] [--domain D ...] [--workers N] [--dry-run]
      Check due sites until H hours have passed. --dry-run fetches the sitemaps (network) and counts, writes nothing.
  refresh status [--db PATH]
      Counts only; no network, no write.
  refresh migrate-done --dry-run|--apply [--db PATH]
      Adds the freshness columns and moves every `done` site to `crawling` (fetch_tier kept).

Columns on `domains` (added by ensure_columns, idempotent; existing rows get the defaults):
  last_checked_at     ISO UTC; set when a sitemap check of the site finishes, whatever it found (PO rule 4)
  last_new_recipe_at  ISO UTC; set only by confirm_new_recipes (below), never by a check (PO rule 5)
  check_every_days    the check ladder LADDER = 1, 2, 5, 7, 10, 14 days; START_DAYS 7
  activity            'active' (checked every check_every_days) or 'dormant' (every DORMANT_DAYS = 90 days)

`done` is retired (PO rule 1). The old writers (crawl/engine.py, crawl/run_batch.py, fetch/import_collection.py)
now leave a site with zero pending URLs on `crawling`; `common.db.set_domain_status` refuses 'done'.

Content floor (Ship 6b, PO 09-DEC; pipeline/content_floor.py): a site with fewer than CONTENT_MIN_PAGES (50)
phase4.db page rows (bare + www. host summed) is never due ("not due: below content floor"). The counts are read
once per refresh start; a missing phase4.db or `page` table refuses the start. Due sites run richest first:
(-phase4 pages, last_checked_at or '' (never checked first), domain).

Due (due_rows): status not in NOT_DUE; at or above the content floor; activity 'active' and last_checked_at null or older than check_every_days,
or 'dormant' and null or older than 90 days; the host not in state/legacy-hygiene.db legacy_domain (dead hosts).
NOT_DUE: closed, rejected (PO-set); dropped_no_recipe, dropped_tld, dropped_brand; queued, enumerating (the first crawl has not run yet);
done (run migrate-done first). browser, needs_po, needs_headless, paused, seed-run and crawling sites are due;
their status is never changed by a check.

One check (check_one + record):
  1. Sitemaps: robots.txt `Sitemap:` lines on the host and www. host, else /sitemap_index.xml and /sitemap.xml; child
     sitemaps followed, same host only (fetch/seed_sitemap.py sitemap_start, collect_locs, http_fetch: 1 s between
     requests, gzip unpacked). The site's status is not set to `seed-run`.
  2. Each <loc> is kept when (keep_reason): it canonicalizes; its host is the site or www.site; its path is not a
     static file (seed_sitemap.STATIC_SUFFIXES) and not the home page; crawl.canonicalize.skip finds no reason
     (with config.yaml domain_rules); and it is under the site's discovery.db evidence.recipe_path_prefixes when
     those exist, unless they would drop a hyphenated one-folder post (crawl.a5_enumerate, the first-crawl scope).
  3. A kept loc is known (skipped) when its url_hash is in the crawl DB urls, or its url_key is in phase4.db page or
     pages-new.db pages for the site, or in legacy-hygiene.db do_not_chase_url. Otherwise it is inserted as
     `pending`, discovered_via TAG_FIRST on the site's first check (last_checked_at null: the partial-crawl
     backlog, PO rule 6) and TAG on later checks.
  4. last_checked_at = now; the ladder moves (after_check). With new pending rows, a `crawling` site stays
     `crawling`; no other status is touched (the plain pass already takes crawling safari sites).

Ladder (PO rules 2, 3; after_check, confirm_new_recipes):
  - A check after which no scan-confirmed new recipe has landed since the previous check (last_new_recipe_at null
    or not later than the previous last_checked_at) moves check_every_days one step up. At 14 such a check sets
    activity 'dormant'. A dormant site stays at 14 and is checked every 90 days.
  - Queued addresses alone never shorten the ladder or set last_new_recipe_at.
  - confirm_new_recipes (called after every register run, pipeline/register.py): a site with a TAG url (never
    TAG_FIRST) that is `uploaded`, has a phase4.db page row with markup in RECIPE_MARKUP, and was fetched after
    last_new_recipe_at gets last_new_recipe_at = now, activity 'active', and check_every_days one step down
    (dormant sites too: 14 -> 10). Once per site per register run.

Wall clock: --hours H is required. At the deadline, or on the first SIGINT/SIGTERM, no new site starts; a site
whose walk is in flight is abandoned at its next sitemap request and nothing is written for it (last_checked_at
not set). Workers get crawl.a6_fetch.HARD_STOP_GRACE_S (60 s); a second signal stops at once.
Writes run on the main thread only, one commit per site; workers fetch only. A lock file <db>.refresh.lock refuses
a second refresh on the same database. Log: stdout and reports/phase4/pipeline-refresh.log.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import pathlib
import re
import signal
import sqlite3
import threading
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from common import db
from common.config import ROOT, load as load_config
from crawl.canonicalize import canonicalize, skip, url_hash
from fetch import seed_sitemap as SM
from pipeline import content_floor as CF
from pipeline import crawl_scope as CS
from pipeline import hygiene as H
from pipeline import states as S

TAG = "refresh:sitemap"                 # an address new at a later check: may confirm a new recipe
TAG_FIRST = "refresh:sitemap:first"     # found on a site's first check: backlog, never shortens the ladder
LADDER = (1, 2, 5, 7, 10, 14)
START_DAYS = 7
DORMANT_DAYS = 90
CONTENT_MIN_PAGES = CF.CONTENT_MIN_PAGES     # Ship 6b: phase4.db page rows needed to be due
ACTIVE, DORMANT = "active", "dormant"
CLOSED = "closed"
NOT_DUE = (CLOSED, "rejected", "dropped_no_recipe", "dropped_tld", "dropped_brand",
           "queued", "enumerating", "done")
RECIPE_MARKUP = ("jsonld", "microdata", "plugin-only")      # phase4.db page.markup with recipe markup
COLUMNS = (("last_checked_at", "TEXT"), ("last_new_recipe_at", "TEXT"),
           ("check_every_days", f"INTEGER NOT NULL DEFAULT {START_DAYS}"),
           ("activity", f"TEXT NOT NULL DEFAULT '{ACTIVE}'"))
PAGES_NEW = ROOT / "state/pages-new.db"
DISCOVERY = ROOT / "state/discovery.db"
LOG = S.REPORTS / "pipeline-refresh.log"
WORKERS = 8
COMMIT_EVERY = 1000

EV_CHECK = "pipeline_refresh_check"
EV_MIGRATE_DONE = "pipeline_refresh_migrate_done"
EV_CONFIRM = "pipeline_refresh_confirm"


def _bare(d: str | None) -> str:
    return re.sub(r"^www\.", "", (d or "").lower())


class Abandoned(Exception):
    """The wall clock or a signal stopped a site's walk; nothing is written for it."""


class RefreshRefused(SystemExit):
    """`pipeline refresh` did not start; the message says why."""


# --- schema and done -> crawling ---------------------------------------------------------------------

def has_columns(conn) -> bool:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(domains)")}
    return all(c in cols for c, _ in COLUMNS)


def ensure_columns(conn) -> list[str]:
    """Add the missing freshness columns; fill nulls with the defaults. Returns the columns added."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(domains)")}
    added = []
    for name, decl in COLUMNS:
        if name not in cols:
            conn.execute(f"ALTER TABLE domains ADD COLUMN {name} {decl}")
            added.append(name)
    conn.execute(f"UPDATE domains SET check_every_days={START_DAYS} WHERE check_every_days IS NULL")
    conn.execute(f"UPDATE domains SET activity='{ACTIVE}' WHERE activity IS NULL")
    conn.commit()
    return added


def done_rows(conn) -> list[dict]:
    return [{"domain": r[0], "fetch_tier": r[1], "pending": int(r[2] or 0)} for r in conn.execute(
        "SELECT d.domain, d.fetch_tier, (SELECT COUNT(*) FROM urls u WHERE u.domain = d.domain "
        "AND u.status = 'pending') FROM domains d WHERE d.status = 'done' ORDER BY d.domain")]


def migrate_done(conn) -> list[dict]:
    """Columns added, then every `done` site -> `crawling`, activity active, check_every_days 7; fetch_tier kept.
    With or without pending URLs the target is `crawling`: the plain pass takes the pending ones, refresh visits
    the idle ones when due. One event per site."""
    ensure_columns(conn)
    moved = []
    for r in done_rows(conn):
        if S.move(conn, r["domain"], frm="done", to=S.CRAWLING, event=EV_MIGRATE_DONE,
                  detail=f"done retired (Ship 6); {r['pending']} pending; fetch_tier {r['fetch_tier']} kept"):
            conn.execute(f"UPDATE domains SET activity='{ACTIVE}', check_every_days={START_DAYS} WHERE domain=?",
                         (r["domain"],))
            moved.append(r)
    conn.commit()
    return moved


# --- ladder ------------------------------------------------------------------------------------------

def step_up(days: int) -> int:
    return next((d for d in LADDER if d > days), LADDER[-1])


def step_down(days: int) -> int:
    return next((d for d in reversed(LADDER) if d < days), LADDER[0])


def after_check(row: dict) -> tuple[int, str]:
    """(check_every_days, activity) after a finished check. `row` holds the values before the check."""
    every, activity = int(row["check_every_days"] or START_DAYS), row["activity"] or ACTIVE
    prev, new_recipe = row["last_checked_at"], row["last_new_recipe_at"]
    if new_recipe and (prev is None or new_recipe > prev):
        return every, activity              # a confirmed new recipe since the last check: confirm already moved it
    if activity == DORMANT:
        return every, DORMANT
    if every >= LADDER[-1]:
        return LADDER[-1], DORMANT
    return step_up(every), ACTIVE


# --- who is due --------------------------------------------------------------------------------------

def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat(timespec="seconds")


def _select(conn) -> str:
    if has_columns(conn):
        return "SELECT domain, status, fetch_tier, last_checked_at, last_new_recipe_at, check_every_days, activity"
    return (f"SELECT domain, status, fetch_tier, NULL AS last_checked_at, NULL AS last_new_recipe_at, "
            f"{START_DAYS} AS check_every_days, '{ACTIVE}' AS activity")


def is_due(row, now: datetime) -> bool:
    if row["status"] in NOT_DUE:
        return False
    if not row["last_checked_at"]:
        return True
    days = DORMANT_DAYS if row["activity"] == DORMANT else int(row["check_every_days"] or START_DAYS)
    try:
        last = datetime.fromisoformat(row["last_checked_at"])
    except ValueError:
        return True
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    return now - last >= timedelta(days=days)


def legacy_dead_hosts(path=None) -> set[str]:
    p = pathlib.Path(path or H.HYGIENE)
    if not p.is_file():
        return set()
    with contextlib.closing(H.ro(p)) as c:
        return {_bare(d) for (d,) in c.execute("SELECT domain FROM legacy_domain")}


def due_rows(conn, now: datetime, *, only=None, dead_hosts=frozenset(), counts=None,
             min_pages: int = CONTENT_MIN_PAGES) -> tuple[list[dict], Counter]:
    """Due sites, richest first (phase4 pages descending, then never checked / oldest check, then domain), and
    counts of the sites not due by reason. `counts` (content_floor.PageCounts) applies the floor; None skips it."""
    n = Counter()
    out = []
    sql = _select(conn) + " FROM domains"
    args = ()
    if only:
        sql += f" WHERE domain IN ({','.join('?' * len(only))})"
        args = tuple(only)
    for r in conn.execute(sql, args):
        row = dict(zip(("domain", "status", "fetch_tier", "last_checked_at", "last_new_recipe_at",
                        "check_every_days", "activity"), tuple(r)))
        row["phase4_pages"] = counts.pages(row["domain"]) if counts is not None else 0
        if row["status"] in NOT_DUE:
            n[f"not due: status {row['status']}"] += 1
        elif CS.blocked_domain(row["domain"]):
            n["not due: crawl scope"] += 1
        elif counts is not None and row["phase4_pages"] < min_pages:
            n["not due: below content floor"] += 1
        elif _bare(row["domain"]) in dead_hosts:
            n["not due: legacy dead host"] += 1
        elif not is_due(row, now):
            n[f"not due yet: {row['activity']}"] += 1
        else:
            n[f"due: {row['activity']}"] += 1
            out.append(row)
    out.sort(key=lambda r: (-r["phase4_pages"], r["last_checked_at"] or "", r["domain"]))
    return out, n


def status_counts(conn, now: datetime | None = None, dead_hosts=None, counts=None,
                  min_pages: int = CONTENT_MIN_PAGES) -> Counter:
    """`counts` None reads phase4.db (content_floor.load_page_counts; refuses when it is missing)."""
    now = now or datetime.now(timezone.utc)
    counts = CF.load_page_counts() if counts is None else counts
    _, n = due_rows(conn, now, dead_hosts=legacy_dead_hosts() if dead_hosts is None else dead_hosts,
                    counts=counts, min_pages=min_pages)
    if has_columns(conn):
        n["never checked"] = conn.execute(
            "SELECT COUNT(*) FROM domains WHERE last_checked_at IS NULL").fetchone()[0]
    else:
        n["freshness columns"] = 0          # printed as "missing: run refresh migrate-done --apply"
    return n


def describe_status(n: Counter) -> str:
    parts = [f"below content floor {n['not due: below content floor']:,}",
             f"due now (active) {n['due: active']:,}", f"due dormant {n['due: dormant']:,}",
             f"closed skipped {n['not due: status closed']:,}", f"rejected skipped {n['not due: status rejected']:,}",
             f"still done {n['not due: status done']:,}"]
    if "never checked" in n:
        parts.append(f"never checked {n['never checked']:,}")
    parts.append(f"not due yet {n['not due yet: active'] + n['not due yet: dormant']:,}")
    if "freshness columns" in n:
        parts.append("freshness columns missing (refresh migrate-done --apply)")
    return "refresh status: " + " · ".join(parts)


# --- which locs are kept and which are new -----------------------------------------------------------

def _rules(cfg=None) -> dict:
    cfg = cfg if cfg is not None else load_config()
    return {d: [re.compile(p) for p in v] for d, v in (cfg.get("domain_rules") or {}).items()}


def site_prefixes(domain: str, path=None) -> list[str]:
    """discovery.db evidence.recipe_path_prefixes for the site (the first-crawl scope), [] when none."""
    p = pathlib.Path(path or DISCOVERY)
    if not p.is_file():
        return []
    with contextlib.closing(H.ro(p)) as c:
        try:
            r = c.execute("SELECT recipe_path_prefixes FROM evidence WHERE domain=?", (domain,)).fetchone()
        except sqlite3.Error:
            return []
    try:
        return list(json.loads(r[0])) if r and r[0] else []
    except (TypeError, ValueError):
        return []


def keep_reason(raw: str, domain: str, extra=None) -> tuple[str | None, str | None]:
    """(canonical URL, None) when the loc is kept, else (canonical or None, drop reason)."""
    try:
        c = canonicalize(raw)
    except ValueError:
        return None, "invalid_url"
    if not SM.same_site(c, domain):
        return c, "other_host"
    if not CS.allowed_url(domain, c):
        return c, "crawl_scope"
    path = urlsplit(c).path
    if path.lower().endswith(SM.STATIC_SUFFIXES):
        return c, "static_suffix"
    if path.strip("/") == "":
        return c, "home_page"
    reason = skip(c, extra)
    return c, (f"skip:{reason}" if reason else None)


def scope(canon: list[str], prefixes: list[str]) -> tuple[list[str], int]:
    """Locs under the prefixes (crawl.a5_enumerate rule), and the count dropped. Prefixes that would drop a
    hyphenated one-folder post are not applied (a5 clears them the same way)."""
    from crawl.a5_enumerate import prefixes_block_hyphenated_posts, under_prefixes
    if not prefixes or prefixes_block_hyphenated_posts(prefixes, canon):
        return canon, 0
    kept = [c for c in canon if under_prefixes(c, prefixes)]
    return kept, len(canon) - len(kept)


class Known:
    """Read-only lookups of the addresses already held: phase4.db page, pages-new.db pages (per site, by url_key),
    legacy-hygiene.db do_not_chase_url (per address). Missing files are skipped."""

    def __init__(self, phase4=None, pages_new=None, hygiene=None):
        self.conns = {}
        for name, path in (("phase4", phase4 or S.PHASE4), ("pages-new", pages_new or PAGES_NEW),
                           ("hygiene", hygiene or H.HYGIENE)):
            if pathlib.Path(path).is_file():
                self.conns[name] = H.ro(path)

    def site_keys(self, domain: str) -> set[str]:
        hosts = (_bare(domain), "www." + _bare(domain))
        out = set()
        for name, sql in (("phase4", "SELECT url FROM page WHERE domain IN (?,?)"),
                          ("pages-new", "SELECT url FROM pages WHERE domain IN (?,?)")):
            c = self.conns.get(name)
            if c is not None:
                out |= {H.url_key(u) for (u,) in c.execute(sql, hosts)}
        return out

    def do_not_chase(self, key: str) -> bool:
        c = self.conns.get("hygiene")
        return c is not None and c.execute("SELECT 1 FROM do_not_chase_url WHERE url_key=? LIMIT 1",
                                           (key,)).fetchone() is not None

    def close(self):
        for c in self.conns.values():
            c.close()


# --- one check ---------------------------------------------------------------------------------------

def check_one(domain: str, fetch, stop) -> tuple[list[str], list[str]]:
    """Walk the site's sitemaps (network only). Raises Abandoned when `stop()` turns true mid-walk."""
    def guarded(url):
        if stop():
            raise Abandoned(domain)
        return fetch(url)
    return SM.collect_locs(SM.sitemap_start(domain, guarded), domain, guarded)


def record(conn, row: dict, locs: list[str], errors: list[str], known: Known, *, now: str, dry_run: bool,
           rules=None, prefixes_fn=site_prefixes) -> Counter:
    """Write one finished check: new pending rows, last_checked_at, ladder. With dry_run, count only."""
    domain = row["domain"]
    first = row["last_checked_at"] is None
    tag = TAG_FIRST if first else TAG
    n = Counter(locs=len(locs))
    kept = []
    for raw in dict.fromkeys(locs):
        c, reason = keep_reason(raw, domain, (rules or {}).get(domain))
        if reason:
            n[f"drop {reason}"] += 1
        else:
            kept.append((raw, c))
    canon, dropped = scope([c for _, c in kept], prefixes_fn(domain))
    n["drop outside recipe_path_prefixes"] += dropped
    inscope = set(canon)
    held = known.site_keys(domain)
    added = 0
    ceiling = CS.site_ceiling(domain)
    pending_now = conn.execute(
        "SELECT COUNT(*) FROM urls WHERE domain=? AND status='pending'", (domain,)).fetchone()[0]
    room = max(0, ceiling - int(pending_now or 0))
    ceiling_hit = False
    for raw, c in kept:
        if c not in inscope:
            continue
        if not CS.allowed_url(domain, c):
            n["drop crawl_scope"] += 1
            continue
        key = H.url_key(c)
        h = url_hash(c)
        if key in held:
            n["known phase4/pages-new"] += 1
            continue
        if conn.execute("SELECT 1 FROM urls WHERE url_hash=?", (h,)).fetchone():
            n["known crawl db"] += 1
            continue
        if known.do_not_chase(key):
            n["do_not_chase"] += 1
            continue
        if added >= room:
            ceiling_hit = True
            n["drop frontier_ceiling"] += 1
            continue
        held.add(key)
        added += 1
        if not dry_run:
            conn.execute("INSERT OR IGNORE INTO urls (url_hash, domain, url, canonical_url, discovered_via, status)"
                         " VALUES (?,?,?,?,?, 'pending')", (h, domain, raw, c, tag))
            if added % COMMIT_EVERY == 0:
                conn.commit()
    n["queued"] = added
    if ceiling_hit:
        n["frontier_ceiling_hit"] = 1
    every, activity = after_check(row)
    if not dry_run:
        conn.execute("UPDATE domains SET last_checked_at=?, check_every_days=?, activity=? WHERE domain=?",
                     (now, every, activity, domain))
        if ceiling_hit:
            note = (f"frontier_ceiling_hit: queued {added} at ceiling {ceiling} — PAUSED for PO review")
            conn.execute(
                "UPDATE domains SET status='paused', notes=coalesce(notes || ' | ', '') || ? "
                "WHERE domain=? AND status NOT IN ('rejected', 'closed', 'dropped_no_recipe', "
                "'dropped_tld', 'dropped_brand')",
                (note, domain))
            db.log_event(conn, "frontier_ceiling_hit", domain,
                         f"added={added} ceiling={ceiling} pending_before={pending_now}")
        db.log_event(conn, EV_CHECK, domain, json.dumps({
            "tag": tag, "locs": len(locs), "queued": added, "every": every, "activity": activity,
            "status": row["status"], "errors": errors[:5]}))
        conn.commit()
    n["every"], n["activity"] = every, activity
    return n


# --- confirm hook (register) -------------------------------------------------------------------------

def confirm_new_recipes(conn, phase4_path=None, *, now: str | None = None) -> list[str]:
    """After a page scan: sites with a TAG url (not TAG_FIRST) uploaded, scanned with recipe markup and fetched
    after last_new_recipe_at -> last_new_recipe_at now, active, one ladder step down. Returns those sites.
    A no-op when the freshness columns or phase4.db are absent."""
    phase4_path = pathlib.Path(phase4_path or S.PHASE4)
    if not has_columns(conn) or not phase4_path.is_file():
        return []
    if conn.execute("SELECT 1 FROM urls WHERE discovered_via=? AND status='uploaded' LIMIT 1", (TAG,)).fetchone() \
            is None:
        return []
    rows = conn.execute(
        "SELECT u.domain, u.url, u.fetched_at, d.check_every_days, d.last_new_recipe_at FROM urls u "
        "JOIN domains d ON d.domain = u.domain WHERE u.discovered_via=? AND u.status='uploaded' "
        "AND u.fetched_at > COALESCE(d.last_new_recipe_at, '')", (TAG,)).fetchall()
    if not rows:
        return []
    marks = ",".join("?" * len(RECIPE_MARKUP))
    hit: dict[str, int] = {}
    with contextlib.closing(H.ro(phase4_path)) as p4:
        for dom, url, _, every, _ in rows:
            if dom in hit:
                continue
            if p4.execute(f"SELECT 1 FROM page WHERE url=? AND markup IN ({marks}) LIMIT 1",
                          (url, *RECIPE_MARKUP)).fetchone():
                hit[dom] = int(every or START_DAYS)
    now = now or db.utcnow()
    for dom, every in sorted(hit.items()):
        new_every = step_down(every)
        conn.execute("UPDATE domains SET last_new_recipe_at=?, activity=?, check_every_days=? WHERE domain=?",
                     (now, ACTIVE, new_every, dom))
        db.log_event(conn, EV_CONFIRM, dom, f"scan-confirmed new recipe; check_every_days {every} -> {new_every}")
    conn.commit()
    return sorted(hit)


# --- the lane ----------------------------------------------------------------------------------------

class Log:
    def __init__(self, path):
        self.path = path

    def __call__(self, msg: str) -> None:
        line = f"{db.utcnow()} {msg}"
        print(line, flush=True)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


@contextlib.contextmanager
def refresh_lock(db_path):
    path = pathlib.Path(f"{db_path}.refresh.lock")
    fh = path.open("w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.close()
        raise RefreshRefused(f"pipeline refresh: not started; another refresh holds {path}")
    try:
        yield
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


def live_fetch_factory():
    """One httpx client per worker thread, seed_sitemap's headers and 1 s request spacing."""
    import httpx
    local = threading.local()

    def fetch(url):
        if not hasattr(local, "fn"):
            local.fn = SM.http_fetch(httpx.Client(headers=SM.HEADERS, timeout=30.0, follow_redirects=True))
        return local.fn(url)
    return fetch


def grace_s() -> float:
    from crawl import a6_fetch
    return float(a6_fetch.HARD_STOP_GRACE_S)


def run(db_path, *, hours: float, dry_run: bool = False, only=None, workers: int = WORKERS, fetch=None,
        known=None, rules=None, prefixes_fn=site_prefixes, dead_hosts=None, log=None,
        clock=time.monotonic, signals: bool = True, grace=None, phase4=None,
        min_pages: int = CONTENT_MIN_PAGES, page_counts=None) -> dict:
    """Check due sites until `hours` pass. Returns totals. `fetch` (tests) replaces the live sitemap fetch.
    `page_counts` (tests) replaces the phase4.db read of the content floor."""
    log = log or Log(LOG)
    if not hours or hours <= 0:
        raise RefreshRefused("pipeline refresh: not started; --hours must be above 0")
    try:
        min_pages = CF.check_min_pages(min_pages)
        counts = CF.load_page_counts(phase4) if page_counts is None else page_counts
    except CF.FloorRefused as e:
        raise RefreshRefused(f"pipeline refresh: not started; {e}")
    deadline = clock() + hours * 3600
    stop_reason = {}

    def stop() -> bool:
        if not stop_reason and clock() >= deadline:
            stop_reason["why"] = f"--hours {hours:g} reached"
        return bool(stop_reason)

    old = {}
    if signals:
        def on_signal(signum, _frame):
            if stop_reason.get("signal"):
                raise KeyboardInterrupt
            stop_reason.setdefault("why", f"{signal.Signals(signum).name} received")
            stop_reason["signal"] = True
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(ValueError):
                old[sig] = signal.signal(sig, on_signal)

    conn = db.connect(db_path)
    own_known = known is None
    known = known or Known()
    rules = _rules() if rules is None else rules
    fetch = fetch or live_fetch_factory()
    totals = Counter()
    try:
        if not dry_run:
            added = ensure_columns(conn)
            if added:
                log(f"refresh: added columns {', '.join(added)}")
        rows, n = due_rows(conn, datetime.now(timezone.utc), only=only,
                           dead_hosts=legacy_dead_hosts() if dead_hosts is None else dead_hosts,
                           counts=counts, min_pages=min_pages)
        log(f"refresh {'dry-run (fetches sitemaps, writes nothing)' if dry_run else 'apply'} on {db_path}: "
            f"{len(rows):,} due (floor {min_pages} phase4 pages, richest first), --hours {hours:g}, {workers} worker(s); "
            + ", ".join(f"{k} {v:,}" for k, v in sorted(n.items())))
        todo = list(rows)
        pool = ThreadPoolExecutor(max_workers=max(1, workers))
        inflight = {}
        grace_end = None
        try:
            while todo or inflight:
                while todo and len(inflight) < max(1, workers) and not stop():
                    row = todo.pop(0)
                    inflight[pool.submit(check_one, row["domain"], fetch, stop)] = row
                if not inflight:
                    break
                done_f, _ = wait(list(inflight), timeout=1.0, return_when=FIRST_COMPLETED)
                for f in done_f:
                    row = inflight.pop(f)
                    try:
                        locs, errors = f.result()
                    except Abandoned:
                        totals["abandoned"] += 1
                        log(f"refresh {row['domain']}: abandoned ({stop_reason.get('why')}); nothing written")
                        continue
                    except Exception as e:          # one site's failure does not end the lane
                        totals["site errors"] += 1
                        log(f"refresh {row['domain']}: error {type(e).__name__}: {e}; nothing written")
                        continue
                    c = record(conn, row, locs, errors, known, now=db.utcnow(), dry_run=dry_run, rules=rules,
                               prefixes_fn=prefixes_fn)
                    totals["checked"] += 1
                    totals["queued"] += c["queued"]
                    totals["locs"] += c["locs"]
                    if not c["locs"]:
                        totals["no_sitemap"] += 1
                    log(f"refresh {row['domain']} ({row['status']}/{row['fetch_tier']}, "
                        f"{row['phase4_pages']:,} pages): locs {c['locs']:,}, "
                        f"queued {c['queued']:,} ({TAG_FIRST if row['last_checked_at'] is None else TAG}), "
                        f"every {c['every']} d, {c['activity']}"
                        + (f"; {errors[0]}" if not c["locs"] and errors else ""))
                if inflight and stop():
                    if grace_end is None:
                        grace_end = clock() + (grace_s() if grace is None else grace)
                    if clock() >= grace_end:
                        totals["abandoned"] += len(inflight)
                        log(f"refresh: grace over; {len(inflight)} site walk(s) unfinished; nothing written for them")
                        inflight.clear()
                        break
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        totals["not started"] = len(todo)
    finally:
        for sig, h in old.items():
            signal.signal(sig, h)
        if own_known:
            known.close()
        conn.close()
    why = stop_reason.get("why") or "no due site left"
    log(f"refresh end ({why}): checked {totals['checked']:,} · queued {totals['queued']:,} · "
        f"no_sitemap {totals['no_sitemap']:,} · abandoned {totals['abandoned']:,} · "
        f"not started {totals['not started']:,} · site errors {totals['site errors']:,}"
        + (" · dry-run: nothing written" if dry_run else ""))
    keys = ("checked", "queued", "locs", "no_sitemap", "abandoned", "not started", "site errors")
    return {**{k: totals[k] for k in keys}, "stop": why}
