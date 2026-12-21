"""Ship ready recipes to Supabase in batches until the waiting pile is empty (B61; B66 22-OCT).

PO owns the rule and the credentials once. This loop ships without a PO keystroke
per batch. "Waiting" is `push_supabase.ready`, the same test `pick` uses (P5-Def-33).
A rejected recipe goes to `push_dead` and the loop continues (P5-Def-30). It stops
when psql fails, or when every row of a batch is rejected (a schema break; no numeric
cap, `RECIPE-PIPELINE-FLOW-22OCT2026.md` §10). A batch of only `skipped` rows is
progress: those URLs are now in `pushed`.

Credentials: ``SUPABASE_DB_URL``, or ``supabase link`` + ``SUPABASE_DB_PASSWORD``.

    nohup ./venv/bin/python -m phase5.push_loop --limit 20000 \\
      >> reports/phase5/push-loop.nohup 2>&1 &
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

from phase5 import push_supabase
from phase5.common import ROOT
from phase5.loader import OUT

REPORT = ROOT / "reports/phase5" / "push-loop.nohup"


def waiting_count(target: str, path=None) -> int:
    db = sqlite3.connect(f"file:{path or OUT}?mode=ro", uri=True)
    by, _ = push_supabase.ready(db, target)
    return sum(len(v) for v in by.values())


def after_batch(summary: dict) -> str | None:
    """Reason to stop after a finished batch, or None to go on."""
    outcomes = summary.get("outcomes") or {}
    batch = int(summary.get("batch") or 0)
    rejected = int(outcomes.get("rejected") or 0)
    if batch == 0:
        return "push_loop: stop — batch was empty while recipes were waiting"
    if rejected == batch:
        return f"push_loop: stop — every row of the batch rejected ({rejected}); see the push-*/summary.json"
    return None


def ship(limit: int, url_env: str) -> str | None:
    """One batch. Reason to stop, or None."""
    print(f"push_loop: starting batch limit={limit}", flush=True)
    try:
        out, summary = push_supabase.main(limit, push_supabase.every_domain(), url_env)
    except push_supabase.PsqlFailed as e:
        return f"push_loop: stop — {e}"
    rejected = int((summary.get("outcomes") or {}).get("rejected") or 0)
    if rejected:
        print(f"push_loop: {rejected} rejected into push_dead ({out.name})", flush=True)
    return after_batch(summary)


def main(limit: int, url_env: str, sleep_s: int) -> None:
    target = push_supabase.target_of(push_supabase.connection(url_env)[0])
    while True:
        waiting = waiting_count(target)
        print(f"push_loop: waiting_for_push={waiting}", flush=True)
        if waiting <= 0:
            print("push_loop: pile empty — done", flush=True)
            return
        stop = ship(limit, url_env)
        if stop:
            sys.exit(stop)
        if sleep_s > 0:
            time.sleep(sleep_s)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--limit", type=int, default=20000, help="recipes per batch (default 20000)")
    a.add_argument("--url-env", default="SUPABASE_DB_URL")
    a.add_argument("--sleep", type=int, default=2, help="seconds between batches")
    x = a.parse_args()
    Path(REPORT).parent.mkdir(parents=True, exist_ok=True)
    main(x.limit, x.url_env, x.sleep)
