"""A7 upload for the new pipeline: staged pages of state/crawl-new.db to GCS new/<domain>/<url_hash>.html.gz, copy kept in
mirror/new/ (cc-fetch-backlog-SSOT-06OCT2026.md, step plan: "crawl/a7_upload.py (raw_prefix="new")").

crawl/a7_upload.py takes raw_prefix from config.yaml ("raw"); crawl/ is called, never changed (fetch/fetch-methods.md).
This builds the same Uploader with raw_prefix "new". Only crawl-new.db rows with status 'fetched' are uploaded.

    ./venv/bin/python -m fetch.upload_new              # drain until no fetched row is left
    ./venv/bin/python -m fetch.upload_new --interval 60   # keep draining while a6 fetches
"""
import argparse
import time

from common import db
from common.config import ROOT, load as load_config
from crawl.a7_upload import GCSBackend, Uploader, _close_backend, _tick, mirror_root, validate_mirror_root

DB = ROOT / 'state/crawl-new.db'


def build(conn):
    cfg = load_config()
    gcs, workers = cfg['gcs'], cfg['staging'].get('upload_workers', 10)
    backend = GCSBackend(gcs['bucket'], str(ROOT / gcs['key_file']), max_clients=workers)
    return Uploader(conn, ROOT / cfg['paths']['staging_dir'], backend, raw_prefix='new',
                    snapshot_prefix=gcs['state_snapshot_prefix'], cap_gb=cfg['staging']['cap_gb'],
                    batch_files=cfg['staging']['upload_batch_files'], upload_workers=workers, mirror=mirror_root(cfg))


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--interval', type=int, default=0, help='seconds between drains; 0 = stop when nothing is left')
    a = a.parse_args()
    reason = validate_mirror_root(load_config())
    if reason:
        raise SystemExit(f'upload_new: refusing to start: {reason}')
    conn = db.init_crawl(str(DB))
    up = build(conn)
    locked = 0
    try:
        while True:
            s = _tick(up)
            if s.get('locked'):                      # H-28: retry instead of exiting on a locked DB
                locked += 1
                if not a.interval and locked >= 30:
                    raise SystemExit('upload_new: crawl-new.db locked on 30 tries; rerun to continue')
                time.sleep(a.interval or 10)
                continue
            locked = 0
            if not s['uploaded'] and not s['failed']:
                if not a.interval:
                    break
                time.sleep(a.interval)
    finally:
        _close_backend(up.backend)
        conn.close()


if __name__ == '__main__':
    main()
