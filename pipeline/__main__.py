"""`python -m pipeline <command>` — Ship 1, 2, 4, 5, 5b-5g and 6 commands. See pipeline/README.md."""
from __future__ import annotations

import argparse
import pathlib
import sys

from common import db
from pipeline import settings as psettings
from pipeline import states as S


def cmd_migrate(args) -> int:
    from pipeline import migrate
    conn = db.connect(args.db)
    try:
        rows = migrate.plan(conn)
        print(f"migrate {'apply' if args.apply else 'dry-run'} on {args.db}", flush=True)
        print("  " + migrate.describe(migrate.summary(rows)), flush=True)
        if not args.apply:
            print("  dry-run: nothing written", flush=True)
            return 0
        moved = migrate.apply(conn)
        print(f"  moved {len(moved)} site(s) paused -> needs_headless", flush=True)
        return 0
    finally:
        conn.close()


def cmd_po(args) -> int:
    from pipeline import po
    conn = db.connect(args.db)
    try:
        rows = po.needs_po_sites(conn)
    finally:
        conn.close()
    po.write_list(rows)
    print(f"needs_po: {len(rows)} site(s) with pending URLs, {sum(r['pending'] for r in rows):,} pending; "
          f"list {po.LIST_CSV}", flush=True)
    for r in rows[:20]:
        print(f"  {r['domain']:<40} {r['pending']:>7,} pending  kept {r['kept']:>6,}  {r['headless_test']}",
              flush=True)
    if args.list or not rows:
        return 0
    if pathlib.Path(args.db).resolve() != pathlib.Path(S.CRAWL_NEW).resolve():
        print("pipeline po: the PO's Chrome step works on state/crawl-new.db only; use --list with --db",
              flush=True)
        return 2
    po.run_batch(rows, sites=args.sites, pass_limit=args.pass_limit, budget_min=args.budget_min,
                 wait_s=args.wait_s)
    return 0


def chrome_timing(args) -> tuple[str | None, str]:
    """Ship 5b, 5d: `--chrome` needs exactly one of `--start` / `--end` / `--interleaved`, and they need `--chrome`.
    Returns (timing or None, refusal reason or "")."""
    picked = [t for t in ("start", "end", "interleaved") if getattr(args, t)]
    if not args.chrome:
        if picked:
            return None, (f"pipeline run: not started; --{picked[0]} needs --chrome "
                          "(--chrome --start, --chrome --end or --chrome --interleaved)")
        return None, ""
    if len(picked) != 1:
        return None, ("pipeline run: not started; --chrome needs exactly one timing: --start (one batch first, "
                      "then automated work alone), --end (one batch after the run) or --interleaved (one batch per "
                      "cycle); the PO must be at the machine, in an interactive terminal")
    if pathlib.Path(args.db).resolve() != pathlib.Path(S.CRAWL_NEW).resolve():
        return None, ("pipeline run: not started; the PO's Chrome step works on state/crawl-new.db only "
                      "(fetch.challenge_sites); drop --chrome or --db")
    return picked[0], ""


TEMPLATE_RUN_FLAGS = ("apply_templates", "learn_templates", "learn_limit", "week_target", "pace_margin",
                      "save_settings")
TEMPLATES_POINTER = ("pipeline run: templates are separate; use: python -m pipeline templates status | "
                     "learn --count N [--hours H] | apply --hours H (week cap: python -m pipeline settings)")


def cmd_run(args) -> int:
    import asyncio
    from pipeline import run
    used = [f"--{f.replace('_', '-')}" for f in TEMPLATE_RUN_FLAGS if getattr(args, f) not in (None, False)]
    if used:                                    # Ship 5g: kept one release as refusals, never silently ignored
        print(f"{TEMPLATES_POINTER}; not started ({' '.join(used)})", flush=True)
        return 2
    chrome, refusal = chrome_timing(args)
    if refusal:
        print(refusal, flush=True)
        return 2
    try:
        out = run.run(args.db, hours=args.hours, pool_size=args.pool_size, concurrency=args.sites_at_once,
                      sample=args.sample, pass_pages=args.need, pass_limit=args.pass_limit,
                      min_free_gb=args.min_free_gb, status_every=args.status_every,
                      upload=args.upload, register=args.register, census_workers=args.census_workers,
                      plain=args.plain, enqueue=args.enqueue, pass_budget_min=args.pass_budget_min,
                      chrome=chrome)
    except run.RunRefused as e:
        print(e, flush=True)
        return 3
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("pipeline run: stopped at once by a second signal; rows not reached stay pending; "
              "rerun the same command", flush=True)
        return 130
    stop = out.get("stop") or ""
    if stop == "SIGINT received":
        return 130
    if stop == "SIGTERM received":
        return 143
    return 1 if stop == "Chrome closed" or stop.endswith("failed cycles in a row") else 0


