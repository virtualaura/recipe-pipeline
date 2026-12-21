"""The one reader for the helper CSVs in masters/helper-files/ (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.2, PO 7 Dec:
one reader module). UNITS.csv, QUALIFIERS.csv, SITE-RULES.csv, and (v3_11) CONNECTORS / OPTIONAL-WORDS /
NON-ENGLISH-MARKERS / SMALL-WORDS / NUMBER-WORDS.

UNITS.csv: one row per (language, word). Columns used here: `word`, `standard_unit`, `cased` (`yes` = this spelling only,
`EL`, `El`, `P`), `kind`, `amount_reader_reads`, `proposal`. A unit word's standard unit is the `standard_unit` of its
row; a word with a blank `standard_unit` (quantity words such as `each`, modifiers such as `heaping`) has none.

`unit_standard(unit)` replaces `phase5/units.std_unit()` for the new writer: no fallback. `std_unit()` cut the last `s`
of a word that was not in its table (`inches` -> `inche`, `bunches` -> `bunche`, `leaves` -> `leave`); a unit word
that is not in the file gets None here, never a guess (PO 7 Dec: the fresh load into Supabase must not carry cut words).

Amount reader (v8): `amount_reader_pattern()` builds the `UNITS` alternation from the file (keep / add proposals;
quantity words and modifiers out). Uncased `el`, `cs`, `p` are excluded (8 Dec evidence: Spanish *el* collision;
`cs` no standard; lowercase `p` junk examples). Cased `EL` / `El` / `P` stay.

QUALIFIERS.csv (writer v9): `word`, `language`, `kind`, `stays_in_food` (yes/no). `stays_in_food=yes` is the product
word set that used to be `KEEP_IN_FOOD` (single tokens and multi-word rows such as PO-added `extra virgin`). A blank
`stays_in_food` refuses the file.

v3_11 word lists: English recipes load `en` + `ALL`. Digits / fraction glyphs / connector symbols stay shapes in code.
PLURALS.csv may sit in helper-files unpired (PO 9 Dec: do not wire; likely delete with foodname fold later).

The same word in two languages must give the same standard unit; the file is refused at load otherwise.
Capital `T` is a tablespoon, lower case `t` a teaspoon (PO 4 Nov), as in `std_unit()`.
"""
import csv
import os
import re

MASTERS = str(__import__('pathlib').Path(__file__).resolve().parents[1]) + '/input/masters/'     # as CC__capture_body_v3_8.MASTERS
HELPER_FILES = MASTERS + 'helper-files/'
UNITS_CSV = HELPER_FILES + 'UNITS.csv'
QUALIFIERS_CSV = HELPER_FILES + 'QUALIFIERS.csv'
SITE_RULES_CSV = HELPER_FILES + 'SITE-RULES.csv'
CONNECTORS_CSV = HELPER_FILES + 'CONNECTORS.csv'
OPTIONAL_WORDS_CSV = HELPER_FILES + 'OPTIONAL-WORDS.csv'
NON_ENGLISH_MARKERS_CSV = HELPER_FILES + 'NON-ENGLISH-MARKERS.csv'
SMALL_WORDS_CSV = HELPER_FILES + 'SMALL-WORDS.csv'
NUMBER_WORDS_CSV = HELPER_FILES + 'NUMBER-WORDS.csv'

# SITE-RULES action → line_rules / capture name. `catalogue` stays in the file but is not applied (PO parked).
SITE_ACTION_TO_RULE = {
    'strip-label-prefix': 'label_prefix',
    'count-after-to-lead': 'count_after',
    'catalogue': 'catalogue',
}
SITE_ACTIVE_ACTIONS = frozenset({'strip-label-prefix', 'count-after-to-lead'})  # not catalogue, not heading


KEEP_OUT_KINDS = frozenset({'quantity word', 'modifier'})
# Uncased only — cased EL/El/P remain. See amount-reader-diff-08DEC2026.md (Cursor 8 Dec).
AMOUNT_READER_EXCLUDE_UNCASED = frozenset({'el', 'cs', 'p'})


