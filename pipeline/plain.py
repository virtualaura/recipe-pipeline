"""Ship 5 plain download step: `pipeline run` downloads `crawling` sites on the plain tiers (T1/T2/safari).

Copies what fetch/overnight_capture_v2.py does per cycle; that file is not edited (#595 pinned, PO 06-DEC):
  - enqueue: when `needs_enqueue`, fetch.queue_s2_batch.main with the old arguments (--limit 8000, --apply,
    --hold-listing-harvest, --hold-log reports/phase4/capture-holds-v2.csv), plus --crawl-new <the run's db>;
  - download: crawl.a6_fetch.run_pass with the old gate mode (enforce), reject log, pass limit and pass budget,
    the same mid-pass top-up, domains=None (every plain site). The pass budget is cut to the hours left.
No #595 back-off: the hold log grows on every enqueue call (known cost, spec D).

`other_writers()` reads the process list (`ps`, read only) for a running fetch.overnight_capture_v2 or
fetch.capture_loop: `pipeline run` refuses to start next to them (spec G), and also when the list cannot be read
(Amendment 1 item 5).

Logs carried over from the old script (Amendment 1 item 4): one row per cycle in
reports/phase4/capture-yield-v2.csv (same columns) and the reject-shape summary lines
(top address_shape and reason values of the reject log), per cycle and at the end.
"""
from __future__ import annotations

import csv
import os
import pathlib
from collections import Counter
import re
import subprocess

from crawl.a6_fetch import HARD_STOP_GRACE_S, MAX_ATTEMPTS, PLAIN_PASS_SQL, run_pass  # noqa: F401 (HARD_STOP_GRACE_S: pipeline.run)
from crawl.recipe_gate import resolve_gate_mode
from fetch import overnight_capture_v2 as oc
from fetch import queue_s2_batch

PENDING_FLOOR = oc.PENDING_FLOOR                    # 2,000
QUEUE_LIMIT = oc.DEFAULT_QUEUE_LIMIT                # 8,000
MIN_DOMAINS_WITH_WORK = oc.MIN_DOMAINS_WITH_WORK    # 32
PASS_BUDGET_MIN = oc.PASS_BUDGET_S / 60             # 60
REJECT_CSV = oc.REJECT_CSV
HOLD_CSV = oc.HOLD_CSV
YIELD_CSV = oc.YIELD_CSV
YIELD_FIELDS = ["ts", "cycle", "pending_crawling", "domains_with_work", "uploaded", "rejected", "failed", "fetched",
                "gate_reject_rows_file", "hold_rows_file", "free_gb"]      # oc.append_yield columns

_PENDING = ("SELECT {what} FROM urls u JOIN domains d ON d.domain = u.domain "
            f"WHERE u.status = 'pending' AND {PLAIN_PASS_SQL}")


def pending_n(conn) -> int:
    """oc.pending_n on the run's connection: pending rows on plain-pass sites."""
    return int(conn.execute(_PENDING.format(what="COUNT(*)")).fetchone()[0])


def domains_with_work_n(conn) -> int:
    return int(conn.execute(_PENDING.format(what="COUNT(DISTINCT u.domain)")).fetchone()[0])


def needs_enqueue(conn, pending_floor: int = PENDING_FLOOR, queue_limit: int = QUEUE_LIMIT) -> bool:
    """oc.needs_enqueue on the run's connection (the old one opens state/crawl-new.db by its fixed path)."""
    n = pending_n(conn)
    return n < pending_floor or (n < queue_limit and domains_with_work_n(conn) < MIN_DOMAINS_WITH_WORK)


def has_work(conn) -> bool:
    """Plain pending rows a pass can take (a6_fetch takes only attempts < MAX_ATTEMPTS). Used by the stop rule."""
    return conn.execute(_PENDING.format(what="1") + " AND u.attempts < ? LIMIT 1", (MAX_ATTEMPTS,)).fetchone() \
        is not None


def enqueue_args(db_path, limit: int = QUEUE_LIMIT, hold_log=HOLD_CSV) -> list[str]:
    return ["--limit", str(limit), "--apply", "--hold-listing-harvest", "--hold-log", str(hold_log),
            "--crawl-new", str(db_path)]


def enqueue(db_path, limit: int = QUEUE_LIMIT, *, runner=None) -> None:
    """oc.enqueue with the run's database named. `runner` replaces queue_s2_batch.main in tests."""
    rc = (runner or queue_s2_batch.main)(enqueue_args(db_path, limit))
    if rc != 0:
        raise RuntimeError(f"queue_s2_batch exited {rc}")


