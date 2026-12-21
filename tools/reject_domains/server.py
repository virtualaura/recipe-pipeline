"""Local page for rejecting non-recipe domains (PO 29-SEP). Serves index.html and a small JSON API
over `common.reject_domains`. Binds to 127.0.0.1 only.

  ./venv/bin/python -m tools.reject_domains.server      # then open http://127.0.0.1:8765
"""
from __future__ import annotations

import csv
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from common import reject_domains as rd
from common.config import ROOT, load

PAGE = Path(__file__).with_name("index.html")
PORT = 8765
PING_TIMEOUT_S = 90  # a hidden tab can be throttled to about one ping a minute
BYE_GRACE_S = 10     # after the page says it is closing; a reload pings again and cancels this
DEADLINE = [0.0]     # time.monotonic() value after which the watchdog stops the server


def cloud_backend():
    from crawl.a7_upload import GCSBackend
    cfg = load()
    return GCSBackend(cfg["gcs"]["bucket"], str(ROOT / cfg["gcs"]["key_file"]))


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body) if ctype == "application/json" else body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/ping":
                DEADLINE[0] = time.monotonic() + PING_TIMEOUT_S
                return self._send(200, {"ok": True})
            if u.path == "/api/list":
                return self._send(200, rd.read_list())
            if u.path == "/api/urls":
                rows = ([{**r, "kind": "not a recipe"} for r in rd.read_urls()]
                        + [{**r, "kind": "listing"} for r in rd.read_urls(rd.LISTING_LIST)])
                return self._send(200, sorted(rows, key=lambda r: r["marked_at"], reverse=True))
            if u.path == "/api/preview":
                pv = rd.preview(q["domain"])
                return self._send(200, {**pv, "urls": pv["urls"][:200], "url_count": len(pv["urls"])})
            if u.path == "/api/urls.csv":
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["url"])
                w.writerows([x] for x in rd.preview(q["domain"])["urls"])
                return self._send(200, buf.getvalue(), "text/csv; charset=utf-8")
            return self._send(404, {"error": "not found"})
        except Exception as exc:
            return self._send(500, {"error": str(exc)})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path == "/api/bye":
                DEADLINE[0] = min(DEADLINE[0], time.monotonic() + BYE_GRACE_S)
                return self._send(200, {"ok": True})
            if self.path == "/api/add":
                return self._send(200, rd.add(body["domain"], body.get("reason", "")))
            if self.path == "/api/mark_url":
                marks = {"not-recipe": rd.mark_url, "listing": rd.mark_listing_url}
                if body.get("kind") not in marks:
                    return self._send(400, {"error": "kind must be 'not-recipe' or 'listing'"})
                mark = marks[body["kind"]]
                return self._send(200, [mark(x, body.get("reason", "")) for x in body["urls"] if x.strip()])
            if self.path == "/api/remove":
                return self._send(200, {"removed": rd.remove_pending(body["domain"])})
            if self.path == "/api/apply":
                backend = cloud_backend() if body.get("delete_cloud") else None
                out = [rd.apply(d, next((r["reason"] for r in rd.read_list() if r["domain"] == d), ""),
                                delete_mirror=bool(body.get("delete_mirror")), cloud_backend=backend)
                       for d in body["domains"]]
                return self._send(200, out)
            return self._send(404, {"error": "not found"})
        except Exception as exc:
            return self._send(500, {"error": str(exc)})

    def log_message(self, *args):
        pass


def watchdog(server: ThreadingHTTPServer) -> None:
    """Stop the server when the page is gone (PO 6-DEC): no ping for PING_TIMEOUT_S, or BYE_GRACE_S after /api/bye."""
    while True:
        time.sleep(1)
        if time.monotonic() > DEADLINE[0]:
            print("Reject domains: page closed, server stopped.", flush=True)
            server.shutdown()
            return


def main() -> None:
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as exc:
        raise SystemExit(f"Port {PORT} is in use ({exc}). Another reject-domains server is probably still running: "
                         f"open http://127.0.0.1:{PORT}, or stop it with: lsof -nP -iTCP:{PORT} -sTCP:LISTEN")
    print(f"Reject domains: http://127.0.0.1:{PORT} (stops itself when the page is closed)", flush=True)
    DEADLINE[0] = time.monotonic() + PING_TIMEOUT_S
    threading.Thread(target=watchdog, args=(server,), daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
