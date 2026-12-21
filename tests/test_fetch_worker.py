"""B11 unit acceptance: staging writes, status transitions per failure
taxonomy, kill-switch honored mid-pass, challenge auto-pause. All fetchers
injected — no network, no browser."""

import asyncio
import gzip
import pathlib

import pytest

from common import db
from crawl import a6_fetch
from crawl.a6_fetch import MAX_ATTEMPTS, FetchWorker, _fetch_concurrency
from crawl.canonicalize import url_hash
from crawl.fetch import FetchResult
from crawl.politeness import PolitenessScheduler

RECIPE_HTML = (
    '<html><head><script type="application/ld+json">'
    '{"@type":"Recipe","name":"Pie"}</script></head>'
    "<body><h1>Pie</h1>" + "content " * 200 + "</body></html>"
)


def setup(tmp_path, fetch_tier="T2"):
    conn = db.init_crawl(tmp_path / "c.db")
    conn.execute(
        "INSERT INTO domains(domain, status, fetch_tier) VALUES ('example.com','crawling',?)",
        (fetch_tier,),
    )
    conn.commit()
    sched = PolitenessScheduler(default_delay=0.001, min_delay=0.001)
    return conn, tmp_path / "staging", sched


def add_url(conn, path="/recipes/pie"):
    c = f"https://example.com{path}"
    db.insert_url_if_new(conn, url_hash(c), "example.com", c, c, "sitemap")
    conn.commit()
    return url_hash(c)


def result(status=200, outcome="ok", html=RECIPE_HTML, shot=b"\xff\xd8x", error=None):
    return FetchResult(url="u", tier="T2", outcome=outcome, http_status=status,
                       html=html if outcome == "ok" else None,
                       screenshot=shot if outcome == "ok" else None, error=error)


def run(worker, domain="example.com", limit=10):
    return asyncio.run(worker.run_domain_pass(domain, limit))


def test_ok_fetch_stages_and_marks(tmp_path):
    conn, staging, sched = setup(tmp_path)
    h = add_url(conn)
    async def t2(url):
        return result()
    w = FetchWorker(conn, staging, sched, t2=t2)
    assert run(w) == 1
    row = conn.execute("SELECT * FROM urls").fetchone()
    assert row["status"] == "fetched" and row["tier_used"] == "T2"
    assert row["content_sha256"] and row["fetched_at"]
    html_file = staging / "example.com" / f"{h}.html.gz"
    assert gzip.decompress(html_file.read_bytes()).decode() == RECIPE_HTML
    assert (staging / "example.com" / f"{h}.jpg").read_bytes() == b"\xff\xd8x"


def test_gone_is_failed_no_retry(tmp_path):
    conn, staging, sched = setup(tmp_path)
    add_url(conn)
    async def t2(url):
        return result(status=404, outcome="error")
    w = FetchWorker(conn, staging, sched, t2=t2)
    run(w)
    row = conn.execute("SELECT status, last_error FROM urls").fetchone()
    assert row["status"] == "failed" and row["last_error"] == "gone"


def test_transient_errors_retry_then_fail(tmp_path):
    conn, staging, sched = setup(tmp_path)
    add_url(conn)
    async def t2(url):
        return result(status=500, outcome="error", error="http_500")
    w = FetchWorker(conn, staging, sched, t2=t2)
    for expected_status in ["pending", "pending", "failed"]:
        run(w)
        row = conn.execute("SELECT status, attempts FROM urls").fetchone()
        assert row["status"] == expected_status
    assert row["attempts"] == MAX_ATTEMPTS
    assert run(w) == 0                       # exhausted URLs never re-picked


def test_kill_switch_honored_mid_pass(tmp_path):
    conn, staging, sched = setup(tmp_path)
    for i in range(5):
        add_url(conn, f"/recipes/dish-{i}-of-many")
    calls = 0
    async def t2(url):
        nonlocal calls
        calls += 1
        db.set_domain_status(conn, "example.com", "paused")   # pause after first fetch
        return result()
    w = FetchWorker(conn, staging, sched, t2=t2)
    run(w)
    assert calls == 1                        # loop stopped at the status check
    assert conn.execute("SELECT count(*) FROM urls WHERE status='pending'").fetchone()[0] == 4


