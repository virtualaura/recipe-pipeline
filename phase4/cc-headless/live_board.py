"""Print the pipeline board to the terminal every 5 minutes until 08:00 local.

Same counts as po_pipeline_dashboard.py. Read-only. One pass can take a few
minutes because it counts pages the same way the board does.

    ./venv/bin/python phase4/cc-headless/live_board.py
    ./venv/bin/python phase4/cc-headless/live_board.py --once
"""
from __future__ import annotations

import argparse
import copy
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import po_pipeline_dashboard as dash
from remeasure_loop import busy, due, load_state

ROOT = dash.ROOT


def chg(now, prev) -> str:
    if prev is None or now is None:
        return "—"
    return f"{now - prev:+,}"


def num(v) -> str:
    if v is None:
        return "—"
    return f"{v:,}"


def stop_at(hour: int = 8, now: datetime | None = None) -> datetime:
    now = now or datetime.now()
    stop = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if stop <= now:
        stop += timedelta(days=1)
    return stop


def moved_5m() -> tuple[int, int]:
    """Pages saved or given up in the last 5 minutes, by fetched_at."""
    path = ROOT / "state/crawl-new.db"
    if not path.exists():
        return 0, 0
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(timespec="seconds")
    c = dash.ro(path)
    saved, failed = c.execute(
        "SELECT "
        "SUM(status IN ('fetched', 'uploaded')), "
        "SUM(status = 'failed') "
        "FROM urls WHERE fetched_at >= ?",
        (cutoff,),
    ).fetchone()
    return int(saved or 0), int(failed or 0)


def next_domain() -> str:
    """Largest new-page site the ready-list refresh would run, skipping one already running."""
    ranked = [t for t in due(copy.deepcopy(load_state())) if not busy(t[0])]
    if not ranked:
        return "none"
    domain, _total, new = ranked[0]
    return f"{domain}:{new} new"


def working_now() -> str:
    """Template work directory touched in the last 30 minutes, with its saved page count."""
    now = dash.templating_now()
    if not now["active"]:
        return "none"
    domain = now["active"][0].split(" ", 1)[0]
    path = ROOT / "state/phase4.db"
    pages = 0
    if path.exists():
        c = dash.ro(path)
        pages = c.execute(
            "SELECT COUNT(*) FROM page WHERE missing=0 AND (domain=? OR domain=?)",
            (domain, "www." + domain if not domain.startswith("www.") else domain[4:]),
        ).fetchone()[0]
    return f"{domain}:{pages}"


def templated_counts() -> tuple[int, int]:
    path = ROOT / "state/cc-templates.db"
    if not path.exists():
        return 0, 0
    c = dash.ro(path)
    total = c.execute("SELECT COUNT(DISTINCT domain) FROM template_version").fetchone()[0]
    hour = c.execute(
        "SELECT COUNT(DISTINCT domain) FROM template_version WHERE created_at >= ?",
        (time.time() - 3600,),
    ).fetchone()[0]
    return int(hour or 0), int(total or 0)


def gather() -> dict:
    s2 = dash.s2_column()
    saved, failed = moved_5m()
    cats = dash.cat_counts()
    push = dash.phase5_push()
    unt = dash.untemplated_column()
    hour, total = templated_counts()
    return {
        "s2": s2["s2"],
        "saved": saved,
        "failed": failed,
        "next": next_domain(),
        "measured": cats["cat1_cat2"],
        "ready": push["passers_waiting"],
        "pushed": push["pushed"],
        "untemplated": unt["n_ready"],
        "working": working_now(),
        "templated_hour": hour,
        "templated": total,
    }


def render(row: dict, prev: dict | None) -> str:
    prev = prev or {}
    clock = datetime.now().strftime("%H:%M")
    line1 = (
        f"{clock}  S2 {num(row['s2'])}"
        f" | 5m saved {num(row['saved'])} / failed {num(row['failed'])}"
        f" | next {row['next']}"
        f" | Cat1+Cat2 {num(row['measured'])} ({chg(row['measured'], prev.get('measured'))})"
        f" | ready {num(row['ready'])} ({chg(row['ready'], prev.get('ready'))})"
        f" | pushed {num(row['pushed'])} ({chg(row['pushed'], prev.get('pushed'))})"
    )
    line2 = (
        f"{clock}  untemplated {num(row['untemplated'])}"
        f" | working {row['working']}"
        f" | templated 1h {num(row['templated_hour'])}"
        f" | templated {num(row['templated'])}"
    )
    return line1 + "\n" + line2


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--interval", type=int, default=300, help="seconds between prints")
    ap.add_argument("--until-hour", type=int, default=8, help="local hour to stop")
    ap.add_argument("--hours", type=float, default=None, help="stop after this many hours instead")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args(argv)
    if args.hours is not None:
        stop = datetime.now() + timedelta(hours=args.hours)
    else:
        stop = stop_at(args.until_hour)
    print(f"live board every {args.interval}s until {stop.strftime('%Y-%m-%d %H:%M')}", flush=True)
    prev = None
    while True:
        if datetime.now() >= stop:
            print("live board end", flush=True)
            return 0
        t0 = time.monotonic()
        try:
            row = gather()
        except (sqlite3.Error, OSError) as e:
            print(f"{datetime.now().strftime('%H:%M')}  board read failed: {e}", flush=True)
        else:
            print(render(row, prev), flush=True)
            prev = row
        if args.once:
            return 0
        time.sleep(max(0, args.interval - (time.monotonic() - t0)))


if __name__ == "__main__":
    raise SystemExit(main())
