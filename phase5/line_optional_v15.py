"""line_optional_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of line_optional_v14.py; imports point at the v15 copies.
v14 copy of phase5/line_optional.py (fix round 12 Dec): JUNK from phase5/lines_v14 (the same regex), so the v14
path does not load lines_v3 or the units module. Nothing else differs.

line_optional (11 Dec 2026): is a recipe line optional, from its printed text and its section title.

Design: ingredient-cleanup/CC-CURSOR-OPTIONAL-INGREDIENTS-v2-11DEC2026.md section 4 (PO rulings 10-11 Dec).
Inputs are the stored line's `raw` and `group`; the stored `optional` flag is not an input. Positive matches only;
anything else is required. Lists: masters/helper-files/OPTIONAL-WORDS.csv kind=heading (section titles) and
kind=label (line-start labels), compared in phase5.helper_lists.heading_key form.

Status: written for the 10.6 measure (PO 11 Dec). Not wired into capture, leftover pass or writer.
Test: venv/bin/python -m unittest phase5.test_line_optional
"""
import re

from phase5 import helper_lists as HL
from phase5.lines_v15 import JUNK                                  # v14: same regex as lines_v3.JUNK

WORD = re.compile(r'\boptional\b', re.I)                          # "(optional)", ", optional", "Optional:"
PLUS_MORE = re.compile(r'\bplus more\b.*\boptional\b', re.I)       # optional applies to the extra amount only
# #619 (PO 14 Dec): START reads OPTIONAL-WORDS.csv kind=optional; the line-start shape stays in code.
START_WORDS = tuple(sorted(HL.optional_word_texts(kinds=('optional',)), key=lambda w: (-len(w), w)))
START = re.compile(r'^\s*(?:\(\s*)?(?:' + '|'.join(re.escape(w) for w in START_WORDS) + r')\b', re.I)   # Optionally / Suggested…
OMITTED = re.compile(r'\boptionally\s+(?:be\s+)?omitted\b', re.I)  # "can optionally be omitted"
LABEL = re.compile(r'^\s*(?P<label>[^:()\d]{1,40}?)\s*:')          # text before the first colon, no digit / bracket
_LISTS = {}


def _list(kind):
    if kind not in _LISTS:
        _LISTS[kind] = frozenset(HL.heading_key(t) for t in HL.optional_word_texts(kinds=(kind,)))
    return _LISTS[kind]


def optional_reason(raw, group):
    """The trigger that makes the line optional, or None (required)."""
    text = JUNK.sub('', raw or '')
    if WORD.search(text) and not PLUS_MORE.search(text):
        return 'word optional'
    if START.search(text):
        return 'line start optionally / suggested'
    if OMITTED.search(text):
        return 'optionally omitted'
    m = LABEL.match(text)
    if m:
        lab = m.group('label')
        if HL.heading_key(lab) in _list('label') or WORD.search(lab):
            return 'label'
    if group and HL.heading_key(group) in _list('heading'):
        return 'heading'
    return None


def line_optional(raw, group):
    return optional_reason(raw, group) is not None