def test_challenge_rate_auto_pauses(tmp_path):
    conn, staging, sched = setup(tmp_path)
    for i in range(30):
        add_url(conn, f"/recipes/dish-{i}-of-many")
    async def t2(url):
        return result(status=403, outcome="error", error="http_403")
    w = FetchWorker(conn, staging, sched, t2=t2)
    run(w, limit=30)
    assert conn.execute("SELECT status FROM domains").fetchone()[0] == "paused"
    events = conn.execute(
        "SELECT count(*) FROM events WHERE kind='auto_pause_challenge_rate'"
    ).fetchone()[0]
    assert events >= 1


def test_challenge_rate_at_half_does_not_pause(tmp_path):
    """10/20 = 50% is not over CHALLENGE_PAUSE_FRACTION (must be strictly > 0.50)."""
    conn, staging, sched = setup(tmp_path)
    for i in range(20):
        add_url(conn, f"/recipes/dish-{i}-of-many")
    n = {"i": 0}

    async def t2(url):
        n["i"] += 1
        if n["i"] <= 10:
            return result(status=403, outcome="error", error="http_403")
        return result()

    w = FetchWorker(conn, staging, sched, t2=t2)
    run(w, limit=20)
    assert conn.execute("SELECT status FROM domains").fetchone()[0] == "crawling"


def test_challenge_rate_over_half_pauses(tmp_path):
    conn, staging, sched = setup(tmp_path)
    for i in range(20):
        add_url(conn, f"/recipes/dish-{i}-of-many")
    n = {"i": 0}

    async def t2(url):
        n["i"] += 1
        if n["i"] <= 11:
            return result(status=403, outcome="error", error="http_403")
        return result()

    w = FetchWorker(conn, staging, sched, t2=t2)
    run(w, limit=20)
    assert conn.execute("SELECT status FROM domains").fetchone()[0] == "paused"


def test_t1_tier_escalates_shell(tmp_path):
    conn, staging, sched = setup(tmp_path, fetch_tier="T1")
    add_url(conn)
    async def t1(url):
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200,
                           html='<html><body><div id="root"></div></body></html>')
    async def t2(url):
        return result()
    w = FetchWorker(conn, staging, sched, t1=t1, t2=t2)
    run(w)
    row = conn.execute("SELECT status, tier_used FROM urls").fetchone()
    assert row["status"] == "fetched" and row["tier_used"] == "T2"


def test_t1_only_no_escalation(tmp_path):
    # Def-19: with no T2 (t2=None), a JS-shell page is NOT escalated — the plain
    # T1 result is kept and tier_used stays T1. No BrowserPool exists to render.
    # `gate=False` isolates that path from B30 (a JS shell is not a recipe).
    conn, staging, sched = setup(tmp_path, fetch_tier="T1")
    add_url(conn)
    async def t1(url):
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200,
                           html='<html><body><div id="root"></div></body></html>')
    w = FetchWorker(conn, staging, sched, t1=t1, t2=None, gate=False)
    run(w)
    row = conn.execute("SELECT status, tier_used FROM urls").fetchone()
    assert row["status"] == "fetched" and row["tier_used"] == "T1"


def test_fetch_concurrency_bounded_by_ulimit(monkeypatch):
    # Def-15: fetch concurrency + client pool cap must be bounded by the OS FD
    # limit — not all crawling domains at once through a default 100-conn client.
    cfg = {"enumeration": {"enumerate_concurrency": 150}}
    monkeypatch.setattr(a6_fetch.resource, "getrlimit", lambda _: (256, 256))
    assert _fetch_concurrency(cfg) == (256 - 64) // 3        # low FD limit → capped to 64
    monkeypatch.setattr(a6_fetch.resource, "getrlimit", lambda _: (1_048_576, 1_048_576))
    assert _fetch_concurrency(cfg) == 150                    # high FD limit → the config cap


