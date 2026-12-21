"""Ship 5f: pipeline-owned settings. pipeline/settings.json is the one file a person (or a later UI) edits.

  week_target         % of the weekly Claude limit template learn may use by the weekly reset (cc_loop week cap)
  pace_margin         % above cc_loop's straight pace line still allowed
  min_pages_template  English pages a site needs for a template session. Listed only: the value in force is
                      cc_loop.MIN_PAGES (50); nothing reads this key yet (pipeline/README.md, settings audit)

Set:  ./venv/bin/python -m pipeline settings --week-target 60 --pace-margin 3   (writes this file, syncs pace.json)
Show: ./venv/bin/python -m pipeline settings

cc_loop.py (not edited) reads phase4/cc-headless/loop/pace.json at every check. The pipeline writes that file from
these settings (sync_pace) when `pipeline settings` saves and before `pipeline run --learn-templates` starts learn;
pace.json is a sync target, not edited by hand. A missing settings file means DEFAULTS (not cc_loop's own 99 %).

Week usage is the same meter cc_loop and po_pipeline_dashboard.py read: `claude -p /usage` (no model tokens),
its "Current week (all models): N% used" line (cc_loop.usage / parse_usage). Unreadable -> None, printed n/a.
"""
from __future__ import annotations

import json
import re
import subprocess

from common.config import ROOT

PATH = ROOT / "pipeline" / "settings.json"
PACE = ROOT / "phase4" / "cc-headless" / "loop" / "pace.json"
DEFAULTS = {"week_target": 60, "pace_margin": 3, "min_pages_template": 50}
PACE_KEYS = ("week_target", "pace_margin")
USAGE_CMD = ["claude", "-p", "/usage", "--output-format", "json", "--strict-mcp-config", "--no-session-persistence"]
WEEK_RE = re.compile(r"Current week \(all models\): (\d+)% used")      # as cc_loop.parse_usage


class SettingsError(ValueError):
    pass


def _num(v):
    return int(v) if float(v) == int(float(v)) else float(v)


def check(values: dict) -> dict:
    """Known keys only; week_target in (0, 100], pace_margin >= 0, min_pages_template >= 1."""
    unknown = set(values) - set(DEFAULTS)
    if unknown:
        raise SettingsError(f"unknown setting(s): {', '.join(sorted(unknown))}; known: {', '.join(DEFAULTS)}")
    out = {}
    for k, v in values.items():
        try:
            out[k] = _num(v)
        except (TypeError, ValueError):
            raise SettingsError(f"{k}: not a number ({v!r})") from None
    if "week_target" in out and not 0 < out["week_target"] <= 100:
        raise SettingsError(f"week_target must be above 0 and at most 100, not {out['week_target']}")
    if "pace_margin" in out and out["pace_margin"] < 0:
        raise SettingsError(f"pace_margin must be 0 or more, not {out['pace_margin']}")
    if "min_pages_template" in out and out["min_pages_template"] < 1:
        raise SettingsError(f"min_pages_template must be 1 or more, not {out['min_pages_template']}")
    return out


def load(path=None) -> dict:
    """DEFAULTS, overridden by the file when it exists."""
    p = path or PATH
    s = dict(DEFAULTS)
    if p.exists():
        try:
            s.update(check(json.loads(p.read_text())))
        except json.JSONDecodeError as e:
            raise SettingsError(f"{p}: not valid JSON ({e})") from None
    return s


def save(changes: dict, path=None) -> dict:
    """Merge `changes` into the file (other keys kept); returns the new settings."""
    p = path or PATH
    s = load(p)
    s.update(check(changes))
    p.write_text(json.dumps(s, indent=2) + "\n")
    return s


def sync_pace(s: dict, pace_path=None) -> bool:
    """Write week_target and pace_margin to cc_loop's pace.json (other keys kept). True when the file changed."""
    p = pace_path or PACE
    try:
        cur = json.loads(p.read_text())
    except (OSError, ValueError):
        cur = {}
    new = dict(cur, **{k: s[k] for k in PACE_KEYS})
    if new == cur:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(new))
    return True


def read_week_pct() -> int | None:
    """Week % from `claude -p /usage` (cc_loop's meter); None when it cannot be read."""
    return week_pct_from_usage(subprocess.run)


def week_pct_from_usage(runner) -> int | None:
    try:
        r = runner(USAGE_CMD, cwd="/private/tmp", capture_output=True, text=True, timeout=120)
        m = WEEK_RE.search(json.loads(r.stdout)["result"])
        return int(m.group(1)) if m else None
    except Exception:
        return None


def describe_learn(s: dict, week: int | None) -> str:
    if week is None:
        return f"learn cap {_num(s['week_target'])}% (usage n/a)"
    return f"learn week {week}% / cap {_num(s['week_target'])}%"


def show(s: dict, path=None) -> str:
    return (f"pipeline settings ({path or PATH}): " + " · ".join(f"{k} {_num(v)}" for k, v in s.items()))
