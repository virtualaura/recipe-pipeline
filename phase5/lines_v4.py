"""`split` of phase5/lines_v3.py with two changes (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 2).

1. Defect in lines_v3.split (line 228): `portion = po.group(1)[:-3]` cut the last 3 characters of the matched word to
   drop " of" ("8 cobs of corn" -> "cobs"). Where the line has no "of" it cut the word itself: "1 scoop vanilla protein
   powder" gave unit `sc`, "4 scoops plant based ice cream" `sco`, "4 thick slices bread" `thick sli`, "30 round dumpling
   wrappers" `ro`. In lines_v4 the " of" is removed only when it is there: `re.sub(r"\\s+of$", "", ...)`.
2. PO 8 Dec: `round` / `rounds` is a unit only when the match includes "of" ("1 round of brie"); without "of"
   ("30 round dumpling wrappers") the word stays in the food phrase.

Everything else is lines_v3's (star import). `phase5/ingredient_json_write_v7.py` sets this `split` on `lines_v3`,
`ingredient_lines_v4` and `rule_score_v4` (`use_split()`); `lines_v3.parse` calls it through its module global.
Test: phase5/test_lines_v4.py.
"""
from __future__ import annotations

import re

from phase5.lines_v3 import *  # noqa: F401,F403,E402
from phase5.lines_v3 import (  # noqa: E402,F401
    ARTICLE, CONTAINER, CUT_INTO, ITEM_SIZE, LEAD, LINE, MARKER, MID_PAREN, MULTI, PORTION, PURPOSE, SIZE_PIECE, SPAN,
    TRAIL, TRAIL_PREP, WITH_PART, base, clean, reorder, std_unit,
)


