"""Lines with the same printed text and other values in a full check: what changed, in both directions.
    venv/bin/python tools/changed_values.py DIFFERENCES.csv OUT.csv        (English recipes; A = new, B = stored)"""
import collections, csv, re, sys
csv.field_size_limit(sys.maxsize)
c, ex = collections.Counter(), collections.defaultdict(list)
Q = re.compile(r'"quantity": (null|"[^"]*"|[\d.]+)')
S = re.compile(r'^\{"raw": .*?, "raw_clean"')
def q(t):
    m = S.match(t); m = Q.search(t, m.end() if m else 0)
    return None if not m else m.group(1).strip('"') if m.group(1) != "null" else ""
for r in csv.reader(open(sys.argv[1], newline="")):
    if r[1] != "en" or not (r[2].startswith("keys:") or r[2].startswith("same printed")): continue
    a, b = q(r[4]), q(r[5])
    keys = set(re.sub(r"^keys: ", "", r[2]).split(","))
    k = ("amount unchanged, food or its master changed" if keys & {"food", "master_food"} else "amount and food unchanged, wording or other key") \
        if (a is None or b is None) and "quantity" not in keys else "not readable" if a is None or b is None else "amount gained" if a and not b else "amount lost" if b and not a else "other amount" if a != b else \
        "same amount, food or its master changed" if re.search(r"\b(food|master_food)\b", r[2]) else "same amount and food, other key"
    c[k] += 1; ex[k].append((r[0], r[3], b, a, r[2]))
with open(sys.argv[2], "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(("change", "address", "printed line", "stored amount", "new amount", "keys")); w.writerows((k, *x) for k in ex for x in ex[k])
for k, n in c.most_common():
    print(n, k); [print("     ", x[1][:90], "|", x[2], "->", x[3]) for x in ex[k][:: max(1, len(ex[k]) // 9)][:9]]
