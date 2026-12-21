"""Ship 4 (O5, PO 07-DEC): queue classified English moved-recipe redirect targets into state/crawl-new.db.

`python -m pipeline harvest-redirects` prints counts and writes nothing; `--apply` writes crawl-new.db (PO-run).

Source: state/phase4.db table `redirect` (built from join.db by phase4/redirects.py), rows with language 'en' and
action 're-capture at the landed address' or 'landed page: new recipe candidate'. The target is `landed_url`.
Targets are de-duplicated by url_key (scheme, leading 'www.', trailing '/' removed) and skipped when:
  - the host is cookbooks.com or a rejected domain (crawl-new.db domains.status 'rejected' and
    common.reject_domains.rejected_domains());
  - the url_key is held in phase5.db recipes, phase4.db page or crawl-new.db urls;
  - the url_key is in state/legacy-hygiene.db do_not_chase_url (PO: never fetch again). This needs
    `python -m pipeline legacy-hygiene --apply` first; without it the dry run says so and `--apply` refuses.
verify.db redirects (to a new address) that are not in phase4.db `redirect` have no action, so the rule cannot
be applied: they are listed as `unclassified` and never queued.

Queued rows: urls(status 'pending', discovered_via 'legacy_redirect'). A target host with no `domains` row is
inserted with status 'queued' (the automated new-site path) and reported. An existing domain with status
'queued' that receives rows is set to 'crawling', so the plain download pass (crawl/a6_fetch.py PLAIN_PASS_SQL,
'crawling' only) fetches them (PO 07-DEC, #598: "these are all active, live recipes that we need to capture").
Any other existing status is not changed. One event per --apply: pipeline_harvest_redirects.
"""
from __future__ import annotations

import contextlib
import re
from collections import Counter
from urllib.parse import urlsplit

from common import db
from crawl.canonicalize import canonicalize, url_hash
from pipeline import hygiene as H

VIA = "legacy_redirect"
ACTIONS = ("re-capture at the landed address", "landed page: new recipe candidate")
EV_HARVEST = "pipeline_harvest_redirects"


def bare(d: str | None) -> str:
    return re.sub(r"^www\.", "", (d or "").lower())


def host(u: str) -> str:
    try:
        return bare(urlsplit(u).hostname or "")
    except ValueError:
        return ""


def rejected(crawl_conn) -> set[str]:
    from common.reject_domains import rejected_domains
    out = {bare(d) for (d,) in crawl_conn.execute("SELECT domain FROM domains WHERE status='rejected'")}
    return out | {bare(d) for d in rejected_domains()}


def unclassified(phase4_conn, verify_path) -> list[tuple[str, str]]:
    """verify.db redirects to a new address whose URL is not in phase4.db `redirect`."""
    in_tbl = {u for (u,) in phase4_conn.execute("SELECT url FROM redirect")}
    with contextlib.closing(H.ro(verify_path)) as v:
        return sorted((u, to) for u, to in v.execute(
            "SELECT url, redirect_to_url FROM recipe WHERE redirect_to_url IS NOT NULL")
            if to and H.url_key(to) != H.url_key(u) and u not in in_tbl)


