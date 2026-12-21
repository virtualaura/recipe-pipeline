"""Ship 5f: pipeline-owned settings, week spend cap for template learn (CC-PIPELINE-SHIP5f-PROMPT-08DEC2026.md).

No model session, no `claude -p /usage`, no network: settings.json and pace.json are temp files (conftest
pipeline_settings_sandbox), the week % is a fake reader, the learn child a fake that ends at once.

Ship 5g (PO 08-DEC) took learn out of `pipeline run`: the tests that synced pace.json, applied overrides and checked
the week cap through the run were removed; the same checks run against `pipeline templates learn` in
test_pipeline_ship5g.py. The settings file, `pipeline settings` and `pipeline status` tests stay here.
"""
from __future__ import annotations

import asyncio
import json
import re
import subprocess

import pytest

from common.config import ROOT
from pipeline import __main__ as cli
from pipeline import run as pr
from pipeline import settings as psettings
from pipeline import templates as ptpl
from pipeline.tests.test_pipeline_run import render_fn
from pipeline.tests.test_pipeline_ship5 import FakePass, go

SHIP5F_BASE = "e47b6e430"   # last commit before the Ship 5f build


@pytest.fixture
def tlogs(tmp_path):
    return {"apply": tmp_path / "remeasure-stdout.txt", "learn": tmp_path / "stdout.txt"}   # v14b #621


def quick_children(monkeypatch, sb):
    """Fake spawn; records the pace.json content at the moment learn starts."""
    seen = {}

    async def spawn(*cmd, **k):
        n = "apply" if str(ptpl.APPLY) in cmd else "learn"
        seen[n] = list(cmd)
        if n == "learn":
            seen["pace_at_start"] = json.loads((sb / "pace.json").read_text())

        class P:
            pid, returncode = 999999, 0

            async def wait(self):
                return 0
        return P()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return seen


def learn_run(fx, tmp_path, tlogs, **k):
    fx.domain("a.com").urls("a.com", 2)
    return go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), learn_templates=True,
              template_logs=tlogs, **k)


# --- 1. defaults ------------------------------------------------------------------------------------------------

def test_committed_settings_file_holds_todays_values():
    committed = json.loads((ROOT / "pipeline/settings.json").read_text())
    assert committed == {"week_target": 60, "pace_margin": 3, "min_pages_template": 50} == psettings.DEFAULTS
    pace = json.loads(subprocess.run(["git", "show", f"{SHIP5F_BASE}:phase4/cc-headless/loop/pace.json"], cwd=ROOT,
                                     capture_output=True, text=True).stdout or "{}")
    if pace:
        assert pace == {"week_target": committed["week_target"], "pace_margin": committed["pace_margin"]}


def test_min_pages_template_default_equals_cc_loop_min_pages():
    src = (ROOT / "phase4/cc-headless/cc_loop.py").read_text()
    assert int(re.search(r"^MIN_PAGES = (\d+)", src, re.M).group(1)) == psettings.DEFAULTS["min_pages_template"]


def test_missing_file_gives_defaults_not_cc_loop_99(pipeline_settings_sandbox):
    assert not psettings.PATH.exists()
    s = psettings.load()
    assert s["week_target"] == 60 and s["pace_margin"] == 3


def test_bad_values_refused(pipeline_settings_sandbox):
    for bad in ({"week_target": 0}, {"week_target": 101}, {"pace_margin": -1}, {"week_target": "x"}, {"nope": 1}):
        with pytest.raises(psettings.SettingsError):
            psettings.save(bad)
    assert not psettings.PATH.exists()


# --- 2. pipeline settings writes the file and syncs pace.json ---------------------------------------------------

