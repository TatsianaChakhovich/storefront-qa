"""Run the store locally: the real Lambda handler behind a tiny HTTP server.

    python app/local_server.py            # http://localhost:8000
    PORT=9000 python app/local_server.py
    HOST=0.0.0.0 python app/local_server.py   # inside a container

The API runs in-memory (no AWS needed), so CI can run the full API and UI
test suites before anything is deployed.
"""

from __future__ import annotations

import base64
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from store.handler import handler  # noqa: E402

FRONTEND = ROOT / "frontend"


class LocalRequestHandler(BaseHTTPRequestHandler):
    def _serve_api(self, method: str) -> None:
        url = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        event = {
            "rawPath": url.path,
            "rawQueryString": url.query,
            "requestContext": {"http": {"method": method, "path": url.path}},
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": base64.b64encode(raw).decode() if raw else None,
            "isBase64Encoded": bool(raw),
        }
        result = handler(event, None)
        body = result["body"].encode()
        self.send_response(result["statusCode"])
        for key, value in result["headers"].items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self) -> None:
        path = urlsplit(self.path).path
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        file = (FRONTEND / relative).resolve()
        if FRONTEND not in file.parents or not file.is_file():
            self.send_error(404)
            return
        data = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _route(self, method: str) -> None:
        if self.path.startswith("/api/") or method != "GET":
            self._serve_api(method)
        else:
            self._serve_static()

    def do_GET(self):  # noqa: N802
        self._route("GET")

    def do_PUT(self):  # noqa: N802
        self._route("PUT")

    def do_POST(self):  # noqa: N802
        self._route("POST")

    def do_DELETE(self):  # noqa: N802
        self._route("DELETE")

    def do_PATCH(self):  # noqa: N802
        self._route("PATCH")

    def do_OPTIONS(self):  # noqa: N802
        self._serve_api("OPTIONS")

    def log_message(self, fmt, *args):  # keep test output readable
        if os.environ.get("VERBOSE"):
            super().log_message(fmt, *args)


class LocalServer(ThreadingHTTPServer):
    # The default lets only 5 connections wait. A load test with 200 users showed
    # some being dropped ("connection reset") and others waiting 1-2 seconds.
    request_queue_size = 128


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    # 127.0.0.1 by default; containers set HOST=0.0.0.0 so other pods can reach it.
    host = os.environ.get("HOST", "127.0.0.1")
    server = LocalServer((host, port), LocalRequestHandler)
    print(f"Storefront running at http://localhost:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