async def download(db_path, *, pass_limit: int, budget_s: float, reject_log=REJECT_CSV, top_up=None,
                   run_pass_fn=None, conn=None) -> int:
    """One plain pass, as oc.fetch_pass. Returns the URLs the pass handled (sum of run_pass stats).
    `conn` (Ship 5c): the run's writing connection, passed to run_pass so the pass writes on it."""
    gate, gate_dry = resolve_gate_mode(no_gate=False, gate_dry_run=False, gate_enforce=True)
    kw = {} if conn is None else {"conn": conn}
    stats = await (run_pass_fn or run_pass)(
        str(db_path), pass_limit, top_up=top_up, domains=None, gate=gate, gate_dry_run=gate_dry,
        budget_s=budget_s, reject_log=reject_log, drop_listing_keeps=False, **kw)
    return sum((stats or {}).values())


def refill(conn, db_path, *, queue_limit: int = QUEUE_LIMIT, pending_floor: int = PENDING_FLOOR,
           runner=None, log=print):
    """The mid-pass top-up of oc.fetch_pass, for run_pass(top_up=...)."""
    async def top_up() -> int:
        if not needs_enqueue(conn, pending_floor, queue_limit):
            return 0
        log(f"plain: mid-pass enqueue up to {queue_limit} (hold listing_harvest)")
        enqueue(db_path, queue_limit, runner=runner)   # Ship 5c: on the loop thread, so no run write overlaps it
        return queue_limit
    return top_up


# --- Amendment 1 item 4: the old script's logs ------------------------------------------------------

def url_counts(conn) -> dict[str, int]:
    """oc.counts on the run's connection."""
    return {str(k): int(v) for k, v in conn.execute("SELECT status, COUNT(*) FROM urls GROUP BY status")}


def append_yield(path, conn, cycle: int, c0: dict, c1: dict, *, reject_log=REJECT_CSV, hold_log=HOLD_CSV,
                 free_gb: float = 0.0) -> None:
    """oc.append_yield: one row per cycle, deltas of urls statuses over the cycle."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=YIELD_FIELDS)
        if new:
            w.writeheader()
        w.writerow({"ts": oc.utc(), "cycle": cycle, "pending_crawling": pending_n(conn),
                    "domains_with_work": domains_with_work_n(conn),
                    **{k: c1.get(k, 0) - c0.get(k, 0) for k in ("uploaded", "rejected", "failed", "fetched")},
                    "gate_reject_rows_file": oc._csv_rows(pathlib.Path(reject_log)),
                    "hold_rows_file": oc._csv_rows(pathlib.Path(hold_log)), "free_gb": f"{free_gb:.1f}"})


def reject_shapes(path, limit: int = 25) -> list[str]:
    """oc.summarize_reject_shapes, returned as lines for the run's log (the old one writes the old log file)."""
    path = pathlib.Path(path)
    if not path.is_file():
        return []
    shapes: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            shapes[row.get("address_shape") or "(blank)"] += 1
            reasons[row.get("reason") or "(blank)"] += 1
    return ["reject shapes (top): " + ", ".join(f"{k}={n}" for k, n in shapes.most_common(limit)),
            "reject reasons: " + ", ".join(f"{k}={n}" for k, n in reasons.most_common(15))]


# --- spec G: no second writer ------------------------------------------------------------------------

OTHER_WRITER = re.compile(r"(-m\s+fetch\.(overnight_capture_v2|capture_loop)\b)"
                          r"|(python\S*\s+(\S*/)?fetch/(overnight_capture_v2|capture_loop)\.py\b)")


class ProcessListUnreadable(RuntimeError):
    """`ps` could not be run or failed (seen in a sandbox: PermissionError)."""


def process_lines() -> list[str]:
    try:
        out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.SubprocessError) as e:
        raise ProcessListUnreadable(f"ps: {type(e).__name__}: {e}") from e
    return out.splitlines()


def other_writers(lines=None) -> list[str]:
    """Process lines running fetch.overnight_capture_v2 or fetch.capture_loop, this process excluded."""
    me = str(os.getpid())
    found = []
    for line in (process_lines() if lines is None else lines):
        pid, _, cmd = line.strip().partition(" ")
        if pid != me and OTHER_WRITER.search(cmd):
            found.append(line.strip())
    return found
