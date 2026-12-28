"""tools/flow_map_commas.py: the lines it reads, and that emptying the unit is what changes the celery line."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import flow_map_commas as commas  # noqa: E402


def test_every_case_is_an_english_line_with_a_comma_and_named_once():
    assert all("," in line and line.isascii() for _, line in commas.CASES)
    assert len(set(commas.CASES)) == len(commas.CASES)


def test_unit_and_comma():
    read = commas.reader()
    row = lambda line, empty=False: dict(zip(commas.HEAD[2:], read(line, empty)))
    assert row("1 brown onion, diced")["qualifiers"] == "diced"
    assert row("1/2 small onion, finely chopped")["later parts left out of the food"] == "finely chopped"
    line = "2 celery stalks, finely chopped"
    assert row(line)["master food"] == "celery stalks"
    assert row(line, True)["unit"] == "" and row(line, True)["master food"] == "celery"