def test_run_pass_skips_domains_with_no_pending(tmp_path, monkeypatch):
    """Def-30: the old shape dispatched one task per `crawling` domain — on R11
    that was 2,862 no-ops per pass. Only domains holding work are queued."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db

    conn = _db.init_crawl(tmp_path / "c.db")
    for d in ("has.com", "empty.com"):
        conn.execute("INSERT INTO domains(domain, status) VALUES (?, 'crawling')", (d,))
    conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                 " VALUES ('u1','has.com','https://has.com/1','https://has.com/1','pending')")
    conn.commit(); conn.close()

    seen = []

    async def fake_domain_pass(self, domain, limit):
        seen.append(domain)
        c = _db.init_crawl(tmp_path / "c.db")
        c.execute("UPDATE urls SET status='uploaded' WHERE domain=?", (domain,))
        c.commit(); c.close()
        return 1

    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake_domain_pass)
    asyncio.run(a6_fetch.run_pass(str(tmp_path / "c.db"), pass_limit=10))
    assert seen == ["has.com"]                    # empty.com never dispatched


def test_run_pass_domain_flag_leaves_other_crawling_hosts(tmp_path, monkeypatch):
    """`--domain` must not enqueue other status='crawling' hosts. The refiller
    used `domains_with_work()` over the whole DB; without the filter it would
    pull them in mid-drain."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db

    conn = _db.init_crawl(tmp_path / "c.db")
    for d in ("keep.com", "other.com"):
        conn.execute("INSERT INTO domains(domain, status) VALUES (?, 'crawling')", (d,))
        conn.execute(
            "INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
            " VALUES (?,?,?,?, 'pending')",
            (f"u-{d}", d, f"https://{d}/1", f"https://{d}/1"))
    conn.commit(); conn.close()

    seen = []

    async def fake_domain_pass(self, domain, limit):
        seen.append(domain)
        c = _db.init_crawl(tmp_path / "c.db")
        c.execute("UPDATE urls SET status='fetched' WHERE domain=?", (domain,))
        c.commit(); c.close()
        return 1

    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake_domain_pass)
    asyncio.run(a6_fetch.run_pass(
        str(tmp_path / "c.db"), pass_limit=10, domains=["keep.com"]))
    assert seen == ["keep.com"]
    conn = _db.init_crawl(tmp_path / "c.db")
    rows = {r["domain"]: r["status"] for r in conn.execute(
        "SELECT domain, status FROM urls")}
    assert rows["keep.com"] == "fetched"
    assert rows["other.com"] == "pending"


