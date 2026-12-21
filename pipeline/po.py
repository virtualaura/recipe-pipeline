"""`pipeline po`: the sites headless Chrome could not open (`needs_po`), passed to the PO's Chrome.

Thin wrapper: the sites are handed to `fetch.challenge_sites.batch`, the 05-DEC code that runs
every opened site to the end (commit 15612a2e1). That code works on state/crawl-new.db, sets an
opened site to `browser` and downloads it through the PO's Chrome. A site the PO skips stays
`needs_po`. `fetch.challenge_sites list/batch` itself still lists only `paused` and `browser` sites.

    ./venv/bin/python -m pipeline po --list
    caffeinate -ims ./venv/bin/python -m pipeline po --sites 20      # PO at the screen; network
"""
from __future__ import annotations

import csv

from pipeline import states as S

LIST_CSV = S.REPORTS / "pipeline-needs-po.csv"
FIELDS = ["domain", "status", "pending", "kept", "rejected", "failed", "headless_test"]


def needs_po_sites(conn) -> list[dict]:
    from fetch.challenge_sites import SKIP_SITES
    rows = conn.execute("""
      SELECT d.domain, d.status,
             SUM(u.status = 'pending') AS pending,
             SUM(u.status IN ('fetched', 'uploaded')) AS kept,
             SUM(u.status = 'rejected') AS rejected,
             SUM(u.status = 'failed') AS failed
        FROM domains d JOIN urls u ON u.domain = d.domain
       WHERE d.status = ?
       GROUP BY d.domain HAVING pending > 0
       ORDER BY pending DESC, d.domain
    """, (S.NEEDS_PO,)).fetchall()
    out = []
    for r in rows:
        if r[0] in SKIP_SITES:
            continue
        ev = conn.execute(
            "SELECT detail FROM events WHERE domain=? AND kind IN (?, ?) ORDER BY ts DESC, rowid DESC LIMIT 1",
            (r[0], S.EV_HEADLESS_FAIL, S.EV_HEADLESS_CHALLENGE)).fetchone()
        out.append({"domain": r[0], "status": r[1], "pending": int(r[2] or 0), "kept": int(r[3] or 0),
                    "rejected": int(r[4] or 0), "failed": int(r[5] or 0),
                    "headless_test": ev[0] if ev else ""})
    return out


def write_list(rows: list[dict], path=None) -> None:
    path = path or LIST_CSV
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def run_batch(rows: list[dict], *, sites: int, pass_limit: int, budget_min: float | None, wait_s: float) -> None:
    from fetch import challenge_sites
    challenge_sites.batch(rows[:sites], pass_limit, budget_min, wait_s)
