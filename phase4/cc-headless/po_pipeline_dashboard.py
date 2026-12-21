#!/usr/bin/env python3
"""PO pipeline dashboard — horizontal columns, regenerated on demand.

Writes reports/phase4/po-pipeline-dashboard.html (meta-refresh 900s).
Data only updates when this script runs again (cron / nohup / PO).

    /usr/bin/python3 phase4/cc-headless/po_pipeline_dashboard.py

Refresh loop (PO):

    while true; do /usr/bin/python3 phase4/cc-headless/po_pipeline_dashboard.py; sleep 900; done
"""
from __future__ import annotations

import csv
import html
import json
import re
import sqlite3
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/phase4/po-pipeline-dashboard.html"
REFRESH_SEC = 900
TERMINAL_TITLE = "PO pipeline dashboard"
CAPTURE_DOMAIN_TOP = 100
READY_LIST_TOP = 25
DECILES_CSV_REL = Path("reports/phase4/domain-recipe-deciles-12OCT2026.csv")
# Same edges as domain-recipe-bands-12OCT2026.csv / domain_recipe_reports.BANDS.
PAGE_BANDS = [
    ("5000+", 5000, None),
    ("1000-4999", 1000, 4999),
    ("500-999", 500, 999),
    ("251-499", 251, 499),
    ("100-250", 100, 250),
    ("50-99", 50, 99),
    ("20-49", 20, 49),
    ("under 20", 1, 19),
]


def set_terminal_title(title: str = TERMINAL_TITLE) -> None:
    """Label the terminal tab/window so the PO can find the regenerator."""
    if not sys.stdout.isatty():
        return
    try:
        sys.stdout.write(f"\033]0;{title}\007")
        sys.stdout.flush()
    except OSError:
        pass

# Same cut as fetch/queue_s2_batch.S2_WHERE (G-v2-6 listing-sourced recipes).
S2_WHERE = """
  route = 'RECIPE'
  AND state = 'queued'
  AND coalesce(gcs_html, '') = ''
  AND source = 'pages.db'
  AND (
    source_page = 'listing'
    OR discovered_via = 'listing'
    OR discovered_via LIKE 'listing%'
  )
"""


def ro(path: Path) -> sqlite3.Connection:
    """Read-only. With a `-wal` file (a writer is live), `mode=ro`, which sees committed WAL pages; `immutable=1`
    did not (B69, K-9). Without one, nothing is unmerged and `immutable=1` is exact; `mode=ro` there fails to open
    a WAL-mode file whose `-shm` is gone (`pages-new.db`, `phase4.db`, 22-OCT).
    A failed open ends the run with the reason; the last HTML file stays as it was."""
    mode = "ro" if Path(f"{path}-wal").exists() else "ro&immutable=1"
    try:
        c = sqlite3.connect(f"file:{path}?mode={mode}", uri=True)
        c.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
    except sqlite3.Error as e:
        sys.exit(f"po_pipeline_dashboard: cannot open {path}: {e}")
    return c


def age(path: Path) -> str:
    if not path.exists():
        return "missing"
    sec = time.time() - path.stat().st_mtime
    if sec < 90:
        return f"{int(sec)}s ago"
    if sec < 3600:
        return f"{int(sec // 60)}m ago"
    return f"{sec / 3600:.1f}h ago"