def read_rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class UnitTable:
    """Unit word -> standard unit, from the rows of UNITS.csv."""

    def __init__(self, rows):
        self.std = {}                                   # (word, cased) -> standard unit or ''
        conflicts = []
        for r in rows:
            word = ' '.join((r.get('word') or '').split())
            if not word:
                continue
            cased = (r.get('cased') or '').strip() == 'yes'
            key = (word if cased else word.lower(), cased)
            std = (r.get('standard_unit') or '').strip()
            old = self.std.get(key)
            if old and std and old != std:
                conflicts.append('%r: %r and %r (language %s)' % (word, old, std, r.get('language')))
            self.std[key] = old or std
        if conflicts:
            raise ValueError('UNITS.csv: a word has two standard units: ' + '; '.join(conflicts))
        self.standards = frozenset(s for s in self.std.values() if s)

    def knows(self, unit):
        return self._key(unit) is not None

    def _key(self, unit):
        text = ' '.join(str(unit or '').split())
        for t in (text, text.rstrip('.')):
            if t and (t, True) in self.std:
                return (t, True)
            if t and (t.lower(), False) in self.std:
                return (t.lower(), False)
        return None

    def standard(self, unit):
        """The standard unit of a printed unit word, or None (no unit, a word with no standard, or a word not in the file)."""
        text = ' '.join(str(unit or '').split())
        if not text:
            return None
        if text.rstrip('.') == 'T':
            return 'tbsp'
        key = self._key(text)
        return (self.std[key] or None) if key else None


_CACHE = {}


def units(path=None):
    """The UnitTable of UNITS.csv (read once per path)."""
    path = path or UNITS_CSV
    if path not in _CACHE:
        if not os.path.exists(path):
            raise FileNotFoundError('UNITS.csv not found: %s' % path)
        _CACHE[path] = UnitTable(read_rows(path))
    return _CACHE[path]


def unit_standard(unit, table=None):
    """Standard unit of a printed unit word (None when there is none); see the module docstring."""
    return (table or units()).standard(unit)


_IS_UNIT_CACHE = {}


def is_unit(word, column='capture_strips', path=None):
    """v14 (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 4.2.2): True when `word` is a UNITS.csv word whose `column` is
    yes: `capture_strips` (capture), `amount_reader_reads` (amount reader), `language_reader` (language reader).
    An uncased row matches in any case; a row with cased=yes matches only as written."""
    path = path or UNITS_CSV
    k = (path, column)
    if k not in _IS_UNIT_CACHE:
        unc, cas = set(), set()
        for r in read_rows(path):
            w = ' '.join((r.get('word') or '').split())
            if not w or (r.get(column) or '').strip().lower() != 'yes':
                continue
            if (r.get('cased') or '').strip() == 'yes':
                cas.add(w)
            else:
                unc.add(w.lower())
        _IS_UNIT_CACHE[k] = (frozenset(unc), frozenset(cas))
    unc, cas = _IS_UNIT_CACHE[k]
    w = ' '.join(str(word or '').split())
    return bool(w) and (w in cas or w.lower() in unc)


def amount_reader_entries(path=None):
    """[(word, cased)] for the amount-reader pattern from UNITS.csv (deduped; longest words first)."""
    rows = read_rows(path or UNITS_CSV)
    by = {}  # word -> cased (True wins)
    for r in rows:
        word = ' '.join((r.get('word') or '').split())
        if not word:
            continue
        kind = (r.get('kind') or '').strip()
        prop = (r.get('proposal') or '').strip().lower()
        reads = (r.get('amount_reader_reads') or '').strip() == 'yes'
        cased = (r.get('cased') or '').strip() == 'yes'
        if kind in KEEP_OUT_KINDS or prop.startswith('keep out'):
            continue
        if not (reads or prop.startswith('keep') or prop.startswith('add to the amount reader')):
            continue
        if not cased and word.lower() in AMOUNT_READER_EXCLUDE_UNCASED:
            continue
        key = word if cased else word.lower()
        # prefer the file's spelling for cased rows; uncased keys fold to lower for dedupe of cups/Cups
        store = word if cased else word.lower()
        old = by.get(store)
        if old is None:
            by[store] = cased
        else:
            by[store] = old or cased
    entries = [(w, c) for w, c in by.items()]
    entries.sort(key=lambda e: (-len(e[0]), e[0].lower()))
    return entries


def amount_reader_pattern(path=None):
    """Regex alternation for `lines_v3.UNITS`, built from UNITS.csv (see module docstring)."""
    alts = []
    for word, cased in amount_reader_entries(path):
        esc = r'\s+'.join(re.escape(p) for p in word.split())
        alts.append(('(?-i:%s)' % esc) if cased else esc)
    if not alts:
        raise ValueError('UNITS.csv: no amount-reader words')
    return '|'.join(alts)