def test_run_pass_requeues_a_domain_that_still_has_work(tmp_path, monkeypatch):
    """Def-30: a domain that used its per-turn share but still holds URLs used to
    wait for the whole pass to finish — on R11 the machine idled at in-flight 2
    for the tail of a 1,272 s pass. It is now re-queued immediately."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db

    conn = _db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain, status) VALUES ('deep.com','crawling')")
    for i in range(25):
        conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                     " VALUES (?,?,?,?, 'pending')",
                     (f"u{i}", "deep.com", f"https://deep.com/{i}", f"https://deep.com/{i}"))
    conn.commit(); conn.close()

    turns = {"n": 0}

    async def fake_domain_pass(self, domain, limit):
        turns["n"] += 1
        c = _db.init_crawl(tmp_path / "c.db")
        rows = [r[0] for r in c.execute(
            "SELECT url_hash FROM urls WHERE domain=? AND status='pending' LIMIT ?",
            (domain, limit))]
        c.executemany("UPDATE urls SET status='uploaded' WHERE url_hash=?", [(h,) for h in rows])
        c.commit(); c.close()
        return len(rows)

    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake_domain_pass)
    stats = asyncio.run(a6_fetch.run_pass(str(tmp_path / "c.db"), pass_limit=10))
    assert turns["n"] == 3                        # 10 + 10 + 5, all within one drain
    assert stats["deep.com"] == 25
    conn = _db.init_crawl(tmp_path / "c.db")
    assert conn.execute("SELECT COUNT(*) FROM urls WHERE status='pending'").fetchone()[0] == 0


def test_run_pass_does_not_requeue_a_paused_domain(tmp_path, monkeypatch):
    """B26 can pause a domain mid-drain; the queue must respect that."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db

    conn = _db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain, status) VALUES ('x.com','crawling')")
    for i in range(20):
        conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                     " VALUES (?,?,?,?, 'pending')",
                     (f"u{i}", "x.com", f"https://x.com/{i}", f"https://x.com/{i}"))
    conn.commit(); conn.close()

    async def fake_domain_pass(self, domain, limit):
        c = _db.init_crawl(tmp_path / "c.db")
        rows = [r[0] for r in c.execute(
            "SELECT url_hash FROM urls WHERE domain=? AND status='pending' LIMIT ?",
            (domain, limit))]
        c.executemany("UPDATE urls SET status='uploaded' WHERE url_hash=?", [(h,) for h in rows])
        c.execute("UPDATE domains SET status='paused' WHERE domain=?", (domain,))  # B26 fires
        c.commit(); c.close()
        return len(rows)

    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake_domain_pass)
    asyncio.run(a6_fetch.run_pass(str(tmp_path / "c.db"), pass_limit=5))
    conn = _db.init_crawl(tmp_path / "c.db")
    assert conn.execute("SELECT COUNT(*) FROM urls WHERE status='pending'").fetchone()[0] == 15


