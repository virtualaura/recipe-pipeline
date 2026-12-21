"""A named --domain may fetch seed-run. The capture loop, which passes no domain, may not."""
from crawl.a6_fetch import domain_in_this_pass, domain_status_sql


def test_seed_run_only_when_the_host_is_named():
    assert domain_in_this_pass("crawling", named=False)
    assert domain_in_this_pass("crawling", named=True)
    assert not domain_in_this_pass("seed-run", named=False)
    assert domain_in_this_pass("seed-run", named=True)
    assert not domain_in_this_pass("paused", named=True)
    assert "seed-run" in domain_status_sql(True)
    assert "seed-run" not in domain_status_sql(False)


def test_browser_status_only_when_named():
    # challenge_sites: a PO-solved site is fetched only by its own named pass.
    assert domain_in_this_pass("browser", named=True)
    assert not domain_in_this_pass("browser", named=False)
    assert "'browser'" in domain_status_sql(True)
    assert "browser" not in domain_status_sql(False)