def compile_line(units_pattern):
    """The amount-reader `LINE` regex with a given UNITS alternation (same shape as phase5/lines_v3.LINE)."""
    from phase5.lines_v3 import ABOUT, QTY
    return re.compile(
        rf"^(?P<q>{QTY})?\s*"
        rf"(?:(?P<size>small|medium|large|big|heaping|heaped|level|fat|plump|scant|rounded|generous)\s+(?=(?:\(|(?:{units_pattern})\b)))?"
        rf"(?:\((?P<aq0>{QTY})\s*-?\s*(?P<au0>(?:{units_pattern})\.?)\)\s*(?=(?:{units_pattern})\b))?"
        rf"(?P<u>(?:{units_pattern})\.?(?=\s|$|\(|,))?\s*"
        rf"(?:\({ABOUT}(?P<aq>{QTY})\s*(?P<au>(?:{units_pattern})\.?)"
        rf"(?:\s*[;,/]\s*(?:or\s+)?{ABOUT}(?P<aq2>{QTY})\s*(?P<au2>(?:{units_pattern})\.?))?\)\s*)?"
        r"(?P<rest>.*)$", re.I)


_AMOUNT_READER_ORIG = {}


def apply_amount_reader(path=None):
    """Install file-built UNITS + LINE on the loader v3/v4 modules the Stage 7 writers use."""
    from phase5 import ingredient_lines_v4, lines_v3, lines_v4, rule_score_v4
    from phase5.lines_v3 import QTY

    if not _AMOUNT_READER_ORIG:
        _AMOUNT_READER_ORIG.update(
            UNITS=lines_v3.UNITS, LINE=lines_v3.LINE, split=lines_v3.split,
            IL_UNITS=ingredient_lines_v4.UNITS, PLUS_MID=ingredient_lines_v4.PLUS_MID,
            UNIT_WORD=ingredient_lines_v4.UNIT_WORD, IL_split=ingredient_lines_v4.split,
            RS_split=rule_score_v4.split_line, L4_UNITS=getattr(lines_v4, 'UNITS', None),
            L4_LINE=lines_v4.LINE)

    pat = amount_reader_pattern(path)
    line = compile_line(pat)
    lines_v3.UNITS = lines_v4.UNITS = ingredient_lines_v4.UNITS = pat
    lines_v3.LINE = lines_v4.LINE = line
    ingredient_lines_v4.PLUS_MID = re.compile(
        rf"^(?P<amount>\s*{QTY}\s*(?:{pat})\.?\s*,?\s*(?:plus|\+)\s*{QTY}\s*(?:{pat})\.?)\s*,?\s+"
        r"(?:\([^()]*\)\s*)?(?P<food>[A-Za-z].*)$", re.I)
    ingredient_lines_v4.UNIT_WORD = re.compile(rf"^(?:{pat})\b", re.I)
    # split that keeps whole portion words + round-with-of only
    lines_v3.split = ingredient_lines_v4.split = rule_score_v4.split_line = lines_v4.split
    return pat


def restore_amount_reader():
    """Undo `apply_amount_reader` (for tests). No-op if never applied."""
    if not _AMOUNT_READER_ORIG:
        return
    from phase5 import ingredient_lines_v4, lines_v3, lines_v4, rule_score_v4
    o = _AMOUNT_READER_ORIG
    lines_v3.UNITS, lines_v3.LINE, lines_v3.split = o['UNITS'], o['LINE'], o['split']
    lines_v4.LINE = o['L4_LINE']
    if o['L4_UNITS'] is not None:
        lines_v4.UNITS = o['L4_UNITS']
    elif hasattr(lines_v4, 'UNITS'):
        delattr(lines_v4, 'UNITS')
    ingredient_lines_v4.UNITS = o['IL_UNITS']
    ingredient_lines_v4.PLUS_MID = o['PLUS_MID']
    ingredient_lines_v4.UNIT_WORD = o['UNIT_WORD']
    ingredient_lines_v4.split = o['IL_split']
    rule_score_v4.split_line = o['RS_split']


# Lead MEASURE strip (T12/T22/T25): after a bare number, before the food. Volume/length stay out (STD_UNIT /
# loader already take tsp/cup/…). Weight abbrevs like gm/gms stay in (old MEASURE had them; loader often stores g).
# Quantity words with position before (each) stay in — old MEASURE_WORDS_MINED stripped them after the number.
# Count words may be in lead for "4 sticks butter"; T11 amount_unit uses count_after only (not stick/cube).
# Capture two_amounts uses the full count set (second_measure_unit) so stick on UNITS.csv can fire UNCLEAR.
CAPTURE_LEAD_EXCLUDE_KINDS = frozenset({'modifier', 'volume', 'length'})

# Garlic 2 cloves / after-food counts — NOT "butter 1 stick" / "cut into cubes" (position both).
COUNT_AFTER_FOOD_ONLY = frozenset({
    'clove', 'cloves', 'piece', 'pieces', 'pcs', 'pc', 'sprig', 'sprigs', 'slice', 'slices', 'count',
})


