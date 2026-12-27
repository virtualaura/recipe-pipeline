"""tools/date_stamp_doc.py --refs: a date after every file name, also with function and line and in a chart; dates are renewed."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAY = r" \(\d\d[A-Z]{3}\)"


def test_refs(tmp_path):
    doc = tmp_path / "doc.md"
    doc.write_text("Code: `pipeline/records.py:merge:156` (01JAN), `config.yaml`, `state/none.db`, `none.csv`.\n"
                   "```mermaid\nA[\"Merge (pipeline/records.py)\"] --> B\n```\n```\npython pipeline/records.py\n```\n", encoding="utf-8")
    run = lambda: subprocess.run([sys.executable, str(ROOT / "tools/date_stamp_doc.py"), "--refs", str(doc)], check=True, capture_output=True, text=True).stdout
    assert "none.csv" in run()
    text = doc.read_text(encoding="utf-8")
    assert re.search(rf"`pipeline/records\.py:merge:156`{DAY}, `config\.yaml`{DAY}, `state/none\.db`, `none\.csv`\.", text) and "01JAN" not in text
    assert re.search(rf"\(pipeline/records\.py{DAY}\)\"\] --> B", text) and "\npython pipeline/records.py\n" in text
    run()
    assert doc.read_text(encoding="utf-8") == text