def split(line: str) -> dict | None:
    """Amount, unit, second measure, food phrase(s) and prep, from the line as written
    (case kept). A phrase naming two foods ("salt and pepper", "salt + coriander")
    returns `phrases` and `relation`; anything more complex returns None (model)."""
    text = SPAN.sub(lambda s: f"{s.group(1) or s.group(3)} to {s.group(2) or s.group(4)}", reorder(clean(line)))
    m = LINE.match(text)
    if not m:
        return None
    rest = MARKER.sub("", m.group("rest").strip(" ,:.")).strip()   # "A) Sugar", "A - Honey", "*Beaten egg", "). minced"
    if not m.group("u") and m.group("q") and m.group("rest").startswith("-"):   # "16-ounce can …", "16-pound duck"
        rest = m.group("q") + m.group("rest")
        m_q = None
    else:
        m_q = m.group("q")
    u0, aq0, au0, aside, size_w = None, None, None, [], None
    if not m.group("u"):                       # "12-ounce can coconut milk" (PO 17-OCT ingredient tests)
        cm = CONTAINER.match(rest)
        if cm:
            u0, aq0, au0, rest = cm.group("u"), cm.group("aq"), cm.group("au").rstrip("."), cm.group("rest")
        elif (iw := ITEM_SIZE.match(rest)):    # "4 to 5-pound chicken", "16-pound duck"
            size_w, rest = iw.group("w").strip(), iw.group("rest")
    q0 = m_q
    if m_q is None and m.group("q") and not size_w and not u0:   # "16-" not followed by a weight or container
        q0, rest = m.group("q"), MARKER.sub("", m.group("rest").strip(" ,:.")).strip()
    if not m.group("u") and (sz2 := SIZE_PIECE.match(rest)):   # "A 2-inch piece of ginger": quantity "2-inch"
        q0, u0, rest = sz2.group("size"), sz2.group("unit"), sz2.group("rest")
    if q0 and (m.group("u") or "").lower().startswith(("inch", "cm")):  # "1 inch piece of ginger", "5cm piece
        pc = re.match(r"^(pieces?|knobs?|chunks?|lengths?)\s+(?:of\s+)?(?P<rest>.*)$", rest, re.I)   # pandan"
        if pc:                                 # quantity "5cm", unit "piece", as the Gate 1 reference writes it
            sz = re.search(rf"{re.escape(q0)}\s*{re.escape(m.group('u'))}", clean(line))
            q0, u0, rest = (sz.group(0) if sz else f"{q0} {m.group('u')}"), pc.group(1), pc.group("rest")
    while (pm := MID_PAREN.match(rest)):       # "heavy (whipping) cream or Mexican crema"
        aside.append(pm.group(2).strip())
        rest = f"{pm.group(1)} {pm.group(3)}"
    head = rest.split(",")[0].split("(")[0]
    phrase = head.strip()
    prep = rest[len(head):].strip(" ,")
    while (tm := TRAIL.search(phrase)):        # "Seaweed Salt to taste to taste"
        prep = ", ".join(x for x in [tm.group(1), prep] if x)
        phrase = phrase[:tm.start()].strip(" ,")
    for rx in (CUT_INTO, WITH_PART, PURPOSE):  # "butter cut into small pieces", "tomatoes with juice", "oil for cooking"
        if (cm2 := rx.search(phrase)):
            prep = ", ".join(x for x in [cm2.group(1), prep] if x)
            phrase = phrase[:cm2.start()].strip(" ,")
    portion = None
    if (po := PORTION.match(phrase)):          # "side of salmon", "dusting of cocoa powder"
        matched = po.group(1)
        stem = re.sub(r"\s+of$", "", matched, flags=re.I).strip()
        has_of = bool(re.search(r"\s+of$", matched, flags=re.I))
        # PO 8 Dec: round/rounds is a unit only with "of" ("1 round of brie"); else leave in the food.
        if re.fullmatch(r"rounds?", stem, re.I) and not has_of:
            pass
        else:
            if m.group("q") and not (m.group("u") or u0) and not matched.lower().startswith("pre-"):
                portion = stem                 # "8 cobs of corn": unit "cobs"; no "of": the whole word
            else:
                prep = ", ".join(x for x in [matched.strip(), prep] if x)
            phrase = phrase[po.end():].strip()
    trailing = []
    while (tp := TRAIL_PREP.search(phrase)):
        trailing.insert(0, tp.group(1))
        phrase = phrase[:tp.start()].strip(" ,")
    if trailing:
        prep = ", ".join(x for x in [" ".join(trailing), prep] if x)
    early = []
    phrase = phrase.lstrip("-– ")
    while (lm := LEAD.match(phrase)):          # leading prep before any two-food split
        early.append(lm.group(1))
        phrase = phrase[lm.end():].strip().lstrip("-– ")   # "freshly-grated", "70 g - Softened butter"
    early = [w for w in early if w.lower() != "of"]
    if early:
        prep = ", ".join(x for x in [" ".join(early), prep] if x)
    phrases, relation = None, None
    if re.search(r"/", phrase) or len(MULTI.split(phrase)) > 3:
        return None
    if MULTI.search(phrase):
        a, op, b = MULTI.split(phrase)
        phrases = []
        for part in (a.strip(), b.strip()):
            part = part.lstrip("-– ")
            while (lm := LEAD.match(part)):
                prep = ", ".join(x for x in [lm.group(1), prep] if x)
                part = part[lm.end():].strip().lstrip("-– ")
            if part.lower().startswith("ground "):
                prep = ", ".join(x for x in ["ground", prep] if x)
                part = part[7:].strip() if base(part[7:].lower()) in ("black pepper", "pepper", "white pepper") else part
            phrases.append(ARTICLE.sub("", part.lstrip("-–").strip()).strip(" .*!?†‡"))
        relation = "or" if op.lower() == "or" else "and"
    leads = []
    while True:
        lm = LEAD.match(phrase)
        if not lm:
            break
        leads.append(lm.group(1))
        phrase = phrase[lm.end():].strip().lstrip("-– ")
    phrase = ARTICLE.sub("", phrase.lstrip("-–").strip()).strip(" .*!?†‡")   # "¼ of an onion", "egg*", "powder."
    u = u0 if q0 != m.group("q") else (m.group("u") or "").rstrip(".") or u0
    u = u or portion
    leads = [w for w in leads if w.lower() != "of"]
    prep = re.sub(r"^of(?:,\s*|$)", "", prep or "").strip() or None
    aq = m.group("aq0") or m.group("aq") or aq0
    au = (m.group("au0") or m.group("au") or "").rstrip(".") or au0
    leads = ([m.group("size")] if m.group("size") else []) + leads
    au2 = (m.group("au2") or "").rstrip(".") or None
    return {"q": q0, "u": u, "u_std": std_unit(u), "aq": aq, "au": au,
            "au_std": std_unit(au), "aq2": m.group("aq2"), "au2": au2, "au2_std": std_unit(au2), "phrase": phrase, "phrases": phrases, "relation": relation,
            "prep": ", ".join(x for x in [size_w, " ".join(leads), prep, ", ".join(aside)] if x) or None}