def capture_unit_lists(path=None):
    """Capture measure/count lists from UNITS.csv (replaces MEASURE_* / COUNT_UNITS / T27_*).

    Same uncased exclusions as the amount reader (`el`, `cs`, `p`). Cased `EL`/`El`/`P` kept.

    Returns dict:
      lead        — after-number MEASURE strip (T12/T22/T25)
      trail       — trailing strip (T27), includes quantity words
      count       — kind `count` (all)
      count_after — after-food amount_unit / T11 only (clove/piece/sprig/slice/…; not stick/cube)
      phrases     — multi-word measure phrases as token tuples
      cased       — cased spellings
    """
    rows = read_rows(path or UNITS_CSV)
    lead, trail, count, count_after, phrases, cased_words = set(), set(), set(), set(), set(), set()
    for r in rows:
        word = ' '.join((r.get('word') or '').split())
        if not word:
            continue
        kind = (r.get('kind') or '').strip()
        prop = (r.get('proposal') or '').strip().lower()
        pos = (r.get('position') or '').strip().lower()
        reads = (r.get('amount_reader_reads') or '').strip() == 'yes'
        strips = (r.get('capture_strips') or '').strip() == 'yes'
        cased = (r.get('cased') or '').strip() == 'yes'
        if not cased and word.lower() in AMOUNT_READER_EXCLUDE_UNCASED:
            continue
        keep_amt = (not (kind in KEEP_OUT_KINDS or prop.startswith('keep out'))
                    and (reads or prop.startswith('keep') or prop.startswith('add to the amount reader')))
        # Quantity words: still trail; lead only when they sit before the food (each), as in old MEASURE_MINED.
        keep_qty_lead = (kind == 'quantity word' and strips and 'before' in pos)
        if not (strips or keep_amt or keep_qty_lead):
            continue
        if ' ' in word:
            phrases.add(tuple(p.lower() for p in word.split()))
            continue
        form = word if cased else word.lower()
        if cased:
            cased_words.add(word)
        if strips or keep_qty_lead:
            trail.add(form)
        if kind == 'count':
            count.add(form)
            if form in COUNT_AFTER_FOOD_ONLY or pos == 'after':
                count_after.add(form)
        # Lead: strip-after-number list (not volume/length; quantity only via keep_qty_lead).
        if kind == 'quantity word' and keep_qty_lead:
            lead.add(form)
        elif kind not in CAPTURE_LEAD_EXCLUDE_KINDS and kind != 'quantity word':
            if strips or keep_amt:
                lead.add(form)
    return {
        'lead': lead,
        'trail': trail,
        'count': count,
        'count_after': count_after,
        'phrases': frozenset(phrases),
        'cased': frozenset(cased_words),
    }


