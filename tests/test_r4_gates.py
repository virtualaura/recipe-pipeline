"""R4 rollout gates — the abort conditions must actually fire.

PO 18-JUL: "add some force to the gates". A threshold that is only written in a
plan costs two days of bad rows before a human reads the report; these halt the
batch. Baseline is CAL2 #7 (B5.8, fresh 100): 74 yes / 0 no / 6 ambiguous /
16 limited_data / 4 blocked."""

import pytest

from discovery.r4_gates import BASELINE, BatchGate, GateThresholds


def feed(gate, verdict, n, fetched=3, seconds=1.0):
    for _ in range(n):
        gate.record(verdict, fetched=fetched, seconds=seconds)


def test_a_healthy_batch_matching_the_baseline_does_not_halt():
    gate = BatchGate()
    feed(gate, "yes", 74)
    feed(gate, "ambiguous", 6)
    feed(gate, "limited_data", 16)
    feed(gate, "blocked", 4)
    assert not gate.halted
    assert gate.rate("yes") == pytest.approx(0.74)


def test_rates_are_not_judged_before_the_sample_is_real():
    """Three blocked domains in a row is not evidence of a wall."""
    gate = BatchGate()
    feed(gate, "blocked", 3)
    assert not gate.halted          # 100% blocked, but n=3


def test_an_early_blocked_cluster_that_decays_does_not_halt():
    """The R4.3 shape. Volume ordering front-loads large sites, which carry the
    most bot protection, so the cumulative rate hit 28% at 60 domains and
    settled at 12% by 250. Cumulative rates punished that forever; a rolling
    window ages it out."""
    gate = BatchGate()
    feed(gate, "blocked", 12)
    feed(gate, "yes", 38)
    feed(gate, "blocked", 10)
    feed(gate, "yes", 40)
    feed(gate, "blocked", 8)
    feed(gate, "yes", 142)
    assert not gate.halted
    assert gate.rate("blocked") == pytest.approx(0.12)


def test_gates_judge_the_window_not_the_whole_batch():
    gate = BatchGate()
    feed(gate, "blocked", 100)      # early: whole batch blocked
    feed(gate, "yes", 100)          # window is now entirely healthy
    assert gate.window_rate("blocked") == 0.0
    assert gate.rate("blocked") == pytest.approx(0.5)


def test_being_walled_halts_the_batch():
    """A sustained wall: the last 100 domains are mostly blocked."""
    gate = BatchGate()
    feed(gate, "yes", 100)
    feed(gate, "blocked", 60)       # window is now 60% blocked
    assert gate.halted
    assert "blocked rate" in gate.halted_reason


def test_sampling_failure_halts_the_batch():
    gate = BatchGate()
    feed(gate, "yes", 100)
    feed(gate, "limited_data", 60)  # window is now 60% limited_data
    assert gate.halted
    assert "limited_data" in gate.halted_reason


def test_collapsed_yes_rate_halts_the_batch():
    """A qualifier defect looks like this: everything still fetches, nothing
    qualifies."""
    gate = BatchGate()
    feed(gate, "yes", 100)
    feed(gate, "ambiguous", 90)     # window is 10% yes
    assert gate.halted
    assert "yes rate" in gate.halted_reason


def test_dead_streak_halts_immediately_at_any_sample_size():
    """Network down or a rate-limit wall: nothing fetches. This must not wait
    for min_sample — 25 dead domains means the run is broken now."""
    gate = BatchGate()
    feed(gate, "blocked", 25, fetched=0)
    assert gate.halted
    assert "consecutive" in gate.halted_reason
    assert gate.total == 25         # tripped well before min_sample of 50


def test_a_dead_streak_resets_on_a_successful_fetch():
    """Site variety produces short runs of failures; only a sustained streak is
    a defect. Rate gates are held off here so this tests the streak alone."""
    gate = BatchGate(GateThresholds(min_sample=10_000))
    for _ in range(10):
        feed(gate, "blocked", 20, fetched=0)
        feed(gate, "yes", 1, fetched=5)
    assert not gate.halted
    assert gate.worst_streak == 20
    assert gate.dead_streak == 0


def test_slow_per_domain_latency_alone_does_not_halt():
    """D-1: domains run 200-concurrent, so summed per-domain seconds says nothing
    about how fast a batch finishes. The R4.2 rerun averaged 137 s per domain
    while completing 54.9 domains/min, and the old latency gate halted it."""
    gate = BatchGate()
    feed(gate, "yes", 60, seconds=200.0)
    assert not gate.halted


