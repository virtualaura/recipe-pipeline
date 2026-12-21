"""Catalogue cycle: pushable list → `state/phase5.db` → Supabase, without a person naming domains (B63, B67).

`RECIPE-PIPELINE-FLOW-22OCT2026.md` §8; `CONSOLIDATION-SB-PUSH-phase5-SSOT.md` D.4.

One cycle, in order (B71, `RECIPE-PIPELINE-FLOW-22OCT2026.md` §12.3): the ledger repair (`push_supabase.repair_ledger`),
one push batch of up to `--limit` recipes already ready, then `loader.load_urls` on up to `--load-limit` new URLs
(`urls_to_load`), then up to `--load-limit` held recipes read again (`urls_to_reread`) when a file in `watched()` is
newer than `reports/phase5/reread-watermark.json`. A line before any push or load names both counts. When the
push sets `stop`, neither load runs. `--no-load` skips both loads. It does not start capture or template sessions and does not change foods or line rules. Each
cycle appends one JSON line to `reports/phase5/catalogue-loop.log`.

Launchd runs it, outside this chat, via `tools/catalogue-loop-launch.sh`. A deliberate stop exits 0 so that job stays stopped. A crash exits non-zero and the job starts again. Credentials as `push_supabase.connection`, from `secrets/catalogue-loop.env`.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import sqlite3
import sys
import time

from phase5 import loader, push_loop, push_supabase
from phase5.common import ROOT, recipes_db
from phase5.loader import OUT, PUSHABLE

csv.field_size_limit(sys.maxsize)

LOG = ROOT / "reports/phase5/catalogue-loop.log"
WATERMARK = ROOT / "reports/phase5/reread-watermark.json"


def seen_urls(db) -> set[str]:
    """URLs the loader has already handled: rows in `recipes`, the CSV URL of a row stored under its B25 kept URL
    (`recipe_processing.url_origin.stored_url`), and `load_skip`."""
    tables = {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    out = set()
    if "recipes" in tables:
        out |= {u for (u,) in db.execute("SELECT url FROM recipes")}
    if "recipe_processing" in tables:
        out |= {u for (u,) in db.execute(
            "SELECT json_extract(url_origin, '$.stored_url') FROM recipe_processing "
            "WHERE json_extract(url_origin, '$.stored_url') IS NOT NULL")}
    if "load_skip" in tables:
        out |= {u for (u,) in db.execute("SELECT url FROM load_skip")}
    return out


def urls_to_load(limit: int, csv_path=None, db_path=None) -> list[str]:
    """B71: `pushable=1` URLs in CSV order, cut to `limit`, where neither the URL nor its B25 `keep_url`
    (`loader.variants`) is in `seen_urls`. Read-only."""
    path = db_path or OUT
    seen = seen_urls(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) if path.exists() else set()
    var, out = loader.variants(), []
    for r in csv.DictReader(open(csv_path or PUSHABLE, newline="")):
        if len(out) >= limit:
            break
        keep = var.get(r["url"], (None, None))[1]
        if r["pushable"] == "1" and r["url"] not in seen and not (keep and keep in seen):
            out.append(r["url"])
    return out


def urls_to_reread(target: str, since: float, limit: int, db_path=None) -> tuple[list[str], int]:
    """B71: (CSV URLs cut to `limit`, how many in all) of the recipes `push_supabase.ready` holds — unread lines, an
    empty ingredient list, or the non-Latin strip; never a recipe held only because Stage 7 left a line unapproved
    (`NOT_APPROVED`: reading it again would overwrite its Stage 7 ingredient JSON) — last read before `since` (epoch seconds). The CSV URL is
    `url_origin.stored_url` when set, else `recipes.url`. Read-only."""
    db = sqlite3.connect(f"file:{db_path or OUT}?mode=ro", uri=True)
    _, held = push_supabase.ready(db, target)
    held_urls = [h[1] for h in held if h[4] != push_supabase.NOT_APPROVED]
    rows = {u: (stored, at) for u, stored, at in db.execute(
        "SELECT r.url, json_extract(p.url_origin, '$.stored_url'), p.processed_at "
        "FROM recipes r JOIN recipe_processing p ON p.recipe_id = r.id")}
    out = []
    for u in held_urls:
        stored, at = rows[u]
        if at and datetime.datetime.fromisoformat(at).timestamp() >= since:
            continue
        out.append(stored or u)
    return out[:limit], len(out)


def watched() -> list:
    """Files whose change can turn a held recipe ready (§12.3.3): `is_heading`, `extract`, line rules, approved
    foods, `phrase_memory`."""
    return [ROOT / "phase5/loader.py", ROOT / "phase5/ingredient_lines.py", ROOT / "phase5/line_rules.py",
            recipes_db(), ROOT / "state/phase4.db"]


def mtimes() -> dict[str, float]:
    return {str(p): p.stat().st_mtime for p in watched() if p.exists()}


def reread(target: str, limit: int) -> dict:
    """B71 watermark. No file: write the current mtimes and read nothing again. A watched file newer than its stored
    mtime: `load_urls` on up to `limit` of `urls_to_reread`; the watermark moves only when that list is done."""
    now = mtimes()
    if not WATERMARK.exists():
        WATERMARK.parent.mkdir(parents=True, exist_ok=True)
        WATERMARK.write_text(json.dumps(now, indent=1))
        return {"urls": 0, "watermark": "written"}
    old = json.loads(WATERMARK.read_text())
    newer = [m for k, m in now.items() if m > old.get(k, 0)]
    if not newer:
        return {"urls": 0}
    batch, total = urls_to_reread(target, max(newer), limit)
    if batch:
        loader.load_urls(batch)
    res = {"urls": len(batch), "waiting": total, "watermark": "kept"}
    if total <= limit:
        WATERMARK.write_text(json.dumps(now, indent=1))
        res["watermark"] = "updated"
    return res


def cycle(limit: int, url_env: str, load: bool = True, load_limit: int = 500) -> dict:
    """B67, B71: one cycle. Returns what ran; `stop` is set when the loop must end."""
    target = push_supabase.target_of(push_supabase.connection(url_env)[0])
    res = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "load": load}
    res["ledger_repaired"] = push_supabase.repair_ledger(target)
    res["ready"] = push_loop.waiting_count(target)
    todo = urls_to_load(load_limit) if load else []
    res["to_load"] = len(todo)
    print(f"catalogue_loop: pass start — {res['ready']} ready to push (limit {limit}), "
          f"{len(todo)} new URLs to load (limit {load_limit})", flush=True)
    res["stop"] = None
    if res["ready"]:
        try:
            out, summary = push_supabase.main(limit, push_supabase.every_domain(), url_env)
        except push_supabase.PsqlFailed as e:
            res["stop"] = f"catalogue_loop: stop — {e}"
        else:
            res["push"] = {"report": out.name, "outcomes": summary.get("outcomes")}
            res["stop"] = push_loop.after_batch(summary)
    if todo and not res["stop"]:
        res["loaded"] = loader.load_urls(todo)
    if load and not res["stop"]:
        res["reread"] = reread(target, load_limit)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(res, default=dict) + "\n")
    print(json.dumps(res, default=dict), flush=True)
    return res


def main(limit: int, url_env: str, load: bool, once: bool, sleep_s: int, load_limit: int = 500) -> None:
    while True:
        res = cycle(limit, url_env, load, load_limit)
        if res["stop"]:
            print(res["stop"], file=sys.stderr, flush=True)
            raise SystemExit(0)
        if once:
            return
        time.sleep(sleep_s)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--limit", type=int, default=20000, help="recipes per push batch (default 20000)")
    a.add_argument("--url-env", default="SUPABASE_DB_URL")
    a.add_argument("--load-limit", type=int, default=500, help="new URLs, and held recipes read again, per cycle "
                                                               "(default 500)")
    a.add_argument("--no-load", action="store_true", help="skip both load steps")
    a.add_argument("--once", action="store_true", help="one cycle, then exit")
    a.add_argument("--sleep", type=int, default=60, help="seconds between cycles (default 60)")
    x = a.parse_args()
    main(x.limit, x.url_env, not x.no_load, x.once, x.sleep, x.load_limit)
