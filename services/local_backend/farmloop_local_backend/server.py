"""Stdlib HTTP server implementing the local Supabase-compatible API.

Routes:

* ``GET  /health``                         readiness JSON (``{"ok": true}``)
* ``/auth/v1/...``                         local GoTrue subset (see auth.py)
* ``GET  /rest/v1/{table}``                PostgREST SELECT (see postgrest.py)
* ``POST /rest/v1/rpc/{fn}``               the four H0 RPCs
* ``/realtime/v1/...``                     HTTP 426 (no WebSocket; app polls)
* everything else                          static files + SPA fallback when
                                           ``static_dir`` is configured

Every response carries permissive CORS headers; ``OPTIONS`` returns 204.
Access logs contain only method, path (no query string), status and duration;
request headers, bodies, passwords and tokens are never logged.
"""

from __future__ import annotations

import json
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, parse_qsl, unquote, urlsplit

from . import __version__
from .auth import AuthError, AuthService
from .db import Database
from .postgrest import (
    ALLOWED_TABLES,
    PostgrestError,
    call_rpc,
    select_table,
)
from .serialize import to_jsonable

MAX_BODY_BYTES = 1_000_000

CORS_ALLOW_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD"
CORS_ALLOW_HEADERS = (
    "apikey, authorization, content-type, accept, accept-profile, "
    "content-profile, prefer, x-client-info, range, x-upsert, "
    "x-supabase-api-version, x-retry-count, cache-control, pragma"
)
CORS_EXPOSE_HEADERS = "content-range, content-profile, preference-applied"

MIME_TYPES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".wasm": "application/wasm",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".bin": "application/octet-stream",
}

_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]+")


@dataclass(frozen=True)
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 54321
    dsn: str = "postgresql://postgres@127.0.0.1:55432/farmloop_demo"
    static_dir: str | None = None
    jwt_secret: str = ""


class LocalBackend:
    """Shared state for the HTTP handler (database, auth, static root)."""

    def __init__(self, config: ServerConfig) -> None:
        if not config.jwt_secret:
            raise ValueError("ServerConfig.jwt_secret is required")
        if not config.dsn:
            raise ValueError("ServerConfig.dsn is required")
        self.config = config
        self.db = Database(config.dsn)
        self.auth = AuthService(self.db, config.jwt_secret)
        self.static_root: Path | None = None
        if config.static_dir:
            candidate = Path(config.static_dir).expanduser().resolve()
            if candidate.is_dir():
                self.static_root = candidate


class _BadBody(Exception):
    pass