def test_throughput_gate_halts_a_batch_that_is_not_progressing():
    import time as _t
    gate = BatchGate()
    gate.started_at = _t.monotonic() - 600        # ten minutes of wall clock
    feed(gate, "yes", 100, seconds=1.0)           # only 100 domains → 10/min
    gate.thresholds.min_domains_per_minute = 10.0
    gate.halted_reason = gate._breach()
    assert gate.halted
    assert "domains/min" in gate.halted_reason


def test_rate_is_not_judged_in_the_first_minute():
    """A rate computed over the first seconds of a batch is noise."""
    gate = BatchGate()
    feed(gate, "yes", 60, seconds=1.0)
    assert gate.domains_per_minute() is None
    assert not gate.halted


def test_a_healthy_fast_batch_does_not_halt():
    import time as _t
    gate = BatchGate()
    gate.started_at = _t.monotonic() - 120        # two minutes
    feed(gate, "yes", 110, seconds=137.0)         # 55/min, high latency
    assert not gate.halted
    assert gate.domains_per_minute() > 50


def test_thresholds_are_wide_enough_for_normal_variation():
    """A tier-3 batch legitimately differs from the English baseline. Gates must
    catch broken runs, not merely surprising ones."""
    gate = BatchGate()
    feed(gate, "yes", 45)           # 45% yes — well below baseline 74%
    feed(gate, "limited_data", 35)  # 35% limited_data — double the baseline
    feed(gate, "blocked", 20)       # 20% blocked — 5x the baseline
    assert not gate.halted


def test_halt_is_sticky_and_reported_once():
    gate = BatchGate()
    feed(gate, "blocked", 100)
    first = gate.halted_reason
    feed(gate, "yes", 100)          # a later healthy run does not un-halt it
    assert gate.halted_reason == first


def test_drift_report_shows_every_verdict_against_the_baseline():
    gate = BatchGate()
    feed(gate, "yes", 50)
    feed(gate, "blocked", 50)
    report = "\n".join(gate.drift_report())
    for verdict in BASELINE:
        assert verdict in report
    assert "+46%" in report         # blocked 50% vs baseline 4%
    assert "HALTED" in report
    assert "resume" in report       # the operator is told recovery is free


def test_custom_thresholds_are_honoured():
    gate = BatchGate(GateThresholds(min_sample=10, max_blocked_rate=0.10))
    feed(gate, "blocked", 10)
    assert gate.halted


def test_gate_actually_stops_the_batch_loop(tmp_path, monkeypatch):
    """The tally halting is not enough — qualify_many must stop starting new
    domains. Simulates a total network wall: every domain fetches nothing."""
    import asyncio
    import json

    from common import db
    from discovery import a4_qualify

    conn = db.init_discovery(tmp_path / "d.db")
    for i in range(200):
        db.upsert_candidate(conn, f"d{i:03}.com", "cc")
    conn.commit()          # upsert_candidate does not commit; evidence FKs need these
    conn.close()

    started = []

    async def fake_qualify_domain(domain, *a, **kw):
        started.append(domain)
        return a4_qualify.QualifyResult(
            domain=domain,
            evidence={
                "is_recipe_site": "blocked",
                "classifier_notes": json.dumps({"fetched": 0}),
            },
        )

    monkeypatch.setattr(a4_qualify, "qualify_domain", fake_qualify_domain)
    gate = BatchGate()
    targets = [(f"d{i:03}.com", []) for i in range(200)]
    asyncio.run(a4_qualify.qualify_many(
        targets, str(tmp_path / "d.db"), via=None, gate=gate
    ))

    assert gate.halted and "consecutive" in gate.halted_reason
    # 200 domains queued, but the run stops near the 25-domain dead streak.
    # Concurrency lets in-flight domains finish, so allow headroom — the point
    # is that it stopped early, not that it stopped at exactly 25.
    assert len(started) < 200
    assert gate.total < 100


# --- live progress output (PO 18-JUL: a running batch must not look frozen) ---

def test_batch_prints_a_line_per_domain_and_a_final_summary(tmp_path, monkeypatch, capsys):
    import asyncio
    import json

    from common import db
    from discovery import a4_qualify

    conn = db.init_discovery(tmp_path / "d.db")
    for i in range(5):
        db.upsert_candidate(conn, f"d{i}.com", "cc")
    conn.commit()
    conn.close()

    async def fake_qualify_domain(domain, *a, **kw):
        return a4_qualify.QualifyResult(
            domain=domain,
            evidence={"is_recipe_site": "yes", "language": "en",
                      "language_source": "tld",
                      "classifier_notes": json.dumps({"fetched": 5})},
        )

    monkeypatch.setattr(a4_qualify, "qualify_domain", fake_qualify_domain)
    asyncio.run(a4_qualify.qualify_many(
        [(f"d{i}.com", []) for i in range(5)], str(tmp_path / "d.db"),
        via=None, gate=BatchGate(), progress=True,
    ))
    out = capsys.readouterr().out
    assert "Qualifying 5 domains" in out
    for i in range(5):
        assert f"d{i}.com" in out          # every domain reported as it finishes
    assert "[5/5]" in out                  # counter reaches the total
    assert "yes 5" in out                  # running tally travels with each line
    assert "Batch finished: 5/5" in out


