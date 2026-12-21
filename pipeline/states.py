"""Domain status and fetch_tier values that Ship 1 reads or writes (v2 §4.2).

`status` says which step acts next; `fetch_tier` says how a site downloads. Both are free text in
`domains`; `common.db.set_domain_status` has a fixed list without the new values, so this package
writes them with its own UPDATE and logs an event for every move.
"""
from __future__ import annotations

from common import db
from common.config import ROOT

CRAWL_NEW = ROOT / "state/crawl-new.db"
PHASE4 = ROOT / "state/phase4.db"      # read only here; phase4.markup_census --add-new writes it
REPORTS = ROOT / "reports/phase4"

# status
CRAWLING = "crawling"
PAUSED = "paused"
NEEDS_HEADLESS = "needs_headless"   # headless Chrome test waits (pipeline.headless)
NEEDS_PO = "needs_po"               # the PO's Chrome waits (pipeline po)

# fetch_tier
TIER_HEADLESS = "headless"          # installed Chrome, no window (pipeline.fetch)
TIER_CDP = "cdp"                    # the PO's Chrome; not written by Ship 1

# events written by crawl/a6_fetch.py when it pauses a site
EV_CHALLENGE = "auto_pause_challenge_rate"
EV_THROTTLE = "auto_pause_throttled"
EV_BACKPRESSURE = "backpressure_pause"
PAUSE_EVENTS = (EV_CHALLENGE, EV_THROTTLE, EV_BACKPRESSURE)

# events written by this package
EV_MIGRATE = "pipeline_migrate_needs_headless"
EV_HEADLESS_PASS = "pipeline_headless_pass"
EV_HEADLESS_FAIL = "pipeline_headless_fail"
EV_HEADLESS_CHALLENGE = "pipeline_headless_challenge"
EV_UPLOAD = "pipeline_upload"           # Ship 2: one per upload drain (pipeline.upload)
EV_REGISTER = "pipeline_register"       # Ship 2: one per register run (pipeline.register)

# Printed word for a site that went to needs_po (PO 06-DEC: "headless fails not fails").
# Event kinds, status values and CSV values keep "fail"; only printed text uses this.
PO_REVIEW = "to PO review"

# Recipe pages needed among the sampled pending pages (PO 05-DEC: 3 of 5, crawl.recipe_gate.is_recipe_html).
SAMPLE_PAGES = 5
PASS_PAGES = 3


def move(conn, domain: str, *, frm: str, to: str, event: str, detail: str,
         tier: str | None = None) -> bool:
    """Set `status` (and `fetch_tier` when given) only if the site is still in `frm`. One event per move."""
    if tier is None:
        cur = conn.execute("UPDATE domains SET status=? WHERE domain=? AND status=?", (to, domain, frm))
    else:
        cur = conn.execute("UPDATE domains SET status=?, fetch_tier=? WHERE domain=? AND status=?",
                           (to, tier, domain, frm))
    if cur.rowcount != 1:
        return False
    db.log_event(conn, event, domain, detail)
    return True
