"""State-database layer (SSOT § C.1, § D.1).

Two SQLite databases hold all pipeline state:
  discovery.db — candidate domains + qualification evidence (Phase 1)
  crawl.db     — per-domain crawl policy, URL frontier, event log (Phase 2)

Every write helper is idempotent: re-running any component against the same
data changes nothing. All connections use WAL so readers never block the
single writer.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import datetime, timezone

BUSY_TIMEOUT_MS = 30_000   # Def-17: the continuous A7 upload thread writes crawl.db
                           # concurrently with the crawl; a longer wait lets a writer
                           # ride out a lock burst instead of erroring "database is locked"

DISCOVERY_SCHEMA = """
CREATE TABLE IF NOT EXISTS candidates (
  domain TEXT PRIMARY KEY,           -- registrable domain (publicsuffix2) — key, not scope
  discovered_via TEXT NOT NULL,      -- json array: ["cc","serp","graph","seed","aggregator"]
  observed_urls TEXT,                -- json array: full recipe-page URLs from any channel
  first_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
  domain TEXT PRIMARY KEY REFERENCES candidates(domain),
  dns_ok INTEGER, http_ok INTEGER,
  languages TEXT,
  language TEXT,                     -- B5.7: primary detected language, filterable per use case
  language_source TEXT,              -- B14b: how `language` was decided —
                                     -- 'tld'|'agreement'|'body_over_html'|'html_lang'
                                     -- |'body_text'|'geo_suspect'|'none'. Ranking treats
                                     -- a weak determination differently from a strong one.
  final_url TEXT,                    -- 18-JUL: homepage URL after redirects. Stored, not
                                     -- interpreted: geo-redirects (weber.com → /CH/de/home/)
                                     -- record the crawler's location as the site's language.
                                     -- Which domains redirect is then a query, not a heuristic.
  recipe_path_prefixes TEXT,
  crawl_host TEXT,                   -- 19-JUL: the host serving the sampled recipes
                                     -- (e.g. life.wolt.com), which can differ from the
                                     -- registrable domain. Enumeration crawls THIS host,
                                     -- not `domain`. NULL until backfilled/qualified.
  sitemap_urls TEXT,
  est_recipe_count INTEGER,
  est_method TEXT,                   -- 'sitemap' | 'cc' | 'sample_extrapolation'
  jsonld_rate REAL,
  robots_txt TEXT,
  robots_excluded_prefixes TEXT,
  robots_crawl_delay REAL,
  bot_protection TEXT,               -- 'none'|'cloudflare_challenge'|'403_wall'|'rate_limited'
  paywall_markers INTEGER,
  is_recipe_site TEXT,               -- 'yes'|'no'|'ambiguous'|'limited_data'|'blocked' (B5.8)
  recipe_content_confirmed INTEGER,  -- B20: 1 if a sampled page has an ingredient list,
                                     -- 0 if checked and none, NULL if no stored HTML. Gates
                                     -- the crawl set (D-3); does NOT change is_recipe_site
  classifier_notes TEXT,
  qualified_at TEXT
);
CREATE TABLE IF NOT EXISTS cc_sample_urls (  -- B16: real URLs from the local CC scan
  domain TEXT NOT NULL,                      -- A1 kept only counts and threw the paths
  url TEXT NOT NULL,                         -- away, so qualification had to re-ask the
  matched_prefix TEXT,                       -- CDX API for data already downloaded —
  crawl TEXT,                                -- one rate-limited host serialising 200
  PRIMARY KEY (domain, url)                  -- concurrent domains (R4.2 stall, 18-JUL)
);
CREATE INDEX IF NOT EXISTS idx_cc_sample_urls_domain ON cc_sample_urls(domain);
CREATE TABLE IF NOT EXISTS cc_url_files_done (  -- B16 resumability, separate from A1's
  crawl TEXT NOT NULL,                          -- cc_files_done: the two passes scan the
  file TEXT NOT NULL,                           -- same files for different data and must
  done_at TEXT NOT NULL,                        -- not mark each other complete
  PRIMARY KEY (crawl, file)
);
CREATE TABLE IF NOT EXISTS cc_files_done (   -- A1 resumability: one row per finished parquet file
  crawl TEXT NOT NULL,
  file TEXT NOT NULL,
  done_at TEXT NOT NULL,
  PRIMARY KEY (crawl, file)
);
CREATE TABLE IF NOT EXISTS cc_counts (       -- per-domain URL counts, per crawl snapshot
  domain TEXT NOT NULL,
  crawl TEXT NOT NULL,
  matched_prefix TEXT,
  url_count INTEGER NOT NULL,
  PRIMARY KEY (domain, crawl, matched_prefix)
);
"""

CRAWL_SCHEMA = """
CREATE TABLE IF NOT EXISTS domains (
  domain TEXT PRIMARY KEY,
  status TEXT NOT NULL DEFAULT 'queued',
    -- queued|enumerating|crawling|paused|… ('done' retired, Ship 6)
  fetch_tier TEXT NOT NULL DEFAULT 'T2',
  crawl_delay REAL NOT NULL DEFAULT 1.0,
  batch INTEGER,
  notes TEXT
);
CREATE TABLE IF NOT EXISTS urls (
  url_hash TEXT PRIMARY KEY,          -- sha1(canonical_url)
  domain TEXT NOT NULL,
  url TEXT NOT NULL,
  canonical_url TEXT NOT NULL,
  discovered_via TEXT,                -- sitemap|hreflang|pathcrawl
  status TEXT NOT NULL DEFAULT 'pending',
    -- pending|fetched|uploaded|failed
  http_status INTEGER,
  tier_used TEXT,
  content_sha256 TEXT,
  gcs_html TEXT,
  gcs_png TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  fetched_at TEXT
);
CREATE INDEX IF NOT EXISTS urls_domain_status ON urls(domain, status);
CREATE TABLE IF NOT EXISTS events (
  ts TEXT NOT NULL,
  domain TEXT,
  kind TEXT NOT NULL,
  detail TEXT
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str | pathlib.Path) -> sqlite3.Connection:
    """Open a connection with the settings every component must use."""
    conn = sqlite3.connect(path, timeout=BUSY_TIMEOUT_MS / 1000)
    conn.row_factory = sqlite3.Row
    conn.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_discovery(path: str | pathlib.Path) -> sqlite3.Connection:
    conn = connect(path)
    conn.executescript(DISCOVERY_SCHEMA)
    # B5.7: additive migration for databases created before the language column.
    # CREATE TABLE IF NOT EXISTS won't add a column to an existing evidence table.
    cols = {r[1] for r in conn.execute("PRAGMA table_info(evidence)")}
    if "language" not in cols:
        conn.execute("ALTER TABLE evidence ADD COLUMN language TEXT")
    if "final_url" not in cols:   # 18-JUL: same additive pattern for final_url
        conn.execute("ALTER TABLE evidence ADD COLUMN final_url TEXT")
    if "language_source" not in cols:                              # B14b
        conn.execute("ALTER TABLE evidence ADD COLUMN language_source TEXT")
    if "crawl_host" not in cols:      # 19-JUL: crawl the recipe host, not the registrable domain
        conn.execute("ALTER TABLE evidence ADD COLUMN crawl_host TEXT")
    if "recipe_content_confirmed" not in cols:                     # B20, 20-JUL
        conn.execute("ALTER TABLE evidence ADD COLUMN recipe_content_confirmed INTEGER")
    conn.commit()
    return conn


