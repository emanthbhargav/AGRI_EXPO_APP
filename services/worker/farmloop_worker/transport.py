"""MQTT transport protocol and paho-mqtt v2 implementation (docs/05 §3).

The worker uses one client with the bridge credentials, a persistent session
(``clean_session=False``), TLS with certificate + hostname verification by
default, QoS 1 subscriptions to the five device-originated channels, and
exponential reconnect backoff with resubscription on every connect.
"""

from __future__ import annotations

import logging
import ssl
import threading
from typing import Callable, Protocol

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

from .config import WorkerConfig
from .logging_setup import log_event
from .topics import ingest_subscription_topics

MessageHandler = Callable[[str, bytes], None]


class TransportError(RuntimeError):
    """Raised when a publish cannot be confirmed by the broker."""


class Transport(Protocol):
    def start(self, on_message: MessageHandler) -> None: ...

    def stop(self) -> None: ...

    def publish(
        self, topic: str, payload: bytes, *, qos: int = 1, retain: bool = False
    ) -> None: ...


class PahoTransport:
    """paho-mqtt 2.x client (callback API v2) implementing :class:`Transport`."""

    def __init__(self, config: WorkerConfig, *, logger: logging.Logger | None = None) -> None:
        self._config = config
        self._logger = logger or logging.getLogger("farmloop_worker.transport")
        self._on_message_cb: MessageHandler | None = None
        self._started = False
        self._lock = threading.Lock()

        client = mqtt.Client(
            callback_api_version=CallbackAPIVersion.VERSION2,
            client_id=config.mqtt_client_id,
            clean_session=False,
            protocol=mqtt.MQTTv311,
            reconnect_on_failure=True,
        )
        client.username_pw_set(config.mqtt_username, config.mqtt_password)
        if config.use_tls:
            client.tls_set(
                ca_certs=config.mqtt_ca_path,
                cert_reqs=ssl.CERT_REQUIRED,
                tls_version=ssl.PROTOCOL_TLS_CLIENT,
            )
            client.tls_insecure_set(False)
        # Exponential backoff for initial connect failures and reconnects.
        client.reconnect_delay_set(min_delay=1, max_delay=60)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        self._client = client

    # -- paho callbacks ----------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        failed = getattr(reason_code, "is_failure", None)
        if failed is None:
            failed = reason_code != 0
        if failed:
            log_event(
                self._logger,
                logging.ERROR,
                "mqtt_connect_failed",
                reason=str(reason_code),
            )
            return
        session_present = bool(flags.get("session present", False)) if isinstance(flags, dict) else False
        subscriptions = ingest_subscription_topics(self._config.site_id)
        result, _mid = client.subscribe([(topic, 1) for topic in subscriptions])
        if result != mqtt.MQTT_ERR_SUCCESS:
            log_event(
                self._logger,
                logging.ERROR,
                "mqtt_subscribe_failed",
                result=int(result),
                topics=len(subscriptions),
            )
            return
        log_event(
            self._logger,
            logging.INFO,
            "mqtt_connected",
            host=self._config.mqtt_host,
            port=self._config.mqtt_port,
            tls=self._config.use_tls,
            session_present=session_present,
            topics=len(subscriptions),
        )

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties) -> None:
        log_event(
            self._logger,
            logging.WARNING,
            "mqtt_disconnected",
            reason=str(reason_code),
        )

    def _on_message(self, client, userdata, message) -> None:
        callback = self._on_message_cb
        if callback is None:
            return
        try:
            callback(message.topic, bytes(message.payload))
        except Exception as exc:  # keep the network thread alive
            log_event(
                self._logger,
                logging.ERROR,
                "message_handler_failed",
                topic=getattr(message, "topic", "?"),
                error=type(exc).__name__,
            )

    # -- Transport protocol ------------------------------------------------
    def start(self, on_message: MessageHandler) -> None:
        with self._lock:
            if self._started:
                return
            self._on_message_cb = on_message
            self._client.connect_async(
                self._config.mqtt_host, self._config.mqtt_port, keepalive=30
            )
            self._client.loop_start()
            self._started = True
        log_event(
            self._logger,
            logging.INFO,
            "mqtt_starting",
            host=self._config.mqtt_host,
            port=self._config.mqtt_port,
            tls=self._config.use_tls,
            client_id=self._config.mqtt_client_id,
            site_filter=bool(self._config.site_id),
        )

    def stop(self) -> None:
        with self._lock:
            if not self._started:
                return
            self._started = False
        try:
            self._client.disconnect()
        finally:
            self._client.loop_stop()
            self._client.close()

    def is_connected(self) -> bool:
        return bool(self._client.is_connected())

    def publish(
        self, topic: str, payload: bytes, *, qos: int = 1, retain: bool = False
    ) -> None:
        if not self._client.is_connected():
            raise TransportError("mqtt_not_connected")
        info = self._client.publish(topic, payload=payload, qos=qos, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise TransportError(f"mqtt_publish_rc_{int(info.rc)}")
        try:
            info.wait_for_publish(timeout=5.0)
        except (RuntimeError, ValueError) as exc:
            raise TransportError("mqtt_publish_not_confirmed") from exc
        if not info.is_published():
            raise TransportError("mqtt_publish_not_confirmed")
