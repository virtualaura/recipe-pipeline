"""Plan v7 5.9 items 2 and 5: the printed text of each food on a line (`foods[i].word`). Python, no imports from
phase5, so the naming step and step 6 can both use it."""
import re


def printed_pieces(raw: str, foods: list) -> list:
    """The printed text of each food on the line (`foods[i].word`, plan v7 5.9 items 2 and 5), or None where the
    line prints none of its words. A food printed whole takes its own span; otherwise the longest run of its words
    printed on the line that no other food has taken (`Swiss or Gruyere cheese`: `Swiss`, `Gruyere cheese`)."""
    low = raw.lower()
    taken, out = [], [None] * len(foods)

    def spans(f):                                       # (start, end) of each run of f's words printed on the line
        w = f.lower().split()
        for n in range(len(w), 0, -1):
            for i in range(len(w) - n + 1):
                for m in re.finditer(r"(?<![a-z0-9])" + re.escape(" ".join(w[i:i + n])) + r"(?![a-z0-9])", low):
                    yield m.start(), m.end()

    order = sorted(range(len(foods)), key=lambda i: -len(foods[i]))
    for i in order:
        for a, b in spans(foods[i]):
            if all(b <= x or a >= y for x, y in taken):
                taken.append((a, b)); out[i] = raw[a:b]; break
    return out
