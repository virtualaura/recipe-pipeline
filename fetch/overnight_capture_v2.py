"""Overnight capture v2 — pure B hold + reject/hold shape logs + yield CSV.

PO 04-DEC capture-validity: do not build shape filter C; hold every
`listing_harvest%` row at enqueue (pure B). Log gate rejects and enqueue holds
with `address_shape` so overnight waste can be grouped.

Does **not** resume challenge-paused domains unless you pass
`--resume-paused-non-harvest` (own write go). Without that, only hosts already
`crawling` (or newly inserted and not paused) are fetched.

    # Dry enqueue check (no writes except optional hold log path create):
    ./venv/bin/python -m fetch.overnight_capture_v2 --hours 0 --dry-enqueue 5000

    # Overnight (network + DB writes — PO run):
    nohup ./venv/bin/python -m fetch.overnight_capture_v2 --hours 10 \\
      --resume-paused-non-harvest 40 \\
      > reports/phase4/overnight-capture-v2.nohup 2>&1 &

    # Same run, log followed in this terminal (Ctrl-C stops the run):
    fetch/run-overnight-capture-v2.sh --hours 10 --resume-paused-non-harvest 40

Logs:
  reports/phase4/overnight-capture-v2.log
  reports/phase4/capture-yield-v2.csv
  reports/phase4/capture-rejects-v2.csv     # gate refuses + address_shape
  reports/phase4/capture-holds-v2.csv       # B holds at enqueue + address_shape
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common import db
from common.config import ROOT, load as load_config
from crawl.a6_fetch import PLAIN_PASS_SQL, run_pass
from crawl.a7_upload import _close_backend, _tick, validate_mirror_root
from crawl.recipe_gate import resolve_gate_mode
from fetch import queue_s2_batch
from fetch.upload_new import build as build_uploader

CRAWL_NEW = ROOT / "state/crawl-new.db"
PAGES_NEW = ROOT / "state/pages-new.db"
LOG = ROOT / "reports/phase4/overnight-capture-v2.log"
YIELD_CSV = ROOT / "reports/phase4/capture-yield-v2.csv"
REJECT_CSV = ROOT / "reports/phase4/capture-rejects-v2.csv"
HOLD_CSV = ROOT / "reports/phase4/capture-holds-v2.csv"

PENDING_FLOOR = 2000
MIN_DOMAINS_WITH_WORK = 32
DEFAULT_QUEUE_LIMIT = 8000
CONSECUTIVE_FAIL_STOP = 5
CENSUS_EVERY = 3
PASS_BUDGET_S = 3600
MIN_FREE_GB = 15


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    line = f"{utc()} {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def free_disk_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / (1024 ** 3)


def counts() -> dict[str, int]:
    conn = db.connect(CRAWL_NEW)
    try:
        return {str(k): int(v) for k, v in conn.execute(
            "SELECT status, COUNT(*) FROM urls GROUP BY status")}
    finally:
        conn.close()


def pending_n() -> int:
    conn = db.connect(CRAWL_NEW)
    try:
        return int(conn.execute(
            "SELECT COUNT(*) FROM urls u JOIN domains d ON d.domain = u.domain "
            f"WHERE u.status = 'pending' AND {PLAIN_PASS_SQL}"
        ).fetchone()[0])
    finally:
        conn.close()


def domains_with_work_n() -> int:
    conn = db.connect(CRAWL_NEW)
    try:
        return int(conn.execute(
            "SELECT COUNT(DISTINCT u.domain) FROM urls u JOIN domains d ON d.domain = u.domain "
            f"WHERE u.status = 'pending' AND {PLAIN_PASS_SQL}"
        ).fetchone()[0])
    finally:
        conn.close()


def needs_enqueue(pending_floor: int, queue_limit: int) -> bool:
    n = pending_n()
    return n < pending_floor or (
        n < queue_limit and domains_with_work_n() < MIN_DOMAINS_WITH_WORK)


def ensure_yield_header() -> None:
    YIELD_CSV.parent.mkdir(parents=True, exist_ok=True)
    if YIELD_CSV.is_file():
        return
    with YIELD_CSV.open("w", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=[
            "ts", "cycle", "pending_crawling", "domains_with_work",
            "uploaded", "rejected", "failed", "fetched",
            "gate_reject_rows_file", "hold_rows_file", "free_gb",
        ]).writeheader()


def append_yield(cycle: int, c0: dict[str, int], c1: dict[str, int]) -> None:
    ensure_yield_header()
    with YIELD_CSV.open("a", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=[
            "ts", "cycle", "pending_crawling", "domains_with_work",
            "uploaded", "rejected", "failed", "fetched",
            "gate_reject_rows_file", "hold_rows_file", "free_gb",
        ]).writerow({
            "ts": utc(),
            "cycle": cycle,
            "pending_crawling": pending_n(),
            "domains_with_work": domains_with_work_n(),
            "uploaded": c1.get("uploaded", 0) - c0.get("uploaded", 0),
            "rejected": c1.get("rejected", 0) - c0.get("rejected", 0),
            "failed": c1.get("failed", 0) - c0.get("failed", 0),
            "fetched": c1.get("fetched", 0) - c0.get("fetched", 0),
            "gate_reject_rows_file": _csv_rows(REJECT_CSV),
            "hold_rows_file": _csv_rows(HOLD_CSV),
            "free_gb": f"{free_disk_gb(ROOT):.1f}",
        })


def _csv_rows(path: Path) -> int:
    if not path.is_file():
        return 0
    with path.open(encoding="utf-8") as fh:
        return max(0, sum(1 for _ in fh) - 1)


def enqueue(limit: int) -> None:
    rc = queue_s2_batch.main([
        "--limit", str(limit),
        "--apply",
        "--hold-listing-harvest",
        "--hold-log", str(HOLD_CSV),
    ])
    if rc != 0:
        raise RuntimeError(f"queue_s2_batch exited {rc}")


def resume_paused_non_harvest(max_domains: int) -> int:
    """Set paused → crawling for hosts whose pending URLs are mostly not harvest.

    Own PO go required to pass --resume-paused-non-harvest. Skips seed-run.
    """
    if max_domains <= 0:
        return 0
    conn = db.connect(CRAWL_NEW)
    pages = db.connect(PAGES_NEW)
    try:
        paused = [r[0] for r in conn.execute(
            "SELECT domain FROM domains WHERE status = 'paused' ORDER BY domain"
        )]
        armed = 0
        for dom in paused:
            if armed >= max_domains:
                break
            urls = [u for (u,) in conn.execute(
                "SELECT url FROM urls WHERE domain = ? AND status = 'pending' LIMIT 50",
                (dom,),
            )]
            if not urls:
                continue
            harvest = 0
            other = 0
            for u in urls:
                rr = pages.execute(
                    "SELECT route_reason FROM pages WHERE url = ?", (u,)
                ).fetchone()
                reason = (rr[0] if rr else "") or ""
                if reason.startswith("listing_harvest"):
                    harvest += 1
                else:
                    other += 1
            if other == 0 and harvest > 0:
                continue  # only harvest pending — leave paused under pure B
            conn.execute(
                "UPDATE domains SET status = 'crawling' WHERE domain = ?", (dom,))
            db.log_event(conn, "overnight_v2_resume_non_harvest", dom,
                         f"pending_sample other={other} harvest={harvest}")
            log(f"resume paused→crawling {dom} (sample other={other} harvest={harvest})")
            armed += 1
        conn.commit()
        return armed
    finally:
        conn.close()
        pages.close()


def summarize_reject_shapes(limit: int = 25) -> None:
    """Print top address_shape values from the reject log (understanding waste)."""
    if not REJECT_CSV.is_file():
        return
    from collections import Counter
    shapes: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    with REJECT_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            shapes[row.get("address_shape") or "(blank)"] += 1
            reasons[row.get("reason") or "(blank)"] += 1
    log("reject shapes (top): " + ", ".join(
        f"{s}={n}" for s, n in shapes.most_common(limit)))
    log("reject reasons: " + ", ".join(
        f"{s}={n}" for s, n in reasons.most_common(15)))


def fetch_pass(pass_limit: int, queue_limit: int, pending_floor: int,
               budget_s: float, top_up: bool, drop_listings: bool) -> None:
    gate, gate_dry = resolve_gate_mode(no_gate=False, gate_dry_run=False, gate_enforce=True)

    async def refill() -> int:
        if not needs_enqueue(pending_floor, queue_limit):
            return 0
        log(f"mid-pass enqueue up to {queue_limit} (hold listing_harvest)")
        await asyncio.to_thread(enqueue, queue_limit)
        return queue_limit

    asyncio.run(run_pass(
        str(CRAWL_NEW),
        pass_limit,
        top_up=refill if top_up else None,
        domains=None,
        gate=gate,
        gate_dry_run=gate_dry,
        budget_s=budget_s,
        reject_log=REJECT_CSV,
        drop_listing_keeps=drop_listings,
    ))


def upload_drain() -> dict:
    reason = validate_mirror_root(load_config())
    if reason:
        raise RuntimeError(f"upload refused: {reason}")
    conn = db.init_crawl(str(CRAWL_NEW))
    up = build_uploader(conn)
    totals = {"uploaded": 0, "failed": 0}
    locked = 0
    try:
        while True:
            s = _tick(up)
            if s.get("locked"):
                locked += 1
                if locked >= 30:
                    raise RuntimeError("crawl-new.db locked 30 times during upload")
                time.sleep(10)
                continue
            locked = 0
            totals["uploaded"] += int(s.get("uploaded") or 0)
            totals["failed"] += int(s.get("failed") or 0)
            if not s.get("uploaded") and not s.get("failed"):
                break
    finally:
        _close_backend(up.backend)
        conn.close()
    return totals


def census() -> None:
    cmd = [sys.executable, "-m", "phase4.markup_census", "--add-new"]
    log("census: " + " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def dry_enqueue(limit: int) -> int:
    """Selection only with hold log; no crawl-new writes."""
    rc = queue_s2_batch.main([
        "--limit", str(limit),
        "--hold-listing-harvest",
        "--hold-log", str(HOLD_CSV),
    ])
    return rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hours", type=float, default=10)
    ap.add_argument("--queue-limit", type=int, default=DEFAULT_QUEUE_LIMIT)
    ap.add_argument("--pending-floor", type=int, default=PENDING_FLOOR)
    ap.add_argument("--pass-limit", type=int, default=100)
    ap.add_argument("--pass-budget-min", type=float, default=PASS_BUDGET_S / 60)
    ap.add_argument("--min-free-gb", type=float, default=MIN_FREE_GB)
    ap.add_argument("--no-enqueue", action="store_true")
    ap.add_argument("--drop-listing-keeps", action="store_true",
                    help="do not stage pages kept only on recipe_links (needs PO confirm of 4-OCT)")
    ap.add_argument("--resume-paused-non-harvest", type=int, default=0, metavar="N",
                    help="arm up to N paused domains whose pending is not harvest-only (write go)")
    ap.add_argument("--dry-enqueue", type=int, default=0, metavar="N",
                    help="only run pure-B selection + hold log; exit")
    args = ap.parse_args(argv)

    if args.dry_enqueue:
        log(f"dry-enqueue limit={args.dry_enqueue} hold_log={HOLD_CSV}")
        return dry_enqueue(args.dry_enqueue)

    ensure_yield_header()
    deadline = time.monotonic() + args.hours * 3600
    fails = 0
    cycle = 0
    log(f"overnight_capture_v2 start hours={args.hours} queue_limit={args.queue_limit} "
        f"hold=listing_harvest reject_log={REJECT_CSV} hold_log={HOLD_CSV} "
        f"drop_listings={args.drop_listing_keeps} "
        f"resume_paused_non_harvest={args.resume_paused_non_harvest}")

    if args.resume_paused_non_harvest:
        n = resume_paused_non_harvest(args.resume_paused_non_harvest)
        log(f"armed {n} paused domains → crawling")

    while time.monotonic() < deadline:
        cycle += 1
        free = free_disk_gb(ROOT)
        if free < args.min_free_gb:
            log(f"STOP: free disk {free:.1f} GB < {args.min_free_gb}")
            break
        try:
            c0 = counts()
            log(f"cycle {cycle} counts={c0} pending_crawling={pending_n()} "
                f"domains_work={domains_with_work_n()} free_gb={free:.1f}")

            if not args.no_enqueue and needs_enqueue(args.pending_floor, args.queue_limit):
                log(f"enqueue up to {args.queue_limit} (pure B)")
                enqueue(args.queue_limit)

            if pending_n() == 0 and c0.get("fetched", 0) == 0:
                if args.no_enqueue:
                    log("STOP: nothing pending/fetched and enqueue disabled")
                    break
                log("pending empty — one more enqueue")
                enqueue(args.queue_limit)
                if pending_n() == 0 and args.resume_paused_non_harvest:
                    n = resume_paused_non_harvest(args.resume_paused_non_harvest)
                    log(f"re-armed {n} paused domains → crawling")
                if pending_n() == 0:
                    log("STOP: no crawling pending after enqueue "
                        "(pass --resume-paused-non-harvest N if intentional)")
                    break

            log("download pass")
            fetch_pass(
                args.pass_limit, args.queue_limit, args.pending_floor,
                budget_s=args.pass_budget_min * 60,
                top_up=not args.no_enqueue,
                drop_listings=args.drop_listing_keeps,
            )
            summarize_reject_shapes()

            log("upload drain")
            up = upload_drain()
            log(f"upload={up}")

            if cycle % CENSUS_EVERY == 0:
                census()

            c1 = counts()
            append_yield(cycle, c0, c1)
            fails = 0
            log(f"cycle {cycle} done counts={c1}")
        except Exception as e:
            fails += 1
            log(f"ERROR cycle {cycle} fail {fails}/{CONSECUTIVE_FAIL_STOP}: {e}")
            if fails >= CONSECUTIVE_FAIL_STOP:
                log("STOP: too many consecutive errors")
                return 1
            time.sleep(60)

    try:
        census()
    except Exception as e:
        log(f"final census error (non-fatal): {e}")
    summarize_reject_shapes(40)
    log(f"overnight_capture_v2 end counts={counts()} "
        f"rejects_file={_csv_rows(REJECT_CSV)} holds_file={_csv_rows(HOLD_CSV)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
