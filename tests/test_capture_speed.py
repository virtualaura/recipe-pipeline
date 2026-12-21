"""Capture speed (21-OCT): DNS lookups on their own pool with a cache; a pass budget that ends the drain without
waiting on backed-off hosts; mid-pass top-up so the slots stay busy. No network."""
import asyncio
import socket

from common import db
from crawl import a6_fetch


def test_dns_answer_cached_failure_not_cached(monkeypatch):
    calls = []

    def fake_gai(host, port, family=0, type=0, proto=0, flags=0):
        calls.append(host)
        if host == 'bad.com' and calls.count('bad.com') == 1:
            raise socket.gaierror(8, 'nodename nor servname provided')
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('192.0.2.1', port))]

    monkeypatch.setattr(socket, 'getaddrinfo', fake_gai)

    async def go():
        loop = asyncio.get_running_loop()
        pool = a6_fetch.install_dns_cache(loop, threads=4)
        try:
            a = await loop.getaddrinfo('ok.com', 443, type=socket.SOCK_STREAM)
            b = await loop.getaddrinfo('ok.com', 443, type=socket.SOCK_STREAM)
            try:
                await loop.getaddrinfo('bad.com', 443)
            except socket.gaierror:
                pass
            c = await loop.getaddrinfo('bad.com', 443)
        finally:
            pool.shutdown(wait=False)
        return a, b, c

    a, b, c = asyncio.run(go())
    assert a == b and c
    assert calls == ['ok.com', 'bad.com', 'bad.com']


def seed(path, domains):
    conn = db.init_crawl(path)
    for d in domains:
        conn.execute("INSERT INTO domains(domain, status) VALUES (?, 'crawling')", (d,))
        conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status) VALUES (?,?,?,?, 'pending')",
                     (f'u-{d}', d, f'https://{d}/1', f'https://{d}/1'))
    conn.commit()
    conn.close()


def test_budget_ends_pass_while_a_domain_is_snoozed(tmp_path, monkeypatch):
    path = tmp_path / 'c.db'
    seed(path, ['slow.com'])
    monkeypatch.setattr(a6_fetch.PolitenessScheduler, 'wait_time', lambda self, d: 100.0)   # always in backoff
    topped = []

    async def top_up():
        topped.append(1)
        return 0

    asyncio.run(asyncio.wait_for(a6_fetch.run_pass(str(path), pass_limit=10, top_up=top_up, budget_s=0), 10))
    conn = db.init_crawl(path)
    assert conn.execute("SELECT status FROM urls").fetchone()[0] == 'pending'   # left for the next pass
    assert topped == []


def test_budget_stops_another_turn_while_pages_remain(tmp_path, monkeypatch):
    path = tmp_path / 'c.db'
    seed(path, ['busy.com'])
    calls = []

    async def fake_domain_pass(self, domain, limit):
        calls.append(domain)
        await asyncio.sleep(1.5)            # the budget runs out during this turn
        return 1

    # Ship 5b (08-DEC): with budget_s=0 the queued domain is not started at all (hard stop),
    # so the turn starts inside a 1 s budget and must not get a second one.
    monkeypatch.setattr(a6_fetch.FetchWorker, 'run_domain_pass', fake_domain_pass)
    asyncio.run(asyncio.wait_for(
        a6_fetch.run_pass(str(path), pass_limit=10, budget_s=1.0), 10))
    assert calls == ['busy.com']
    conn = db.init_crawl(path)
    assert conn.execute("SELECT status FROM urls").fetchone()[0] == 'pending'


def test_top_up_mid_pass_feeds_new_domains(tmp_path, monkeypatch):
    path = tmp_path / 'c.db'
    seed(path, ['first.com'])
    monkeypatch.setattr(a6_fetch, 'REFILL_INTERVAL_S', 0.05)
    seen = []

    async def fake_domain_pass(self, domain, limit):
        seen.append(domain)
        c = db.init_crawl(path)
        c.execute("UPDATE urls SET status='uploaded' WHERE domain=?", (domain,))
        c.commit()
        c.close()
        return 1

    async def top_up():
        if 'second.com' in seen or len(seen) == 0:
            return 0
        conn = db.init_crawl(path)
        added = conn.execute("SELECT COUNT(*) FROM domains WHERE domain='second.com'").fetchone()[0] == 0
        conn.close()
        if added:
            seed(path, ['second.com'])
        return int(added)

    monkeypatch.setattr(a6_fetch.FetchWorker, 'run_domain_pass', fake_domain_pass)
    asyncio.run(asyncio.wait_for(a6_fetch.run_pass(str(path), pass_limit=10, top_up=top_up, budget_s=60), 20))
    assert seen == ['first.com', 'second.com']
