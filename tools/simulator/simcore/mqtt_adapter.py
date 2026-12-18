"""Thin paho-mqtt v2 adapter for the Farm Loop H0 simulator.

The engine stays pure; this module owns transport, topic names, TLS, LWT and
reconnect/subscribe behaviour (doc 05 §3).

Security defaults:
* TLS is on by default (port 8883) with certificate + hostname verification.
  ``MQTT_CA_PATH`` optionally pins the broker CA bundle.
* Plaintext MQTT is only possible with an explicit opt-in
  (``--plaintext-localhost`` / ``allow_plaintext_localhost=True``) and only
  against ``127.0.0.1``. There is no automatic fallback.
"""
from __future__ import annotations

import json
import logging
import ssl
import threading
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse

import paho.mqtt.client as mqtt

from .engine import DEFAULT_DEVICE_ID, FIRMWARE, SOURCE, iso_z, SimulatorEngine

log = logging.getLogger("farmloop.simulator.mqtt")

TOPIC_ROOT = "farmloop/v1/sites"
DEVICE_CHANNELS = ("state", "status", "events", "ack", "config_ack")
PLAINTEXT_OPT_IN_HOST = "127.0.0.1"


def topic_base(site_id: str, device_id: str) -> str:
    return f"{TOPIC_ROOT}/{site_id}/devices/{device_id}/"


def topic_for(site_id: str, device_id: str, channel: str) -> str:
    return topic_base(site_id, device_id) + channel


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True)
class MqttSettings:
    host: str
    port: int
    site_id: str
    device_id: str
    username: str | None = None
    password: str | None = None
    ca_path: str | None = None
    use_tls: bool = True

    @classmethod
    def from_env(
        cls,
        env: dict[str, str] | None = None,
        *,
        allow_plaintext_localhost: bool = False,
    ) -> "MqttSettings":
        import os

        env = dict(os.environ if env is None else env)
        site_id = (env.get("SITE_ID") or "").strip()
        if not site_id:
            raise ValueError("SITE_ID is required (site to publish under)")
        device_id = (env.get("DEVICE_ID") or DEFAULT_DEVICE_ID).strip() or DEFAULT_DEVICE_ID
        host = (env.get("MQTT_HOST") or "").strip()
        if not host:
            raise ValueError("MQTT_HOST is required")
        ca_path = (env.get("MQTT_CA_PATH") or "").strip() or None
        username = (env.get("MQTT_DEVICE_USERNAME") or env.get("MQTT_USERNAME") or "").strip() or None
        password = env.get("MQTT_DEVICE_PASSWORD")
        if password is None or password == "":
            password = env.get("MQTT_PASSWORD")
        if password == "":
            password = None

        raw_port = (env.get("MQTT_PORT") or "").strip()
        try:
            explicit_port = int(raw_port) if raw_port else None
        except ValueError as exc:
            raise ValueError("MQTT_PORT must be an integer") from exc

        if allow_plaintext_localhost:
            if host != PLAINTEXT_OPT_IN_HOST:
                raise ValueError(
                    "plaintext MQTT is only allowed on 127.0.0.1 with explicit opt-in"
                )
            return cls(
                host=host,
                port=explicit_port or 1883,
                site_id=site_id,
                device_id=device_id,
                username=username,
                password=password,
                ca_path=ca_path,
                use_tls=False,
            )

        port = explicit_port or 8883
        return cls(
            host=host,
            port=port,
            site_id=site_id,
            device_id=device_id,
            username=username,
            password=password,
            ca_path=ca_path,
            use_tls=True,
        )

    @classmethod
    def from_url(
        cls,
        url: str,
        *,
        site_id: str,
        device_id: str = DEFAULT_DEVICE_ID,
        username: str | None = None,
        password: str | None = None,
        ca_path: str | None = None,
        allow_plaintext_localhost: bool = False,
    ) -> "MqttSettings":
        """Build settings from ``mqtt://`` (localhost only) or ``mqtts://`` URL."""
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        if scheme not in ("mqtt", "mqtts"):
            raise ValueError("MQTT URL scheme must be mqtt:// or mqtts://")
        if not parsed.hostname:
            raise ValueError("MQTT URL is missing a host")
        if not site_id:
            raise ValueError("SITE_ID is required (site to publish under)")
        use_tls = scheme == "mqtts"
        if not use_tls:
            if not allow_plaintext_localhost:
                raise ValueError(
                    "plaintext mqtt:// requires explicit opt-in and is limited to 127.0.0.1"
                )
            if parsed.hostname != PLAINTEXT_OPT_IN_HOST:
                raise ValueError("plaintext MQTT is only allowed on 127.0.0.1")
        port = parsed.port or (8883 if use_tls else 1883)
        return cls(
            host=parsed.hostname,
            port=port,
            site_id=site_id,
            device_id=device_id,
            username=username if username is not None else parsed.username,
            password=password if password is not None else parsed.password,
            ca_path=ca_path,
            use_tls=use_tls,
        )


