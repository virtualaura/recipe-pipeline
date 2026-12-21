"""Drop a site after 50 captured pages with no recipe page (INV-0423, PO 05-DEC).

Counts from `state/crawl-new.db` history, at enqueue (CURSOR-RECIPE-CAPTURE-VALIDITY-04DEC2026.md
section 13.5: a6_fetch keeps its counters in memory per process, so the count is read from the DB).

A captured page is a `urls` row the gate judged: status `fetched` or `uploaded` (kept) or
`rejected`. A site with at least `MIN_PAGES` rejected rows and no kept row gets
`domains.status = 'dropped_no_recipe'`. Nothing is deleted: its pending rows stay `pending`,
and a6_fetch skips them because it drains only `crawling` domains. `queue_s2_batch` does not
enqueue new URLs for a dropped site and never sets it back to `crawling`.

    ./venv/bin/python -m fetch.drop_no_recipe_domains            # dry run: CSV of sites that would drop
    ./venv/bin/python -m fetch.drop_no_recipe_domains --apply    # write domains.status

Report: reports/phase4/drop-no-recipe-domains.csv (one row per site that drops or would drop).
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from common.config import ROOT

CRAWL_NEW = ROOT / "state/crawl-new.db"
REPORT = ROOT / "reports/phase4/drop-no-recipe-domains.csv"
MIN_PAGES = 50
DROPPED = "dropped_no_recipe"
# Domain statuses never re-armed or re-enqueued by queue_s2_batch.
STOPPED_STATUSES = (DROPPED, "rejected")
# Only sites the crawl would still work on are dropped; done/rejected/seed-run are left alone.
ELIGIBLE = ("crawling", "paused", "queued")

FIELDS = ["ts", "domain", "status_before", "rejected", "kept", "pending", "top_reasons", "applied"]


def candidates(conn: sqlite3.Connection, min_pages: int = MIN_PAGES) -> list[dict]:
    q = f"""
      SELECT d.domain, d.status,
             SUM(u.status = 'rejected') AS rej,
             SUM(u.status IN ('fetched', 'uploaded')) AS kept,
             SUM(u.status = 'pending') AS pend
      FROM domains d JOIN urls u ON u.domain = d.domain
      WHERE d.status IN ({",".join("?" * len(ELIGIBLE))})
      GROUP BY d.domain
      HAVING rej >= ? AND kept = 0
      ORDER BY rej DESC
    """
    out = []
    for dom, st, rej, kept, pend in conn.execute(q, (*ELIGIBLE, min_pages)):
        reasons = conn.execute(
            "SELECT coalesce(last_error, ''), COUNT(*) n FROM urls "
            "WHERE domain = ? AND status = 'rejected' GROUP BY 1 ORDER BY n DESC LIMIT 3",
            (dom,),
        ).fetchall()
        out.append({
            "domain": dom, "status_before": st, "rejected": rej, "kept": kept,
            "pending": pend, "top_reasons": "; ".join(f"{r}={n}" for r, n in reasons),
        })
    return out


def drop(conn: sqlite3.Connection, min_pages: int = MIN_PAGES, apply: bool = False,
         report: Path | None = REPORT) -> list[dict]:
    rows = candidates(conn, min_pages)
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if apply:
        for r in rows:
            note = f"{DROPPED} {ts[:10]}: {r['rejected']} rejected, 0 kept (INV-0423)"
            conn.execute(
                "UPDATE domains SET status = ?, notes = coalesce(notes || ' | ', '') || ? "
                "WHERE domain = ? AND status = ?",
                (DROPPED, note, r["domain"], r["status_before"]),
            )
            conn.execute(
                "INSERT INTO events(ts, domain, kind, detail) VALUES (?, ?, ?, ?)",
                (ts, r["domain"], DROPPED, note),
            )
        conn.commit()
    if report is not None and rows:
        report.parent.mkdir(parents=True, exist_ok=True)
        new = not report.is_file()
        with report.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            if new:
                w.writeheader()
            for r in rows:
                w.writerow({"ts": ts, **r, "applied": int(apply)})
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="write domains.status")
    ap.add_argument("--min-pages", type=int, default=MIN_PAGES)
    ap.add_argument("--crawl-new", type=Path, default=CRAWL_NEW)
    ap.add_argument("--report", type=Path, default=REPORT)
    args = ap.parse_args(argv)
    uri = f"file:{args.crawl_new}" + ("" if args.apply else "?mode=ro")
    conn = sqlite3.connect(uri, uri=True, timeout=60)
    try:
        rows = drop(conn, args.min_pages, args.apply, args.report)
    finally:
        conn.close()
    verb = "dropped" if args.apply else "would drop"
    print(f"{verb} {len(rows)} sites (>= {args.min_pages} rejected, 0 kept); "
          f"pending rows on them: {sum(r['pending'] for r in rows)}; report {args.report}",
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
