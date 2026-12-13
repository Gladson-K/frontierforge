"""Dependency-free local GUI server for FrontierForge.

Serves the static frontend and a small JSON API that runs the seven seeded
CPU demos. It never executes arbitrary code, writes to the repository, or
contacts external services.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from gui.backend.engines import ValidationError, public_engines, run_engine
else:
    from .engines import ValidationError, public_engines, run_engine

from frontierforge import __version__

HERE = Path(__file__).resolve().parents[1]
FRONTEND = HERE / "frontend"
MAX_BODY_BYTES = 64 * 1024
RUN_LOCK = threading.Lock()
STARTED_AT = time.time()

try:
    META = json.loads((HERE / "repo.json").read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError):
    META = {
        "name": "FrontierForge",
        "tagline": "Frontier computation workbench",
        "description": "CPU-only simulation console.",
        "links": {},
    }

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; "
       "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
       "object-src 'none'; base-uri 'none'; form-action 'self'; "
       "frame-ancestors 'none'")


class Handler(BaseHTTPRequestHandler):
    server_version = "FrontierForgeGUI/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        if os.environ.get("GUI_LOG"):
            super().log_message(fmt, *args)

    def _headers(self, status, content_type, length, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        if self.close_connection:
            self.send_header("Connection", "close")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def _json(self, status, payload, extra=None):
        body = json.dumps(payload, indent=2).encode("utf-8")
        self._headers(status, "application/json; charset=utf-8", len(body), extra)
        if self.command != "HEAD":
            self.wfile.write(body)

    def _error(self, status, message, extra=None):
        self._json(status, {"ok": False, "error": message}, extra)

    def _static(self, raw_path):
        rel = unquote(raw_path.lstrip("/")) or "index.html"
        if "\x00" in rel:
            self._error(HTTPStatus.BAD_REQUEST, "invalid path")
            return
        candidate = (FRONTEND / rel).resolve()
        if candidate != FRONTEND and FRONTEND not in candidate.parents:
            self._error(HTTPStatus.FORBIDDEN, "path outside frontend")
            return
        if not candidate.is_file() or candidate.name.startswith("."):
            self._error(HTTPStatus.NOT_FOUND, "file not found")
            return
        try:
            body = candidate.read_bytes()
        except OSError:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "read failed")
            return
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
                "application/javascript", "application/json"):
            content_type += "; charset=utf-8"
        self._headers(HTTPStatus.OK, content_type, len(body))
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        if path == "/api/health":
            self._json(HTTPStatus.OK, {
                "status": "ok",
                "name": META.get("name", "FrontierForge"),
                "version": __version__,
                "engine_count": len(public_engines()),
                "mode": "cpu-simulation",
                "uptime_seconds": round(time.time() - STARTED_AT, 3),
            })
            return
        if path == "/api/meta":
            self._json(HTTPStatus.OK, {**META, "version": __version__,
                                       "engine_count": len(public_engines())})
            return
        if path == "/api/engines":
            self._json(HTTPStatus.OK, {"count": len(public_engines()),
                                       "engines": public_engines()})
            return
        if path == "/api/run":
            self._error(HTTPStatus.METHOD_NOT_ALLOWED, "use POST /api/run",
                        {"Allow": "POST"})
            return
        if path.startswith("/api/"):
            self._error(HTTPStatus.NOT_FOUND, "unknown endpoint")
            return
        self._static(path)

    def do_POST(self):
        parsed = urlsplit(self.path)
        if parsed.path != "/api/run":
            self._error(HTTPStatus.NOT_FOUND, "unknown endpoint")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.close_connection = True
            self._error(HTTPStatus.BAD_REQUEST, "invalid Content-Length")
            return
        if length <= 0:
            self._error(HTTPStatus.BAD_REQUEST, "request body required")
            return
        if length > MAX_BODY_BYTES:
            self.close_connection = True
            self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        f"body exceeds {MAX_BODY_BYTES} bytes")
            return
        raw = self.rfile.read(length)
        content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if content_type != "application/json":
            self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                        "Content-Type must be application/json")
            return
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._error(HTTPStatus.BAD_REQUEST, "body must be valid UTF-8 JSON")
            return
        if not isinstance(payload, dict):
            self._error(HTTPStatus.BAD_REQUEST, "body must be a JSON object")
            return
        engine = payload.get("engine")
        params = payload.get("params", {})
        started = time.perf_counter()
        try:
            with RUN_LOCK:
                bundle = run_engine(engine, params)
        except ValidationError as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
            return
        except Exception:  # pragma: no cover - defensive, never leak internals
            if os.environ.get("GUI_LOG"):
                import traceback
                traceback.print_exc()
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "engine run failed")
            return
        bundle["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
        bundle["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self._json(HTTPStatus.OK, bundle)

    def do_OPTIONS(self):
        self._error(HTTPStatus.METHOD_NOT_ALLOWED, "method not allowed",
                    {"Allow": "GET, HEAD, POST"})


def make_server(host="127.0.0.1", port=0):
    server = ThreadingHTTPServer((host, int(port)), Handler)
    server.daemon_threads = True
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description="FrontierForge local GUI")
    parser.add_argument("--host", default=os.environ.get("GUI_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("GUI_PORT", "18112")))
    args = parser.parse_args(argv)
    server = make_server(args.host, args.port)
    host, port = server.server_address[:2]
    print(f"FrontierForge GUI on http://{host}:{port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping GUI", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
