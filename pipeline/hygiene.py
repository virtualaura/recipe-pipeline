"""Ship 4 (Option C, v2 §1.8): copy what future URL work needs from the old join.db and verify.db into
state/legacy-hygiene.db, so new pipeline stages do not read the old databases.

`python -m pipeline legacy-hygiene` prints counts and writes nothing; `--apply` writes the file (PO-run).
join.db and verify.db (in supabase-recipe-processing/state) are opened read only; so are phase5.db, phase4.db
and crawl-new.db, which only say which URLs are already held.

Tables written:
  do_not_chase_url(url, url_key, status, source)   join.db recipe.srp_url_status in DO_NOT_CHASE (source 'join').
      verify.db recipe.url_status holds the same four values; its URLs are compared with join.db's first and
      only verify.db-only URLs are added (source 'verify').
  legacy_domain(domain, verify_status, join_status, sample_final_url)   domain_status neither 'live' (verify.db)
      nor 'responding' (join.db). redirect_to is empty in both old tables (Step 0, 07-DEC), so it is not copied.
  verify_seed_unharvested(url, url_key, domain, found_on, discovered_via)   verify.db seed URLs whose url_key is
      in none of phase5.db recipes, phase4.db page, crawl-new.db urls. For Ship 6 review; nothing is queued.
  meta(key, value)   counts and time of the export.

`load_do_not_chase()` returns the url_key set of do_not_chase_url, or None when the file is absent.
"""
from __future__ import annotations

import contextlib
import os
import pathlib
import re
import sqlite3
from collections import Counter

from common.config import ROOT, load as load_config
from common.db import utcnow

HYGIENE = ROOT / "state/legacy-hygiene.db"
PHASE5 = ROOT / "state/phase5.db"
PHASE4 = ROOT / "state/phase4.db"
CRAWL_NEW = ROOT / "state/crawl-new.db"
DO_NOT_CHASE = ("fetch_error", "nxdomain", "unreachable", "redirect_gone")   # fetch/queue_s2_batch.py:37
LIVE = ("live", "responding")   # verify.db says 'live', join.db says 'responding' (Step 0, 07-DEC)

