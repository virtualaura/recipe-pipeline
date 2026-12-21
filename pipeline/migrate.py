"""One-off and start-of-run move: challenge-paused sites -> `needs_headless`.

For each `paused` site, the latest pause event decides (ties broken by insert order):
  auto_pause_challenge_rate -> needs_headless (the headless Chrome test takes it)
  auto_pause_throttled      -> stays paused (the cooldown step is not in Ship 1)
  backpressure_pause        -> stays paused (crawl/a7_upload.py resumes it)
  no pause event            -> stays paused
Idempotent: a site already moved is no longer `paused`. Counts come from the database at run time.

    ./venv/bin/python -m pipeline migrate --db state/crawl-new.db --dry-run
    ./venv/bin/python -m pipeline migrate --db state/crawl-new.db --apply
"""
from __future__ import annotations

from collections import Counter

from pipeline import states as S

LATEST_PAUSE_SQL = f"""
SELECT d.domain,
       (SELECT e.kind FROM events e
         WHERE e.domain = d.domain AND e.kind IN ({",".join("?" * len(S.PAUSE_EVENTS))})
         ORDER BY e.ts DESC, e.rowid DESC LIMIT 1) AS last_kind,
       (SELECT COUNT(*) FROM urls u WHERE u.domain = d.domain AND u.status = 'pending') AS pending
  FROM domains d
 WHERE d.status = ?
 ORDER BY d.domain
"""


def plan(conn) -> list[dict]:
    """Every paused site with its latest pause event, its pending count and where it goes."""
    out = []
    for r in conn.execute(LATEST_PAUSE_SQL, (*S.PAUSE_EVENTS, S.PAUSED)):
        kind = r[1] or ""
        out.append({"domain": r[0], "last_pause": kind or "none", "pending": int(r[2] or 0),
                    "to": S.NEEDS_HEADLESS if kind == S.EV_CHALLENGE else S.PAUSED})
    return out


def summary(rows: list[dict]) -> Counter:
    c = Counter(r["last_pause"] for r in rows)
    c["paused_total"] = len(rows)
    c["to_needs_headless"] = sum(r["to"] == S.NEEDS_HEADLESS for r in rows)
    c["pending_to_needs_headless"] = sum(r["pending"] for r in rows if r["to"] == S.NEEDS_HEADLESS)
    return c


def apply(conn) -> list[dict]:
    """Move the challenge-last paused sites. Returns the rows moved."""
    moved = []
    for r in plan(conn):
        if r["to"] != S.NEEDS_HEADLESS:
            continue
        if S.move(conn, r["domain"], frm=S.PAUSED, to=S.NEEDS_HEADLESS, event=S.EV_MIGRATE,
                  detail=f"latest pause {r['last_pause']}; {r['pending']} pending"):
            moved.append(r)
    conn.commit()
    return moved


def describe(c: Counter) -> str:
    return (f"paused {c['paused_total']}: latest pause challenge {c[S.EV_CHALLENGE]}, "
            f"throttle {c[S.EV_THROTTLE]}, backpressure {c[S.EV_BACKPRESSURE]}, none {c['none']}; "
            f"to needs_headless {c['to_needs_headless']} ({c['pending_to_needs_headless']:,} pending URLs)")
