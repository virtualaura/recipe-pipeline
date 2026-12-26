"""pipeline records --trace / --calls: without the flags every step starts exactly as before; with them, through run_traced.py."""
import argparse
import csv
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from pipeline import records as rec

PY, ROOT = sys.executable, rec.ROOT


@pytest.fixture(autouse=True)
def no_trace(monkeypatch):
    monkeypatch.setattr(rec, "TRACE", None)
    monkeypatch.setattr(rec, "CALLS", None)
    monkeypatch.setattr(rec, "COVERAGE", None)


def started(tmp_path, monkeypatch):
    """The commands one_part starts for a part with one English recipe; no program runs."""
    got, part = [], tmp_path / "p0"
    part.mkdir()
    (part / "urls.txt").write_text("https://a.com/1\n")

    def run(cmd, cwd, stdout, stderr):
        got.append((cmd, Path(cwd)))
        name = Path(stdout.name).stem
        if name == "load":
            (part / "load").mkdir()
            con = sqlite3.connect(part / "load/recipes.db")
            con.execute("CREATE TABLE recipes (url, language)")
            con.execute("INSERT INTO recipes VALUES ('https://a.com/1', 'en')")
            con.commit()
        if name == "dry":
            (part / "dry").mkdir()
            csv.writer(open(part / "dry/summary.csv", "w")).writerow(["lines", 1])
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(rec.subprocess, "run", run)
    monkeypatch.setattr(rec, "record_dropped", lambda *a: [])
    monkeypatch.setattr(rec, "reviewed_languages", lambda db: 0)
    rec.one_part(part, Path("/lists/UNCLEAR.csv"))
    return part, got


def today(part):
    """The seven commands as pipeline/records.py started them before --trace existed (commit 6011b13)."""
    db, cap = str(part / "load/recipes.db"), rec.CAPTURE
    tests = [x for t in rec.CAPTURE_TESTS for x in ("--test", t)]
    writer = ["-I", "phase5/ingredient_json_write_v15.py", str(part / "leftover")]
    return [([PY, "-m", "phase5.loader_v2", "--out", str(part / "load"), "--urls", str(part / "urls.txt")], ROOT),
            ([PY, "-I", "CC__capture_v3_15.py", str(part / "capture"), "--db", db, "--masters", f"{rec.MASTERS}/", *tests], cap),
            ([PY, "-I", "leftover_pass_v15.py", str(part / "capture"), str(rec.MASTERS), "/lists/UNCLEAR.csv", str(part / "leftover"), "--db", db], cap),
            ([PY, *writer, str(part / "dry"), "--db", db], ROOT),
            ([PY, *writer, str(part / "write"), "--db", db, "--write", "--backup", str(part / "before.db"),
              "--hashes", str(part / "dry/recipe-hashes.csv")], ROOT),
            ([PY, "-m", "pipeline.raw_flag", "--db", db, "--work", str(part / "raw")], ROOT)]


def test_without_the_flag_the_commands_are_todays(tmp_path, monkeypatch):
    part, got = started(tmp_path, monkeypatch)
    assert got == today(part)


@pytest.mark.parametrize("calls", [None, Path("/abs/lines.csv")])
def test_with_the_flag_each_step_starts_through_the_tracer(tmp_path, monkeypatch, calls):
    monkeypatch.setattr(rec, "TRACE", tmp_path / "trace")
    monkeypatch.setattr(rec, "CALLS", calls)
    part, got = started(tmp_path, monkeypatch)
    extra, names = ["--calls", "/abs/lines.csv"] if calls else [], ["load", "capture", "leftover", "dry", "write", "raw"]
    for (cmd, cwd), (old, old_cwd), name in zip(got, today(part), names, strict=True):
        alone = old[1:2] == ["-I"]
        head = [PY, *(["-I"] if alone else []), str(ROOT / "tools/trace/run_traced.py"), str(tmp_path / "trace/p0" / name), *extra]
        extra_cov = ["--coverage", "/abs/cover.csv"] if rec.COVERAGE else []
        assert cmd == head + extra_cov + old[1 + alone:] and cwd == old_cwd


def test_with_coverage_the_file_is_passed_to_every_step(tmp_path, monkeypatch):
    monkeypatch.setattr(rec, "TRACE", tmp_path / "trace")
    monkeypatch.setattr(rec, "COVERAGE", Path("/abs/cover.csv"))
    part, got = started(tmp_path, monkeypatch)
    names = ["load", "capture", "leftover", "dry", "write", "raw"]
    for (cmd, cwd), (old, old_cwd), name in zip(got, today(part), names, strict=True):
        alone = old[1:2] == ["-I"]
        head = [PY, *(["-I"] if alone else []), str(ROOT / "tools/trace/run_traced.py"), str(tmp_path / "trace/p0" / name),
                "--coverage", "/abs/cover.csv"]
        assert cmd == head + old[1 + alone:] and cwd == old_cwd


def test_flags(tmp_path, monkeypatch):
    p = argparse.ArgumentParser()
    rec.add_parser(p.add_subparsers())
    monkeypatch.setattr(rec, "select", lambda a: [])
    monkeypatch.setattr(rec, "groups", lambda u: [])
    lines = tmp_path / "lines.csv"
    lines.write_text("line\n")
    monkeypatch.chdir(tmp_path)
    cover = tmp_path / "cover.csv"
    cover.write_text("line\n")
    a = p.parse_args(["records", "--all", "--dry", "--trace", "t", "--calls", "lines.csv"])
    assert a.func(a) == 0 and (rec.TRACE, rec.CALLS) == ((tmp_path / "t").resolve(), lines.resolve())   # steps run in other folders
    a = p.parse_args(["records", "--all", "--dry", "--trace", "t", "--coverage", "cover.csv"])
    assert a.func(a) == 0 and rec.COVERAGE == cover.resolve()
    a = p.parse_args(["records", "--all", "--dry"])
    assert a.func(a) == 0 and rec.TRACE is None and rec.CALLS is None and rec.COVERAGE is None
    for bad in (["--calls", "lines.csv"], ["--trace", "t", "--calls", "not-there.csv"],
                ["--coverage", "cover.csv"], ["--trace", "t", "--coverage", "not-there.csv"]):
        a = p.parse_args(["records", "--all", *bad])
        with pytest.raises(SystemExit):
            a.func(a)


def test_a_traced_step_runs(tmp_path, monkeypatch):
    (tmp_path / "p0").mkdir()
    (tmp_path / "x.py").write_text("print('ran')\n")
    monkeypatch.setattr(rec, "TRACE", tmp_path / "trace")
    rec.step("load", ["-I", "x.py"], tmp_path / "p0", tmp_path)
    assert (tmp_path / "p0/load.log").read_text() == "ran\n" and list((tmp_path / "trace/p0/load").glob("*.jsonl"))