def plan(*, phase4=None, phase5=None, crawl=None, verify=None, hygiene=None, rejected_set=None,
         log=print) -> dict:
    """Counts and the rows to insert. Reads only."""
    phase4, crawl = phase4 or H.PHASE4, crawl or H.CRAWL_NEW
    n = Counter()
    with contextlib.closing(H.ro(phase4)) as p4, contextlib.closing(H.ro(crawl)) as cn:
        marks = ",".join("?" * len(ACTIONS))
        src = p4.execute(f"SELECT landed_url FROM redirect WHERE language='en' AND action IN ({marks})",
                         ACTIONS).fetchall()
        n["source rows"] = len(src)
        targets: dict[str, str] = {}
        for (landed,) in src:
            if landed:
                targets.setdefault(H.url_key(landed), landed)
        n["distinct targets"] = len(targets)
        rej = rejected(cn) if rejected_set is None else rejected_set
        dom_status = {bare(d): s for d, s in cn.execute("SELECT domain, status FROM domains")}
        extras = unclassified(p4, verify or H.verify_path())
    held = H.held_keys(phase5, phase4, crawl, log=log)
    dnc = H.load_do_not_chase(hygiene)
    n["do_not_chase rule"] = "applied" if dnc is not None else "not applied: state/legacy-hygiene.db missing"
    rows, seen_hash = [], set()
    for k, landed in targets.items():
        h = host(landed)
        from pipeline.crawl_scope import allowed_url
        if not allowed_url(h, landed):
            n["skip crawl scope"] += 1
            continue
        if h == "cookbooks.com" or h.endswith(".cookbooks.com"):
            n["skip cookbooks.com"] += 1
        elif not h or h in rej:
            n["skip rejected domain"] += 1
        elif k in held["phase5"]:
            n["held in phase5.db"] += 1
        elif k in held["phase4"]:
            n["held in phase4.db"] += 1
        elif k in held["crawl-new"]:
            n["held in crawl-new.db"] += 1
        else:
            n["to queue before do_not_chase"] += 1
            if dnc is not None and k in dnc:
                n["removed by do_not_chase"] += 1
                continue
            try:
                canon = canonicalize(landed)
            except ValueError:
                n["skip cannot canonicalize"] += 1
                continue
            uh = url_hash(canon)
            if uh in seen_hash:
                n["skip same canonical URL"] += 1
                continue
            seen_hash.add(uh)
            rows.append((uh, h, landed, canon))
    n["to queue"] = len(rows)
    by_status = Counter(dom_status.get(h, "(no domains row)") for _, h, _, _ in rows)
    new_domains = sorted({h for _, h, _, _ in rows if h not in dom_status})
    n["to queue on existing domains"] = sum(v for s, v in by_status.items() if s != "(no domains row)")
    n["to queue on new domains"] = by_status.get("(no domains row)", 0)
    n["new domains to insert as queued"] = len(new_domains)
    n["queued domains to set crawling"] = len({h for _, h, _, _ in rows if dom_status.get(h) == "queued"})
    n["unclassified verify.db redirects (not queued)"] = len(extras)
    return {"rows": rows, "counts": n, "by_status": by_status, "new_domains": new_domains,
            "unclassified": extras, "do_not_chase_applied": dnc is not None}


def apply(conn, p: dict) -> Counter:
    """Insert the planned rows into crawl-new.db (INSERT OR IGNORE). Refuses without the do_not_chase rule."""
    if not p["do_not_chase_applied"]:
        raise SystemExit("harvest-redirects --apply needs state/legacy-hygiene.db: "
                         "run python -m pipeline legacy-hygiene --apply first")
    c = Counter()
    with conn:
        for d in p["new_domains"]:
            cur = conn.execute("INSERT OR IGNORE INTO domains (domain, status, notes) VALUES (?, 'queued', ?)",
                               (d, "Ship 4 harvest-redirects: moved-recipe target host"))
            c["domains inserted"] += cur.rowcount
        for uh, d, url, canon in p["rows"]:
            cur = conn.execute("INSERT OR IGNORE INTO urls (url_hash, domain, url, canonical_url, discovered_via, status)"
                               " VALUES (?,?,?,?,?, 'pending')", (uh, d, url, canon, VIA))
            c["urls inserted" if cur.rowcount == 1 else "urls ignored (url_hash present)"] += 1
        for d in sorted({h for _, h, _, _ in p["rows"]} - set(p["new_domains"])):
            cur = conn.execute("UPDATE domains SET status='crawling' WHERE domain=? AND status='queued'", (d,))
            c["domains queued -> crawling"] += cur.rowcount
        db.log_event(conn, EV_HARVEST, None,
                     f"inserted {c['urls inserted']} ignored {c['urls ignored (url_hash present)']} "
                     f"domains {c['domains inserted']} queued->crawling {c['domains queued -> crawling']}")
    return c
