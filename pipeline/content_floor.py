"""Ship 6b: the content floor on the crawl DB (CC-PIPELINE-SHIP6b-PROMPT-09DEC2026.md, PO 09-DEC).

A site is kept on the download list when state/phase4.db table `page` holds at least CONTENT_MIN_PAGES rows for it,
the bare host and the www. host counted together (40 on site.com + 20 on www.site.com = 60, kept). The same floor
as template learn (settings min_pages_template = 50).

  refresh drop-tail --dry-run|--apply [--db PATH] [--phase4 PATH] [--min-pages N]
      Plans keep/drop for every crawl `domains` row and writes DROP_TAIL_CSV (both modes). --apply then deletes,
      for each dropped site, its `urls` rows and its `domains` row from the crawl DB, whatever its status
      (rejected and closed included; PO rule 5), and logs one EV_DROP_TAIL event. Nothing else is deleted:
      phase4.db, phase5.db, GCS, mirrors and template files are not touched. A second --apply drops 0.

Refusals (FloorRefused, nothing read further, nothing deleted): phase4.db missing, its `page` table missing,
min_pages below 1, and (apply) a held <db>.pipeline.lock or <db>.refresh.lock (a live run or refresh writing).
`pipeline refresh` and `refresh status` use the same counts (refresh.due_rows: below the floor is not due).
"""
from __future__ import annotations

import contextlib
import csv
import fcntl
import json
import pathlib
import re
import sqlite3
from collections import Counter

from common import db
from pipeline import hygiene as H
from pipeline import states as S

CONTENT_MIN_PAGES = 50
DROP_TAIL_CSV = S.REPORTS / "pipeline-refresh-drop-tail.csv"
CSV_COLUMNS = ("domain", "status", "fetch_tier", "phase4_pages", "url_rows", "pending_rows", "action")
EV_DROP_TAIL = "pipeline_refresh_drop_tail"
CHUNK = 500


class FloorRefused(SystemExit):
    """The content floor could not be read or the drop could not start; the message says why."""


def _bare(d: str | None) -> str:
    return re.sub(r"^www\.", "", (d or "").lower())


def check_min_pages(min_pages) -> int:
    if min_pages is None or int(min_pages) < 1:
        raise FloorRefused(f"content floor: refused; --min-pages must be 1 or more (got {min_pages})")
    return int(min_pages)


def open_phase4(path=None) -> sqlite3.Connection:
    """Read-only phase4.db with a `page` table, else FloorRefused (never read as 'every site has 0')."""
    p = pathlib.Path(path or S.PHASE4)
    if not p.is_file():
        raise FloorRefused(f"content floor: refused; {p} not found, so no site's page count is known")
    conn = H.ro(p)
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='page'").fetchone() is None:
        conn.close()
        raise FloorRefused(f"content floor: refused; {p} has no `page` table, so no site's page count is known")
    return conn


def phase4_page_count(phase4_conn, domain: str) -> int:
    """phase4.db page rows for the site: domain IN (bare, 'www.'+bare)."""
    b = _bare(domain)
    return int(phase4_conn.execute("SELECT COUNT(*) FROM page WHERE domain IN (?,?)", (b, "www." + b)).fetchone()[0])


class PageCounts(dict):
    """Bare host -> phase4.db page rows (bare + www. summed). A host with no row counts 0."""

    def pages(self, domain: str) -> int:
        return self.get(_bare(domain), 0)


def load_page_counts(phase4_path=None) -> PageCounts:
    """One GROUP BY over phase4.db page (indexed on domain)."""
    with contextlib.closing(open_phase4(phase4_path)) as c:
        out = PageCounts()
        for d, n in c.execute("SELECT domain, COUNT(*) FROM page GROUP BY domain"):
            b = _bare(d)
            out[b] = out.get(b, 0) + int(n)
    return out


def keep_domains(crawl_conn, phase4_path=None, min_pages: int = CONTENT_MIN_PAGES, counts=None) -> set[str]:
    """Crawl `domains` rows meeting the floor."""
    min_pages = check_min_pages(min_pages)
    counts = load_page_counts(phase4_path) if counts is None else counts
    return {d for (d,) in crawl_conn.execute("SELECT domain FROM domains") if counts.pages(d) >= min_pages}


# --- drop-tail ---------------------------------------------------------------------------------------