class QualifierTable:
    """QUALIFIERS.csv rows: stays_in_food yes/no, kind, single-token and multi-word stays phrases."""

    def __init__(self, rows):
        self.rows = []
        self.stays = set()          # all stays_in_food=yes words (normalized)
        self.stays_tokens = set()   # single-token yes
        self.stays_phrases = []     # multi-word yes, longest first, each a tuple of tokens
        self.by_kind = {}
        blanks = []
        seen = {}
        for r in rows:
            word = ' '.join((r.get('word') or '').lower().replace('\u2019', "'").split())
            if not word:
                continue
            stays = (r.get('stays_in_food') or '').strip().lower()
            if stays not in ('yes', 'no'):
                blanks.append(word)
                continue
            kind = (r.get('kind') or '').strip() or 'prep'
            lang = (r.get('language') or '').strip() or 'en'
            key = (word, lang)
            if key in seen and seen[key] != stays:
                raise ValueError('QUALIFIERS.csv: %r has two stays_in_food values' % word)
            seen[key] = stays
            self.rows.append({'word': word, 'language': lang, 'kind': kind, 'stays_in_food': stays})
            self.by_kind.setdefault(kind, set()).add(word)
            if stays == 'yes':
                self.stays.add(word)
                if ' ' in word:
                    self.stays_phrases.append(tuple(word.split()))
                else:
                    self.stays_tokens.add(word)
        if blanks:
            raise ValueError('QUALIFIERS.csv: blank stays_in_food for: ' + ', '.join(sorted(blanks)[:20]))
        self.stays_phrases.sort(key=len, reverse=True)
        self.stays = frozenset(self.stays)
        self.stays_tokens = frozenset(self.stays_tokens)
        self.by_kind = {k: frozenset(v) for k, v in self.by_kind.items()}

    def token_stays(self, w):
        return (w or '').lower() in self.stays_tokens

    def leftover_is_stays(self, w, words):
        """True if token `w` is a stays token, or sits inside a stays phrase that appears in `words`."""
        w = (w or '').lower()
        if w in self.stays_tokens:
            return True
        toks = ' '.join((words or '').lower().split()).split()
        if w not in toks:
            return False
        for ph in self.stays_phrases:
            n = len(ph)
            for i in range(len(toks) - n + 1):
                if tuple(toks[i:i + n]) == ph and w in ph:
                    return True
        return False

    def before_ok(self, before, stop, prep_match):
        """Every token in `before` is STOP, prep, or covered by a stays match (phrase or token)."""
        toks = list(before)
        i = 0
        while i < len(toks):
            matched = False
            for ph in self.stays_phrases:
                n = len(ph)
                if i + n <= len(toks) and tuple(toks[i:i + n]) == ph:
                    i += n
                    matched = True
                    break
            if matched:
                continue
            w = toks[i]
            if w in self.stays_tokens or w in stop or prep_match(w):
                i += 1
                continue
            return False
        return True

    def kept_before_hit(self, words, hit):
        """Product stays words from `words` (order kept), excluding the hit tokens (prefer hit at end)."""
        toks = ' '.join((words or '').lower().split()).split()
        hit_toks = ' '.join((hit or '').lower().split()).split()
        exclude = set()
        if hit_toks and len(hit_toks) <= len(toks) and toks[-len(hit_toks):] == hit_toks:
            for j in range(len(toks) - len(hit_toks), len(toks)):
                exclude.add(j)
        else:
            hit_set = set(hit_toks)
            for j, t in enumerate(toks):
                if t in hit_set:
                    exclude.add(j)
        kept_idx = set()
        i = 0
        while i < len(toks):
            if i in exclude:
                i += 1
                continue
            matched = False
            for ph in self.stays_phrases:
                n = len(ph)
                if (i + n <= len(toks) and tuple(toks[i:i + n]) == ph
                        and not any(j in exclude for j in range(i, i + n))):
                    for j in range(i, i + n):
                        kept_idx.add(j)
                    i += n
                    matched = True
                    break
            if matched:
                continue
            if toks[i] in self.stays_tokens:
                kept_idx.add(i)
            i += 1
        return [toks[j] for j in range(len(toks)) if j in kept_idx]


_QUAL_CACHE = {}
_KEEP_ORIG = None


def qualifiers(path=None):
    """QualifierTable of QUALIFIERS.csv (read once per path)."""
    path = path or QUALIFIERS_CSV
    if path not in _QUAL_CACHE:
        if not os.path.exists(path):
            raise FileNotFoundError('QUALIFIERS.csv not found: %s' % path)
        _QUAL_CACHE[path] = QualifierTable(read_rows(path))
    return _QUAL_CACHE[path]


def stays_in_food(path=None):
    """Frozenset of words with stays_in_food=yes (includes multi-word rows)."""
    return qualifiers(path).stays


def capture_qualifier_words(path=None):
    """All QUALIFIERS.csv words for capture QUALIFIERS / QUAL_37 (stays_in_food is writer-only)."""
    return {r['word'] for r in qualifiers(path).rows}


def apply_keep_in_food(path=None):
    """Install QUALIFIERS.csv stays_in_food=yes as ingredient_lines_v4 KEEP_IN_FOOD (+ multi-word phrases)."""
    global _KEEP_ORIG
    from phase5 import ingredient_lines_v4 as il
    table = qualifiers(path)
    if _KEEP_ORIG is None:
        _KEEP_ORIG = {
            'KEEP_IN_FOOD': set(il.KEEP_IN_FOOD),
            'KEEP_IN_FOOD_PHRASES': getattr(il, 'KEEP_IN_FOOD_PHRASES', frozenset()),
            'qualifier_table': getattr(il, 'qualifier_table', None),
        }
    il.KEEP_IN_FOOD = set(table.stays_tokens)
    il.KEEP_IN_FOOD_PHRASES = frozenset(' '.join(p) for p in table.stays_phrases)
    il.qualifier_table = table
    return table


def restore_keep_in_food():
    """Undo apply_keep_in_food."""
    global _KEEP_ORIG
    if _KEEP_ORIG is None:
        return
    from phase5 import ingredient_lines_v4 as il
    il.KEEP_IN_FOOD = _KEEP_ORIG['KEEP_IN_FOOD']
    il.KEEP_IN_FOOD_PHRASES = _KEEP_ORIG['KEEP_IN_FOOD_PHRASES']
    il.qualifier_table = _KEEP_ORIG['qualifier_table']
    _KEEP_ORIG = None


