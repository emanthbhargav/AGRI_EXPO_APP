"""Optional localhost HTTP control API for the Farm Loop H0 simulator.

Binds to 127.0.0.1 only. Endpoints:

* ``GET /status``            current full state snapshot + raw scenario status
* ``POST /scenario/<name>``  trigger a scenario toggle (see ``SCENARIOS``)

The API is a convenience for local demos/tests; MQTT remains the contract surface.
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import unquote, urlparse

from .engine import SimulatorEngine, iso_z

log = logging.getLogger("farmloop.simulator.control")

BIND_HOST = "127.0.0.1"

# name -> engine method
SCENARIOS: dict[str, str] = {
    "low-rain": "toggle_rain_low",
    "rain": "toggle_rain_low",
    "sump-low": "toggle_sump_low",
    "sump": "toggle_sump_low",
    "estop": "toggle_estop",
    "dht-fault": "toggle_dht_fault",
    "dht": "toggle_dht_fault",
    "soil-fault": "toggle_soil_fault",
    "soil": "toggle_soil_fault",
    "expander-fault": "toggle_expander_fault",
    "expander": "toggle_expander_fault",
    "clock-unsynced": "toggle_clock_synced",
    "clock": "toggle_clock_synced",
    "tank-temp-high": "toggle_tank_temp_high",
    "tank-temp-low": "toggle_tank_temp_low",
    "reset": "reset_scenarios",
}


def _compact(payload: Any) -> bytes:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class _Handler(BaseHTTPRequestHandler):
    server_version = "FarmLoopSimulator/1.0"

    # The server object is a ThreadingHTTPServer subclass carrying these attrs.
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        log.debug("http %s - %s", self.address_string(), format % args)

    def _send_json(self, status: int, payload: Any) -> None:
        body = _compact(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _status_payload(self) -> dict[str, Any]:
        srv: ControlServer = self.server.control  # type: ignore[attr-defined]
        with srv.lock:
            state = srv.engine.build_state()
            scenarios = srv.engine.scenario_status()
        return {
            "ok": True,
            "device_id": srv.engine.device_id,
            "site_id": srv.engine.site_id,
            "server_time_utc": iso_z(datetime.now(timezone.utc)),
            "state": state,
            "scenarios": scenarios,
        }

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/status":
            self._send_json(200, self._status_payload())
            return
        self._send_json(
            404,
            {
                "ok": False,
                "error": "not_found",
                "endpoints": ["GET /status", "POST /scenario/<name>"],
            },
        )

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/scenario/"):
            self._send_json(404, {"ok": False, "error": "not_found"})
            return
        name = unquote(path[len("/scenario/"):]).strip("/").lower()
        method_name = SCENARIOS.get(name)
        if method_name is None:
            self._send_json(
                404,
                {
                    "ok": False,
                    "error": "unknown_scenario",
                    "scenario": name,
                    "available": sorted(SCENARIOS),
                },
            )
            return
        srv: ControlServer = self.server.control  # type: ignore[attr-defined]
        with srv.lock:
            try:
                method = getattr(srv.engine, method_name)
                produced = method()
            except Exception as exc:  # pragma: no cover - defensive
                log.exception("scenario %s failed", name)
                self._send_json(
                    500, {"ok": False, "error": "scenario_failed", "detail": str(exc)}
                )
                return
            pending = srv.engine.drain_outbox()
            state = srv.engine.build_state()
            scenarios = srv.engine.scenario_status()
        if srv.publisher is not None:
            try:
                srv.publisher(pending)
            except Exception:  # pragma: no cover
                log.exception("publisher failed for scenario %s", name)
        if srv.on_messages is not None and produced:
            try:
                srv.on_messages(produced)
            except Exception:  # pragma: no cover
                log.exception("on_messages failed for scenario %s", name)
        self._send_json(
            200,
            {
                "ok": True,
                "scenario": name,
                "action": method_name,
                "state": state,
                "scenarios": scenarios,
                "messages": [
                    {"channel": m["channel"], "retain": m["retain"]} for m in produced
                ],
            },
        )


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class ControlServer:
    """Background-thread localhost HTTP server wrapping ``SimulatorEngine``."""

    def __init__(
        self,
        engine: SimulatorEngine,
        *,
        port: int = 0,
        lock: threading.RLock | None = None,
        publisher: Callable[[list[dict[str, Any]]], None] | None = None,
        on_messages: Callable[[list[dict[str, Any]]], None] | None = None,
    ) -> None:
        if not (0 <= port <= 65535):
            raise ValueError("port must be 0..65535 (0 picks a free port)")
        self.engine = engine
        self.lock = lock or threading.RLock()
        self.publisher = publisher
        self.on_messages = on_messages
        self._httpd = _Server((BIND_HOST, port), _Handler)
        self._httpd.control = self  # type: ignore[attr-defined]
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    @property
    def base_url(self) -> str:
        return f"http://{BIND_HOST}:{self.port}"

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="farmloop-sim-http",
            kwargs={"poll_interval": 0.2},
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        if self._thread is None:
            return
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=3.0)
        self._thread = None

    def __enter__(self) -> "ControlServer":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


__all__ = ["BIND_HOST", "ControlServer", "SCENARIOS"]
