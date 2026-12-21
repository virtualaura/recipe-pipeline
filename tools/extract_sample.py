"""extract_sample.py URLS OUT : template extraction (domain_run.work, no database write) of these pages, one JSON line per page.
Run with two interpreters and compare the outputs."""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "phase4/cc-templates"), str(ROOT)]
import domain_run as dr

def job(u):
    with dr.ro(ROOT / "state/phase4.db") as c, dr.ro(dr.JOIN) as j:
        r = c.execute("SELECT * FROM page WHERE url=? AND missing=0 ORDER BY store='rgd'", (u,)).fetchone()
        jr = j.execute("SELECT * FROM recipe WHERE url=?", (u,)).fetchone()
    if not r: return u, None
    p = dict(r); p.update(path=str(ROOT / "mirror" / p["object_path"]), split="full", site_cards=frozenset(),
        stored={k: jr[k] for k in dr.STORED} if jr else dict.fromkeys(dr.STORED), stored_rows=dr.stored_rows(jr) if jr else [])
    p["ingredient_evidence"] = [{"stored_n": len(p["stored_rows"])}]
    try: t = json.load(open(dr.template_for(p["domain"].replace("www.", "", 1) if p["domain"].startswith("www.") else p["domain"])))
    except FileNotFoundError: return u, None
    return u, dr.work((p, t))

if __name__ == "__main__":
    t = time.time(); urls = [u for u in open(sys.argv[1]).read().split("\n") if u]
    with ProcessPoolExecutor(4) as ex, open(sys.argv[2], "w") as f:
        n = 0
        for u, r in ex.map(job, urls, chunksize=20):
            n += r is not None; f.write(json.dumps([u, r], sort_keys=True, ensure_ascii=False) + "\n")
    print(sys.version.split()[0], n, "pages", round(time.time() - t), "s")