def test_throttled_domain_releases_its_worker(tmp_path, monkeypatch):
    """Def-31 (second half): a host in backoff must not pin a worker. 100 URLs at a
    30 s delay would hold one of N workers for 50 minutes."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db
    from crawl.politeness import PolitenessScheduler

    conn = _db.init_crawl(tmp_path / "c.db")
    for d in ("slow.com", "fast.com"):
        conn.execute("INSERT INTO domains(domain, status) VALUES (?, 'crawling')", (d,))
        for i in range(4):
            conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                         " VALUES (?,?,?,?, 'pending')",
                         (f"{d}{i}", d, f"https://{d}/{i}", f"https://{d}/{i}"))
    conn.commit(); conn.close()

    order = []

    async def fake_domain_pass(self, domain, limit):
        # slow.com is deep in backoff, so run_domain_pass must return immediately
        if self.sched.wait_time(domain) > a6_fetch.DEFER_AFTER_S:
            return 0
        order.append(domain)
        c = _db.init_crawl(tmp_path / "c.db")
        c.execute("UPDATE urls SET status='uploaded' WHERE domain=?", (domain,))
        c.commit(); c.close()
        return 4

    real_init = PolitenessScheduler.__init__

    def patched_init(self, *a, **k):
        real_init(self, *a, **k)
        self.record_response("slow.com", "throttled", retry_after=8.0)

    monkeypatch.setattr(PolitenessScheduler, "__init__", patched_init)
    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake_domain_pass)
    asyncio.run(a6_fetch.run_pass(str(tmp_path / "c.db"), pass_limit=10))

    # The healthy domain is served without waiting on the throttled one, and the
    # throttled one is deferred rather than dropped — it is fetched once its
    # backoff expires, which is why this asserts ordering, not that it is untouched.
    assert order[0] == "fast.com"
    assert "slow.com" in order


def test_throttle_does_not_burn_an_attempt(tmp_path, monkeypatch):
    """Def-36: a 429 says 'come back later', not 'this URL is bad'. Counting it
    against MAX_ATTEMPTS burned 12,662 URLs to `failed`."""
    import asyncio
    from crawl import a6_fetch
    from crawl.fetch import FetchResult
    from common import db as _db
    from crawl.politeness import PolitenessScheduler

    conn = _db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain, status, fetch_tier) VALUES ('x.com','crawling','T1')")
    conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                 " VALUES ('u1','x.com','https://x.com/1','https://x.com/1','pending')")
    conn.commit()

    async def throttled(url):
        return FetchResult(url=url, tier="T1", outcome="throttled", http_status=429)

    w = a6_fetch.FetchWorker(conn, tmp_path / "staging", PolitenessScheduler(), t1=throttled)
    row = conn.execute("SELECT * FROM urls WHERE url_hash='u1'").fetchone()
    asyncio.run(w.process("x.com", row))
    got = conn.execute("SELECT status, attempts FROM urls WHERE url_hash='u1'").fetchone()
    assert got["status"] == "pending"      # still retryable
    assert got["attempts"] == 0            # the 429 cost nothing

    # a real error still counts
    async def broken(url):
        return FetchResult(url=url, tier="T1", outcome="error", http_status=500)
    w2 = a6_fetch.FetchWorker(conn, tmp_path / "staging", PolitenessScheduler(), t1=broken)
    row = conn.execute("SELECT * FROM urls WHERE url_hash='u1'").fetchone()
    asyncio.run(w2.process("x.com", row))
    assert conn.execute("SELECT attempts FROM urls WHERE url_hash='u1'").fetchone()[0] == 1


def test_backed_off_domain_is_snoozed_not_respun(tmp_path, monkeypatch):
    """Def-36: re-queueing a backed-off domain immediately made every worker cycle
    it — 156,474 deferrals in 7,214 s. It now leaves the queue until its backoff
    expires, and the refiller returns it."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db
    from crawl.politeness import PolitenessScheduler

    conn = _db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain, status) VALUES ('slow.com','crawling')")
    for i in range(3):
        conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                     " VALUES (?,?,?,?, 'pending')",
                     (f"s{i}", "slow.com", f"https://slow.com/{i}", f"https://slow.com/{i}"))
    conn.commit(); conn.close()

    real_init = PolitenessScheduler.__init__

    def patched(self, *a, **k):
        real_init(self, *a, **k)
        self.record_response("slow.com", "throttled", retry_after=7.0)
    monkeypatch.setattr(PolitenessScheduler, "__init__", patched)

    turns = {"n": 0}

    async def fake(self, domain, limit):
        turns["n"] += 1
        c = _db.init_crawl(tmp_path / "c.db")
        c.execute("UPDATE urls SET status='uploaded' WHERE domain=?", (domain,))
        c.commit(); c.close()
        return 3
    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake)

    asyncio.run(a6_fetch.run_pass(str(tmp_path / "c.db"), pass_limit=10))
    # It was snoozed, woken by the refiller once the backoff expired, then served
    # exactly once — not spun through hundreds of deferrals.
    assert turns["n"] == 1
    conn = _db.init_crawl(tmp_path / "c.db")
    assert conn.execute("SELECT COUNT(*) FROM urls WHERE status='pending'").fetchone()[0] == 0