def test_heartbeat_reports_while_domains_are_still_in_flight(tmp_path, monkeypatch, capsys):
    """With 200 domains in flight a slow cohort produces minutes of silence.
    The heartbeat must speak even when nothing has completed."""
    import asyncio
    import json

    from common import db
    from discovery import a4_qualify

    conn = db.init_discovery(tmp_path / "d.db")
    db.upsert_candidate(conn, "slow.com", "cc")
    conn.commit()
    conn.close()

    monkeypatch.setattr(a4_qualify, "HEARTBEAT_S", 0.05)

    async def slow_qualify_domain(domain, *a, **kw):
        await asyncio.sleep(0.3)           # nothing completes for 6 heartbeats
        return a4_qualify.QualifyResult(
            domain=domain,
            evidence={"is_recipe_site": "yes",
                      "classifier_notes": json.dumps({"fetched": 5})},
        )

    monkeypatch.setattr(a4_qualify, "qualify_domain", slow_qualify_domain)
    asyncio.run(a4_qualify.qualify_many(
        [("slow.com", [])], str(tmp_path / "d.db"),
        via=None, gate=BatchGate(), progress=True,
    ))
    out = capsys.readouterr().out
    assert "… running" in out
    assert "domains/min" in out


def test_from_db_keeps_the_audit_dump_out_of_the_terminal(tmp_path, monkeypatch, capsys):
    """PO 18-JUL after R4.1: the per-domain audit block is CAL-era output. At R4
    scale a 5,000-domain chunk would be ~5 MB of terminal text. Terminal gets
    progress + drift; the file keeps everything."""
    import json
    import sys

    from common import db
    from discovery import a4_qualify

    conn = db.init_discovery(tmp_path / "d.db")
    for i in range(3):
        db.upsert_candidate(conn, f"d{i}.com", "cc")
        db.cc_add_file_counts(conn, "c1", f"f{i}", [(f"d{i}.com", "/recipes/", 10)])
    conn.commit()
    conn.close()

    async def fake_qualify_domain(domain, *a, **kw):
        return a4_qualify.QualifyResult(
            domain=domain,
            evidence={"is_recipe_site": "yes", "language": "en",
                      "language_source": "tld", "jsonld_rate": 1.0,
                      "classifier_notes": json.dumps(
                          {"fetched": 5, "sample_urls": ["https://x/secret-detail"]})},
        )

    monkeypatch.setattr(a4_qualify, "qualify_domain", fake_qualify_domain)
    report = tmp_path / "r.md"
    monkeypatch.setattr(sys, "argv", [
        "a4_qualify", "--from-db", "--language-tier", "1",
        "--db", str(tmp_path / "d.db"), "--report", str(report),
    ])
    a4_qualify.main()

    out = capsys.readouterr().out
    assert "secret-detail" not in out          # audit detail stays off screen
    assert "[3/3]" in out                      # progress still shown
    assert "| verdict |" in out                # drift table still shown
    assert str(report) in out                  # and the terminal says where detail is

    written = report.read_text()
    assert "secret-detail" in written          # the file keeps everything
    assert "| verdict |" in written


def test_csv_and_domains_runs_keep_the_full_audit_output(tmp_path, monkeypatch, capsys):
    """CAL-style commands are unchanged — that review workflow still wants it."""
    import json
    import sys

    from discovery import a4_qualify

    async def fake_qualify_domain(domain, *a, **kw):
        return a4_qualify.QualifyResult(
            domain=domain,
            evidence={"is_recipe_site": "yes",
                      "classifier_notes": json.dumps(
                          {"fetched": 5, "sample_urls": ["https://x/secret-detail"]})},
        )

    monkeypatch.setattr(a4_qualify, "qualify_domain", fake_qualify_domain)
    monkeypatch.setattr(sys, "argv", [
        "a4_qualify", "--domains", "example.com", "--db", str(tmp_path / "d.db"),
    ])
    a4_qualify.main()
    assert "secret-detail" in capsys.readouterr().out
