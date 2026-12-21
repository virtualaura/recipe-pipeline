"""Bot-check sites: the PO opens the door in a normal Google Chrome, then that Chrome downloads.

Sites that a6_fetch paused for bot checks (`auto_pause_challenge_rate`: over half of the last
200 answers were HTTP 403/401/429) hold most of the pending URLs in `state/crawl-new.db`.

Why a normal Chrome: callmepmc.com (05-DEC) asked for the Cloudflare check again and again in any
Chrome that Playwright starts, and passed once in a Chrome started the normal way. Cookies copied to
a headless browser were refused (HTTP 403). So one normal Chrome (own profile,
secrets/cdp-chrome-profile, debugging port 9333) is started per batch and does both steps.

`batch --sites 20`:
  Step 1 (PO at the screen): each site opens as a tab in that Chrome, through Chrome's own tab
         list, with no automation attached (with it attached, Cloudflare repeated its check). The
         PO passes the check or logs in if one shows. The tab moves on by itself once the title is
         the site's page and not a check page (checked every 2 s), or on Enter. s + Enter skips the site, q + Enter stops opening and goes to step 2.
         An opened site gets `domains.status = 'browser'`: the standard run and the overnight
         re-arm leave it alone; enqueue does not set it back to `crawling`.
  Step 2 (unattended): the window is minimized and the same Chrome downloads every opened site's
         pending URLs in background tabs, up to 10 at a time, until every opened site has no pending
         URL left (PO 05-DEC: capture ALL of a site; `--budget-min N` sets a time limit), through
         the same recipe gate and reject log as the standard run. Kept pages become `fetched`; the
         standard run's upload step uploads them. Chrome closes at the end.

Sites in SKIP_SITES are never offered (PO 05-DEC: spinneys.com, a shop catalogue answering 403).

    ./venv/bin/python -m fetch.challenge_sites list
    caffeinate -ims ./venv/bin/python -m fetch.challenge_sites batch --sites 20   # network: PO run
    ./venv/bin/python -m fetch.challenge_sites batch --domain callmepmc.com      # one site

Per-site results: reports/phase4/challenge-sites-runs.csv. Site list: reports/phase4/challenge-sites.csv.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import os
import select
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from common import db
from common.config import ROOT

CRAWL_NEW = ROOT / "state/crawl-new.db"
LIST_CSV = ROOT / "reports/phase4/challenge-sites.csv"
RUNS_CSV = ROOT / "reports/phase4/challenge-sites-runs.csv"
REJECT_CSV = ROOT / "reports/phase4/capture-rejects-v2.csv"
PROFILE = ROOT / os.environ.get("CHALLENGE_CHROME_PROFILE", "secrets/cdp-chrome-profile")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = int(os.environ.get("CHALLENGE_CDP_PORT", "9333"))   # a second batch needs its own port + profile
CDP_URL = f"http://127.0.0.1:{PORT}"
BROWSER = "browser"
SKIP_SITES = {"spinneys.com"}   # PO 05-DEC

LIST_FIELDS = ["domain", "status", "pending", "kept", "rejected", "failed",
               "pause_events", "last_pause", "last_pause_detail"]
RUN_FIELDS = ["ts", "domain", "answer", "fetched", "uploaded", "rejected", "failed",
              "pending_left", "status_after", "minutes"]
RECIPE_MARKERS = ('"recipeIngredient"', "wprm-recipe", "tasty-recipe", "mv-create-ingredients",
                  '"@type":"Recipe"', '"@type": "Recipe"')


def utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def looks_like_recipe(html: str) -> bool:
    return any(m in html for m in RECIPE_MARKERS)


def sites(conn) -> list[dict]:
    rows = conn.execute("""
      SELECT d.domain, d.status,
             SUM(u.status = 'pending') AS pending,
             SUM(u.status IN ('fetched', 'uploaded')) AS kept,
             SUM(u.status = 'rejected') AS rejected,
             SUM(u.status = 'failed') AS failed
      FROM domains d JOIN urls u ON u.domain = d.domain
      WHERE d.status IN ('paused', 'needs_po', ?)   -- needs_po added 06-DEC (PO): one command for the manual review
      GROUP BY d.domain HAVING pending > 0
      ORDER BY pending DESC
    """, (BROWSER,)).fetchall()
    out = []
    for r in rows:
        if r["domain"] in SKIP_SITES:
            continue
        ev = conn.execute(
            "SELECT COUNT(*), MAX(ts) FROM events WHERE domain = ? AND kind = 'auto_pause_challenge_rate'",
            (r["domain"],)).fetchone()
        last = conn.execute(
            "SELECT detail FROM events WHERE domain = ? AND kind = 'auto_pause_challenge_rate' "
            "ORDER BY ts DESC LIMIT 1", (r["domain"],)).fetchone()
        out.append({**dict(r), "pause_events": ev[0], "last_pause": ev[1] or "",
                    "last_pause_detail": (last[0] if last else "")[:120]})
    return out


def write_list(rows: list[dict]) -> None:
    LIST_CSV.parent.mkdir(parents=True, exist_ok=True)
    with LIST_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LIST_FIELDS)
        w.writeheader()
        w.writerows(rows)


def counts(conn, domain: str) -> dict:
    r = conn.execute("""
      SELECT SUM(status='fetched') f, SUM(status='uploaded') u, SUM(status='rejected') r,
             SUM(status='failed') x, SUM(status='pending') p
      FROM urls WHERE domain = ?""", (domain,)).fetchone()
    st = conn.execute("SELECT status FROM domains WHERE domain = ?", (domain,)).fetchone()
    return {"fetched": r["f"] or 0, "uploaded": r["u"] or 0, "rejected": r["r"] or 0,
            "failed": r["x"] or 0, "pending": r["p"] or 0, "status": st["status"] if st else ""}


def start_chrome() -> subprocess.Popen:
    PROFILE.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [CHROME, f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFILE}",
         "--no-first-run", "--no-default-browser-check", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=1).read()
            return proc
        except Exception:
            time.sleep(0.5)
    proc.terminate()
    raise RuntimeError("Chrome did not open its debugging port")


CHECK_TITLES = ("just a moment", "attention required", "access denied", "verify", "verifying",
                "security check", "checking your browser", "please wait", "one moment", "ddos",
                "captcha", "are you a robot", "human")


def _cdp_json(path: str, method: str = "GET"):
    import json
    req = urllib.request.Request(f"{CDP_URL}/json/{path}", method=method)
    with urllib.request.urlopen(req, timeout=5) as r:
        body = r.read().decode()
    try:
        return json.loads(body)
    except ValueError:
        return body


def tab_state(tab_id: str) -> tuple[str, str]:
    for t in _cdp_json("list"):
        if t.get("id") == tab_id:
            return t.get("title", ""), t.get("url", "")
    return "", ""


def passed_check(title: str, url: str, domain: str) -> bool:
    t = title.strip().lower()
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    return bool(t) and host.endswith(domain) and not any(w in t for w in CHECK_TITLES) \
        and not t.removeprefix("www.").startswith(host)


def wait_for_po(tab_id: str, domain: str, wait_s: float) -> str:
    """Poll the tab's title every 2 s through Chrome's own tab list (no automation attached).
    Passes once the title is the site's page, not a check page, twice in a row.
    Enter = ok now, s = skip, q = quit."""
    tty = sys.stdin.isatty()
    end = time.monotonic() + wait_s
    seen = 0
    while time.monotonic() < end:
        try:
            title, url = tab_state(tab_id)
        except Exception:
            title, url = "", ""
        seen = seen + 1 if passed_check(title, url, domain) else 0
        if seen >= 2:
            print(f"  page showing: {title[:80]!r}", flush=True)
            return "ok"
        if tty and select.select([sys.stdin], [], [], 2)[0]:
            ans = sys.stdin.readline().strip().lower()
            return {"s": "skip", "q": "quit"}.get(ans, "ok")
        if not tty:
            time.sleep(2)
    print(f"  no page after {wait_s:g} s; skipping", flush=True)
    return "timeout"


def open_sites(rows: list[dict], sample: dict[str, str], wait_s: float) -> dict[str, str]:
    """Step 1: one tab per site, opened through Chrome's own tab list. No automation tool is
    attached while the PO solves: with Playwright attached, callmepmc.com's Cloudflare check
    repeated (05-DEC); attached only after the page had loaded, it passed."""
    answers: dict[str, str] = {}
    for i, r in enumerate(rows, 1):
        dom = r["domain"]
        print(f"\n[{i}/{len(rows)}] {dom}: {r['pending']:,} pending", flush=True)
        tab = _cdp_json("new?" + urllib.parse.quote(sample[dom], safe=""), method="PUT")
        tab_id = tab["id"]
        try:
            _cdp_json(f"activate/{tab_id}")
            print("  In Chrome: pass the check or log in if one shows. Moves on by itself when the "
                  "site's page shows.\n  Enter = continue now.  s + Enter = skip.  "
                  "q + Enter = stop opening, download what is open.", flush=True)
            ans = wait_for_po(tab_id, dom, wait_s)
        finally:
            try:
                _cdp_json(f"close/{tab_id}")
            except Exception:
                pass
        answers[dom] = ans
        if ans == "ok":
            conn = db.connect(CRAWL_NEW)
            try:
                conn.execute("UPDATE domains SET status = ? WHERE domain = ?", (BROWSER, dom))
                db.log_event(conn, "challenge_solved_by_po", dom, "normal Chrome (CDP)")
                conn.commit()
            finally:
                conn.close()
        if ans == "quit":
            break
    minimize_chrome()
    return answers


def minimize_chrome() -> None:
    """Step 2 runs in background tabs; keep the window out of the way."""
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            ctx = p.chromium.connect_over_cdp(CDP_URL).contexts[0]
            keep = ctx.pages[0] if ctx.pages else ctx.new_page()
            cdp = ctx.new_cdp_session(keep)
            win = cdp.send("Browser.getWindowForTarget")
            cdp.send("Browser.setWindowBounds",
                     {"windowId": win["windowId"], "bounds": {"windowState": "minimized"}})
    except Exception as e:  # noqa: BLE001 — cosmetic
        print(f"  (could not minimize Chrome: {type(e).__name__})", flush=True)


def batch(rows: list[dict], pass_limit: int, budget_min: float | None, wait_s: float) -> None:
    from crawl.a6_fetch import run_pass
    from crawl.recipe_gate import resolve_gate_mode

    conn = db.connect(CRAWL_NEW)
    try:
        before = {r["domain"]: counts(conn, r["domain"]) for r in rows}
        sample = {r["domain"]: conn.execute(
            "SELECT url FROM urls WHERE domain = ? AND status = 'pending' LIMIT 1",
            (r["domain"],)).fetchone()["url"] for r in rows}
    finally:
        conn.close()

    chrome = start_chrome()
    t0 = datetime.now(timezone.utc)
    answers: dict[str, str] = {}
    try:
        print(f"\nSTEP 1 of 2: opening {len(rows)} sites ({sum(r['pending'] for r in rows):,} pending) "
              "as tabs in one Chrome window.", flush=True)
        answers = open_sites(rows, sample, wait_s)
        opened = [d for d, a in answers.items() if a == "ok"]
        if not opened:
            print("no site opened; nothing to download", flush=True)
            return
        print(f"\nSTEP 2 of 2: downloading {len(opened)} sites in background tabs of that Chrome "
              f"(window minimized), " + (f"up to {budget_min:g} min" if budget_min else "until every opened site is done")
              + ". You can leave; Ctrl-C stops.", flush=True)
        t0 = datetime.now(timezone.utc)
        gate, gate_dry = resolve_gate_mode(no_gate=False, gate_dry_run=False, gate_enforce=True)
        asyncio.run(run_pass(
            str(CRAWL_NEW), pass_limit, domains=opened, gate=gate, gate_dry_run=gate_dry,
            cdp_url=CDP_URL, budget_s=(budget_min * 60 if budget_min else None), reject_log=REJECT_CSV,
        ))
    finally:
        chrome.terminate()
        report(before, answers, t0)


def report(before: dict, answers: dict, t0: datetime) -> None:
    mins = round((datetime.now(timezone.utc) - t0).total_seconds() / 60, 1)
    conn = db.connect(CRAWL_NEW)
    try:
        after = {d: counts(conn, d) for d in before}
    finally:
        conn.close()
    RUNS_CSV.parent.mkdir(parents=True, exist_ok=True)
    new = not RUNS_CSV.is_file()
    tot = {"kept": 0, "rejected": 0, "failed": 0, "left": 0}
    print(f"\nRESULT ({mins} min of downloading). Per-site rows in {RUNS_CSV}", flush=True)
    with RUNS_CSV.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RUN_FIELDS)
        if new:
            w.writeheader()
        for d, b in before.items():
            a = after[d]
            res = {"ts": utc(), "domain": d, "answer": answers.get(d, "not reached"),
                   "fetched": a["fetched"] - b["fetched"] + a["uploaded"] - b["uploaded"],
                   "uploaded": a["uploaded"] - b["uploaded"],
                   "rejected": a["rejected"] - b["rejected"],
                   "failed": a["failed"] - b["failed"],
                   "pending_left": a["pending"], "status_after": a["status"], "minutes": mins}
            w.writerow(res)
            tot["kept"] += res["fetched"]; tot["rejected"] += res["rejected"]
            tot["failed"] += res["failed"]; tot["left"] += res["pending_left"]
            note = "  <- blocked again" if a["status"] == "paused" and res["answer"] == "ok" else ""
            print(f"  {d:<38} {res['answer']:<11} downloaded {res['fetched']:>5}  "
                  f"not recipe {res['rejected']:>4}  failed {res['failed']:>4}  "
                  f"still to download {res['pending_left']:>6,}{note}", flush=True)
    print(f"  TOTAL downloaded {tot['kept']:,}, not recipe {tot['rejected']:,}, "
          f"failed {tot['failed']:,}, still to download {tot['left']:,}", flush=True)
    print("Downloaded pages are uploaded by the next normal capture run. "
          "Run batch again for the next sites (sites with pages left come first).", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sp = sub.add_parser("batch")
    sp.add_argument("--sites", type=int, default=20)
    sp.add_argument("--domain", action="append", default=None, help="only these sites (repeatable)")
    sp.add_argument("--pass-limit", type=int, default=100)
    sp.add_argument("--budget-min", type=float, default=None,
                    help="optional time limit in minutes; default: run until the opened sites have no pending URL")
    sp.add_argument("--wait-s", type=float, default=300,
                    help="seconds to wait for a recipe page in step 1 before skipping the site")
    args = ap.parse_args(argv)

    conn = db.connect(CRAWL_NEW)
    try:
        rows = sites(conn)
    finally:
        conn.close()
    write_list(rows)
    print(f"{len(rows)} sites for manual review (paused, needs_po, browser) with pending URLs, {sum(r['pending'] for r in rows):,} pending; "
          f"list {LIST_CSV}", flush=True)
    if args.cmd == "list":
        for r in rows[:20]:
            print(f"  {r['domain']:<40} {r['pending']:>7,} pending  kept {r['kept'] or 0:>6,}  "
                  f"status {r['status']}", flush=True)
        return 0
    if args.domain:
        want = {d.lower().removeprefix("www.") for d in args.domain}
        rows = [r for r in rows if r["domain"] in want]
    batch(rows[:args.sites], args.pass_limit, args.budget_min, args.wait_s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
