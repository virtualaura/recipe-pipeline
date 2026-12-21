"""Ship 1 part D: `pipeline po` lists needs_po sites and hands only those to challenge_sites.batch."""
from fetch import challenge_sites
from pipeline import po
from pipeline import states as S
from pipeline.__main__ import main


def _build(fx):
    fx.domain("big.com", S.NEEDS_PO).urls("big.com", 7).urls("big.com", 2, status="fetched", prefix="k")
    fx.event("big.com", S.EV_HEADLESS_FAIL, "1/5 recipe pages (need 3)")
    fx.domain("small.com", S.NEEDS_PO).urls("small.com", 2)
    fx.domain("done.com", S.NEEDS_PO).urls("done.com", 3, status="uploaded")
    fx.domain("spinneys.com", S.NEEDS_PO).urls("spinneys.com", 9)          # SKIP_SITES (PO 05-DEC)
    fx.domain("paused.com", "paused").urls("paused.com", 9)
    fx.domain("nh.com", S.NEEDS_HEADLESS).urls("nh.com", 9)


def test_list(fx):
    _build(fx)
    rows = po.needs_po_sites(fx.conn)
    assert [r["domain"] for r in rows] == ["big.com", "small.com"]
    assert rows[0]["pending"] == 7 and rows[0]["kept"] == 2
    assert rows[0]["headless_test"] == "1/5 recipe pages (need 3)"


def test_challenge_sites_reads_needs_po_too(fx):
    """06-DEC (PO): `fetch.challenge_sites list/batch` is the one command for the manual review."""
    _build(fx)
    fx.domain("br.com", "browser").urls("br.com", 3)
    rows = challenge_sites.sites(fx.conn)
    assert {r["domain"] for r in rows} == {"big.com", "small.com", "paused.com", "br.com"}


def test_cli_list_opens_nothing(fx, tmp_path, monkeypatch, capsys):
    _build(fx)
    monkeypatch.setattr(po, "LIST_CSV", tmp_path / "needs-po.csv")
    called = []
    monkeypatch.setattr(challenge_sites, "batch", lambda *a, **k: called.append(a))
    assert main(["po", "--db", str(fx.path), "--list"]) == 0
    assert called == []
    assert "needs_po: 2 site(s)" in capsys.readouterr().out
    assert (tmp_path / "needs-po.csv").read_text().count("\n") == 3


def test_cli_batch_gets_only_needs_po(fx, tmp_path, monkeypatch):
    _build(fx)
    monkeypatch.setattr(po, "LIST_CSV", tmp_path / "needs-po.csv")
    monkeypatch.setattr(S, "CRAWL_NEW", fx.path)
    called = []
    monkeypatch.setattr(challenge_sites, "batch", lambda rows, *a: called.append(([r["domain"] for r in rows], a)))
    assert main(["po", "--db", str(fx.path), "--sites", "1"]) == 0
    assert called == [(["big.com"], (100, None, 300.0))]


def test_cli_refuses_batch_on_other_db(fx, tmp_path, monkeypatch):
    _build(fx)
    monkeypatch.setattr(po, "LIST_CSV", tmp_path / "needs-po.csv")
    monkeypatch.setattr(challenge_sites, "batch", lambda *a: (_ for _ in ()).throw(AssertionError("opened")))
    assert main(["po", "--db", str(fx.path)]) == 2
