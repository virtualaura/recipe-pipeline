"""raw_clean_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of raw_clean.py; imports point at the v15 copies.
`raw_clean` for the line JSON: `clean_raw(raw)`, `needs_clean_raw(raw)`.

Moved unchanged from phase5/food_po_rulings.py (25 Nov 2026, PO: "the files need to be clean").
19 Dec (docs/handover-transcripts/cc-prompt-u0096-glued-dash-19DEC2026.md section 8.1): `clean_raw` also maps U+0091 to
U+0097 to the Windows-1252 punctuation of that byte, and puts spaces around a dash glued to the amount after a food
word (`split_glued_dash`), and one between a number and its unit after such a dash (`split_glued_unit`, #632). The unit words come from UNITS.csv and the number words from NUMBER-WORDS.csv
(helper_lists). phase5/raw_clean.py re-exports this module, so there is one cleaner. Capture v15 and the v15 writer
(`AmountReader`) both read `clean_raw`.
"""
import re
import unicodedata

from phase5 import helper_lists as HL

RAW_MARKS = re.compile(r'^\s*(?:[-–—*•▪◦]+|"+|\'\')\s*|\s*(?:"+|--+)\s*$|"{2,}|\s--+\s')

INVISIBLE = set("\ufe0e\ufe0f\u20e3\u2800\ufffd") | {chr(c) for c in range(0x1F3FB, 0x1F400)}   # emoji variation and skin marks, blank braille, the broken-character mark


NUMERO = re.compile(r"(?<![^\W\d_])([nN])°(?=\s*\d)")    # R45: `n°` / `N°` before a number belongs to a food
NUMERO_MARK = "\uE000"

# 19 Dec: Windows-1252 bytes 0x91-0x97 stored as control characters. Not after U+0080, `Â` or `Ã`: there the character is
# the last byte of broken double-encoded text (`â` U+0080 U+0093), not punctuation of its own.
C1_PUNCTUATION = {"\x91": "\u2018", "\x92": "\u2019", "\x93": "\u201c", "\x94": "\u201d", "\x95": "\u2022",
                  "\x96": "\u2013", "\x97": "\u2014"}
C1 = re.compile("(?<![\x80ÂÃ])[\x91-\x97]")

_FRAC = "½¼¾⅓⅔⅛⅜⅝⅞"
_NUMBER = rf"[\d{_FRAC}](?:[\d{_FRAC}/.,\-–⁄]*[\d{_FRAC}])?"
_UNIT = re.compile(rf"(?:{HL.amount_reader_pattern()})", re.I)
_UNIT_AFTER = re.compile(rf"{_NUMBER}(?:\s*(?:to|or|-|–)\s*{_NUMBER}|\s+{_NUMBER})?\s*(?:{HL.amount_reader_pattern()})(?![^\W\d_])",
                         re.I)
# a word of letters (3 or more; `semi-sweet` is one word), or `)`, then a dash, then a digit or fraction sign
GLUED_DASH = re.compile(rf"(?P<word>(?<![\w\-–—'’.°])[^\W\d_{_FRAC}]+(?:[-'’][^\W\d_{_FRAC}]+)*|\))"
                        rf"(?P<space>\s*)(?:(?P<dash>[-–—])(?=[\d{_FRAC}])|(?P<wide>[–—])\s+(?=[\d{_FRAC}]))")
_NUMBER_BEFORE = re.compile(rf"[\d{_FRAC}]\s*$")
_NUMBER_WORDS = frozenset(r["word"].strip().lower() for r in HL.read_rows(HL.NUMBER_WORDS_CSV) if (r.get("word") or "").strip())


_URL = re.compile(r"://|www\.", re.I)


def _in_url(text: str, at: int) -> bool:
    """True when the word (no spaces) that holds position `at` is a URL."""
    return bool(_URL.search(re.search(r"\S*$", text[:at])[0] + re.match(r"\S*", text[at:])[0]))


