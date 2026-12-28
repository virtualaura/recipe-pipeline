"""is_raw v4: does the method heat a given produce? Pure functions, no I/O.

produce_status(method, heads) -> {head: (status, evidence)}; status is
  cooked  the produce is named in a clause that heats it: an active cooking verb (COOK_VERB) or a cooked-result phrase
          (UNTIL_COOKED) in the clause; or it is put in a heat vessel (HOT_VESSEL); or it is added while a pan is on the
          heat (state `hot`, set by a cooking clause, cleared by RESET); or the clause is followed, with no RESET between,
          by a clause that starts with a cooking verb and names no other produce (LOOKAHEAD: "Toss the cauliflower with
          oil. Roast 25 minutes.").
          A later cooking step that names no food, or a heat vessel, cooks every produce named since the last change of
          context (see produce_status).
  raw     the produce is named, never cooked, and at least once in a serving / salad clause (RAW_LOCK).
  weak    the produce is named, never cooked, but never in a serving / salad clause.
  absent  the produce is not named in the method.
A produce named both ways is cooked. has_heat(method) says whether the method heats anything at all.
"""
import re

from is_raw_v4_words import alt, items

COOK_VERB = re.compile(r"(?i)(?<![\w-])(" + alt("COOK_VERB") + r")(?![\w-])")
UNTIL_COOKED = re.compile(r"(?i)\b(" + alt("UNTIL_LEAD") + r")\b.{0,40}\b(" + alt("UNTIL_RESULT") + r")\b|"
                          r"\b\d+\s*(?:-\s*\d+\s*)?" + alt("MINUTES") + r"\b")
HOT_VESSEL = re.compile(r"(?i)\b(?:" + alt("VESSEL_LEAD") + r")\s+(?:" + alt("VESSEL_ARTICLE") + r")?\s*(?:"
                        + alt("VESSEL_SIZE") + r"|-)*(?:" + alt("VESSEL") + r")\b")
RESET = re.compile(r"(?i)\b(" + alt("RESET") + r")\b")
OTHER_COOKING = re.compile(r"(?i)\b(" + alt("OTHER_COOKING") + r")\b")
NEW_CONTEXT = re.compile(r"(?i)^(?:" + alt("NEWCTX_LEAD") + ")?" + alt("NEWCTX_IN") + " (?:" + alt("NEWCTX_ARTICLE")
                         + r")\b")
RAW_LOCK = re.compile(r"(?i)\b(" + alt("RAW_LOCK") + r")\b")
# Seasoning pepper is not the produce pepper: removed from the method before produce names are matched.
SEASONING = re.compile(r"(?i)\b(" + alt("SEASONING") + r")\b")
# A cooked-form word, or a cooked dish word, just before the produce name: "roasted asparagus", "mashed cauliflower".
COOKED_BEFORE = r"(?i)\b(" + alt("COOKED_BEFORE") + r")\s+(?:\w+\s+)?"
ADD_IN = re.compile(r"(?i)\b(" + alt("ADD_IN") + r")\b")
_THEN, _AND_THEN = items("SPLIT_THEN")
SPLIT = re.compile(r"(?<=[.!?;:\n])\s+|\s(?=\d{1,2}[.)]\s)|,\s*" + _THEN + r"\b|\b" + _THEN + r"\b|\b" + _AND_THEN + r"\b")
SUB = re.compile(r"[,()]")


def word_re(w):
    stem = re.sub(r"(ies|es|s)$", "", w.lower())
    return re.compile(r"(?i)(?<![\w-])" + re.escape(stem) + r"\w{0,3}(?![\w-])")


def has_heat(method):
    return bool(COOK_VERB.search(method) or HOT_VESSEL.search(method))


def clauses(method):
    """[(sentence index, clause text)] in order; seasoning pepper removed."""
    out = []
    method = SEASONING.sub("seasoning", method or "")
    for i, s in enumerate(x for x in SPLIT.split(method) if x and x.strip()):
        for c in SUB.split(s):
            if c.strip():
                out.append((i, " ".join(c.split())))
    return out


def produce_status(method, heads, others=()):
    """heads: produce name words to decide; others: name words of the recipe's other foods (meat, pasta, flour...).

    pending = produce named since the last change of context (a RESET clause, or a cooking clause that names a food).
    A cooking clause that names no food at all ("Bake 25 minutes", "Bring to a boil") or a clause that puts something in
    a heat vessel cooks every pending produce (mixture rule)."""
    cl = clauses(method)
    res = {h: ("absent", "") for h in heads}
    pats = {h: word_re(h) for h in heads}
    cpats = {h: re.compile(COOKED_BEFORE + word_re(h).pattern.replace("(?i)", "")) for h in heads}
    opats = [word_re(o) for o in others if o not in heads]
    hot, pending = False, []
    lock_si, sent_named = -1, []

    def cook(h, why, c):
        res[h] = ("cooked", f"{why}: {c[:150]}")

    for k, (si, c) in enumerate(cl):
        cooking = bool(COOK_VERB.search(c)) and not OTHER_COOKING.search(c)
        reset = bool(RESET.search(c))
        vessel = bool(HOT_VESSEL.search(c))
        named = [h for h in heads if pats[h].search(c)]
        other_named = any(p.search(c) for p in opats)
        start_ctx = bool(NEW_CONTEXT.match(c.strip()))
        if (reset and not cooking) or start_ctx:
            hot = hot and not reset
            pending = []
            if start_ctx and not cooking:
                vessel = False
        if not sent_named or sent_named[0] != si:
            sent_named = [si]
        lock = bool(RAW_LOCK.search(c)) and not cooking and not vessel
        if lock:
            lock_si = si
        elif lock_si == si and not cooking and not vessel:
            lock = True
        if cooking and not reset:
            for h in sent_named[1:]:
                if res[h][0] != "cooked":
                    cook(h, "cooking verb later in the same sentence", c)
        sent_named += named
        for h in named:
            if cooking or (UNTIL_COOKED.search(c) and not reset):
                cook(h, "cooking verb or cooked result in clause", c)
            elif cpats[h].search(c):
                cook(h, "cooked-form word before the name", c)
            elif vessel:
                cook(h, "put in a heat vessel", c)
            elif hot and not reset and ADD_IN.search(c):
                cook(h, "added while the pan is on the heat", c)
            elif lock:
                res[h] = ("raw", f"serving or salad clause: {c[:150]}")
            elif res[h][0] == "absent":
                res[h] = ("weak", c[:150])
            if res[h][0] != "cooked" and h not in pending:
                pending.append(h)
        if (cooking and not named and not other_named) or (vessel and not named):
            for h in pending:
                if res[h][0] != "cooked":
                    cook(h, "a later step cooks the mixture", c)
            pending = []
        elif cooking and other_named and not named:
            pending = []
        if cooking or (vessel and COOK_VERB.search(c)):
            hot = True
    return res
