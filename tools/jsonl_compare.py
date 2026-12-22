"""jsonl_compare.py NAME A.jsonl B.jsonl [C.jsonl ...] : outputs of tools/extract_sample.py or tools/gate_sample.py, line by line
against the first file. Writes docs/results/NAME.csv: one row per address that differs, and a last row with the counts."""
import csv, json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
name, files = sys.argv[1], sys.argv[2:]
read = lambda f: {u: r for u, r in (json.loads(l) for l in open(f))}
base, rows, tot = read(files[0]), [], []
for f in files[1:]:
    other = read(f)
    diff = [u for u in base if base[u] != other.get(u)] + [u for u in other if u not in base]
    rows += [(Path(f).name, u, json.dumps(base.get(u), ensure_ascii=False)[:400], json.dumps(other.get(u), ensure_ascii=False)[:400]) for u in diff]
    tot.append((Path(files[0]).name, Path(f).name, len(base), sum(v is not None for v in base.values()), len(diff)))
with open(R / f"docs/results/{name}.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["A", "B", "addresses", "with a result in A", "addresses that differ"]); w.writerows(tot)
    w.writerow([]); w.writerow(["B file", "url", "A", "B"]); w.writerows(rows)
for t in tot: print(*t)