_SITE_CACHE = {}


def site_rules(path=None):
    """Rows of SITE-RULES.csv: domain, language, match, action, ruling, example."""
    path = path or SITE_RULES_CSV
    if path not in _SITE_CACHE:
        if not os.path.exists(path):
            raise FileNotFoundError('SITE-RULES.csv not found: %s' % path)
        rows = []
        for r in read_rows(path):
            domain = (r.get('domain') or '').strip().lower()
            action = (r.get('action') or '').strip().lower()
            if not domain or not action:
                continue
            rows.append({
                'domain': domain,
                'language': (r.get('language') or 'en').strip() or 'en',
                'match': (r.get('match') or '').strip(),
                'action': action,
                'ruling': (r.get('ruling') or '').strip(),
                'example': (r.get('example') or '').strip(),
            })
        _SITE_CACHE[path] = rows
    return _SITE_CACHE[path]


def site_line_rule_domains(path=None):
    """domain -> tuple of line_rules names (label_prefix, count_after, …). catalogue excluded (parked)."""
    out = {}
    for r in site_rules(path):
        if r['action'] not in SITE_ACTIVE_ACTIONS:
            continue
        name = SITE_ACTION_TO_RULE.get(r['action'])
        if not name:
            continue
        out.setdefault(r['domain'], [])
        if name not in out[r['domain']]:
            out[r['domain']].append(name)
    return {d: tuple(names) for d, names in out.items()}


def site_heading_match(domain, text, path=None):
    """True when SITE-RULES has action=heading for this domain and `match` hits `text` (T32)."""
    dom = (domain or '').strip().lower()
    if not dom or not text:
        return False
    for r in site_rules(path):
        if r['domain'] != dom or r['action'] != 'heading':
            continue
        pat = r['match']
        if not pat:
            continue
        if re.search(pat, text, re.I):
            return True
    return False


# --- v3_11 word lists (CONNECTORS / OPTIONAL / NON-EN / SMALL / NUMBER). PLURALS not read (PO 9 Dec). ---

_WORD_CACHE = {}


def _lang_ok(lang, languages=('en', 'ALL')):
    return ((lang or 'en').strip() or 'en') in languages


def _is_regex_row(r):
    return (r.get('regex') or '').strip().lower() == 'yes'


def _alt_fragment(text, as_regex):
    """One alternation arm: regex fragment as written, or escaped word / phrase."""
    t = ' '.join((text or '').split())
    if not t:
        return None
    if as_regex:
        return t
    if ' ' in t:
        return r'\s+'.join(re.escape(p) for p in t.split())
    return r'\b%s\b' % re.escape(t)


def _rows_lang(path, languages=('en', 'ALL')):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return [r for r in read_rows(path) if _lang_ok(r.get('language'), languages)]


def small_words(path=None, languages=('en', 'ALL')):
    """Frozenset of SMALL-WORDS.csv (TITLE_SMALL)."""
    path = path or SMALL_WORDS_CSV
    key = ('small', path, languages)
    if key not in _WORD_CACHE:
        words = set()
        for r in _rows_lang(path, languages):
            w = ' '.join((r.get('word') or '').lower().split())
            if w:
                words.add(w)
        _WORD_CACHE[key] = frozenset(words)
    return _WORD_CACHE[key]


def optional_word_texts(path=None, languages=('en', 'ALL'), kinds=None):
    """OPTIONAL-WORDS.csv texts (lower). Default kinds: optional only (capture OPTIONAL_LINE)."""
    path = path or OPTIONAL_WORDS_CSV
    kinds = frozenset(kinds or ('optional',))
    key = ('optional', path, languages, kinds)
    if key not in _WORD_CACHE:
        texts = set()
        for r in _rows_lang(path, languages):
            if (r.get('kind') or '').strip().lower() not in kinds:
                continue
            t = ' '.join((r.get('text') or '').lower().split())
            if t:
                texts.add(t)
        _WORD_CACHE[key] = frozenset(texts)
    return _WORD_CACHE[key]


def number_word_map(path=None, languages=('en', 'ALL')):
    """NUMBER-WORDS.csv: word -> float value (blank value skipped for the map; word still listed)."""
    path = path or NUMBER_WORDS_CSV
    key = ('number', path, languages)
    if key not in _WORD_CACHE:
        values, words = {}, set()
        for r in _rows_lang(path, languages):
            w = ' '.join((r.get('word') or '').lower().split())
            if not w:
                continue
            words.add(w)
            raw = (r.get('value') or '').strip()
            if not raw:
                continue
            try:
                values[w] = float(raw)
            except ValueError:
                raise ValueError('NUMBER-WORDS.csv: bad value %r for %r' % (raw, w))
        _WORD_CACHE[key] = (dict(values), frozenset(words))
    return _WORD_CACHE[key]