class _Handler(BaseHTTPRequestHandler):
    server_version = f"FarmLoopLocalBackend/{__version__}"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    backend: LocalBackend  # set on the generated subclass

    # -- logging ----------------------------------------------------------

    @staticmethod
    def _clean_log(value: Any, limit: int = 300) -> str:
        return _CTRL_RE.sub(" ", str(value))[:limit]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Suppress BaseHTTPRequestHandler's default stderr line (it includes
        # the query string); _access_log emits the compact safe line instead.
        return

    def _access_log(
        self, method: str, path: str, status: int, elapsed: float
    ) -> None:
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        sys.stderr.write(
            f"[{stamp}] {method} {self._clean_log(path)} -> {status} "
            f"({elapsed * 1000:.0f}ms)\n"
        )
        sys.stderr.flush()

    # -- HTTP method entry points ----------------------------------------

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._dispatch("OPTIONS")

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("HEAD")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_PUT(self) -> None:  # noqa: N802
        self._dispatch("PUT")

    def do_PATCH(self) -> None:  # noqa: N802
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")

    # -- response helpers ------------------------------------------------

    def _cors_header_pairs(self) -> list[tuple[str, str]]:
        origin = self.headers.get("Origin") if self.headers else None
        return [
            ("Access-Control-Allow-Origin", origin if origin else "*"),
            ("Vary", "Origin"),
            ("Access-Control-Allow-Methods", CORS_ALLOW_METHODS),
            ("Access-Control-Allow-Headers", CORS_ALLOW_HEADERS),
            ("Access-Control-Expose-Headers", CORS_EXPOSE_HEADERS),
            ("Access-Control-Max-Age", "86400"),
        ]

    def _begin_response(
        self, status: int, extra_headers: dict[str, str] | None = None
    ) -> None:
        self._response_started = True
        self.send_response(status)
        for key, value in self._cors_header_pairs():
            self.send_header(key, value)
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> int:
        self._begin_response(status, extra_headers)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body and self.command != "HEAD" and status not in (204, 304):
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
        return status

    def _send_json(
        self,
        status: int,
        payload: Any,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> int:
        body = json.dumps(
            to_jsonable(payload), ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        return self._send_bytes(
            status, body, "application/json; charset=utf-8", extra_headers
        )

    def _send_empty(
        self, status: int, *, extra_headers: dict[str, str] | None = None
    ) -> int:
        self._begin_response(status, extra_headers)
        # 204 responses carry no body and need no Content-Length; for other
        # empty statuses Content-Length: 0 keeps keep-alive framing valid.
        if status not in (204, 304):
            self.send_header("Content-Length", "0")
        self.end_headers()
        return status

    def _not_found_json(self) -> int:
        return self._send_json(
            404,
            {
                "code": "PGRST404",
                "message": "Not found",
                "details": None,
                "hint": None,
            },
        )

    # -- request parsing helpers ----------------------------------------

    def _bearer_token(self) -> str | None:
        header = self.headers.get("Authorization")
        if not header:
            return None
        parts = header.strip().split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return None
        token = parts[1].strip()
        return token or None

    def _require_rest_user(self) -> str:
        token = self._bearer_token()
        if not token:
            raise PostgrestError(
                401,
                "JWT invalid",
                code="PGRST301",
                details="Missing or malformed Authorization bearer token",
            )
        try:
            return self.backend.auth.resolve_user_id(token)
        except AuthError as exc:
            if exc.status == 401:
                raise PostgrestError(
                    401,
                    "JWT invalid",
                    code="PGRST301",
                    details="The JWT is invalid or expired",
                ) from None
            raise

    def _read_json_body(self, *, allow_empty: bool = True) -> Any:
        transfer_encoding = (
            self.headers.get("Transfer-Encoding", "") or ""
        ).strip().lower()
        if transfer_encoding and transfer_encoding != "identity":
            raise _BadBody("Chunked request bodies are not supported")
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raw = b""
        else:
            try:
                length = int(raw_length)
            except (TypeError, ValueError):
                raise _BadBody("Invalid Content-Length header") from None
            if length < 0:
                raise _BadBody("Invalid Content-Length header")
            if length > MAX_BODY_BYTES:
                raise _BadBody("Request body too large")
            raw = self.rfile.read(length) if length else b""
            if len(raw) < length:
                raise _BadBody("Incomplete request body")
        if not raw.strip():
            if allow_empty:
                return {}
            raise _BadBody("Request body is required")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise _BadBody("Request body is not valid JSON") from None

    # -- dispatch --------------------------------------------------------

    def _dispatch(self, method: str) -> None:
        started = time.monotonic()
        parsed = urlsplit(self.path)
        path = parsed.path or "/"
        status = 0
        self._response_started = False
        try:
            try:
                status = self._route(method, path, parsed.query)
            except PostgrestError as err:
                status = self._send_json(err.status, err.to_dict())
            except AuthError as err:
                status = self._send_json(err.status, err.to_dict())
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            status = status or 499
        except Exception as exc:  # never expose internals to the client
            stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
            sys.stderr.write(
                f"[{stamp}] internal error on {method} {self._clean_log(path)}: "
                f"{type(exc).__name__}: {self._clean_log(exc)}\n"
            )
            sys.stderr.flush()
            if not self._response_started:
                try:
                    status = self._send_json(
                        500,
                        {
                            "code": "PGRST000",
                            "message": "Internal server error",
                            "details": None,
                            "hint": None,
                        },
                    )
                except Exception:
                    status = 500
            else:
                self.close_connection = True
                status = status or 500
        finally:
            self._access_log(method, path, status, time.monotonic() - started)

    def _route(self, method: str, path: str, query: str) -> int:
        if method == "OPTIONS":
            return self._send_empty(204)
        if path == "/health" and method in ("GET", "HEAD"):
            return self._handle_health()
        if path.startswith("/realtime/v1"):
            return self._handle_realtime()
        if path.startswith("/rest/v1"):
            return self._route_rest(method, path, query)
        if path.startswith("/auth/v1"):
            return self._route_auth(method, path, query)
        if method in ("GET", "HEAD"):
            return self._serve_static(path)
        return self._not_found_json()

    # -- health -----------------------------------------------------------

    def _handle_health(self) -> int:
        try:
            ok = self.backend.db.ping()
        except Exception:
            ok = False
        if ok:
            return self._send_json(200, {"ok": True, "db": True})
        return self._send_json(503, {"ok": False, "db": False})

    # -- realtime (intentionally unsupported) ----------------------------

    def _handle_realtime(self) -> int:
        # The Flutter realtime client fails the WebSocket handshake and falls
        # back to 3-second polling. Respond immediately with HTTP 426 so the
        # failure is fast and unambiguous.
        self.close_connection = True
        return self._send_json(
            426,
            {
                "code": "REALTIME_DISABLED",
                "message": (
                    "Realtime WebSocket is not provided by the local backend; "
                    "the app falls back to polling."
                ),
                "details": None,
                "hint": None,
            },
            extra_headers={"Connection": "close"},
        )

    # -- REST / PostgREST -------------------------------------------------

    def _route_rest(self, method: str, path: str, query: str) -> int:
        rest = path[len("/rest/v1") :]
        if not rest.startswith("/"):
            return self._send_json(
                404,
                {
                    "code": "PGRST205",
                    "message": "Table not found",
                    "details": None,
                    "hint": None,
                },
            )
        segments = [part for part in rest.strip("/").split("/") if part]

        if method in ("GET", "HEAD"):
            if len(segments) == 1 and segments[0] != "rpc":
                user_id = self._require_rest_user()
                pairs = parse_qsl(query, keep_blank_values=True)
                rows = select_table(
                    self.backend.db, user_id, segments[0], pairs
                )
                return self._send_json(200, rows)
            if len(segments) == 2 and segments[0] == "rpc":
                return self._send_json(
                    405,
                    {
                        "code": "PGRST105",
                        "message": "RPC functions require POST",
                        "details": None,
                        "hint": None,
                    },
                )
            return self._send_json(
                404,
                {
                    "code": "PGRST205",
                    "message": "Table not found",
                    "details": None,
                    "hint": None,
                },
            )

        if method == "POST":
            if len(segments) == 2 and segments[0] == "rpc":
                user_id = self._require_rest_user()
                try:
                    payload = self._read_json_body(allow_empty=True)
                except _BadBody as exc:
                    raise PostgrestError(
                        400, str(exc), code="PGRST102"
                    ) from None
                result = call_rpc(
                    self.backend.db, user_id, segments[1], payload
                )
                return self._send_json(200, result)
            if len(segments) == 1 and segments[0] in ALLOWED_TABLES:
                return self._send_json(
                    405,
                    {
                        "code": "PGRST105",
                        "message": (
                            "Direct table writes are not allowed; use an RPC"
                        ),
                        "details": None,
                        "hint": None,
                    },
                )
            if len(segments) == 1:
                return self._send_json(
                    404,
                    {
                        "code": "PGRST205",
                        "message": "Table not found",
                        "details": None,
                        "hint": None,
                    },
                )
            return self._send_json(
                405,
                {
                    "code": "PGRST105",
                    "message": "Method not allowed",
                    "details": None,
                    "hint": None,
                },
            )

        # PUT / PATCH / DELETE (and any other write method)
        if len(segments) == 1 and segments[0] in ALLOWED_TABLES:
            return self._send_json(
                405,
                {
                    "code": "PGRST105",
                    "message": "Direct table writes are not allowed; use an RPC",
                    "details": None,
                    "hint": None,
                },
            )
        if len(segments) == 1:
            return self._send_json(
                404,
                {
                    "code": "PGRST205",
                    "message": "Table not found",
                    "details": None,
                    "hint": None,
                },
            )
        return self._send_json(
            405,
            {
                "code": "PGRST105",
                "message": "Method not allowed",
                "details": None,
                "hint": None,
            },
        )

    # -- Auth (GoTrue subset) ---------------------------------------------

    def _route_auth(self, method: str, path: str, query: str) -> int:
        sub = path[len("/auth/v1") :].strip("/")
        auth = self.backend.auth

        if method == "POST" and sub == "token":
            grants = parse_qs(query, keep_blank_values=True).get(
                "grant_type", [""]
            )
            grant_type = grants[0] if grants else ""
            try:
                body = self._read_json_body(allow_empty=True)
            except _BadBody as exc:
                raise AuthError(400, "validation_failed", str(exc)) from None
            if grant_type == "password":
                session = auth.sign_in_with_password(body)
            elif grant_type == "refresh_token":
                session = auth.refresh_access_token(body)
            elif not grant_type:
                raise AuthError(
                    400, "validation_failed", "grant_type is required"
                )
            else:
                raise AuthError(
                    400,
                    "unsupported_grant_type",
                    f"Unsupported grant type: {grant_type[:40]}",
                )
            return self._send_json(200, session)

        if method == "GET" and sub == "user":
            token = self._bearer_token()
            if not token:
                raise AuthError(401, "bad_jwt", "JWT invalid")
            return self._send_json(200, auth.get_user(token))

        if method == "POST" and sub == "logout":
            auth.logout(self._bearer_token())
            return self._send_empty(204)

        if method == "GET" and sub == "health":
            return self._send_json(200, {"ok": True})

        return self._send_json(
            404, {"code": 404, "error_code": "not_found", "msg": "Not found"}
        )

    # -- static files / SPA fallback --------------------------------------

    def _serve_static(self, path: str) -> int:
        root = self.backend.static_root
        if root is None:
            return self._not_found_json()
        decoded = unquote(path)
        if "\x00" in decoded:
            return self._not_found_json()
        relative = decoded.replace("\\", "/").lstrip("/")
        parts: list[str] = []
        for segment in relative.split("/"):
            if segment in ("", "."):
                continue
            if segment == ".." or ":" in segment:
                return self._not_found_json()
            parts.append(segment)
        try:
            candidate = root.joinpath(*parts).resolve() if parts else root
            inside = candidate == root or candidate.is_relative_to(root)
        except (OSError, ValueError):
            inside = False
            candidate = root
        if not inside:
            return self._not_found_json()

        if candidate.is_dir():
            index_candidate = candidate / "index.html"
            if index_candidate.is_file():
                return self._serve_file(index_candidate)
        elif candidate.is_file():
            return self._serve_file(candidate)

        # SPA fallback: unknown non-API paths get index.html.
        index_file = root / "index.html"
        if index_file.is_file():
            return self._serve_file(index_file)
        return self._not_found_json()

    def _serve_file(self, file_path: Path) -> int:
        suffix = file_path.suffix.lower()
        content_type = MIME_TYPES.get(suffix, "application/octet-stream")
        try:
            stat = file_path.stat()
        except OSError:
            return self._not_found_json()
        if (
            file_path.name == "index.html"
            or suffix == ".html"
            or file_path.name
            in ("flutter_service_worker.js", "flutter_bootstrap.js", "manifest.json")
        ):
            cache_control = "no-cache"
        else:
            cache_control = "public, max-age=3600"

        self._begin_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(stat.st_size))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            try:
                with file_path.open("rb") as handle:
                    while True:
                        chunk = handle.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
        return 200


class BackendHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    backend: LocalBackend


def make_handler(backend: LocalBackend) -> type[_Handler]:
    handler_cls = type(
        "LocalBackendHandler", (_Handler,), {"backend": backend}
    )
    return handler_cls


def create_server(config: ServerConfig) -> BackendHTTPServer:
    """Create a ready-to-serve :class:`BackendHTTPServer` (bind + listen)."""
    backend = LocalBackend(config)
    handler_cls = make_handler(backend)
    server = BackendHTTPServer((config.host, config.port), handler_cls)
    server.backend = backend
    return server