def cmd_status(args) -> int:
    from pipeline import run
    conn = db.connect(args.db)
    try:
        print(run.status_line(conn), flush=True)
    finally:
        conn.close()
    st = psettings.load()                       # Ship 5f: the learn cap and the week % (claude -p /usage)
    print(f"settings: week_target {st['week_target']} · pace_margin {st['pace_margin']} · "
          f"{psettings.describe_learn(st, psettings.read_week_pct())} ({psettings.PATH})", flush=True)
    return 0


def cmd_templates(args) -> int:
    """Ship 5g: the template lane (pipeline/templates_cmd.py)."""
    from pipeline import templates_cmd as T
    if args.action == "status":
        try:
            return T.cmd_status()
        except RuntimeError as e:
            print(f"pipeline templates status: {e}", flush=True)
            return 1
    if args.action == "learn":
        return T.learn(args.count, hours=args.hours)
    return T.apply(args.hours)


def cmd_refresh(args) -> int:
    """Ship 6: the URL-supply lane (pipeline/refresh.py); Ship 6b: content floor and drop-tail."""
    from pipeline import content_floor as CF
    from pipeline import refresh as R
    if args.action == "drop-tail":
        try:
            CF.drop_tail(args.db, apply=args.drop_apply, phase4_path=args.phase4, min_pages=args.min_pages,
                         log=lambda m: print(m, flush=True))
        except CF.FloorRefused as e:
            print(e, flush=True)
            return 3
        return 0
    if args.action == "drop-tld":
        from pipeline import drop_tld as DT
        try:
            DT.drop_tld(args.db, apply=args.tld_apply, keep_csv=args.keep_csv, report=args.report,
                        phase4_path=args.phase4, log=lambda m: print(m, flush=True))
        except CF.FloorRefused as e:
            print(e, flush=True)
            return 3
        return 0
    if args.action == "status":
        try:
            CF.check_min_pages(args.min_pages)
            counts = CF.load_page_counts(args.phase4)
        except CF.FloorRefused as e:
            print(e, flush=True)
            return 3
        conn = db.connect(args.db)
        try:
            print(R.describe_status(R.status_counts(conn, counts=counts, min_pages=args.min_pages)), flush=True)
        finally:
            conn.close()
        return 0
    if args.action == "migrate-done":
        conn = db.connect(args.db)
        try:
            rows = R.done_rows(conn)
            print(f"refresh migrate-done {'apply' if args.mig_apply else 'dry-run'} on {args.db}: "
                  f"{len(rows):,} done site(s), {sum(r['pending'] for r in rows):,} pending URLs; all -> crawling, "
                  f"activity active, check_every_days {R.START_DAYS}, fetch_tier kept", flush=True)
            for r in rows[:20]:
                print(f"  {r['domain']:<40} {r['fetch_tier']:<9} {r['pending']:>7,} pending", flush=True)
            if not args.mig_apply:
                print(f"  dry-run: nothing written (freshness columns "
                      f"{'present' if R.has_columns(conn) else 'missing'})", flush=True)
                return 0
            moved = R.migrate_done(conn)
            print(f"  moved {len(moved):,} site(s) done -> crawling; done left "
                  f"{len(R.done_rows(conn)):,}", flush=True)
            return 0
        finally:
            conn.close()
    if not args.hours or args.hours <= 0:
        print("pipeline refresh: not started; --hours H is required (above 0)", flush=True)
        return 2
    try:
        with R.refresh_lock(args.db):
            out = R.run(args.db, hours=args.hours, dry_run=args.dry_run, only=args.domain or None,
                        workers=args.workers, phase4=args.phase4, min_pages=args.min_pages)
    except R.RefreshRefused as e:
        print(e, flush=True)
        return 3
    except KeyboardInterrupt:
        print("pipeline refresh: stopped at once by a second signal; finished sites are written; "
              "rerun the same command", flush=True)
        return 130
    return 130 if out["stop"].startswith("SIGINT") else 143 if out["stop"].startswith("SIGTERM") else 0


