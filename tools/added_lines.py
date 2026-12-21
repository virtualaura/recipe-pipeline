"""The lines a full check found only in the new recipes or only in the stored ones: most frequent texts.
    venv/bin/python tools/added_lines.py DIFFERENCES.csv OUT.csv"""
import collections, csv, sys
csv.field_size_limit(sys.maxsize)
c = collections.defaultdict(collections.Counter)
for r in csv.reader(open(sys.argv[1], newline="")):
    if r[1] == "en" and r[2].startswith("line only"):
        c[r[2].replace("only in A", "only in the new recipe").replace("only in B", "only in the stored recipe")][r[3].strip()] += 1
with open(sys.argv[2], "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(("kind", "printed line", "lines"))
    for k, v in sorted(c.items()):
        w.writerow((k, "ALL", sum(v.values()))); w.writerows((k, t, n) for t, n in v.most_common(200))
        print(k, sum(v.values()), "different texts", len(v), "ending with a colon", sum(n for t, n in v.items() if t.endswith(":")), v.most_common(14))