def cc_url_file_is_done(conn: sqlite3.Connection, crawl: str, file: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM cc_url_files_done WHERE crawl=? AND file=?", (crawl, file)
    ).fetchone() is not None


def cc_add_sample_urls(
    conn: sqlite3.Connection, crawl: str, file: str,
    rows: list[tuple[str, str, str]], per_domain_cap: int,
) -> int:
    """Insert (domain, url, matched_prefix) rows and mark the file done in ONE
    transaction — same atomicity as A1's counts: an interrupted run loses at
    most the file in flight, and a rerun skips what is already stored.

    The cap is enforced against what is already in the table, not just against
    this file: 1,200 files each contributing a few URLs for a popular domain
    would otherwise store thousands. Qualification samples ~5 per domain."""
    inserted = 0
    have = {
        r[0]: r[1] for r in conn.execute(
            "SELECT domain, count(*) FROM cc_sample_urls GROUP BY domain"
        )
    }
    for domain, url, prefix in rows:
        if have.get(domain, 0) >= per_domain_cap:
            continue
        cur = conn.execute(
            "INSERT OR IGNORE INTO cc_sample_urls(domain, url, matched_prefix, crawl)"
            " VALUES (?,?,?,?)",
            (domain, url, prefix, crawl),
        )
        if cur.rowcount:
            have[domain] = have.get(domain, 0) + 1
            inserted += 1
    conn.execute(
        "INSERT OR REPLACE INTO cc_url_files_done(crawl, file, done_at) VALUES (?,?,?)",
        (crawl, file, utcnow()),
    )
    conn.commit()
    return inserted


def cc_sample_urls_for(conn: sqlite3.Connection, domain: str, limit: int = 20) -> list[str]:
    return [
        r[0] for r in conn.execute(
            "SELECT url FROM cc_sample_urls WHERE domain=? LIMIT ?", (domain, limit)
        )
    ]


def init_crawl(path: str | pathlib.Path) -> sqlite3.Connection:
    conn = connect(path)
    conn.executescript(CRAWL_SCHEMA)
    conn.commit()
    return conn


# --- discovery.db helpers ---------------------------------------------------