def connector_texts(path=None, languages=('en', 'ALL'), kinds=None):
    """CONNECTORS.csv texts by kind. kinds=None → all kinds except for-tail/lead-t26 (those stay capture shapes)."""
    path = path or CONNECTORS_CSV
    skip = frozenset({'for-tail', 'lead-t26'})
    key = ('conn', path, languages, kinds)
    if key not in _WORD_CACHE:
        by = {}
        for r in _rows_lang(path, languages):
            kind = (r.get('kind') or '').strip().lower()
            if not kind:
                continue
            if kinds is not None and kind not in kinds:
                continue
            if kinds is None and kind in skip:
                continue
            t = ' '.join((r.get('text') or '').split())
            if not t:
                continue
            by.setdefault(kind, []).append((t, _is_regex_row(r)))
        _WORD_CACHE[key] = {k: tuple(v) for k, v in by.items()}
    return _WORD_CACHE[key]


def non_english_patterns(path=None, languages=('en', 'ALL', 'nl', 'it', 'fr', 'de', 'es', 'la')):
    """Compiled crumb / binomial / sku patterns from NON-ENGLISH-MARKERS.csv."""
    path = path or NON_ENGLISH_MARKERS_CSV
    key = ('non_en', path, languages)
    if key not in _WORD_CACHE:
        crumbs, bins, skus = [], [], []
        for r in _rows_lang(path, languages):
            kind = (r.get('kind') or '').strip().lower()
            text = (r.get('text') or '').strip()
            if not text or not kind:
                continue
            if kind == 'sku':
                # Shape after the listed prefix (g0SX → g0SX[A-Z]?digits); prefix not a free word list.
                skus.append(r'(?i)\b%s[A-Z]?\d+\b' % re.escape(text))
                continue
            frag = _alt_fragment(text, _is_regex_row(r))
            if not frag:
                continue
            if kind == 'crumb':
                crumbs.append(frag)
            elif kind == 'binomial':
                bins.append(frag)
        if not crumbs:
            raise ValueError('NON-ENGLISH-MARKERS.csv: no crumb rows')
        crumb = re.compile(r'(?i)(%s)' % '|'.join(crumbs))
        binomial = re.compile(r'(?i)\b(%s)\b' % '|'.join(bins)) if bins else re.compile(r'(?!)')
        sku = re.compile('|'.join(skus)) if skus else re.compile(r'(?!)')
        _WORD_CACHE[key] = {'crumb': crumb, 'binomial': binomial, 'sku': sku}
    return _WORD_CACHE[key]


