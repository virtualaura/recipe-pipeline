"""gate_sample.py PAGES OUT : the download check (crawl.recipe_gate.gate_verdict: recipe page or not, language, keep or refuse) on
saved pages, one JSON line per page. Run in two code folders and compare (tools/jsonl_compare.py). Read-only.
PAGES: lines "url<TAB>path of the saved page (.html.gz)", relative to the folder the command runs in (mirror/new/...)."""
import gzip, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).absolute().parent.parent))
from crawl.recipe_gate import gate_verdict

def job(line):
    u, p = line.split("\t")
    return u, list(gate_verdict(gzip.open(p, "rt", errors="replace").read(), u))

if __name__ == "__main__":
    t = time.time(); pages = [l for l in open(sys.argv[1]).read().split("\n") if l]
    with ProcessPoolExecutor(6) as ex, open(sys.argv[2], "w") as f:
        for u, r in ex.map(job, pages, chunksize=20):
            f.write(json.dumps([u, r], ensure_ascii=False) + "\n")
    import crawl.recipe_gate as g
    print(sys.version.split()[0], len(pages), "pages", round(time.time() - t), "s, code", g.__file__)