SCHEMA = """
CREATE TABLE do_not_chase_url (url TEXT PRIMARY KEY, url_key TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL);
CREATE INDEX do_not_chase_url_key ON do_not_chase_url(url_key);
CREATE TABLE legacy_domain (domain TEXT PRIMARY KEY, verify_status TEXT, join_status TEXT, sample_final_url TEXT);
CREATE TABLE verify_seed_unharvested (url TEXT PRIMARY KEY, url_key TEXT NOT NULL, domain TEXT, found_on TEXT,
  discovered_via TEXT);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""


def join_path() -> pathlib.Path:
    raw = (load_config().get("phase4") or {}).get("join_db")
    return pathlib.Path(raw or ROOT / "state/legacy-join.db")


def verify_path() -> pathlib.Path:
    return join_path().with_name("legacy-verify.db")   # same folder as join.db (phase4/cc-templates/domain_run.py:41-42)


def ro(path) -> sqlite3.Connection:
    p = pathlib.Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"{p} not found")
    return sqlite3.connect(f"file:{p.resolve()}?mode=ro", uri=True)


def url_key(u: str | None) -> str:
    """Scheme, leading 'www.' and trailing '/' removed (phase4/cc-templates/domain_run.py url_key)."""
    return re.sub(r"^www\.", "", re.sub(r"^[a-zA-Z]+://", "", u or "")).rstrip("/")


def held_keys(phase5=None, phase4=None, crawl=None, log=print) -> dict[str, set[str]]:
    """url_key sets of the URLs already held: phase5.db recipes, phase4.db page (every store), crawl-new.db urls."""
    out = {}
    for name, path, sql in (("phase5", phase5 or PHASE5, "SELECT url FROM recipes"),
                            ("phase4", phase4 or PHASE4, "SELECT url FROM page"),
                            ("crawl-new", crawl or CRAWL_NEW, "SELECT url FROM urls")):
        with contextlib.closing(ro(path)) as c:
            out[name] = {url_key(u) for (u,) in c.execute(sql)}
        log(f"  held {name}: {len(out[name]):,} url_keys")
    return out


def plan(join=None, verify=None, phase5=None, phase4=None, crawl=None, log=print) -> dict:
    """Rows of the three tables, and counts. Reads only."""
    join, verify = join or join_path(), verify or verify_path()
    n = Counter()
    marks = ",".join("?" * len(DO_NOT_CHASE))
    with contextlib.closing(ro(join)) as j, contextlib.closing(ro(verify)) as v:
        dnc = {u: s for u, s in j.execute(
            f"SELECT url, srp_url_status FROM recipe WHERE srp_url_status IN ({marks})", DO_NOT_CHASE)}
        vdnc = {u: s for u, s in v.execute(
            f"SELECT url, url_status FROM recipe WHERE url_status IN ({marks})", DO_NOT_CHASE)}
        n["do_not_chase join.db"] = len(dnc)
        n["do_not_chase verify.db"] = len(vdnc)
        n["do_not_chase in both"] = len(dnc.keys() & vdnc.keys())
        n["do_not_chase verify.db only"] = len(vdnc.keys() - dnc.keys())
        n["do_not_chase join.db only"] = len(dnc.keys() - vdnc.keys())
        dnc_rows = [(u, url_key(u), s, "join") for u, s in dnc.items()]
        dnc_rows += [(u, url_key(u), s, "verify") for u, s in vdnc.items() if u not in dnc]

        doms: dict[str, list] = {}
        for d, s, final in v.execute("SELECT domain, domain_status, sample_final_url FROM domain"):
            if s not in LIVE:
                row = doms.setdefault(d, [None, None, None])   # verify_status, join_status, sample_final_url
                row[0], row[2] = s, final
        for d, s in j.execute("SELECT domain, domain_status FROM domain"):
            if s not in LIVE:
                doms.setdefault(d, [None, None, None])[1] = s
        dom_rows = [(d, *x) for d, x in sorted(doms.items())]
        n["legacy_domain rows"] = len(dom_rows)

        held = held_keys(phase5, phase4, crawl, log=log)
        allheld = set().union(*held.values())
        seed_rows, seen = [], set()
        for u, d, found_on, via in v.execute("SELECT url, domain, found_on, discovered_via FROM seed"):
            n["seed rows"] += 1
            k = url_key(u)
            if k in allheld or u in seen:
                continue
            seen.add(u)
            seed_rows.append((u, k, d, found_on, via))
        n["verify_seed_unharvested rows"] = len(seed_rows)
    n["do_not_chase_url rows"] = len(dnc_rows)
    return {"do_not_chase_url": dnc_rows, "legacy_domain": dom_rows, "verify_seed_unharvested": seed_rows,
            "counts": n}


def write(p: dict, out=None) -> pathlib.Path:
    """Build the file beside its final name, then rename: a reader never sees half a file."""
    out = pathlib.Path(out or HYGIENE)
    tmp = out.with_suffix(".db.tmp")
    if tmp.exists():
        tmp.unlink()
    with contextlib.closing(sqlite3.connect(tmp)) as c:
        c.executescript(SCHEMA)
        c.executemany("INSERT INTO do_not_chase_url VALUES (?,?,?,?)", p["do_not_chase_url"])
        c.executemany("INSERT INTO legacy_domain VALUES (?,?,?,?)", p["legacy_domain"])
        c.executemany("INSERT INTO verify_seed_unharvested VALUES (?,?,?,?,?)", p["verify_seed_unharvested"])
        c.executemany("INSERT INTO meta VALUES (?,?)",
                      [("exported_at", utcnow())] + [(k, str(v)) for k, v in sorted(p["counts"].items())])
        c.commit()
    os.replace(tmp, out)
    return out


def load_do_not_chase(path=None) -> set[str] | None:
    """url_keys of do_not_chase_url; None when state/legacy-hygiene.db has not been exported."""
    path = pathlib.Path(path or HYGIENE)
    if not path.is_file():
        return None
    with contextlib.closing(ro(path)) as c:
        return {k for (k,) in c.execute("SELECT url_key FROM do_not_chase_url")}