def capture_word_lists(helper_dir=None, languages=('en', 'ALL')):
    """Patterns and sets capture v3_11 installs from the five helper CSVs (not PLURALS).

    Returns dict:
      title_small, optional_line (re), optional_bare (re),
      conn (re), or_split (re), such_as_paren (re), such_as_tail (re),
      line_chrome_num (str alternation of single-token number words),
      number_values (dict), non_en (crumb/binomial/sku compiled).
    """
    h = helper_dir or HELPER_FILES
    small = small_words(h + 'SMALL-WORDS.csv', languages)
    opt = optional_word_texts(h + 'OPTIONAL-WORDS.csv', languages, kinds=('optional',))
    if not opt:
        raise ValueError('OPTIONAL-WORDS.csv: no kind=optional rows')
    opt_alt = '|'.join(re.escape(t) for t in sorted(opt, key=len, reverse=True))
    optional_line = re.compile(r'\b(?:%s)\b' % opt_alt, re.I)
    # Bare "optional" (loader-style strip): prefer that exact word if present, else first optional text.
    bare = 'optional' if 'optional' in opt else sorted(opt, key=len)[0]
    optional_bare = re.compile(r'[-–—,]?\s*\b%s\b' % re.escape(bare), re.I)

    conn = connector_texts(h + 'CONNECTORS.csv', languages, kinds=frozenset({'and', 'or', 'example'}))
    ands = [t for t, _ in conn.get('and', ())]
    ors = [t for t, _ in conn.get('or', ())]
    if not ands or not ors:
        raise ValueError('CONNECTORS.csv: need kind=and and kind=or')
    ao = sorted(set(ands) | set(ors), key=len, reverse=True)
    ao_alt = '|'.join(re.escape(t) for t in ao)
    conn_re = re.compile(r'\b(?:%s)\b|[&+]|(?<!\d)/|/(?!\d)' % ao_alt, re.I)
    or_split = re.compile(r'\s*(?:,|/|\b(?:%s)\b)\s*' % ao_alt, re.I)
    examples = [t for t, _ in conn.get('example', ())]
    if not examples:
        raise ValueError('CONNECTORS.csv: need kind=example (such as)')
    # Longest first; space-flexible.
    ex_alts = []
    for t in sorted(examples, key=len, reverse=True):
        ex_alts.append(r'\s+'.join(re.escape(p) for p in t.split()))
    ex = '|'.join(ex_alts)
    such_paren = re.compile(r'\(\s*(?:%s)\b[^)]*\)' % ex, re.I)
    such_tail = re.compile(r'(?:,\s*|\s+)(?:%s)\b.*$' % ex, re.I)

    values, words = number_word_map(h + 'NUMBER-WORDS.csv', languages)
    # LINE_CHROME "N recipe": single-token number words only (digits/fractions stay shapes in capture).
    single = sorted((w for w in words if ' ' not in w), key=len, reverse=True)
    if not single:
        raise ValueError('NUMBER-WORDS.csv: no single-token words')
    line_chrome_num = '|'.join(re.escape(w) for w in single)

    # Non-EN markers: load every language in the file (crumbs are language-tagged).
    non_en = non_english_patterns(
        h + 'NON-ENGLISH-MARKERS.csv',
        languages=('en', 'ALL', 'nl', 'it', 'fr', 'de', 'es', 'la'))

    if not small:
        raise ValueError('SMALL-WORDS.csv: empty')
    return {
        'title_small': small,
        'optional_line': optional_line,
        'optional_bare': optional_bare,
        'conn': conn_re,
        'or_split': or_split,
        'such_as_paren': such_paren,
        'such_as_tail': such_tail,
        'line_chrome_num': line_chrome_num,
        'number_values': values,
        'non_en': non_en,
    }


def _phrase_alt(texts):
    """Longest-first regex alternation. Literal spaces (same as historic WORDNUM) — not \\s+,
    which nests badly inside LINE/QTY and can thrash on millions of lines."""
    alts = []
    for t in sorted(set(texts), key=lambda x: (-len(x), x)):
        alts.append(re.escape(t))
    if not alts:
        raise ValueError('empty phrase alternation')
    return '|'.join(alts)


_WORD_LIST_ORIG = {}


def apply_word_lists(helper_dir=None, languages=('en', 'ALL')):
    """Install NUMBER-WORDS.csv → quantities.WORDS only (writer v11).

    OPTIONAL / EXAMPLE / ARTICLE_RE / WORDNUM / QTY / LINE stay as shipped in code (same hot path
    as writer v9). Rebuilding those from CSVs nested into the amount reader and made dry runs
    many× slower (PO 9 Dec). Capture already reads the five CSVs via capture_word_lists.
    NON-ENGLISH-MARKERS capture-only; PLURALS unwired.
    """
    from phase5 import quantities

    h = helper_dir or HELPER_FILES
    values, _words = number_word_map(h + 'NUMBER-WORDS.csv', languages)
    if not values:
        raise ValueError('NUMBER-WORDS.csv: no valued words')
    values = {w: (int(v) if float(v) == int(v) else v) for w, v in values.items()}

    if not _WORD_LIST_ORIG:
        _WORD_LIST_ORIG.update(WORDS=dict(quantities.WORDS))

    quantities.WORDS = dict(values)
    return {'number_values': values}


def restore_word_lists():
    """Undo apply_word_lists."""
    if not _WORD_LIST_ORIG:
        return
    from phase5 import quantities
    quantities.WORDS = _WORD_LIST_ORIG['WORDS']
    _WORD_LIST_ORIG.clear()



# --- OPTIONAL-WORDS kind=heading / kind=label key (PO 11 Dec, v2 optional design 10.3: one normalisation) ---

def heading_key(text):
    """The compare form of a section title or line-start label for OPTIONAL-WORDS.csv kind=heading / kind=label:
    `(s)` / `(es)` dropped, `'s` -> `s`, lower case, every run of characters other than a-z, 0-9, & -> one space.
    `Optional Add-In(s)` -> `optional add in`; `add-in's` -> `add ins`; `→ Garnish` -> `garnish`."""
    t = re.sub(r"\((?:e?s)\)", '', (text or '').lower())
    t = re.sub(r"['’]s\b", 's', t)
    return ' '.join(re.sub(r'[^a-z0-9&]+', ' ', t).split())