def test_top_up_fires_while_a_domain_is_snoozed(tmp_path, monkeypatch):
    """Def-37: the refiller's gate skipped top_up() whenever ANY domain was
    snoozed. In production some domain is snoozed almost continuously (normal
    per-domain politeness delay), so top_up never ran once in a 9h live run
    and the working set could never refill. `slow.com` stays snoozed for the
    whole test — top_up must still fire and its domain must still get served."""
    import asyncio
    from crawl import a6_fetch
    from common import db as _db
    from crawl.politeness import PolitenessScheduler

    dbp = tmp_path / "c.db"
    conn = _db.init_crawl(dbp)
    conn.execute("INSERT INTO domains(domain, status) VALUES ('slow.com','crawling')")
    conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                 " VALUES ('s0','slow.com','https://slow.com/0','https://slow.com/0','pending')")
    conn.commit(); conn.close()

    real_init = PolitenessScheduler.__init__

    def patched(self, *a, **k):
        real_init(self, *a, **k)
        # Backoff far longer than the test runs — slow.com must stay snoozed
        # for the entire test, the exact condition that starved top-up live.
        self.record_response("slow.com", "throttled", retry_after=100.0)
    monkeypatch.setattr(PolitenessScheduler, "__init__", patched)

    async def fake(self, domain, limit):
        c = _db.init_crawl(dbp)
        c.execute("UPDATE urls SET status='uploaded' WHERE domain=?", (domain,))
        c.commit(); c.close()
        return 1
    monkeypatch.setattr(a6_fetch.FetchWorker, "run_domain_pass", fake)

    calls = {"top_up": 0}

    async def top_up():
        calls["top_up"] += 1
        if calls["top_up"] == 1:
            c = _db.init_crawl(dbp)
            c.execute("INSERT INTO domains(domain, status) VALUES ('new.com','crawling')")
            c.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status)"
                       " VALUES ('n0','new.com','https://new.com/0','https://new.com/0','pending')")
            c.commit(); c.close()
        return 1

    async def run():
        try:
            await asyncio.wait_for(
                a6_fetch.run_pass(str(dbp), pass_limit=10, top_up=top_up), timeout=8.0)
        except asyncio.TimeoutError:
            pass  # expected: slow.com never wakes, so the drain never completes on its own

    asyncio.run(run())

    assert calls["top_up"] >= 1, "top_up must fire even while a domain is snoozed"
    conn = _db.init_crawl(dbp)
    assert conn.execute(
        "SELECT status FROM urls WHERE url_hash='n0'").fetchone()[0] == "uploaded", (
        "the domain top_up loaded must still get enumerated and served mid-drain")


# --- Def-48: a host that only throttles pauses itself ------------------------

def _throttle_worker(conn, staging, sched, status):
    async def t1(url):
        return FetchResult(url=url, tier="T1", outcome="error",
                           http_status=status, html=None, screenshot=None,
                           error=f"http_{status}")
    return FetchWorker(conn, staging, sched, t1=t1, t2=None)


def test_endless_503_pauses_the_domain(tmp_path):
    """Def-36 stopped 503 consuming an attempt, so the host retried forever."""
    conn, staging, sched = setup(tmp_path, fetch_tier="T1")
    for i in range(a6_fetch.THROTTLE_PAUSE_STREAK + 5):
        add_url(conn, f"/recipes/{i}")
    w = _throttle_worker(conn, staging, sched, 503)
    run(w, limit=a6_fetch.THROTTLE_PAUSE_STREAK + 5)

    assert conn.execute(
        "SELECT status FROM domains WHERE domain='example.com'").fetchone()[0] == "paused"
    assert conn.execute(
        "SELECT COUNT(*) FROM events WHERE kind='auto_pause_throttled'").fetchone()[0] == 1
    # the URLs are untouched — still pending, no attempts burned (Def-36 holds)
    assert conn.execute(
        "SELECT COUNT(*) FROM urls WHERE status='pending' AND attempts=0"
    ).fetchone()[0] > 0


def test_a_few_throttles_do_not_pause(tmp_path):
    conn, staging, sched = setup(tmp_path, fetch_tier="T1")
    for i in range(3):
        add_url(conn, f"/recipes/{i}")
    w = _throttle_worker(conn, staging, sched, 429)
    run(w, limit=3)
    assert conn.execute(
        "SELECT status FROM domains WHERE domain='example.com'").fetchone()[0] == "crawling"


def test_one_good_fetch_resets_the_streak(tmp_path):
    conn, staging, sched = setup(tmp_path, fetch_tier="T1")
    total = a6_fetch.THROTTLE_PAUSE_STREAK * 2
    for i in range(total):
        add_url(conn, f"/recipes/{i}")
    calls = {"n": 0}

    async def t1(url):
        calls["n"] += 1
        # one success every few requests — a slow host, not a dead one
        if calls["n"] % 5 == 0:
            return FetchResult(url=url, tier="T1", outcome="ok", http_status=200,
                               html=RECIPE_HTML, screenshot=None, error=None)
        return FetchResult(url=url, tier="T1", outcome="error", http_status=503,
                           html=None, screenshot=None, error="http_503")

    w = FetchWorker(conn, staging, sched, t1=t1, t2=None)
    run(w, limit=total)
    assert conn.execute(
        "SELECT status FROM domains WHERE domain='example.com'").fetchone()[0] == "crawling"