def upsert_candidate(
    conn: sqlite3.Connection,
    domain: str,
    via: str,
    observed_url: str | None = None,
) -> None:
    """Insert or merge a candidate. discovered_via accumulates as a set;
    observed_urls accumulates without duplicates. Idempotent."""
    row = conn.execute(
        "SELECT discovered_via, observed_urls FROM candidates WHERE domain=?",
        (domain,),
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO candidates(domain, discovered_via, observed_urls, first_seen_at)"
            " VALUES (?,?,?,?)",
            (
                domain,
                json.dumps([via]),
                json.dumps([observed_url] if observed_url else []),
                utcnow(),
            ),
        )
        return
    vias = set(json.loads(row["discovered_via"]))
    urls = list(json.loads(row["observed_urls"] or "[]"))
    changed = False
    if via not in vias:
        vias.add(via)
        changed = True
    if observed_url and observed_url not in urls:
        urls.append(observed_url)
        changed = True
    if changed:
        conn.execute(
            "UPDATE candidates SET discovered_via=?, observed_urls=? WHERE domain=?",
            (json.dumps(sorted(vias)), json.dumps(urls), domain),
        )


def write_evidence(conn: sqlite3.Connection, domain: str, **fields) -> None:
    """Insert-or-replace the evidence row for a domain. One atomic row per
    domain (SSOT § C.5); qualified_at is set here unless supplied."""
    fields.setdefault("qualified_at", utcnow())
    cols = ["domain", *fields.keys()]
    conn.execute(
        f"INSERT OR REPLACE INTO evidence({','.join(cols)})"
        f" VALUES ({','.join('?' * len(cols))})",
        (domain, *fields.values()),
    )
    conn.commit()


def mark_cc_file_done(conn: sqlite3.Connection, crawl: str, file: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO cc_files_done(crawl, file, done_at) VALUES (?,?,?)",
        (crawl, file, utcnow()),
    )


def cc_file_is_done(conn: sqlite3.Connection, crawl: str, file: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM cc_files_done WHERE crawl=? AND file=?", (crawl, file)
        ).fetchone()
        is not None
    )


def cc_add_file_counts(
    conn: sqlite3.Connection,
    crawl: str,
    file: str,
    rows: list[tuple[str, str, int]],   # (domain, matched_prefix, url_count)
) -> bool:
    """Add one parquet file's aggregated counts and mark the file done — in
    ONE transaction, so a crash can never half-count a file. Returns False
    (no-op) when the file is already done: reruns are idempotent."""
    if cc_file_is_done(conn, crawl, file):
        return False
    with conn:
        conn.executemany(
            "INSERT INTO cc_counts(domain, crawl, matched_prefix, url_count)"
            " VALUES (?,?,?,?)"
            " ON CONFLICT(domain, crawl, matched_prefix)"
            " DO UPDATE SET url_count = url_count + excluded.url_count",
            [(d, crawl, p, c) for d, p, c in rows],
        )
        conn.execute(
            "INSERT INTO cc_files_done(crawl, file, done_at) VALUES (?,?,?)",
            (crawl, file, utcnow()),
        )
    return True


def promote_cc_candidates(conn: sqlite3.Connection, min_count: int) -> int:
    """Upsert every domain at/above the noise floor as a candidate
    (discovered_via 'cc'). Idempotent. Returns the number of qualifying domains."""
    rows = conn.execute(
        "SELECT domain FROM cc_counts GROUP BY domain HAVING sum(url_count) >= ?",
        (min_count,),
    ).fetchall()
    for row in rows:
        upsert_candidate(conn, row["domain"], "cc")
    conn.commit()
    return len(rows)


# --- crawl.db helpers --------------------------------------------------------

def insert_url_if_new(
    conn: sqlite3.Connection,
    url_hash: str,
    domain: str,
    url: str,
    canonical_url: str,
    discovered_via: str,
) -> bool:
    """INSERT OR IGNORE into the frontier. Returns True if the row is new."""
    from pipeline.crawl_scope import allowed_url
    if not allowed_url(domain, canonical_url or url):
        return False
    cur = conn.execute(
        "INSERT OR IGNORE INTO urls(url_hash, domain, url, canonical_url, discovered_via)"
        " VALUES (?,?,?,?,?)",
        (url_hash, domain, url, canonical_url, discovered_via),
    )
    return cur.rowcount == 1


def set_domain_status(conn: sqlite3.Connection, domain: str, status: str) -> None:
    allowed = {"queued", "enumerating", "crawling", "paused"}   # Ship 6 (PO 09-DEC): 'done' retired
    if status not in allowed:
        raise ValueError(f"invalid domain status: {status}")
    conn.execute("UPDATE domains SET status=? WHERE domain=?", (status, domain))
    conn.commit()


def log_event(
    conn: sqlite3.Connection, kind: str, domain: str | None = None, detail: str = ""
) -> None:
    conn.execute(
        "INSERT INTO events(ts, domain, kind, detail) VALUES (?,?,?,?)",
        (utcnow(), domain, kind, detail),
    )
