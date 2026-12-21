"""P4-3: Gate 2 model trial on the development set.

Runs phase4.flow on every page A in pages.csv, for each input (visible, region),
with the model loaded in LM Studio. Scores each result against the Gate 1
reference and writes a stamped HTML report.

Output (one folder per run, PO 24-SEP):
  reports/phase4/model-trial/<DDMMYYYY-HHMM>/run.json
  reports/phase4/model-trial/<DDMMYYYY-HHMM>/<model>/<input>/<domain>.json
  reports/phase4/model-trial-<DDMMYYYY-HHMM>.html

  python -m phase4.model_trial --model qwen/qwen3.6-35b-a3b --context 183296
  python -m phase4.model_trial --report <run folder>        # rescore, no model calls
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import statistics
from datetime import datetime
from difflib import SequenceMatcher

from phase4 import flow
from phase4.excerpt import url_hash
from phase4.foodname import base
from phase4.read import INPUTS
from phase4.working_set import ROOT, dev_set_dir, mirror_dir

CORPUS_PAGES = 2_106_316
TRIAL_DIR = ROOT / "reports" / "phase4" / "model-trial"


# ---------- scoring ----------

def _n(v) -> str:
    return re.sub(r"[\W_]+", " ", str(v or "").lower()).strip()


def _minutes(iso) -> int | None:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?", str(iso or ""))
    return None if not m or not iso else int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


def _ref_val(ref: dict, key: str):
    v = ref.get(key)
    if not isinstance(v, dict) or v.get("source") == "model":
        return None, False             # model-suggested reference values are not scored
    return v.get("value"), True


def score(ref: dict, out: dict) -> dict:
    rec = out.get("record") or {}
    s: dict = {"issues": []}
    pre_ok = (bool(rec.get("single_recipe")) == ref["preconditions"]["single_recipe"]
              and bool(rec.get("english")) == ref["preconditions"]["english"])
    s["preconditions"] = pre_ok
    ref_lines = ref["ingredients"]["lines"]
    got_lines = rec.get("ingredients") or []
    rf = {base(_n(f["food"])) for l in ref_lines for f in l["food"]}
    gf = {base(_n(f.get("food"))) for l in got_lines for f in l.get("foods", [])}
    tp = len(rf & gf)
    s["food_precision"] = tp / len(gf) if gf else 0.0
    s["food_recall"] = tp / len(rf) if rf else 1.0
    s["food_missed"] = sorted(rf - gf)
    s["food_extra"] = sorted(gf - rf)
    s["lines_ref"], s["lines_got"] = len(ref_lines), len(got_lines)
    qty_ok = unit_ok = matched = 0
    for rl in ref_lines:
        best = max(got_lines, default=None,
                   key=lambda g: SequenceMatcher(None, _n(rl["raw"]), _n(g.get("raw"))).ratio())
        if not best or SequenceMatcher(None, _n(rl["raw"]), _n(best.get("raw"))).ratio() < 0.6:
            s["issues"].append(f"line missing: {rl['raw']}")
            continue
        matched += 1
        qty_ok += _n(rl.get("quantity")) == _n(best.get("quantity"))
        u_ok = _n(rl.get("unit")) == _n(best.get("unit"))
        unit_ok += u_ok
        if _n(rl.get("quantity")) != _n(best.get("quantity")) or not u_ok:
            s["issues"].append(f"qty/unit: {rl['raw']} — ref {rl.get('quantity')} {rl.get('unit')} · "
                               f"model {best.get('quantity')} {best.get('unit')}")
    s["qty_acc"] = qty_ok / matched if matched else None
    s["unit_acc"] = unit_ok / matched if matched else None
    s["is_raw"] = (ref.get("is_raw") or {}).get("value") == rec.get("is_raw")
    s["component_type"] = (ref.get("component_type") or {}).get("value") == rec.get("component_type")
    fields = {}
    for key in ["recipe_name", "author_name", "image_alt", "image_credit",
                "date_published"]:
        rv, scored = _ref_val(ref, key)
        if scored:
            fields[key] = _n(rv)[:10 if key == "date_published" else None] == \
                          _n(rec.get(key))[:10 if key == "date_published" else None]
    for key in ["prep_time", "cook_time", "additional_time", "total_time"]:
        rv, scored = _ref_val(ref, key)
        if scored:
            fields[key] = _minutes(rv) == _minutes(rec.get(key))
    rv, scored = _ref_val(ref, "servings")
    if scored:
        rv = rv or {}
        gv = rec.get("servings") or {}
        fields["servings"] = (rv.get("min"), rv.get("max")) == (gv.get("min"), gv.get("max"))
    for key in ["recipe_category", "recipe_cuisine"]:
        rv, scored = _ref_val(ref, key)
        if scored:
            fields[key] = {_n(x) for x in rv or []} == {_n(x) for x in rec.get(key) or []}
    s["fields"] = fields
    for k, ok in fields.items():
        if not ok:
            rv, _ = _ref_val(ref, k)
            s["issues"].append(f"{k}: ref {json.dumps(rv, ensure_ascii=False)} · model "
                               f"{json.dumps(rec.get(k), ensure_ascii=False)}")
    if not s["is_raw"]:
        s["issues"].append(f"is_raw: ref {(ref.get('is_raw') or {}).get('value')} · model {rec.get('is_raw')}")
    if not s["component_type"]:
        s["issues"].append(f"component_type: ref {(ref.get('component_type') or {}).get('value')} · "
                           f"model {rec.get('component_type')}")
    return s


# ---------- run ----------

def pages() -> list[dict]:
    return [r for r in csv.DictReader((dev_set_dir() / "pages.csv").open()) if r["role"] == "A"]


def reference(r: dict) -> dict:
    return json.loads((dev_set_dir() / "reference" /
                       f"{r['domain']}--A--{url_hash(r['url'])}.json").read_text())


def run(model: str, context: int, inputs: list[str]) -> str:
    stamp = f"{datetime.now():%d%m%Y-%H%M}"
    root = TRIAL_DIR / stamp
    root.mkdir(parents=True, exist_ok=True)
    (root / "run.json").write_text(json.dumps({
        "model": model, "context": context, "inputs": inputs,
        "prompt_version": flow.PROMPT_VERSION, "started": stamp,
        "pages": len(pages())}, indent=1))
    for kind in inputs:
        out_dir = root / model.replace("/", "_") / kind
        out_dir.mkdir(parents=True, exist_ok=True)
        for i, r in enumerate(pages(), 1):
            out = flow.run(mirror_dir() / r["object_path"], kind, model, context)
            out["url"] = r["url"]
            (out_dir / f"{r['domain']}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
            print(f"{kind} {i}/{len(pages())} {r['domain']} {out['seconds']}s {out['route']}"
                  f"{' ERR ' + '; '.join(out['errors']) if out['errors'] else ''}", flush=True)
    return str(root)


# ---------- report ----------

def _pct(v) -> str:
    return "—" if v is None else f"{100 * v:.0f}%"


def report(root_str: str) -> str:
    from pathlib import Path
    root = Path(root_str)
    meta = json.loads((root / "run.json").read_text())
    refs = {r["domain"]: reference(r) for r in pages()}
    summary, detail = [], []
    for model_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for in_dir in sorted(p for p in model_dir.iterdir() if p.is_dir()):
            rows = []
            for f in sorted(in_dir.glob("*.json")):
                out = json.loads(f.read_text())
                sc = score(refs[f.stem], out)
                rows.append((f.stem, out, sc))
            if not rows:
                continue
            secs = [o["seconds"] for _, o, _ in rows]
            recipe_rows = [(d, o, s) for d, o, s in rows if refs[d]["preconditions"]["single_recipe"]]
            fp = statistics.mean(s["food_precision"] for _, _, s in recipe_rows)
            fr = statistics.mean(s["food_recall"] for _, _, s in recipe_rows)
            qa = [s["qty_acc"] for _, _, s in recipe_rows if s["qty_acc"] is not None]
            ua = [s["unit_acc"] for _, _, s in recipe_rows if s["unit_acc"] is not None]
            allf = [ok for _, _, s in recipe_rows for ok in s["fields"].values()]
            med = statistics.median(secs)
            summary.append(
                f"<tr><td>{html.escape(model_dir.name)}</td><td>{html.escape(in_dir.name)}</td>"
                f"<td>{len(rows)}</td><td>{_pct(fp)}</td><td>{_pct(fr)}</td>"
                f"<td>{_pct(statistics.mean(qa) if qa else None)}</td>"
                f"<td>{_pct(statistics.mean(ua) if ua else None)}</td>"
                f"<td>{_pct(statistics.mean(s['is_raw'] for _, _, s in recipe_rows))}</td>"
                f"<td>{_pct(statistics.mean(s['component_type'] for _, _, s in recipe_rows))}</td>"
                f"<td>{_pct(statistics.mean(allf) if allf else None)}</td>"
                f"<td>{sum(o['route'] == 'clean' for _, o, _ in rows)}</td>"
                f"<td>{med:.0f}</td><td>{statistics.mean(secs):.0f}</td>"
                f"<td>{CORPUS_PAGES * statistics.mean(secs) / 86400:,.0f}</td></tr>")
            items = []
            for d, o, s in rows:
                bits = s["issues"] + ([f"foods missed: {', '.join(s['food_missed'])}"] if s["food_missed"] else []) \
                    + ([f"foods extra: {', '.join(s['food_extra'])}"] if s["food_extra"] else []) \
                    + [f"model error: {e}" for e in o["errors"]]
                if not s["preconditions"]:
                    bits.insert(0, "preconditions differ from reference")
                items.append(f"<details><summary>{html.escape(d)} — {o['seconds']:.0f}s · {o['route']} · "
                             f"{len(bits)} differences</summary><ul>"
                             + "".join(f"<li>{html.escape(b)}</li>" for b in bits) + "</ul></details>")
            detail.append(f"<h3>{html.escape(model_dir.name)} · {html.escape(in_dir.name)}</h3>" + "".join(items))
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Model Trial</title>
<style>:root{{--bg:#fbfaf7;--fg:#1d1d1b;--mut:#6b6a66;--line:#e2dfd8}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1a1a19;--fg:#ecebe8;--mut:#a09e98;--line:#383734}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 -apple-system,system-ui,sans-serif}}
main{{max-width:1200px;margin:0 auto;padding:16px}}table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{border-bottom:1px solid var(--line);padding:5px 6px;text-align:right}}th:nth-child(-n+2),td:nth-child(-n+2){{text-align:left}}
th{{color:var(--mut);font-weight:500}}.wrap{{overflow-x:auto}}details{{margin:4px 0}}summary{{cursor:pointer}}
.meta{{color:var(--mut)}}</style></head><body><main>
<h1>Gate 2 model trial — {html.escape(meta['started'])}</h1>
<p class="meta">Prompt {html.escape(meta['prompt_version'])} · {meta['pages']} development pages (page A) ·
scored against the Gate 1 references; model-suggested reference values not scored.
Days for corpus = {CORPUS_PAGES:,} pages × mean seconds, one stream.</p>
<div class="wrap"><table><tr><th>model</th><th>input</th><th>pages</th><th>food precision</th><th>food recall</th>
<th>qty</th><th>unit</th><th>is_raw</th><th>component</th><th>other fields</th><th>routed clean</th>
<th>median s</th><th>mean s</th><th>days for corpus</th></tr>{''.join(summary)}</table></div>
<h2>Differences per page</h2>{''.join(detail)}</main></body></html>"""
    out = ROOT / "reports" / "phase4" / f"model-trial-{root.name}.html"
    out.write_text(page)
    return str(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model")
    ap.add_argument("--context", type=int, default=183296)
    ap.add_argument("--inputs", default=",".join(INPUTS))
    ap.add_argument("--report", help="rescore an existing run folder")
    args = ap.parse_args(argv)
    root = args.report or run(args.model, args.context, args.inputs.split(","))
    print("report:", report(root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
