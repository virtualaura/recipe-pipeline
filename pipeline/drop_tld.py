"""Ship 6c: TLD allowlist and name-pattern prune of the crawl DB (CC-PIPELINE-SHIP6c-PROMPT-09DEC2026.md).
Relevance step 1; runs on the full backlog, not gated on Ship 6b.

  refresh drop-tld --dry-run|--apply [--db PATH] [--keep-csv PATH] [--report PATH] [--phase4 PATH]

Per crawl `domains` row (host compared without a leading www.):
  1. A NAME_PATTERNS match drops the site, grandfathered or not: reason pattern:<name>.
  2. Else the last host label in TLD_KEEP (.com + European country codes; .co.uk → uk) keeps it: allowlist.
  3. Else action=keep in the grandfather CSV keeps it: grandfather-keep.
  4. Else it drops: reason tld.

PO 10-DEC: --apply soft-flags drops as domains.status=dropped_tld (notes carry the reason). Nothing is
deleted — urls and domains rows stay so a host can be restored later. Refresh / enqueue skip dropped_tld.
Both modes write the report. Refuses while a run/refresh lock is held, or if grandfather CSV / phase4 missing.
"""
from __future__ import annotations

import contextlib
import csv
import json
import pathlib
import re
from collections import Counter

from common import db
from pipeline import content_floor as CF
from pipeline import states as S

TLD_KEEP = frozenset(("com", "uk", "de", "fr", "it", "es", "nl", "be", "at", "ch", "se", "no", "dk", "fi", "pl", "ie",
                      "pt", "cz", "hu", "ro", "gr", "sk", "si", "hr", "lt", "lv", "ee", "lu", "is"))
NAME_PATTERNS = (
    ("punycode", lambda h: any(lab.startswith("xn--") for lab in h.split("."))),
    ("x-prefix", lambda h: h.startswith("x-")),
    ("biocoop-prefix", lambda h: h.startswith("biocoop-")),
    ("blog-subdomain", lambda h: h.startswith("blog.") and h.count(".") >= 2),
    ("oceanspray", lambda h: h.startswith("oceanspray.")),
    ("demo.typo3.org", lambda h: h == "demo.typo3.org"),
)
REPORT_CSV = S.REPORTS / "pipeline-refresh-drop-tld.csv"
REPORT_COLUMNS = ("domain", "phase4_pages", "reason", "action")
EV_DROP_TLD = "pipeline_refresh_drop_tld"
STATUS_DROPPED = "dropped_tld"


def _host(d: str) -> str:
    return re.sub(r"^www\.", "", (d or "").strip().lower().rstrip("."))


def pattern(domain: str) -> str | None:
    h = _host(domain)
    return next((name for name, hit in NAME_PATTERNS if hit(h)), None)


def tld_ok(domain: str) -> bool:
    return _host(domain).rsplit(".", 1)[-1] in TLD_KEEP


def grandfathered(keep_csv=None) -> set[str]:
    """Hosts with action=keep in the grandfather CSV; CF.FloorRefused when the file is missing or keeps nothing."""
    p = pathlib.Path(keep_csv or CF.DROP_TAIL_CSV)
    if not p.is_file():
        raise CF.FloorRefused(f"drop-tld: refused; grandfather CSV {p} not found (today's .net keep sites would drop)")
    with p.open(newline="", encoding="utf-8") as f:
        out = {_host(r["domain"]) for r in csv.DictReader(f) if (r.get("action") or "").strip() == "keep"}
    if not out:
        raise CF.FloorRefused(f"drop-tld: refused; grandfather CSV {p} has no action=keep row")
    return out


def decide(domain: str, grand: set[str]) -> tuple[str, str]:
    """(reason, action) for one site."""
    name = pattern(domain)
    if name:
        return f"pattern:{name}", "drop"
    if tld_ok(domain):
        return "allowlist", "keep"
    if _host(domain) in grand:
        return "grandfather-keep", "keep"
    return "tld", "drop"


def plan(crawl_conn, grand: set[str], counts) -> list[dict]:
    rows = []
    for (d,) in crawl_conn.execute("SELECT domain FROM domains"):
        reason, action = decide(d, grand)
        rows.append({"domain": d, "phase4_pages": counts.pages(d), "reason": reason, "action": action})
    rows.sort(key=lambda r: (-r["phase4_pages"], r["domain"]))
    return rows


def describe(rows: list[dict], *, applied: bool, flagged=None) -> str:
    n = Counter(r["action"] for r in rows)
    by = Counter(r["reason"] for r in rows)
    reasons = " · ".join(f"{k} {v:,}" for k, v in sorted(by.items()))
    if flagged is not None:
        tail = f" · soft-flagged {flagged:,} → {STATUS_DROPPED} (nothing deleted)"
    else:
        tail = " · dry-run: crawl DB unchanged"
    return f"drop-tld {'apply' if applied else 'dry-run'}: keep {n['keep']:,} · drop {n['drop']:,} ({reasons}){tail}"


def write_report(rows: list[dict], path=None) -> pathlib.Path:
    p = pathlib.Path(path or REPORT_CSV)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REPORT_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return p


def flag_dropped(crawl_conn, drops: list[dict]) -> int:
    """Set status=dropped_tld for drop rows not already flagged. Returns rows updated."""
    n = 0
    for r in drops:
        note = f"drop-tld {r['reason']} (soft-flag; not deleted)"
        cur = crawl_conn.execute(
            "UPDATE domains SET status=?, notes=trim(coalesce(notes,'')||' | '||?) "
            "WHERE domain=? AND status!=?",
            (STATUS_DROPPED, note, r["domain"], STATUS_DROPPED),
        )
        n += cur.rowcount
    return n


def drop_tld(db_path, *, apply: bool, keep_csv=None, report=None, phase4_path=None, log=print) -> dict:
    grand = grandfathered(keep_csv)
    counts = CF.load_page_counts(phase4_path)
    lock = CF.writers_idle(db_path) if apply else contextlib.nullcontext()
    flagged = None
    with lock:
        conn = db.connect(db_path)
        try:
            rows = plan(conn, grand, counts)
            if apply:
                drops = [r for r in rows if r["action"] == "drop"]
                flagged = flag_dropped(conn, drops)
                db.log_event(conn, EV_DROP_TLD, None, json.dumps({
                    "keep": len(rows) - len(drops), "drop": len(drops),
                    "domains_flagged": flagged, "status": STATUS_DROPPED,
                    "grandfather_csv": str(keep_csv or CF.DROP_TAIL_CSV),
                    "reasons": dict(Counter(r["reason"] for r in rows)),
                    "deleted": False}))
                conn.commit()
        finally:
            conn.close()
    p = write_report(rows, report)
    log(describe(rows, applied=apply, flagged=flagged))
    log(f"  report: {p} ({len(rows):,} rows, richest first); grandfather keep set {len(grand):,} hosts")
    n = Counter(r["action"] for r in rows)
    return {"keep": n["keep"], "drop": n["drop"], "reasons": dict(Counter(r["reason"] for r in rows)),
            "flagged": flagged or 0, "deleted": {"urls": 0, "domains": 0}, "report": str(p)}