def test_settings_command_writes_file_and_syncs_pace(pipeline_settings_sandbox, capsys):
    sb = pipeline_settings_sandbox
    (sb / "pace.json").write_text(json.dumps({"week_target": 60, "pace_margin": 3}))
    assert cli.main(["settings", "--week-target", "40"]) == 0
    assert json.loads((sb / "settings.json").read_text()) == {"week_target": 40, "pace_margin": 3,
                                                               "min_pages_template": 50}
    assert json.loads((sb / "pace.json").read_text()) == {"week_target": 40, "pace_margin": 3}
    out = capsys.readouterr().out
    assert "wrote week_target 40" in out and "week_target 40 · pace_margin 3 · min_pages_template 50" in out
    assert "written from pipeline settings" in out


def test_settings_command_shows_without_writing(pipeline_settings_sandbox, capsys):
    assert cli.main(["settings"]) == 0
    assert not psettings.PATH.exists()
    assert "week_target 60 · pace_margin 3" in capsys.readouterr().out


def test_settings_command_refuses_bad_value(pipeline_settings_sandbox, capsys):
    assert cli.main(["settings", "--week-target", "150"]) == 2
    assert "not written" in capsys.readouterr().out and not psettings.PATH.exists()


def test_sync_keeps_other_pace_keys(pipeline_settings_sandbox):
    sb = pipeline_settings_sandbox
    (sb / "pace.json").write_text(json.dumps({"week_target": 99, "pace_margin": 3, "other": 1}))
    assert psettings.sync_pace({"week_target": 60, "pace_margin": 3}) is True
    assert json.loads((sb / "pace.json").read_text()) == {"week_target": 60, "pace_margin": 3, "other": 1}
    assert psettings.sync_pace({"week_target": 60, "pace_margin": 3}) is False


# --- 3. learn spawn syncs pace.json first --------------------------------------------------------------------------

# --- 4. week at or over the cap: learn not started -------------------------------------------------------------------

def test_week_reader_parses_usage_text():
    class R:
        stdout = json.dumps({"result": "Current session: 12% used · resets 3pm (Europe/Oslo)\n"
                                       "Current week (all models): 41% used · resets Dec 11, 9am (Europe/Oslo)"})
    assert psettings.week_pct_from_usage(lambda *a, **k: R()) == 41
    assert psettings.week_pct_from_usage(lambda *a, **k: (_ for _ in ()).throw(OSError("no claude"))) is None
    assert psettings.USAGE_CMD[:3] == ["claude", "-p", "/usage"]


# --- 5. status and settings print the cap ------------------------------------------------------------------------------

def test_status_command_prints_cap(fx, monkeypatch, capsys):
    monkeypatch.setattr(psettings, "read_week_pct", lambda *a, **k: 33)
    assert cli.main(["status", "--db", str(fx.path)]) == 0
    assert "settings: week_target 60 · pace_margin 3 · learn week 33% / cap 60%" in capsys.readouterr().out


def test_status_command_usage_unreadable(fx, capsys):
    assert cli.main(["status", "--db", str(fx.path)]) == 0
    assert "learn cap 60% (usage n/a)" in capsys.readouterr().out


# --- 6. surgical ------------------------------------------------------------------------------------------------------

def test_template_code_and_working_pipeline_code_unchanged_since_ship5f_base():
    paths = ["phase4/cc-templates/", ":(exclude)phase4/cc-templates/templates/",   # saved templates: loop output "phase4/cc-headless/remeasure_loop.py", "phase4/cc-headless/cc_loop.py",
             "phase4/cc-headless/cc_loop_v2.py", "phase4/cc-headless/loop/pace.json", "fetch/overnight_capture_v2.py",
             "fetch/challenge_sites.py", "pipeline/db_writer.py", "pipeline/upload.py", "pipeline/plain.py",
             "crawl/a6_fetch.py"]   # v14b: pipeline/templates.py left out (#621 LOGS line; test_pipeline_ship5g pins it)
    r = subprocess.run(["git", "diff", "--stat", SHIP5F_BASE, "--", *paths], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    assert r.stdout == ""