def split_glued_dash(text: str) -> str:
    """`Water –3/4 cup`, `Water–3/4 cup`, `Water-3/4 cup` -> the dash with a space on each side, so the amount is its own
    token. An en or em dash glued to the food only (`Water– 3/4 cup`) gets the space too; `Oil- 1 tbsp` is capture T4n.
    What stands before the dash is not checked against the masters (PO 19 Dec,
    cc-prompt-u0096-glued-amount-spaces-19DEC2026.md): `Butter, melted-7 tbsp` and `Optional-1 cup walnuts` are split.
    Not changed:
      - a dash inside a URL (`https://…/gingerbread-spice-50g-m/`);
      - a hyphen inside a word (`semi-sweet`) and a number range or mixed number (`2-3`, `1-1/2`): no food word before;
      - a range with the unit printed twice (`1 lb-2 lb`, `2 cups (480 ml)-3 cups`): a number, or a unit word
        with a number earlier on the line, before the dash;
      - a name with a number (`V-8`, `A-1`, `U-15`: under 3 letters; `omega-3`; `Level-1`, `whole-30`: a hyphen with no
        space before it is split only when a UNITS.csv unit follows the amount)."""
    def spaced(m):
        word, before = m["word"], text[:m.start()]
        if _in_url(text, m.start("dash") if m["dash"] else m.start("wide")):
            return m[0]
        if word == ")":
            if re.search(rf"[\d{_FRAC}]", before.split("(")[0]):
                return m[0]
        elif (len(word) < 3 or word.lower() == "omega" or word.lower() in _NUMBER_WORDS or _NUMBER_BEFORE.search(before)
              or re.search(rf"[\d{_FRAC}]", before) and _UNIT.fullmatch(word)):
            return m[0]
        if m["dash"] == "-" and not m["space"] and not _UNIT_AFTER.match(text, m.end()):
            return m[0]
        return f"{word} {m['dash'] or m['wide']} "
    return GLUED_DASH.sub(spaced, text)


# #632 point 2: ` – 1cup` at the end of the line or before `.` `(` or a word; not before `/`
GLUED_UNIT = re.compile(rf"(?P<dash>\s[-–—]\s+)(?P<number>(?:{_NUMBER}\s+)?{_NUMBER})(?P<unit>[A-Za-z]+)(?=[\s.()]|$)(?!\.?\s*/)")
_LAST_WORD = re.compile(rf"([^\W\d_{_FRAC}]+|\))[.,;:]?$")


def split_glued_unit(text: str) -> str:
    """#632 (19 Dec): `Sugar – 1cup` -> `Sugar – 1 cup`, so capture T11 removes the amount and the dash from `phrase` as
    it does for `Sugar – 1 cup`. Only after a dash with spaces that follows a food word, and only for a unit T11
    strips (UNITS.csv capture_strips=yes). Not changed: `1cup flour`, `Flour 1cup`, `30gms/2.5tbsp`, a conversion or
    range (`1 cup – 200g flour`, `100g - 120g flour`), a line with `,` or `;` after the amount (`Salt – 1tsp, sugar`:
    after `1 tsp` capture reads no second food), a line with an earlier spaced dash (`Potato - Chorizo – 1cup`: T11
    removes every dash, and that dash is part of the food), and `40C` (`40°C` loses its ° in clean_raw; it is not 40 cups)."""
    def spaced(m):
        before = text[:m.start()]
        w = _LAST_WORD.search(before)
        if not w or m["unit"].lower() == "c" or not HL.is_unit(m["unit"], "capture_strips"):
            return m[0]
        if re.search(r"\s[-–—]\s", before) or re.search(r"[,;]", re.sub(r"\([^)]*\)", " ", text[m.end():])):
            return m[0]
        outside = before.split("(")[0] if w[1] == ")" else before
        if re.search(rf"[\d{_FRAC}]", outside) and (w[1] == ")" or _UNIT.fullmatch(w[1])):
            return m[0]
        return f"{m['dash']}{m['number']} {m['unit']}"
    return GLUED_UNIT.sub(spaced, text)


def clean_raw(raw: str, keep: str = "") -> str:
    """The line as printed, without emoji, checkboxes, stray quotes or dashes (PO 03-NOV), or invisible characters (PO 05-NOV). ® and ™ stay.
    `°` stays when it belongs to a food (`Spaccatella n° 171`, `GIMBER N°1`), not in a temperature (`110° to 115°`) (R45, plan v6 step 7).
    19 Dec: U+0091-U+0097 read as their Windows-1252 punctuation; a dash glued to the amount gets spaces (split_glued_dash);
    `– 1cup` reads `– 1 cup` (split_glued_unit, #632).
    `keep`: characters not dropped. The v15 writer's AmountReader passes `°`, so `111° C` is not read as 111 cups."""
    raw = C1.sub(lambda m: C1_PUNCTUATION[m[0]], raw)
    raw = NUMERO.sub(lambda m: m[1] + NUMERO_MARK, raw)
    kept = "".join(c for c in raw if c in "®™" + NUMERO_MARK + keep or (unicodedata.category(c) not in ("So", "Cn", "Co", "Cs", "Cf") and c not in INVISIBLE))
    return " ".join(split_glued_unit(split_glued_dash(RAW_MARKS.sub(" ", kept))).split()).replace(NUMERO_MARK, "°")


def needs_clean_raw(raw: str) -> bool:
    return bool(raw) and clean_raw(raw) != " ".join(raw.split())
