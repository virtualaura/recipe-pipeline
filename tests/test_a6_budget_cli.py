"""crawl/a6_fetch.py --budget-min reaches run_pass as budget_s (bounded named run, #598 Cookpad first download)."""
import crawl.a6_fetch as a6


def _capture(monkeypatch):
    seen = {}

    async def fake_run_pass(db_path, pass_limit, **kw):
        seen.update(kw, db_path=db_path, pass_limit=pass_limit)
        return {}
    monkeypatch.setattr(a6, "run_pass", fake_run_pass)
    return seen


def test_budget_min_passed_as_seconds(monkeypatch):
    seen = _capture(monkeypatch)
    a6.main(["--db", "x.db", "--domain", "cookpad.com", "--pass-limit", "50", "--budget-min", "30"])
    assert seen["budget_s"] == 1800 and seen["domains"] == ["cookpad.com"] and seen["pass_limit"] == 50


def test_no_budget_by_default(monkeypatch):
    seen = _capture(monkeypatch)
    a6.main(["--db", "x.db"])
    assert seen["budget_s"] is None and seen["domains"] is None