def cmd_settings(args) -> int:
    """Ship 5f: show pipeline/settings.json; with --week-target / --pace-margin write it and sync pace.json."""
    changes = {k: v for k, v in (("week_target", args.week_target), ("pace_margin", args.pace_margin))
               if v is not None}
    try:
        st = psettings.save(changes) if changes else psettings.load()
    except psettings.SettingsError as e:
        print(f"pipeline settings: not written; {e}", flush=True)
        return 2
    if changes:
        print(f"pipeline settings: wrote {', '.join(f'{k} {v}' for k, v in changes.items())}", flush=True)
    changed = psettings.sync_pace(st)
    print(psettings.show(st), flush=True)
    print(f"{psettings.PACE}: {'written from' if changed else 'matches'} pipeline settings "
          "(cc_loop reads it; do not edit it by hand)", flush=True)
    return 0


def cmd_legacy_hygiene(args) -> int:
    from pipeline import hygiene as H
    print(f"legacy-hygiene {'apply' if args.apply else 'dry-run'}: join.db {H.join_path()}, "
          f"verify.db {H.verify_path()}", flush=True)
    p = H.plan(log=lambda m: print(m, flush=True))
    for k, v in sorted(p["counts"].items()):
        print(f"  {k}: {v:,}", flush=True)
    if not args.apply:
        print(f"  dry-run: nothing written ({H.HYGIENE} not touched)", flush=True)
        return 0
    out = H.write(p)
    print(f"  wrote {out}", flush=True)
    return 0