def pgrep(pattern: str) -> list[str]:
    try:
        out = subprocess.run(
            ["pgrep", "-fl", pattern], capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [ln for ln in out.splitlines() if ln.strip()][:12]


def tail_lines(path: Path, n: int = 8) -> list[str]:
    if not path.exists():
        return []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    return lines[-n:]


def bare_host(d: str) -> str:
    return d[4:] if d.startswith("www.") else d


def templated_set(cc: sqlite3.Connection) -> set[str]:
    out: set[str] = set()
    for (d,) in cc.execute("SELECT DISTINCT domain FROM template_version"):
        b = bare_host(d)
        out.add(d)
        out.add(b)
        out.add("www." + b)
    return out


def is_templated(host: str, templated: set[str]) -> bool:
    b = bare_host(host)
    return host in templated or b in templated or ("www." + b) in templated


def deciles_stamp() -> str:
    """Frozen popularity report stamp (policy reference for MIN_PAGES / bottom 20%)."""
    path = ROOT / DECILES_CSV_REL
    if not path.exists():
        return f"missing {DECILES_CSV_REL.name}"
    try:
        row = next(csv.DictReader(path.open()))
    except (OSError, StopIteration):
        return path.name
    return f"{path.name} · {row.get('generated_at_utc') or '?'}"


def band_coverage(counts: dict[str, int], templated: set[str]) -> list[tuple[str, int, int, int]]:
    """Per size band: (label, domains, templated, untemplated). counts are bare-host page totals."""
    out: list[tuple[str, int, int, int]] = []
    for label, low, high in PAGE_BANDS:
        hosts = [
            h
            for h, n in counts.items()
            if n >= low and (high is None or n <= high)
        ]
        n_t = sum(1 for h in hosts if is_templated(h, templated))
        out.append((label, len(hosts), n_t, len(hosts) - n_t))
    return out


def live_decile_coverage(
    counts: dict[str, int], templated: set[str]
) -> list[tuple[int, int, int, int]]:
    """Cumulative recipe-share tiers from live page counts: (target%, domains, templated, untemplated)."""
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    total = sum(counts.values())
    if not ranked or total <= 0:
        return []
    out: list[tuple[int, int, int, int]] = []
    cumulative = index = 0
    for target in range(10, 101, 10):
        while index < len(ranked) and cumulative * 100 < total * target:
            cumulative += ranked[index][1]
            index += 1
        tier = ranked[:index]
        n_t = sum(1 for h, _ in tier if is_templated(h, templated))
        out.append((target, len(tier), n_t, len(tier) - n_t))
    return out


def pairs_top_rest_html(rows: list[tuple], top: int = CAPTURE_DOMAIN_TOP) -> str:
    """Domain · count list capped at `top`, then one All others row for the rest."""
    if not rows:
        return "<p class='empty'>none</p>"
    show = rows[:top]
    rest = rows[top:]
    parts = []
    for a, b in show:
        if isinstance(b, int):
            parts.append(f"<li><b>{esc(a)}</b> · {b:,}</li>")
        else:
            parts.append(f"<li>{esc(a)} · {esc(b)}</li>")
    if rest:
        pages = sum(n for _, n in rest if isinstance(n, int))
        parts.append(
            f"<li><b>All others</b> · {len(rest):,} domains · {pages:,} pages</li>"
        )
    return f"<ul>{''.join(parts)}</ul>"


def s2_column() -> dict:
    pn = ROOT / "state/pages-new.db"
    if not pn.exists():
        return {"s2": 0, "queued_all": 0, "enqueued": 0, "domains": 0, "top": []}
    c = ro(pn)
    s2 = c.execute(f"SELECT COUNT(*) FROM pages WHERE {S2_WHERE}").fetchone()[0]
    queued_all = c.execute("SELECT COUNT(*) FROM pages WHERE state='queued'").fetchone()[0]
    enqueued = c.execute("SELECT COUNT(*) FROM pages WHERE state='enqueued'").fetchone()[0]
    domains = c.execute(
        f"SELECT COUNT(DISTINCT domain) FROM pages WHERE {S2_WHERE}"
    ).fetchone()[0]
    top = list(
        c.execute(
            f"SELECT domain, COUNT(*) c FROM pages WHERE {S2_WHERE} "
            "GROUP BY domain ORDER BY c DESC LIMIT 25"
        )
    )
    return {
        "s2": s2,
        "queued_all": queued_all,
        "enqueued": enqueued,
        "domains": domains,
        "top": top,
    }


def capture_column() -> dict:
    crawl = ROOT / "state/crawl-new.db"
    p4 = ROOT / "state/phase4.db"
    by_status: dict[str, int] = {}
    active: dict[str, int] = defaultdict(int)
    if crawl.exists():
        c = ro(crawl)
        by_status = dict(c.execute("SELECT status, COUNT(*) FROM urls GROUP BY status"))
        for d, n in c.execute(
            "SELECT domain, COUNT(*) FROM urls WHERE status IN ('pending','fetched','uploaded') "
            "GROUP BY domain ORDER BY 2 DESC"
        ):
            active[d] += n
    store_pages = store_domains = 0
    store_list: list[tuple[str, int]] = []
    store_by: dict[str, tuple[int, int]] = {}
    if p4.exists():
        p = ro(p4)
        store_pages = p.execute("SELECT COUNT(*) FROM page WHERE store='new'").fetchone()[0]
        store_list = list(
            p.execute(
                "SELECT domain, COUNT(*) c FROM page WHERE store='new' "
                "GROUP BY domain ORDER BY c DESC"
            )
        )
        store_domains = len(store_list)
        for st, n, nd in p.execute(
            "SELECT store, COUNT(*), COUNT(DISTINCT domain) FROM page GROUP BY store"
        ):
            store_by[st] = (n, nd)
    return {
        "by_status": by_status,
        "active": sorted(active.items(), key=lambda x: -x[1]),
        "store_pages": store_pages,
        "store_domains": store_domains,
        "store_list": store_list,
        "store_by": store_by,
    }


# Same cuts as cc_loop.candidates / TEMPLATE-PRIORITY Part 2.
OUT_OF_SCOPE = re.compile(r"(^|\.)tastelist\.|(^|\.)cookbooks\.com$")
PAYWALL = frozenset({"177milkstreet.com", "wsj.com"})
MIN_PAGES_TEMPLATE = 103  # cc_loop.MIN_PAGES — bottom 20% of volume ignored


def _seed_domains() -> list[str]:
    path = ROOT / "input/seed-domains-po-17SEP2026.txt"
    if not path.exists():
        return []
    out: list[str] = []
    for line in path.read_text().splitlines():
        line = line.strip().lower()
        if not line or line.startswith("#"):
            continue
        host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", line).split("/")[0])
        if host and host not in out:
            out.append(host)
    return out


def untemplated_column() -> dict:
    """Domains with phase4 HTML already on disk (pages_for pool) and no template_version.

    Not the S2 wishlist (column 0) — only hosts a template session can open today.
    Ordering mirrors cc_loop.candidates: seeds first, then volume ≥ MIN_PAGES_TEMPLATE.
    """
    p4 = ROOT / "state/phase4.db"
    cc_path = ROOT / "state/cc-templates.db"
    crawl = ROOT / "state/crawl-new.db"
    empty = {
        "from_new": [],
        "ready": [],
        "awaiting_census": [],
        "n_new": 0,
        "n_ready": 0,
        "n_ready_listed": 0,
        "n_templates": 0,
        "pages_ready": 0,
        "n_below_min": 0,
        "new_pages_below_min": 0,
        "deciles_stamp": deciles_stamp(),
        "bands": [],
        "deciles": [],
    }
    if not cc_path.exists():
        return empty
    cc = ro(cc_path)
    templated = templated_set(cc)
    n_templates = cc.execute("SELECT COUNT(DISTINCT domain) FROM template_version").fetchone()[0]

    from_new: list[tuple[str, int]] = []
    counts: dict[str, int] = {}
    all_pages: dict[str, int] = {}
    new_by_host: dict[str, int] = defaultdict(int)
    if p4.exists():
        p = ro(p4)
        for d, n in p.execute(
            "SELECT domain, COUNT(*) c FROM page WHERE store='new' "
            "GROUP BY domain ORDER BY c DESC"
        ):
            b = bare_host(d)
            new_by_host[b] += n
            if not is_templated(d, templated):
                from_new.append((d, n))
        for d, n in p.execute(
            "SELECT domain, COUNT(*) c FROM page WHERE missing=0 GROUP BY domain"
        ):
            b = bare_host(d)
            if OUT_OF_SCOPE.search(b) or b in PAYWALL:
                continue
            all_pages[b] = all_pages.get(b, 0) + n
            if is_templated(d, templated):
                continue
            counts[b] = counts.get(b, 0) + n

    seeds = _seed_domains()
    seed_set = set(seeds)
    # Seeds with any saved page; others only if at/above the loop floor.
    seed_ready = [
        (d, counts[d])
        for d in seeds
        if counts.get(d, 0) > 0
    ]
    volume_ready = [
        (d, n)
        for d, n in sorted(counts.items(), key=lambda x: -x[1])
        if n >= MIN_PAGES_TEMPLATE and d not in seed_set
    ]
    ready = seed_ready + volume_ready
    n_ready = len(ready)
    pages_ready = sum(n for _, n in ready)
    # Below the floor and not a seed: cc_loop never opens these (RECIPE-PIPELINE-FLOW-22OCT2026.md §1.3; B69).
    below = [d for d, n in counts.items()
             if n < MIN_PAGES_TEMPLATE and d not in seed_set and new_by_host.get(d)]

    awaiting_census: list[tuple[str, int]] = []
    if crawl.exists():
        c = ro(crawl)
        for d, n in c.execute(
            "SELECT domain, COUNT(*) FROM urls WHERE status IN ('uploaded','fetched') "
            "GROUP BY domain ORDER BY 2 DESC"
        ):
            b = bare_host(d)
            if OUT_OF_SCOPE.search(b) or b in PAYWALL:
                continue
            if is_templated(d, templated):
                continue
            if counts.get(b, 0) > 0:
                continue  # already in phase4 — shown under ready / from_new
            awaiting_census.append((d, n))

    return {
        "from_new": from_new,
        "ready": ready[:READY_LIST_TOP],
        "awaiting_census": awaiting_census[:10],
        "n_new": len(from_new),
        "n_ready": n_ready,
        "n_ready_listed": min(READY_LIST_TOP, n_ready),
        "n_templates": n_templates,
        "pages_ready": pages_ready,
        "n_below_min": len(below),
        "new_pages_below_min": sum(new_by_host.get(d, 0) for d in below),
        "deciles_stamp": deciles_stamp(),
        "bands": band_coverage(all_pages, templated),
        "deciles": live_decile_coverage(all_pages, templated),
    }


def templating_now() -> dict:
    inflight_path = ROOT / "phase4/cc-headless/loop/inflight.json"
    log_path = ROOT / "phase4/cc-headless/loop/loop.log"
    work = ROOT / "phase4/cc-headless/loop/work"
    work_ref = "phase4/cc-headless/loop/work/<domain>/"
    active: list[str] = []
    notes: list[str] = []
    last_24h: list[str] = []

    if inflight_path.exists():
        try:
            inf = json.loads(inflight_path.read_text())
            notes.append(f"inflight.json pids={list((inf.get('pids') or {}).keys())}")
        except (OSError, json.JSONDecodeError):
            pass

    now = time.time()
    if work.exists():
        for p in sorted(work.iterdir(), key=lambda x: -x.stat().st_mtime):
            if not p.is_dir() or "." in p.name:
                continue
            age_s = now - p.stat().st_mtime
            if age_s < 1800:
                stamp = time.strftime("%H:%M", time.localtime(p.stat().st_mtime))
                active.append(f"{p.name} (work mtime {stamp}, {int(age_s // 60)}m)")

    cc_path = ROOT / "state/cc-templates.db"
    if cc_path.exists():
        try:
            cc = ro(cc_path)
            since = now - 86400
            for d, at in cc.execute(
                "SELECT domain, MAX(created_at) FROM template_version "
                "WHERE created_at IS NOT NULL AND created_at >= ? "
                "GROUP BY domain ORDER BY 2 DESC",
                (since,),
            ):
                stamp = time.strftime("%m-%d %H:%M", time.localtime(float(at)))
                last_24h.append(f"{d} (template save {stamp})")
        except sqlite3.Error:
            pass

    for ln in tail_lines(log_path, 12):
        if re.search(r": (digest|session|screen|save|run )", ln, re.I):
            notes.append(ln.strip()[-120:])

    cc_procs = pgrep("cc_loop.py") + pgrep("claude -p") + pgrep("domain_run.py")
    return {
        "active": active,
        "procs": cc_procs,
        "notes": notes[-6:],
        "log_age": age(log_path),
        "work_ref": work_ref,
        "last_24h": last_24h,
    }


def cat_counts() -> dict:
    cc_path = ROOT / "state/cc-templates.db"
    report_csv = ROOT / "reports/phase4/cc-templates/category-report-19oct/category-report.csv"
    out = {
        "pages_measured": 0,
        "cat1": 0,
        "cat1_cat2": 0,
        "pushable_cat1_cat2plus": 0,
        "domains_with_run": 0,
        "source": "missing report — run category_report.py",
        "report_age": age(report_csv),
    }
    if cc_path.exists():
        cc = ro(cc_path)
        out["domains_with_run"] = cc.execute(
            "SELECT COUNT(*) FROM domain WHERE last_run IS NOT NULL"
        ).fetchone()[0]
    if report_csv.exists():
        try:
            rows = list(csv.DictReader(report_csv.open()))
            out["pages_measured"] = sum(int(r.get("pages") or 0) for r in rows)
            out["cat1"] = sum(int(r.get("cat1") or 0) for r in rows)
            out["cat1_cat2"] = sum(int(r.get("cat1_cat2") or 0) for r in rows)
            out["csv_cat1_cat2"] = out["cat1_cat2"]
            out["csv_pushable"] = sum(int(r.get("pushable") or 0) for r in rows)
            out["pushable_cat1_cat2plus"] = out["csv_pushable"]
            out["source"] = f"category-report.csv ({out['report_age']})"
        except OSError:
            pass
    return out


SHIP_CACHE = "reports/phase4/phase5-ship-counts.json"


def ship_waiting(c: sqlite3.Connection) -> int:
    """G: recipes `phase5.push_supabase.ready()` would send now (plan v7 5.9 item 7: one readiness query for the push
    and the dashboard), for the push target recorded in `pushed` (the most used one)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from phase5.push_supabase import ready
    row = c.execute("SELECT target FROM pushed GROUP BY target ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    by, _ = ready(c, row[0] if row else "")
    return sum(len(v) for v in by.values())


def phase5_ro(path: Path) -> sqlite3.Connection:
    """Read `phase5.db` while `load_urls` holds a delete-journal write.

    `ro()` uses `immutable=1` when no `-wal` file exists. That open fails once the file
    changes under it. This file is journal mode delete and is written every round, so
    open `mode=ro` and wait up to 10 minutes for the 500-page save to commit.
    """
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=600)
    c.execute("PRAGMA busy_timeout=600000")
    c.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
    return c


def _ship_cache_path() -> Path:
    return ROOT / SHIP_CACHE


def _read_ship_cache() -> dict:
    path = _ship_cache_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _write_ship_cache(out: dict) -> None:
    path = _ship_cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "passers_waiting": out["passers_waiting"],
        "pushed": out["pushed"],
        "passers": out["passers"],
        "as_of": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
    }))


def _count(c: sqlite3.Connection, sql: str) -> tuple[int | None, str | None]:
    try:
        return c.execute(sql).fetchone()[0], None
    except sqlite3.Error as e:
        return None, str(e)


def phase5_push() -> dict:
    """G = ready recipes not yet shipped; H = recipes recorded as inserted (local ship log).

    A failed read keeps the last good counts and names the error. One failed query does not
    blank the other two.
    """
    out = {"passers_waiting": None, "pushed": None, "passers": None, "error": None, "as_of": None}
    p5 = ROOT / "state/phase5.db"
    if not p5.exists():
        out["error"] = "phase5.db missing"
    else:
        try:
            c = phase5_ro(p5)
        except sqlite3.Error as e:
            out["error"] = str(e)
        else:
            try:
                out["pushed"], e1 = _count(c, "SELECT COUNT(*) FROM pushed WHERE outcome = 'inserted'")
                e2 = None
                try:
                    out["passers_waiting"], e3 = ship_waiting(c), None
                except sqlite3.Error as e:
                    e3 = str(e)
                if out["passers_waiting"] is not None and out["pushed"] is not None:
                    out["passers"] = out["passers_waiting"] + out["pushed"]     # F: waiting + already logged
            finally:
                c.close()
            err = "; ".join(x for x in (e1, e2, e3) if x)
            out["error"] = err or None
    fresh = all(out[k] is not None for k in ("passers_waiting", "pushed", "passers"))
    if fresh:
        _write_ship_cache(out)
        return out
    cached = _read_ship_cache()
    if cached:
        for k in ("passers_waiting", "pushed", "passers"):
            if out[k] is None and cached.get(k) is not None:
                out[k] = cached[k]
        out["as_of"] = cached.get("as_of")
    return out


PUSHABLE_CSV = "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv"
VARIANTS_CSV = "reports/phase5/url-variants-18OCT2026.csv"


def pushable_not_loaded() -> dict:
    """`pushable=1` URLs the loader has not handled: neither the URL nor its B25 `keep_url` is in `recipes.url`,
    `url_origin.stored_url` or `load_skip.url` (same rule as phase5/catalogue_loop.py `urls_to_load`, B71; B69)."""
    path, p5 = ROOT / PUSHABLE_CSV, ROOT / "state/phase5.db"
    if not path.exists():
        return {"urls": None, "domains": None}
    seen: set[str] = set()
    if p5.exists():
        c = ro(p5)
        tables = {t for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "recipes" in tables:
            seen |= {u for (u,) in c.execute("SELECT url FROM recipes")}
        if "recipe_processing" in tables:
            seen |= {u for (u,) in c.execute(
                "SELECT json_extract(url_origin,'$.stored_url') FROM recipe_processing "
                "WHERE json_extract(url_origin,'$.stored_url') IS NOT NULL")}
        if "load_skip" in tables:
            seen |= {u for (u,) in c.execute("SELECT url FROM load_skip")}
    csv.field_size_limit(sys.maxsize)
    keep: dict[str, str] = {}
    variants = ROOT / VARIANTS_CSV
    if variants.exists():
        with variants.open(newline="") as f:
            for r in csv.DictReader(f):
                for a in ("address_1", "address_2", "address_3"):
                    if r[a]:
                        keep[r[a]] = r["keep_url"]
    with path.open(newline="") as f:
        missing = [(r["domain"], r["url"]) for r in csv.DictReader(f)
                   if r["pushable"] == "1" and r["url"] not in seen and keep.get(r["url"]) not in seen]
    return {"urls": len(missing), "domains": len({d for d, _ in missing})}


def phase5_holdouts() -> dict:
    """Held recipes and unread lines live from phase5.db (B69); the three buckets from the latest B60 report."""
    out = {
        "held": None,
        "unread_lines": None,
        "lines": {},
        "recipes": {},
        "source": "buckets: no HOLDOUT-BUCKETS-*.json — run: venv/bin/python -m phase5.holdout_buckets",
    }
    p5 = ROOT / "state/phase5.db"
    if p5.exists():
        try:
            out["held"], out["unread_lines"] = ro(p5).execute(
                "SELECT COUNT(*), coalesce(SUM(u), 0) FROM (SELECT json_extract(p.template_fields,"
                "'$.ingredients.unread') u FROM recipes r JOIN recipe_processing p ON p.recipe_id=r.id) WHERE u > 0"
            ).fetchone()
        except sqlite3.Error:
            pass
    folder = ROOT / "reports/phase5"
    if not folder.is_dir():
        return out
    reports = sorted(
        list(folder.glob("HOLDOUT-BUCKETS-*.json")) + list(folder.glob("holdout-buckets-*.json")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not reports:
        return out
    path = reports[0]
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return out
    age_h = (time.time() - path.stat().st_mtime) / 3600
    age = f"{age_h:.1f}h ago" if age_h >= 1 else f"{int(age_h * 60)}m ago"
    out.update({
        "lines": data.get("lines_by_bucket") or {},
        "recipes": data.get("recipes_by_primary_bucket") or {},
        "source": f"held and unread: live phase5.db · buckets: {path.name} ({age})",
    })
    return out


def counts_block(cap: dict) -> dict:
    """Comparative local counts. GCS needs network — optional one-liner for PO."""
    mirror_new = ROOT / "mirror/new"
    mirror_files = None
    mirror_du = None
    if mirror_new.is_dir():
        try:
            # Fast path: count top-level domain dirs' files via find -maxdepth is slow; use uploaded as proxy note
            n = 0
            for p in mirror_new.iterdir():
                if p.is_dir():
                    n += sum(1 for _ in p.rglob("*") if _.is_file())
                elif p.is_file():
                    n += 1
                if n > 200_000:
                    break
            mirror_files = n
        except OSError:
            mirror_files = None
        try:
            du = subprocess.run(
                ["du", "-sh", str(mirror_new)], capture_output=True, text=True, timeout=60
            )
            mirror_du = (du.stdout or "").split()[0] if du.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            mirror_du = None

    st = cap["by_status"]
    return {
        "mirror_files": mirror_files,
        "mirror_du": mirror_du,
        "crawl_uploaded": st.get("uploaded", 0),
        "crawl_fetched": st.get("fetched", 0),
        "crawl_pending": st.get("pending", 0),
        "store_new": cap["store_pages"],
        "store_by": cap["store_by"],
        "census_lag": max(0, st.get("uploaded", 0) - cap["store_pages"]),
        "gcs_cmd": "gsutil ls gs://…/new/ | wc -l   # needs PO network go; not run by dashboard",
    }


def claude_pulse() -> dict:
    """Live /usage when possible; else last loop.log / state.json reading."""
    out = {
        "window_pct": None,
        "window_reset": None,
        "week_pct": None,
        "week_reset": None,
        "source": "unavailable",
        "pace": None,
        "log_hint": None,
    }
    pace_path = ROOT / "phase4/cc-headless/loop/pace.json"
    if pace_path.exists():
        try:
            out["pace"] = json.loads(pace_path.read_text())
        except (OSError, json.JSONDecodeError):
            pass

    # Prefer live /usage (no model tokens). Fail soft.
    try:
        p = subprocess.run(
            [
                "claude",
                "-p",
                "/usage",
                "--output-format",
                "json",
                "--strict-mcp-config",
                "--no-session-persistence",
            ],
            cwd="/private/tmp",
            capture_output=True,
            text=True,
            timeout=45,
        )
        if p.returncode == 0 and p.stdout.strip():
            result = json.loads(p.stdout).get("result") or ""
            s = re.search(r"Current session: (\d+)% used(?: · resets (.+?) \()?", result)
            w = re.search(
                r"Current week \(all models\): (\d+)% used(?: · resets (.+?) \()?", result
            )
            if w:
                out["week_pct"] = int(w.group(1))
                out["week_reset"] = w.group(2) if w.group(2) else None
                out["window_pct"] = int(s.group(1)) if s else 0
                out["window_reset"] = s.group(2) if s and s.group(2) else None
                out["source"] = "claude -p /usage (live)"
                return out
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, TypeError):
        pass

    for ln in reversed(tail_lines(ROOT / "phase4/cc-headless/loop/loop.log", 120)):
        if re.search(r"\d+%\s*/\s*\d+%|window|week", ln, re.I) and "%" in ln:
            out["log_hint"] = ln.strip()[-220:]
            out["source"] = "loop.log (last matching line)"
            # Try parse "window X% … week Y%"
            m = re.search(r"(\d+)%.*?(\d+)%", ln)
            if m:
                out["window_pct"] = int(m.group(1))
                out["week_pct"] = int(m.group(2))
            break

    # Fallback: last usage_after in state.json
    state_path = ROOT / "phase4/cc-headless/loop/state.json"
    if out["week_pct"] is None and state_path.exists():
        try:
            st = json.loads(state_path.read_text())
            latest = None
            for k, v in st.items():
                if k.startswith("_") or not isinstance(v, dict):
                    continue
                ua = v.get("usage_after")
                at = v.get("at")
                if isinstance(ua, list) and len(ua) >= 2 and at:
                    if latest is None or at > latest[0]:
                        latest = (at, ua[0], ua[1])
            if latest:
                out["window_pct"] = latest[1]
                out["week_pct"] = latest[2]
                out["source"] = f"state.json usage_after @ {latest[0]}"
        except (OSError, json.JSONDecodeError):
            pass
    return out


def background_jobs() -> list[dict]:
    jobs = []
    pairs = [
        ("Capture loop log", ROOT / "reports/phase4/capture-loop.log"),
        ("Capture heartbeat", ROOT / "reports/phase4/capture-loop.nohup"),
        ("CC templates loop log", ROOT / "phase4/cc-headless/loop/loop.log"),
    ]
    for name, path in pairs:
        jobs.append({"name": name, "age": age(path), "tail": tail_lines(path, 3)})
    procs = []
    for pat in (
        "capture_loop",
        "a6_fetch",
        "upload_new",
        "markup_census",
        "cc_loop.py",
        "templates-batch-20",
        "domain_run.py",
        "fix_round.py",
        "claude -p",
    ):
        for ln in pgrep(pat):
            procs.append(ln[:160])
    return [{"kind": "logs", "jobs": jobs}, {"kind": "procs", "lines": procs}]


def column_commands(pulse: dict, now: dict, cap: dict) -> dict[str, list[tuple[str, str]]]:
    """PO copy-paste commands keyed by board column (A–H). Header keeps the refresh loop."""
    out: dict[str, list[tuple[str, str]]] = {k: [] for k in "ABCDEFGH"}
    week = pulse.get("week_pct")
    target = (pulse.get("pace") or {}).get("week_target", 40)
    has_cc = any("cc_loop" in p or "claude -p" in p for p in now.get("procs") or [])
    has_cap = any("capture_loop" in p or "a6_fetch" in p for p in now.get("procs") or [])

    if not has_cap and cap["by_status"].get("pending", 0) < 500:
        out["A"].append(
            (
                "Restart capture loop (if stopped)",
                "nohup ./venv/bin/python -m fetch.capture_loop --hours 12 "
                ">> reports/phase4/capture-loop.nohup 2>&1 &",
            )
        )

    if not has_cc and (week is None or week < float(target) - 2):
        out["C"].append(
            (
                "Start templating (bounded 20 domains)",
                "bash phase4/cc-headless/templates-batch-20.sh",
            )
        )
    elif not has_cc and week is not None and week >= float(target) - 2:
        out["C"].append(
            (
                "Week near target — wait for reset, or raise week_target: ./venv/bin/python -m pipeline settings --week-target N",
                f"# week≈{week}% target={target}% — do not start batch-20 yet",
            )
        )

    out["D"].append(
        (
            "Refresh pushable CSV after many domain_runs",
            "/usr/bin/python3 phase4/cc-headless/category_report.py",
        )
    )
    out["F"].append(
        (
            "Re-measure holdout buckets",
            "./venv/bin/python -m phase5.holdout_buckets",
        )
    )
    out["G"].append(
        (
            "Ship ready recipes in batches (credentials in env; no PO per batch)",
            "nohup ./venv/bin/python -m phase5.push_loop --limit 20000 "
            ">> reports/phase5/push-loop.nohup 2>&1 &",
        )
    )
    return out


def esc(s: object) -> str:
    return html.escape(str(s))


def cmds_html(items: list[tuple[str, str]]) -> str:
    if not items:
        return ""
    bits = "".join(
        f"<p class='sub'><b>{esc(title)}</b></p><pre>{esc(cmd)}</pre>" for title, cmd in items
    )
    return f"<div class='gap cmd'>{bits}</div>"


def list_html(items: list, limit: int | None = None) -> str:
    if not items:
        return "<p class='empty'>none</p>"
    show = items if limit is None else items[:limit]
    more = len(items) - len(show)
    lis = "".join(f"<li>{esc(x)}</li>" for x in show)
    foot = f"<p class='more'>+{more} more</p>" if more > 0 else ""
    return f"<ul>{lis}</ul>{foot}"


def pairs_html(rows: list[tuple], limit: int | None = None) -> str:
    if not rows:
        return "<p class='empty'>none</p>"
    show = rows if limit is None else rows[:limit]
    more = len(rows) - len(show)
    parts = []
    for a, b in show:
        if isinstance(b, int):
            parts.append(f"<li><b>{esc(a)}</b> · {b:,}</li>")
        else:
            parts.append(f"<li>{esc(a)} · {esc(b)}</li>")
    foot = f"<p class='more'>+{more} more</p>" if more > 0 else ""
    return f"<ul>{''.join(parts)}</ul>{foot}"


def render() -> str:
    t0 = time.time()
    s2 = s2_column()
    cap = capture_column()
    unt = untemplated_column()
    now = templating_now()
    cats = cat_counts()
    p5 = phase5_push()
    hold = phase5_holdouts()
    unloaded = pushable_not_loaded()
    counts = counts_block(cap)
    pulse = claude_pulse()
    bg = background_jobs()
    col_cmds = column_commands(pulse, now, cap)
    generated = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    elapsed = time.time() - t0

    st = cap["by_status"]
    pending = st.get("pending", 0)
    fetched = st.get("fetched", 0)
    uploaded = st.get("uploaded", 0)

    procs = next((x["lines"] for x in bg if x.get("kind") == "procs"), [])
    log_blocks = next((x["jobs"] for x in bg if x.get("kind") == "logs"), [])

    def pct(v):
        return "—" if v is None else f"{v}%"

    store_rows = "".join(
        f"<li><b>{esc(k)}</b> · {v[0]:,} pages · {v[1]} domains</li>"
        for k, v in sorted(counts["store_by"].items())
    )

    def nfmt(v):
        return "?" if v is None else f"{v:,}"

    ship_note = ""
    if p5.get("error") and p5.get("as_of"):
        ship_note = (
            f'<span class="warn">This read failed ({esc(p5.get("error"))}). '
            f'Numbers from {esc(p5.get("as_of"))}.</span><br/>'
        )

    rb = hold.get("recipes") or {}
    lb = hold.get("lines") or {}
    hold_recipes = (
        f"no approved food: <b>{nfmt(rb.get('no approved food'))}</b><br/>\n"
        f"      food refused by a guard: <b>{nfmt(rb.get('food refused by a guard'))}</b><br/>\n"
        f"      heading or non-food: <b>{nfmt(rb.get('heading or non-food'))}</b>"
    )
    hold_lines = (
        f"no approved food: <b>{nfmt(lb.get('no approved food'))}</b><br/>\n"
        f"      food refused by a guard: <b>{nfmt(lb.get('food refused by a guard'))}</b><br/>\n"
        f"      heading or non-food: <b>{nfmt(lb.get('heading or non-food'))}</b>"
    )

    if unt.get("bands"):
        band_cov_html = (
            "<ul>"
            + "".join(
                f"<li><b>{esc(lab)}</b> · templated {nt:,} / {nd:,}"
                f" · untemplated {nu:,}</li>"
                for lab, nd, nt, nu in unt["bands"]
            )
            + "</ul>"
        )
    else:
        band_cov_html = "<p class='empty'>none</p>"
    if unt.get("deciles"):
        decile_cov_html = (
            "<ul>"
            + "".join(
                f"<li><b>top {t}%</b> by pages · templated {nt:,} / {nd:,}"
                f" · untemplated {nu:,}</li>"
                for t, nd, nt, nu in unt["deciles"]
            )
            + "</ul>"
        )
    else:
        decile_cov_html = "<p class='empty'>none</p>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta http-equiv="refresh" content="{REFRESH_SEC}"/>
<title>PO pipeline dashboard</title>
<style>
  :root {{
    --ink: #1a1f16; --muted: #5c6554; --line: #d5dccb; --bg: #f3f0e8;
    --panel: #fffcf5; --accent: #2f5d3a; --warn: #8a5a12;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: "IBM Plex Sans", "Source Sans 3", system-ui, sans-serif;
    background: linear-gradient(165deg, #e8ebe0 0%, var(--bg) 45%, #ebe4d6 100%);
    color: var(--ink); min-height: 100vh;
  }}
  header {{
    padding: 1rem 1.25rem 0.4rem; display: flex; justify-content: space-between;
    align-items: baseline; gap: 1rem; flex-wrap: wrap;
  }}
  h1 {{ font-size: 1.1rem; font-weight: 650; margin: 0; letter-spacing: -0.02em; }}
  .meta {{ color: var(--muted); font-size: 0.82rem; }}
  .pulse {{
    margin: 0 1.25rem 0.6rem; padding: 0.65rem 0.9rem; background: var(--panel);
    border: 1px solid var(--line); border-radius: 4px; display: flex; flex-wrap: wrap;
    gap: 1.25rem; align-items: baseline;
  }}
  .pulse .big {{ font-size: 1.35rem; font-weight: 700; font-variant-numeric: tabular-nums; }}
  .board {{
    display: grid;
    grid-template-columns: 1.45fr 1.45fr 1.35fr 1.1fr 0.95fr 0.95fr 1.25fr 1.1fr 1fr;
    gap: 0.65rem; padding: 0.5rem 1.25rem 1rem; align-items: start;
  }}
  @media (max-width: 1600px) {{ .board {{ grid-template-columns: repeat(3, 1fr); }} }}
  @media (max-width: 900px) {{ .board {{ grid-template-columns: 1fr; }} }}
  .col {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 4px;
    padding: 0.75rem 0.8rem;
    display: flex; flex-direction: column; gap: 0.45rem;
  }}
  .col h2 {{
    margin: 0; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em;
    color: var(--accent); font-weight: 650;
  }}
  .count {{
    font-size: 1.7rem; font-weight: 700; letter-spacing: -0.03em; line-height: 1.1;
    font-variant-numeric: tabular-nums;
  }}
  .count-stock {{
    font-size: 1.15rem; font-weight: 650; color: var(--muted); letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums; line-height: 1.1;
  }}
  .sub {{ color: var(--muted); font-size: 0.76rem; line-height: 1.35; }}
  ul {{ margin: 0; padding: 0 0 0 1rem; font-size: 0.74rem; overflow: visible; }}
  li {{ margin: 0.12rem 0; }}
  .empty, .more {{ color: var(--muted); font-size: 0.72rem; margin: 0.2rem 0 0; }}
  section.extra {{
    margin: 0 1.25rem 1.5rem; display: grid; grid-template-columns: 1fr 1fr;
    gap: 0.65rem;
  }}
  @media (max-width: 1000px) {{ section.extra {{ grid-template-columns: 1fr; }} }}
  .panel {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 4px;
    padding: 0.75rem 0.9rem;
  }}
  .panel h2 {{ margin: 0 0 0.45rem; font-size: 0.82rem; color: var(--accent); }}
  pre {{
    margin: 0 0 0.45rem; white-space: pre-wrap; word-break: break-word; font-size: 0.7rem;
    color: var(--muted); font-family: "IBM Plex Mono", ui-monospace, monospace;
  }}
  .gap {{ border-top: 1px dashed var(--line); margin-top: 0.35rem; padding-top: 0.35rem; }}
  .cmd pre {{ color: var(--ink); background: #f0ece1; padding: 0.35rem 0.45rem; border-radius: 3px; }}
  .warn {{ color: var(--warn); }}
</style>
</head>
<body>
<header>
  <h1>Pipeline board · S2 → capture → template → Cat1+Cat2 → holdouts → waiting → Supabase</h1>
  <div class="meta">Generated {esc(generated)} · {elapsed:.1f}s · reload {REFRESH_SEC // 60}m if regenerator running</div>
</header>
<div class="pulse" style="padding-top:0.5rem;padding-bottom:0.5rem">
  <div class="sub" style="flex:1 1 100%">
    <b>Keep updating</b> (repo root; leave this terminal open):
    <pre style="margin:0.25rem 0 0">while true; do /usr/bin/python3 phase4/cc-headless/po_pipeline_dashboard.py; sleep 900; done</pre>
  </div>
</div>

<div class="pulse">
  <div><span class="sub">5-hour window</span><br/><span class="big">{esc(pct(pulse['window_pct']))}</span>
    <span class="sub">reset {esc(pulse['window_reset'] or '—')}</span></div>
  <div><span class="sub">Week (all models)</span><br/><span class="big">{esc(pct(pulse['week_pct']))}</span>
    <span class="sub">reset {esc(pulse['week_reset'] or '—')}</span></div>
  <div><span class="sub">learn cap (pipeline/settings.json)</span><br/><span class="sub">{esc(json.dumps(pulse['pace']) if pulse['pace'] else '—')}</span></div>
  <div class="sub">source: {esc(pulse['source'])}<br/>{esc(pulse['log_hint'] or '')}</div>
</div>

<div class="board">
  <article class="col">
    <h2>0 · S2 not yet queued</h2>
    <div class="count">{s2['s2']:,}</div>
    <p class="sub">Listing-sourced recipes still <b>queued</b> in pages-new (G-v2-6 cut).<br/>
    {s2['domains']:,} domains · all queued {s2['queued_all']:,} · already enqueued {s2['enqueued']:,}</p>
    <div class="gap">
      <p class="sub"><b>Largest still waiting</b></p>
      {pairs_html(s2['top'])}
    </div>
  </article>

  <article class="col">
    <h2>A · Downloading now</h2>
    <div class="count">{pending:,}</div>
    <p class="sub">Addresses on the download list, not saved yet. This pass works through that list. More are taken from the wish list only when fewer than 2,000 are left.<br/>
    Downloaded, not yet filed: <b>{fetched:,}</b><br/>
    Filed in storage, not yet on the saved-page list: <b>{counts['census_lag']:,}</b></p>
    <p class="count-stock">{cap['store_pages']:,}</p>
    <p class="sub">Saved pages we already have. This stock grows as new pages are filed. It does not go back to zero.</p>
    {cmds_html(col_cmds['A'])}
    <div class="gap">
      <p class="sub"><b>store=new by domain</b> (top {CAPTURE_DOMAIN_TOP}; then All others)</p>
      {pairs_top_rest_html(cap['store_list'], CAPTURE_DOMAIN_TOP)}
    </div>
    <div class="gap">
      <p class="sub"><b>Active crawl hosts</b> (pending+fetched+uploaded)</p>
      {pairs_top_rest_html(cap['active'], CAPTURE_DOMAIN_TOP)}
    </div>
  </article>

  <article class="col">
    <h2>B · Untemplated domains</h2>
    <div class="count">{unt['n_ready']:,}</div>
    <p class="sub">Ready for a template session: HTML in <code>phase4.db</code> (<code>missing=0</code>) · <b>no</b> <code>template_version</code>
    · seeds or ≥{MIN_PAGES_TEMPLATE} pages (same cut as <code>cc_loop.candidates</code>).<br/>
    {unt['pages_ready']:,} pages · templates on file: {unt['n_templates']}<br/>
    store=new hosts still without a template (any size): <b>{unt['n_new']:,}</b><br/>
    <span class="warn">Below {MIN_PAGES_TEMPLATE} pages, not a seed (never opened by cc_loop): <b>{unt['n_below_min']:,}</b> domains · <b>{unt['new_pages_below_min']:,}</b> store=new pages</span><br/>
    Popularity reference: <code>{esc(unt['deciles_stamp'])}</code> (bottom 20% floor = {MIN_PAGES_TEMPLATE} pages).</p>
    {cmds_html(col_cmds['B'])}
    <div class="gap">
      <p class="sub"><b>Templated vs not by size band</b> (live phase4 <code>missing=0</code> page counts; band edges from bands CSV)</p>
      {band_cov_html}
    </div>
    <div class="gap">
      <p class="sub"><b>Templated vs not by page-share tier</b> (live cumulative; same shape as deciles CSV)</p>
      {decile_cov_html}
    </div>
    <div class="gap">
      <p class="sub"><b>Ready to template</b> (≥{MIN_PAGES_TEMPLATE} or seed · top {unt['n_ready_listed']} of {unt['n_ready']:,})</p>
      {pairs_html(unt['ready'])}
    </div>
    <div class="gap">
      <p class="sub"><b>Uploaded / fetched, not yet in phase4</b> (census lag)</p>
      {pairs_html(unt['awaiting_census'])}
    </div>
  </article>

  <article class="col">
    <h2>C · Templating now</h2>
    <div class="count">{len(now['active']) or (1 if now['procs'] else 0)}</div>
    <p class="sub">Active work dirs under <code>{esc(now['work_ref'])}</code> with mtime &lt;30m · loop log {esc(now['log_age'])}.
    Domain names = directory names. Regenerator refreshes this list each run.</p>
    {cmds_html(col_cmds['C'])}
    <div class="gap">
      <p class="sub"><b>Domains being worked on now</b></p>
      {list_html(now['active'] or ['(idle — no recent work-dir activity)'])}
    </div>
    <div class="gap">
      <p class="sub"><b>Domains templated last 24 hours</b> (<code>template_version.created_at</code>)</p>
      {list_html(now['last_24h'] or ['(none in last 24h)'])}
    </div>
    <div class="gap">
      <p class="sub"><b>Processes</b></p>
      {list_html(now['procs'] or ['(none)'])}
    </div>
    <div class="gap"><pre>{esc(chr(10).join(now['notes']) or '(quiet)')}</pre></div>
  </article>

  <article class="col">
    <h2>D · Measured Cat1+Cat2</h2>
    <div class="count">{cats['pages_measured']:,}</div>
    <p class="sub">Sum of <code>pages</code> in category-report.csv · {cats['domains_with_run']} domains with <code>domain.last_run</code> in cc-templates.db<br/>
    Cat1 pass {cats['cat1']:,}<br/>
    <span class="warn">{esc(cats['source'])} — not a live DB query; as fresh as last category_report.py</span></p>
    <div class="gap">
      <p class="sub"><b>Code flow into this column</b></p>
      <pre>crawl-new / mirror → markup_census --add-new → phase4.db
→ cc_loop (new template) or remeasure_loop / B37 (already templated)
→ domain_run.py run DOMAIN → cc-templates.db (run / page outcomes)
→ category_report.py → category-report.csv (this number)</pre>
    </div>
    {cmds_html(col_cmds['D'])}
  </article>

  <article class="col">
    <h2>E · Not yet a recipe</h2>
    <div class="count">{nfmt(unloaded['urls'])}</div>
    <p class="sub">Pushable, not yet loaded into phase5.db (not in recipes, load_skip, or stored_url): <b>{nfmt(unloaded['urls'])}</b> URLs · <b>{nfmt(unloaded['domains'])}</b> domains<br/>
    Passed both category checks and can be sent once the ingredient check passes: <b>{cats.get('csv_pushable', cats['pushable_cat1_cat2plus']):,}</b></p>
    <p class="count-stock">{cats.get('csv_cat1_cat2', cats['cat1_cat2']):,}</p>
    <p class="sub">Pages that passed the category checks. This is the stock, not a waiting line.</p>
    <div class="gap">
      <p class="sub"><b>Code flow into this column</b></p>
      <pre>domain_run.py outcomes in cc-templates.db
→ category_report.py → pushable-pages.csv (pushable=1)
→ phase5/catalogue_loop.py → phase5.db recipes
Already shipped count lives in column H (pushed.outcome=inserted).</pre>
    </div>
    {cmds_html(col_cmds['E'])}
  </article>

  <article class="col">
    <h2>F · Recipe holdouts</h2>
    <div class="count">{nfmt(hold.get("held"))}</div>
    <p class="sub">Recipes in phase5.db with ≥1 unread ingredient line (cannot ship until every line has a food).<br/>
    Unread lines: <b>{nfmt(hold.get("unread_lines"))}</b><br/>
    <span class="warn">{esc(hold.get("source") or "")}</span></p>
    {cmds_html(col_cmds['F'])}
    <div class="gap">
      <p class="sub"><b>Recipes by primary bucket</b> (first matching reason)</p>
      <p class="sub">{hold_recipes}</p>
    </div>
    <div class="gap">
      <p class="sub"><b>Unread lines by bucket</b></p>
      <p class="sub">{hold_lines}</p>
    </div>
  </article>

  <article class="col">
    <h2>G · Waiting for Push</h2>
    <div class="count">{nfmt(p5.get("passers_waiting"))}</div>
    <p class="sub"><code>phase5.db</code>: ready recipes (every ingredient has a food) with <b>no</b> row in <code>pushed</code>.<br/>
    Already pushed (local ship log <code>pushed.outcome='inserted'</code>): <b>{nfmt(p5.get("pushed"))}</b><br/>
    Ready total (waiting + already logged): <b>{nfmt(p5.get("passers"))}</b><br/>
    {ship_note}
    Flow: pushable-pages.csv → <code>phase5/loader.py</code> → this column → <code>phase5/push_loop.py</code> → H.</p>
    {cmds_html(col_cmds['G'])}
  </article>

  <article class="col">
    <h2>H · In Supabase</h2>
    <div class="count">{nfmt(p5.get("pushed"))}</div>
    <p class="sub">Same local ship log as G’s “already pushed”: <code>phase5.db</code> <code>pushed</code> where <code>outcome='inserted'</code>.<br/>
    {ship_note}
    Live catalog count needs a network check. Ledger can lag Supabase if a run dies after psql and before the sqlite write.</p>
    {cmds_html(col_cmds['H'])}
  </article>
</div>

<section class="extra">
  <div class="panel">
    <h2>Counts (local comparative)</h2>
    <ul>
      <li>crawl-new uploaded: <b>{counts['crawl_uploaded']:,}</b></li>
      <li>mirror/new files: <b>{esc(counts['mirror_files'] if counts['mirror_files'] is not None else '?')}</b>
        ({esc(counts['mirror_du'] or '?')})</li>
      <li>phase4 store=new: <b>{counts['store_new']:,}</b> (lag {counts['census_lag']:,})</li>
      {store_rows}
    </ul>
    <p class="sub gap warn">GCS object count not queried here (network). PO:</p>
    <pre>{esc(counts['gcs_cmd'])}</pre>
  </div>
  <div class="panel">
    <h2>Background / more ideas</h2>
    {"".join(
      f"<p class='sub'><b>{esc(j['name'])}</b> · {esc(j['age'])}</p><pre>{esc(chr(10).join(j['tail']))}</pre>"
      for j in log_blocks
    )}
    <pre class="gap">{esc(chr(10).join(procs) or '(no matching PIDs)')}</pre>
    <div class="gap">
      <p class="sub"><b>Could still add</b></p>
      <ul>
        <li>domains paused / frontier_ceiling_hit</li>
        <li>upload failures / fetch fail rate</li>
        <li>or-reprocess progress (labelling repo)</li>
        <li>git dirty blockers for auto-commit</li>
        <li>per-seed Cat1% sparklines</li>
        <li>live GCS vs mirror diff after go</li>
      </ul>
    </div>
  </div>
</section>
</body>
</html>
"""


def main() -> None:
    set_terminal_title()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    html_doc = render()
    OUT.write_text(html_doc)
    print(f"wrote {OUT} ({len(html_doc):,} bytes)")


if __name__ == "__main__":
    main()