class SimMqttAdapter:
    """Connects a ``SimulatorEngine`` to MQTT using paho-mqtt 2.x."""

    def __init__(
        self,
        engine: SimulatorEngine,
        settings: MqttSettings,
        *,
        lock: threading.RLock | None = None,
        client: Any | None = None,
        client_factory: Callable[..., Any] | None = None,
        on_messages: Callable[[list[dict[str, Any]]], None] | None = None,
        keepalive: int = 60,
    ) -> None:
        self.engine = engine
        self.settings = settings
        self.lock = lock or threading.RLock()
        self.on_messages = on_messages
        self.keepalive = keepalive
        self.connected = threading.Event()
        self._pending: list[dict[str, Any]] = []
        self._closed = False

        self.base = topic_base(settings.site_id, settings.device_id)
        self.topic_cmd = self.base + "cmd"
        self.topic_config = self.base + "config"
        self.topic_status = self.base + "status"

        if client is not None:
            self.client = client
        elif client_factory is not None:
            self.client = client_factory(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=settings.device_id,
                clean_session=False,
                protocol=mqtt.MQTTv311,
            )
        else:
            self.client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=settings.device_id,
                clean_session=False,
                protocol=mqtt.MQTTv311,
            )

        self._configure_client()

    # ------------------------------------------------------------------
    # setup
    # ------------------------------------------------------------------
    def lwt_payload(self) -> dict[str, Any]:
        return {
            "schema": 1,
            "device_id": self.engine.device_id,
            "online": False,
            "reason": "lwt",
        }

    def online_status_payload(self) -> dict[str, Any]:
        state = self.engine.build_state()
        return {
            "schema": 1,
            "device_id": self.engine.device_id,
            "online": True,
            "source": SOURCE,
            "fw": FIRMWARE,
            "ts_utc": state.get("ts_utc"),
        }

    def offline_status_payload(self, reason: str) -> dict[str, Any]:
        state = self.engine.build_state()
        return {
            "schema": 1,
            "device_id": self.engine.device_id,
            "online": False,
            "source": SOURCE,
            "fw": FIRMWARE,
            "ts_utc": state.get("ts_utc"),
            "reason": reason,
        }

    def _configure_client(self) -> None:
        c = self.client
        s = self.settings
        c.on_connect = self._on_connect
        c.on_disconnect = self._on_disconnect
        c.on_message = self._on_message
        if hasattr(c, "reconnect_delay_set"):
            c.reconnect_delay_set(min_delay=1, max_delay=30)
        if hasattr(c, "enable_logger"):
            c.enable_logger(log)
        if s.username is not None:
            c.username_pw_set(s.username, s.password)
        if s.use_tls:
            if s.ca_path:
                c.tls_set(ca_certs=s.ca_path, cert_reqs=ssl.CERT_REQUIRED)
            else:
                c.tls_set(cert_reqs=ssl.CERT_REQUIRED)
            c.tls_insecure_set(False)
        c.will_set(
            self.topic_status,
            payload=_json(self.lwt_payload()),
            qos=1,
            retain=True,
        )

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def start(self) -> None:
        self.client.connect_async(self.settings.host, self.settings.port, self.keepalive)
        self.client.loop_start()

    def _publish_raw(self, topic: str, payload: Any, *, qos: int, retain: bool) -> Any:
        body = payload if isinstance(payload, str) else _json(payload)
        return self.client.publish(topic, body, qos=qos, retain=retain)

    def _flush_pending_locked(self) -> None:
        pending = self._pending
        self._pending = []
        for msg in pending:
            self._publish_message_raw(msg)

    def _publish_message_raw(self, msg: dict[str, Any]) -> None:
        channel = msg["channel"]
        topic = self.base + channel
        self._publish_raw(
            topic,
            msg["payload"],
            qos=int(msg.get("qos", 1)),
            retain=bool(msg.get("retain", False)),
        )

    def publish_messages(self, messages: list[dict[str, Any]]) -> None:
        """Publish messages produced by the engine (or buffer until connected)."""
        for msg in messages:
            channel = msg.get("channel")
            if channel not in DEVICE_CHANNELS:
                continue
            if self.connected.is_set():
                self._publish_message_raw(msg)
            else:
                self._pending.append(msg)

    def publish_pending(self) -> None:
        """Drain the engine outbox and publish every queued message."""
        with self.lock:
            msgs = self.engine.drain_outbox()
        self.publish_messages(msgs)

    def close(self, timeout: float = 2.0) -> None:
        """Publish retained offline status and disconnect cleanly."""
        if self._closed:
            return
        self._closed = True
        try:
            if self.connected.is_set():
                info = self._publish_raw(
                    self.topic_status,
                    self.offline_status_payload("shutdown"),
                    qos=1,
                    retain=True,
                )
                try:
                    info.wait_for_publish(timeout=timeout)
                except Exception:  # pragma: no cover - best effort on shutdown
                    pass
        finally:
            self.connected.clear()
            try:
                self.client.disconnect()
            except Exception:  # pragma: no cover
                pass
            try:
                self.client.loop_stop()
            except Exception:  # pragma: no cover
                pass

    # ------------------------------------------------------------------
    # paho callbacks (CallbackAPIVersion.VERSION2)
    # ------------------------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        failed = getattr(reason_code, "is_failure", None)
        if failed is None:
            failed = bool(reason_code)
        if failed:
            log.warning("MQTT connect failed: %s", reason_code)
            return
        log.info(
            "MQTT connected to %s:%s as %s; subscribing %s and %s",
            self.settings.host,
            self.settings.port,
            self.engine.device_id,
            self.topic_cmd,
            self.topic_config,
        )
        # On connect: retained online status, then subscribe cmd + config.
        self._publish_raw(
            self.topic_status,
            self.online_status_payload(),
            qos=1,
            retain=True,
        )
        client.subscribe([(self.topic_cmd, 1), (self.topic_config, 1)])
        self.connected.set()
        with self.lock:
            self._flush_pending_locked()

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None) -> None:
        self.connected.clear()
        log.info("MQTT disconnected: %s", reason_code)

    def _on_message(self, client, userdata, msg) -> None:
        topic = getattr(msg, "topic", "")
        payload = getattr(msg, "payload", b"")
        try:
            with self.lock:
                if topic == self.topic_cmd:
                    produced = self.engine.handle_command(payload)
                elif topic == self.topic_config:
                    produced = self.engine.handle_config(payload)
                else:
                    return
                pending = self.engine.drain_outbox()
                # ``produced`` is a suffix of the drained snapshot; everything
                # queued is published in order.
                self.publish_messages(pending)
        except Exception:  # pragma: no cover - defensive: malformed input must not kill loop
            log.exception("error handling MQTT message on %s", topic)
            return
        if self.on_messages is not None and produced:
            try:
                self.on_messages(produced)
            except Exception:  # pragma: no cover
                log.exception("on_messages callback failed")


__all__ = [
    "DEVICE_CHANNELS",
    "MqttSettings",
    "PLAINTEXT_OPT_IN_HOST",
    "SimMqttAdapter",
    "topic_base",
    "topic_for",
]
