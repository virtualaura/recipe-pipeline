"""B3 acceptance: rate ceiling, backoff doubling, recovery floor — simulated clock."""

import pytest

from crawl.politeness import PolitenessScheduler


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture()
def clock():
    return FakeClock()


@pytest.fixture()
def sched(clock):
    return PolitenessScheduler(
        default_delay=1.0, max_delay=30.0, min_delay=1.0,
        speedup_after_ok=50, clock=clock,
    )


def test_never_more_than_one_request_per_delay(sched, clock):
    assert sched.try_acquire("example.com") is True
    assert sched.try_acquire("example.com") is False        # same instant
    clock.advance(0.99)
    assert sched.try_acquire("example.com") is False        # just under
    clock.advance(0.02)
    assert sched.try_acquire("example.com") is True         # 1.01s elapsed


def test_wait_time_reports_remaining(sched, clock):
    sched.try_acquire("example.com")
    assert sched.wait_time("example.com") == pytest.approx(1.0)
    clock.advance(0.6)
    assert sched.wait_time("example.com") == pytest.approx(0.4)
    clock.advance(1.0)
    assert sched.wait_time("example.com") == 0.0


def test_throttle_doubles_and_caps(sched):
    for expected in [2.0, 4.0, 8.0, 16.0, 30.0, 30.0]:      # cap at 30
        sched.record_response("example.com", "throttled")
        assert sched.current_delay("example.com") == expected


def test_recovery_needs_full_ok_streak(sched):
    sched.record_response("example.com", "throttled")
    sched.record_response("example.com", "throttled")       # delay 4.0
    for _ in range(49):
        sched.record_response("example.com", "ok")
    assert sched.current_delay("example.com") == 4.0        # streak not complete
    sched.record_response("example.com", "ok")              # 50th
    assert sched.current_delay("example.com") == 3.0        # 4.0 * 0.75


def test_error_resets_streak_without_backoff(sched):
    sched.record_response("example.com", "throttled")       # delay 2.0
    for _ in range(49):
        sched.record_response("example.com", "ok")
    sched.record_response("example.com", "error")
    assert sched.current_delay("example.com") == 2.0        # unchanged
    for _ in range(49):
        sched.record_response("example.com", "ok")
    assert sched.current_delay("example.com") == 2.0        # streak restarted
    sched.record_response("example.com", "ok")
    assert sched.current_delay("example.com") == 1.5


def test_recovery_floors_at_min_delay(sched):
    for _ in range(50):
        sched.record_response("example.com", "ok")
    assert sched.current_delay("example.com") == 1.0        # never below min


def test_robots_delay_raises_floor(sched):
    sched.set_robots_delay("example.com", 5.0)
    assert sched.current_delay("example.com") == 5.0
    sched.record_response("example.com", "throttled")       # 10.0
    for _ in range(50):
        sched.record_response("example.com", "ok")
    assert sched.current_delay("example.com") == 7.5
    for _ in range(200):
        sched.record_response("example.com", "ok")
    assert sched.current_delay("example.com") == 5.0        # robots floor holds


def test_robots_delay_below_min_is_ignored(sched):
    sched.set_robots_delay("example.com", 0.1)
    assert sched.current_delay("example.com") == 1.0        # min_delay wins


def test_domains_are_independent(sched, clock):
    assert sched.try_acquire("a.com") is True
    assert sched.try_acquire("b.com") is True               # a's slot doesn't block b
    sched.record_response("a.com", "throttled")
    assert sched.current_delay("a.com") == 2.0
    assert sched.current_delay("b.com") == 1.0


def test_invalid_outcome_rejected(sched):
    with pytest.raises(ValueError):
        sched.record_response("example.com", "fine")


def test_retry_after_sets_the_next_allowed_time():
    """Def-31: the server's own answer beats blind doubling."""
    from crawl.politeness import PolitenessScheduler
    t = {"now": 0.0}
    s = PolitenessScheduler(default_delay=1.0, max_delay=30.0, min_delay=1.0,
                            clock=lambda: t["now"])
    assert s.try_acquire("x.com") is True
    s.record_response("x.com", "throttled", retry_after=12.0)
    assert 11.9 < s.wait_time("x.com") <= 12.0
    t["now"] = 12.1
    assert s.try_acquire("x.com") is True


def test_retry_after_is_capped_at_max_delay():
    """A server asking for an hour is answered with max_delay, not obeyed literally."""
    from crawl.politeness import PolitenessScheduler
    t = {"now": 0.0}
    s = PolitenessScheduler(default_delay=1.0, max_delay=30.0, min_delay=1.0,
                            clock=lambda: t["now"])
    s.record_response("x.com", "throttled", retry_after=3600.0)
    assert s.wait_time("x.com") <= 30.0


def test_throttled_still_doubles_when_no_header_is_sent():
    from crawl.politeness import PolitenessScheduler
    s = PolitenessScheduler(default_delay=1.0, max_delay=30.0, min_delay=1.0)
    s.record_response("x.com", "throttled")
    assert s.current_delay("x.com") == 2.0


def test_failures_do_not_count_toward_a_speedup():
    """Regression for the Def-31 root cause: a6_fetch recorded 'ok' after every
    fetch, so failures counted as successes and the delay was cut by 0.75 every
    50 responses — the crawler accelerated while being rate-limited."""
    from crawl.politeness import PolitenessScheduler
    s = PolitenessScheduler(default_delay=4.0, max_delay=30.0, min_delay=1.0,
                            speedup_after_ok=5)
    for _ in range(4):
        s.record_response("x.com", "ok")
    s.record_response("x.com", "error")          # resets the streak
    for _ in range(4):
        s.record_response("x.com", "ok")
    assert s.current_delay("x.com") == 4.0       # no speedup: the streak never reached 5