def test_force_t2_skips_t1(tmp_path):
    """Def-51: a logged-in Chromium session must not first hit T1 (that is the 403)."""
    conn, staging, sched = setup(tmp_path, fetch_tier="T1")
    add_url(conn)
    calls = {"t1": 0, "t2": 0}

    async def t1(url):
        calls["t1"] += 1
        return result(status=403, outcome="error", error="http_403")

    async def t2(url):
        calls["t2"] += 1
        return result()

    w = FetchWorker(conn, staging, sched, t1=t1, t2=t2, force_t2=True)
    run(w)
    assert calls == {"t1": 0, "t2": 1}
    row = conn.execute("SELECT status, tier_used FROM urls").fetchone()
    assert row["status"] == "fetched" and row["tier_used"] == "T2"


def test_run_pass_storage_state_requires_domain(tmp_path):
    import pytest
    db.init_crawl(tmp_path / "c.db").close()
    with pytest.raises(ValueError, match="requires --domain"):
        asyncio.run(a6_fetch.run_pass(
            str(tmp_path / "c.db"), pass_limit=10, storage_state="/nope.json"))


def test_run_pass_storage_state_opens_pool_when_t1_only(tmp_path, monkeypatch):
    opened = {}

    class FakePool:
        def __init__(self, size=None, storage_state=None):
            opened["state"] = storage_state

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def render(self, url):
            return FetchResult(url=url, tier="T2", outcome="ok", http_status=200,
                               html=RECIPE_HTML, screenshot=b"\xff\xd8x")

    monkeypatch.setattr(a6_fetch, "BrowserPool", FakePool)
    conn = db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain, status) VALUES ('wsj.com','crawling')")
    conn.execute(
        "INSERT INTO urls(url_hash, domain, url, canonical_url, status) VALUES"
        " ('w','wsj.com','https://wsj.com/recipes/a','https://wsj.com/recipes/a','pending')")
    conn.commit()
    conn.close()
    state = tmp_path / "wsj.json"
    state.write_text("{}", encoding="utf-8")
    asyncio.run(a6_fetch.run_pass(
        str(tmp_path / "c.db"), pass_limit=10,
        domains=["wsj.com"], storage_state=str(state)))
    assert opened["state"] == str(state)
    conn = db.init_crawl(tmp_path / "c.db")
    row = conn.execute("SELECT status, tier_used FROM urls").fetchone()
    assert row["status"] == "fetched" and row["tier_used"] == "T2"
    conn.close()



def test_run_pass_cdp_url_requires_domain(tmp_path):
    import asyncio, pytest
    from crawl import a6_fetch
    with pytest.raises(ValueError):
        asyncio.run(a6_fetch.run_pass(str(tmp_path / "c.db"), 1, cdp_url="http://127.0.0.1:1"))


@pytest.mark.parametrize("error", [
    "TargetClosedError: BrowserContext.new_page: Target page, context or browser has been closed",
    "Exception: Page.goto: Connection closed while reading from the driver",          # Chrome crash 05-DEC 16:10
    "Exception: Page.goto: Route.abort: Connection closed while reading from the driver",
])
def test_browser_closed_leaves_row_and_flags_stop(tmp_path, error):
    # 05-DEC: a closed Chrome burned attempts on 2,925 URLs, then on 2,419 more; now the row is untouched.
    conn, staging, sched = setup(tmp_path)
    add_url(conn)
    async def t2(url):
        return result(status=None, outcome="error", error=error)
    w = FetchWorker(conn, staging, sched, t2=t2)
    for _ in range(MAX_ATTEMPTS + 1):
        run(w)
    row = conn.execute("SELECT status, attempts, last_error FROM urls").fetchone()
    assert row["status"] == "pending" and row["attempts"] == 0 and row["last_error"] is None
    assert w.browser_gone