def cmd_harvest_redirects(args) -> int:
    from pipeline import harvest
    print(f"harvest-redirects {'apply' if args.apply else 'dry-run'} on {args.db}", flush=True)
    p = harvest.plan(crawl=args.db, log=lambda m: print(m, flush=True))
    for k, v in p["counts"].items():
        print(f"  {k}: {v:,}" if isinstance(v, int) else f"  {k}: {v}", flush=True)
    for s, v in sorted(p["by_status"].items(), key=lambda x: -x[1]):
        print(f"  to queue on domains with status {s}: {v:,}", flush=True)
    for d in p["new_domains"][:20]:
        print(f"  new domain: {d}", flush=True)
    for u, to in p["unclassified"]:
        print(f"  unclassified: {u} -> {to}", flush=True)
    if not args.apply:
        print("  dry-run: nothing written", flush=True)
        return 0
    conn = db.connect(args.db)
    try:
        c = harvest.apply(conn, p)
    finally:
        conn.close()
    for k, v in sorted(c.items()):
        print(f"  {k}: {v:,}", flush=True)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m pipeline", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("migrate", help="challenge-paused sites -> needs_headless")
    m.add_argument("--db", default=str(S.CRAWL_NEW))
    g = m.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    m.set_defaults(func=cmd_migrate)

    p = sub.add_parser("po", help="needs_po sites -> the PO's Chrome (fetch.challenge_sites batch)")
    p.add_argument("--db", default=str(S.CRAWL_NEW))
    p.add_argument("--list", action="store_true", help="list only; open nothing")
    p.add_argument("--sites", type=int, default=20)
    p.add_argument("--pass-limit", type=int, default=100)
    p.add_argument("--budget-min", type=float, default=None)
    p.add_argument("--wait-s", type=float, default=300)
    p.set_defaults(func=cmd_po)

    r = sub.add_parser("run", help="migrate -> enqueue -> plain download -> headless test -> headless download, "
                                   "with upload and register")
    r.add_argument("--db", default=str(S.CRAWL_NEW))
    r.add_argument("--hours", type=float, required=True)
    r.add_argument("--pool-size", type=int, default=None, help="Chrome pages at once (default fetch.playwright_contexts)")
    r.add_argument("--sites-at-once", type=int, default=None, help="default: --pool-size")
    r.add_argument("--sample", type=int, default=S.SAMPLE_PAGES, help="pages loaded per headless test")
    r.add_argument("--need", type=int, default=S.PASS_PAGES, help="recipe pages needed to pass (PO 05-DEC: 3)")
    r.add_argument("--pass-limit", type=int, default=100, help="URLs per site per turn")
    r.add_argument("--min-free-gb", type=float, default=15)
    r.add_argument("--status-every", type=float, default=60)
    r.add_argument("--pass-budget-min", type=float, default=60,
                   help="Ship 5: minutes per plain download pass (as overnight_capture_v2), cut to the hours left")
    r.add_argument("--no-plain", dest="plain", action="store_false",
                   help="Ship 5: skip enqueue, plain download and the migrate after it (the Ship 2 run)")
    r.add_argument("--no-enqueue", dest="enqueue", action="store_false",
                   help="Ship 5: add no S2 addresses from state/pages-new.db")
    r.add_argument("--no-upload", dest="upload", action="store_false",
                   help="Ship 5: no GCS upload (on by default: after each download pass and at the end)")
    r.add_argument("--no-register", dest="register", action="store_false",
                   help="Ship 5: no page scan (on by default: --add-new every third cycle and at the end)")
    r.add_argument("--upload", dest="upload", action="store_true",
                   help="Ship 2 flag, kept so older commands work; upload is now on by default")
    r.add_argument("--register", dest="register", action="store_true",
                   help="Ship 2 flag, kept so older commands work; register is now on by default")
    r.set_defaults(plain=True, enqueue=True, upload=True, register=True)
    r.add_argument("--chrome", action="store_true",
                   help="Ship 5b: open the PO's Chrome for needs_po sites (as pipeline po --sites 20); "
                        "needs --start, --end or --interleaved; start from an interactive terminal")
    r.add_argument("--start", action="store_true",
                   help="with --chrome (Ship 5d): one Chrome batch first, then automated work until --hours")
    r.add_argument("--end", action="store_true", help="with --chrome: one Chrome batch after the run")
    r.add_argument("--interleaved", action="store_true", help="with --chrome: one Chrome batch per cycle")
    for flag in ("--apply-templates", "--learn-templates", "--save-settings"):      # Ship 5g: refused, exit 2
        r.add_argument(flag, action="store_true", help="refused since Ship 5g: use python -m pipeline templates")
    for flag in ("--learn-limit", "--week-target", "--pace-margin"):
        r.add_argument(flag, type=float, default=None, help="refused since Ship 5g: use python -m pipeline templates")
    r.add_argument("--census-workers", type=int, default=None,
                   help="with --register: scan workers (default: the page scan's own, 8)")
    r.set_defaults(func=cmd_run)

    se = sub.add_parser("settings", help="Ship 5f: show pipeline/settings.json; with flags, write it and sync "
                                         "phase4/cc-headless/loop/pace.json")
    se.add_argument("--week-target", type=float, default=None, help="week cap %% for template learn")
    se.add_argument("--pace-margin", type=float, default=None, help="%% above the pace line still allowed")
    se.set_defaults(func=cmd_settings)

    tp = sub.add_parser("templates", help="Ship 5g: template lane, separate from pipeline run "
                                          "(status | learn --count N | apply --hours H)")
    tsub = tp.add_subparsers(dest="action", required=True)
    tsub.add_parser("status", help="need learn / due apply / week %% and cap; read-only, starts nothing")
    tl = tsub.add_parser("learn", help="template up to N new sites (cc_loop_v2.py --templates-only --limit N); "
                                       "model sessions; refused at the week cap")
    tl.add_argument("--count", type=int, required=True, help="sites to template this session (1 or more)")
    tl.add_argument("--hours", type=float, default=None, help="optional wall clock; the child is stopped at it")
    ta = tsub.add_parser("apply", help="template apply (remeasure_loop.py --hours H); no week cap")
    ta.add_argument("--hours", type=float, required=True, help="wall clock for the apply loop")
    tp.set_defaults(func=cmd_templates)

    rf = sub.add_parser("refresh", help="Ship 6: URL-supply lane, separate from pipeline run: read due sites' "
                                        "sitemaps, queue unknown addresses as pending (--hours H | status | "
                                        "migrate-done)")
    rf.add_argument("--db", default=str(S.CRAWL_NEW))
    rf.add_argument("--hours", type=float, default=None, help="wall clock; required to check sites")
    rf.add_argument("--dry-run", action="store_true",
                    help="fetch the sitemaps (network) and count; write nothing")
    rf.add_argument("--domain", action="append", default=None,
                    help="check only this site when due (repeat for an allowlist)")
    rf.add_argument("--workers", type=int, default=8, help="sites walked at once (writes stay on one thread)")
    rf.add_argument("--phase4", default=None, help="phase4.db for the content floor (default state/phase4.db)")
    rf.add_argument("--min-pages", type=int, default=50,
                    help="content floor: phase4.db page rows (bare + www.) a site needs to be due or kept")
    rsub = rf.add_subparsers(dest="action", required=False)
    rs = rsub.add_parser("status", help="due now / due dormant / closed skipped / still done; no network, no write")
    rs.add_argument("--db", default=argparse.SUPPRESS)
    rm = rsub.add_parser("migrate-done", help="add the freshness columns and move every done site to crawling")
    rm.add_argument("--db", default=argparse.SUPPRESS)
    rg = rm.add_mutually_exclusive_group(required=True)
    rg.add_argument("--dry-run", dest="mig_dry", action="store_true")
    rg.add_argument("--apply", dest="mig_apply", action="store_true")
    rd = rsub.add_parser("drop-tail", help="Ship 6b: delete from the crawl DB (urls, then domains) every site below "
                                           "the content floor; CSV reports/phase4/pipeline-refresh-drop-tail.csv")
    for p_ in (rs, rd):
        p_.add_argument("--phase4", default=argparse.SUPPRESS)
        p_.add_argument("--min-pages", type=int, default=argparse.SUPPRESS)
    rd.add_argument("--db", default=argparse.SUPPRESS)
    dg = rd.add_mutually_exclusive_group(required=True)
    dg.add_argument("--dry-run", dest="drop_dry", action="store_true", help="plan and CSV only; crawl DB unchanged")
    dg.add_argument("--apply", dest="drop_apply", action="store_true", help="delete the drops (PO go)")
    rt = rsub.add_parser("drop-tld", help="Ship 6c: delete from the crawl DB every site off the TLD allowlist (.com + "
                                          "Europe; grandfather keep CSV exempt) or matching a junk name pattern")
    rt.add_argument("--db", default=argparse.SUPPRESS)
    rt.add_argument("--phase4", default=argparse.SUPPRESS)
    rt.add_argument("--keep-csv", default=None,
                    help="grandfather CSV (action=keep rows); default reports/phase4/pipeline-refresh-drop-tail.csv")
    rt.add_argument("--report", default=None, help="default reports/phase4/pipeline-refresh-drop-tld.csv")
    tg = rt.add_mutually_exclusive_group(required=True)
    tg.add_argument("--dry-run", dest="tld_dry", action="store_true", help="report only; crawl DB unchanged")
    tg.add_argument("--apply", dest="tld_apply", action="store_true", help="delete the drops (PO go)")
    rf.set_defaults(func=cmd_refresh, action=None, mig_apply=False, drop_apply=False, tld_apply=False)

    from pipeline import records
    records.add_parser(sub)

    st = sub.add_parser("status", help="one status line")
    st.add_argument("--db", default=str(S.CRAWL_NEW))
    st.set_defaults(func=cmd_status)

    lh = sub.add_parser("legacy-hygiene",
                        help="Ship 4: copy dead URLs, dead hosts and unharvested seeds from join.db/verify.db "
                             "into state/legacy-hygiene.db (dry run unless --apply)")
    lh.add_argument("--apply", action="store_true")
    lh.set_defaults(func=cmd_legacy_hygiene)

    hr = sub.add_parser("harvest-redirects",
                        help="Ship 4: queue English moved-recipe redirect targets (dry run unless --apply)")
    hr.add_argument("--db", default=str(S.CRAWL_NEW))
    hr.add_argument("--apply", action="store_true")
    hr.set_defaults(func=cmd_harvest_redirects)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
