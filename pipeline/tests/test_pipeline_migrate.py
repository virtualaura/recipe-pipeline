"""Ship 1 part A: only sites whose latest pause is a challenge pause move to needs_headless."""
from pipeline import migrate
from pipeline import states as S
from pipeline.__main__ import main


def _build(fx):
    fx.domain("challenge.com", "paused").urls("challenge.com", 4).event("challenge.com", S.EV_CHALLENGE)
    fx.domain("throttle.com", "paused").urls("throttle.com", 3).event("throttle.com", S.EV_THROTTLE)
    # challenge first, throttle later: latest is throttle -> stays
    fx.domain("c-then-t.com", "paused").event("c-then-t.com", S.EV_CHALLENGE).event("c-then-t.com", S.EV_THROTTLE)
    # throttle first, challenge later: latest is challenge -> moves
    fx.domain("t-then-c.com", "paused").urls("t-then-c.com", 2)
    fx.event("t-then-c.com", S.EV_THROTTLE).event("t-then-c.com", S.EV_CHALLENGE)
    # a later backpressure pause wins over an earlier challenge pause
    fx.domain("bp.com", "paused").event("bp.com", S.EV_CHALLENGE).event("bp.com", S.EV_BACKPRESSURE)
    fx.domain("nopause.com", "paused")
    fx.domain("already.com", S.NEEDS_HEADLESS).event("already.com", S.EV_CHALLENGE)
    fx.domain("crawl.com", "crawling").event("crawl.com", S.EV_CHALLENGE)
    fx.domain("browser.com", "browser").event("browser.com", S.EV_CHALLENGE)


def test_plan_counts(fx):
    _build(fx)
    c = migrate.summary(migrate.plan(fx.conn))
    assert c["paused_total"] == 6
    assert c["to_needs_headless"] == 2
    assert c["pending_to_needs_headless"] == 6
    assert c[S.EV_CHALLENGE] == 2 and c[S.EV_THROTTLE] == 2 and c[S.EV_BACKPRESSURE] == 1 and c["none"] == 1


def test_apply_moves_only_challenge_last(fx):
    _build(fx)
    moved = {r["domain"] for r in migrate.apply(fx.conn)}
    assert moved == {"challenge.com", "t-then-c.com"}
    assert fx.status("challenge.com") == (S.NEEDS_HEADLESS, "T1")
    assert fx.status("t-then-c.com") == (S.NEEDS_HEADLESS, "T1")
    for d in ("throttle.com", "c-then-t.com", "bp.com", "nopause.com"):
        assert fx.status(d)[0] == "paused", d
    assert fx.status("already.com")[0] == S.NEEDS_HEADLESS
    assert fx.status("crawl.com")[0] == "crawling"
    assert fx.status("browser.com")[0] == "browser"
    assert sorted(fx.events(S.EV_MIGRATE)) == ["challenge.com", "t-then-c.com"]


def test_apply_is_idempotent(fx):
    _build(fx)
    migrate.apply(fx.conn)
    assert migrate.apply(fx.conn) == []
    assert len(fx.events(S.EV_MIGRATE)) == 2


def test_cli_dry_run_writes_nothing(fx, capsys):
    _build(fx)
    assert main(["migrate", "--db", str(fx.path), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "to needs_headless 2" in out and "nothing written" in out
    assert fx.status("challenge.com")[0] == "paused"
    assert fx.events(S.EV_MIGRATE) == []


def test_cli_apply(fx, capsys):
    _build(fx)
    assert main(["migrate", "--db", str(fx.path), "--apply"]) == 0
    assert "moved 2 site(s)" in capsys.readouterr().out
    assert fx.status("challenge.com")[0] == S.NEEDS_HEADLESS
