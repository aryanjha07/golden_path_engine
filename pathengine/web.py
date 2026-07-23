from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .service import PlatformEngine


STATIC = Path(__file__).with_name("static")


class DashboardHandler(BaseHTTPRequestHandler):
    engine: PlatformEngine

    def log_message(self, format: str, *args: object) -> None:
        print(f"dashboard: {format % args}")

    def _json(self, value: Any, status: int = 200) -> None:
        body = json.dumps(value, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, filename: str, content_type: str) -> None:
        path = STATIC / filename
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
        self.end_headers()
        self.wfile.write(body)

    def _static_head(self, filename: str, content_type: str) -> None:
        path = STATIC / filename
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
        self.end_headers()

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 32_000:
            raise ValueError("request body is too large")
        raw = self.rfile.read(length)
        value = json.loads(raw or b"{}")
        if not isinstance(value, dict):
            raise ValueError("request body must be an object")
        return value

    def do_GET(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        if route == "/":
            return self._static("index.html", "text/html; charset=utf-8")
        if route == "/app.js":
            return self._static("app.js", "text/javascript; charset=utf-8")
        if route == "/styles.css":
            return self._static("styles.css", "text/css; charset=utf-8")
        if route == "/api/catalog":
            return self._json(self.engine.catalog.list())
        if route == "/api/plans":
            return self._json(
                [{k: v for k, v in item.to_dict().items() if k != "manifest"} for item in self.engine.store.list_plans()]
            )
        if route == "/api/deployments":
            return self._json([item.to_dict() for item in self.engine.store.list_deployments()])
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_HEAD(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        assets = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
        }
        if route in assets:
            filename, content_type = assets[route]
            return self._static_head(filename, content_type)
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        try:
            body = self._body()
            if route == "/api/parse":
                result = self.engine.parse(
                    str(body.get("prompt", "")),
                    provider=str(body.get("provider", "auto")),
                    name=body.get("name"),
                )
                return self._json(result.to_dict())
            if route == "/api/plan":
                plan = self.engine.plan(
                    str(body.get("prompt", "")),
                    provider=str(body.get("provider", "auto")),
                    name=body.get("name"),
                )
                data = plan.to_dict()
                data.pop("manifest", None)
                return self._json(data, HTTPStatus.CREATED)
            if route == "/api/apply":
                if body.get("mode", "simulate") != "simulate":
                    raise ValueError("the dashboard only permits simulation; use the CLI for Kubernetes apply")
                deployment = self.engine.apply(
                    str(body.get("plan_id", "")), mode="simulate", approved=body.get("approved") is True
                )
                return self._json(deployment.to_dict(), HTTPStatus.CREATED)
            self.send_error(HTTPStatus.NOT_FOUND)
        except (KeyError, ValueError, RuntimeError, PermissionError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)


def serve(engine: PlatformEngine, *, host: str = "127.0.0.1", port: int = 8787) -> None:
    handler = type("BoundDashboardHandler", (DashboardHandler,), {"engine": engine})
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Golden Path Engine dashboard: http://{host}:{port}")
    print("Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
