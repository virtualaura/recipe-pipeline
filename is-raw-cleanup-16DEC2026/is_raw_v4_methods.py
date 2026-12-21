"""is_raw v4, step 3: re-read the method of every in-scope recipe from its saved page. Read-only on state/phase4.db and
mirror/ (same selection as checks.py run(), through is_raw_v2_measure.method_for).
Writes reports/is-raw-review-16DEC2026/v4-methods.jsonl ({id, src, method}) and review-v4/method-counts.csv.
Resumable: ids already in the output are skipped. Prints progress.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v4_methods.py [--workers 10]
"""
import argparse, collections, csv, json, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parent
BIG = ROOT / "reports/is-raw-review-16DEC2026"
sys.path.insert(0, str(H)); sys.path.insert(0, str(ROOT))


def work(items):
    import is_raw_v3_qualify_fix  # noqa: F401  (sets import paths as in the A14 run)
    from is_raw_v2_measure import method_for
    out = []
    for rid, url, path, dom in items:
        try:
            m, src = method_for(url, path, dom)
        except Exception as e:
            m, src = "", f"error: {type(e).__name__}"
        out.append({"id": rid, "src": src, "method": m})
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument("--workers", type=int, default=10); args = a.parse_args()
    t = time.time()
    outp = BIG / "v4-methods.jsonl"
    done = {json.loads(s)["id"] for s in open(outp)} if outp.exists() else set()
    by_dom = collections.defaultdict(list)
    for s in open(BIG / "v4-scope.jsonl"):
        r = json.loads(s)
        if r["id"] not in done:
            by_dom[r["domain"]].append((r["id"], r["url"], r["path"], r["domain"]))
    tasks = [x[i:i + 200] for x in by_dom.values() for i in range(0, len(x), 200)]
    todo = sum(len(x) for x in tasks)
    print(f"methods: {len(done)} done before, {todo} to read, {len(tasks)} tasks", flush=True)
    n = 0
    with open(outp, "a") as fh, ProcessPoolExecutor(max_workers=args.workers) as pool:
        for fut in as_completed([pool.submit(work, x) for x in tasks]):
            for r in fut.result():
                fh.write(json.dumps(r) + "\n")
            n += 200; fh.flush()
            if n % 10000 < 200:
                print(f"methods: ~{min(n, todo)} / {todo}, {time.time() - t:.0f}s", flush=True)
    c = collections.Counter()
    for s in open(outp):
        r = json.loads(s)
        c["recipes"] += 1
        c["method text found" if r["method"].strip() else f"no method text ({r['src'][:40]})"] += 1
    with open(H / "review-v4/method-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "recipes"]); w.writerows(c.most_common())
    for k, v in c.most_common(12):
        print(k, v)


if __name__ == "__main__":
    sys.exit(main())
