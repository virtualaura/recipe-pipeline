"""optional_line_key_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of optional_line_key.py; imports point at the v15 copies.
optional_line_key.py (11 Dec 2026, optional align v3_12): the key of one capture reading.

Build prompt: ingredient-cleanup/CC-PROMPT-optional-align-v3_12-11DEC2026.md. One definition, imported by capture
body v3_12, leftover_pass_v10, build_to_classify_v5, writer v13 and optional_align_report_v3_12.

A reading is keyed by the whitespace-normalised printed line plus that recipe line's optional mark
(`line_optional(raw, group)`). A line with the `Header,` shape keeps the recipe site in the key, as capture
v3_9 did (`T32_HEADER`): `site_heading_match` decides whether `Header,` is a heading, and only on boarshead.com
(SITE-RULES.csv). The site in the key keeps a boarshead.com reading on boarshead.com.

Test: venv/bin/python -m unittest phase5.test_line_optional_align
"""
import re

HEADER_SHAPE = re.compile(r'^\s*Header\s*,\s', re.I)    # same pattern as CC__capture_body_v3_9.T32_HEADER


def ws(s):
    return ' '.join((s or '').split())


def line_key(raw, optional, domain=None):
    """(printed line, optional) or, for the `Header,` shape, (printed line, site, optional)."""
    r = ws(raw)
    return (r, domain or None, bool(optional)) if HEADER_SHAPE.match(r) else (r, bool(optional))


def record_key(rec):
    """The key of a lines.jsonl record: its `raw`, its own `optional`, and its `domain` on a `Header,` line."""
    return line_key(rec.get('raw'), rec.get('optional'), rec.get('domain'))


def csv_flag(v):
    """MIXED.csv / UNCLEAR-LINES.csv `optional` column: 'true' or 'false'."""
    return 'true' if v else 'false'


def csv_key(row):
    """The key of a MIXED.csv / UNCLEAR-LINES.csv row written by capture v3_12."""
    return line_key(row.get('printed_line'), (row.get('optional') or '').strip().lower() == 'true',
                    (row.get('domain') or '').strip() or None)