def plan(crawl_conn, counts: PageCounts, min_pages: int = CONTENT_MIN_PAGES) -> list[dict]:
    """Every crawl `domains` row with its page count, url rows, pending rows and keep/drop; richest first."""
    min_pages = check_min_pages(min_pages)
    urls = {d: (int(n), int(p or 0)) for d, n, p in crawl_conn.execute(
        "SELECT domain, COUNT(*), SUM(status='pending') FROM urls GROUP BY domain")}
    rows = []
    for d, status, tier in crawl_conn.execute("SELECT domain, status, fetch_tier FROM domains"):
        pages = counts.pages(d)
        n, p = urls.get(d, (0, 0))
        rows.append({"domain": d, "status": status, "fetch_tier": tier, "phase4_pages": pages, "url_rows": n,
                     "pending_rows": p, "action": "keep" if pages >= min_pages else "drop"})
    rows.sort(key=lambda r: (-r["phase4_pages"], r["domain"]))
    return rows


def summary(rows: list[dict]) -> Counter:
    n = Counter()
    for r in rows:
        n[r["action"]] += 1
        if r["action"] == "drop":
            n["drop urls"] += r["url_rows"]
            n["drop pending"] += r["pending_rows"]
    return n


def describe(n: Counter, *, applied: bool, min_pages: int) -> str:
    verb = "deleted" if applied else "would be deleted"
    return (f"drop-tail {'apply' if applied else 'dry-run'} (floor {min_pages} phase4 pages, bare + www.): "
            f"keep {n['keep']:,} · drop {n['drop']:,} · urls {verb} {n['drop urls']:,} · "
            f"pending among drops {n['drop pending']:,}")


def write_csv(rows: list[dict], path=None) -> pathlib.Path:
    p = pathlib.Path(path or DROP_TAIL_CSV)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return p


@contextlib.contextmanager
def writers_idle(db_path):
    """Hold <db>.pipeline.lock and <db>.refresh.lock for the delete; FloorRefused when either is held."""
    held = []
    try:
        for suffix in ("pipeline.lock", "refresh.lock"):
            path = pathlib.Path(f"{db_path}.{suffix}")
            fh = path.open("w")
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                fh.close()
                raise FloorRefused(f"drop-tail: refused; {path} is held (a pipeline run or refresh is writing); "
                                   f"nothing deleted")
            held.append(fh)
        yield
    finally:
        for fh in held:
            fcntl.flock(fh, fcntl.LOCK_UN)
            fh.close()


def delete_domains(crawl_conn, domains: list[str]) -> Counter:
    """urls rows, then the domains row, for each site; one transaction."""
    n = Counter()
    try:
        for i in range(0, len(domains), CHUNK):
            part = domains[i:i + CHUNK]
            marks = ",".join("?" * len(part))
            n["urls"] += crawl_conn.execute(f"DELETE FROM urls WHERE domain IN ({marks})", part).rowcount
            n["domains"] += crawl_conn.execute(f"DELETE FROM domains WHERE domain IN ({marks})", part).rowcount
        crawl_conn.commit()
    except BaseException:
        crawl_conn.rollback()
        raise
    return n


def drop_tail(db_path, *, apply: bool, phase4_path=None, min_pages: int = CONTENT_MIN_PAGES, csv_path=None,
              log=print) -> dict:
    """Plan, write the CSV, and with apply delete the drops. Returns the summary counts."""
    min_pages = check_min_pages(min_pages)
    counts = load_page_counts(phase4_path)
    lock = writers_idle(db_path) if apply else contextlib.nullcontext()
    with lock:
        conn = db.connect(db_path)
        try:
            rows = plan(conn, counts, min_pages)
            n = summary(rows)
            if apply:
                drops = [r["domain"] for r in rows if r["action"] == "drop"]
                done = delete_domains(conn, drops)
                db.log_event(conn, EV_DROP_TAIL, None, json.dumps({
                    "min_pages": min_pages, "keep": n["keep"], "drop": n["drop"], "domains_deleted": done["domains"],
                    "urls_deleted": done["urls"], "pending_among_drops": n["drop pending"]}))
                conn.commit()
                n["drop urls"], n["drop"] = done["urls"], done["domains"]
        finally:
            conn.close()
    p = write_csv(rows, csv_path)
    log(describe(n, applied=apply, min_pages=min_pages))
    log(f"  csv: {p} ({len(rows):,} rows, richest first)" + ("" if apply else "; dry-run: crawl DB unchanged"))
    return {"keep": n["keep"], "drop": n["drop"], "urls": n["drop urls"], "pending": n["drop pending"],
            "csv": str(p)}
