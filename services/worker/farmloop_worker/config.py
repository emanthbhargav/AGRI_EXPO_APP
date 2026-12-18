"""Environment-driven worker configuration with verified TLS by default.

Secrets (``MQTT_PASSWORD`` and ``DATABASE_URL``) are excluded from ``repr`` and
must never be logged. Plaintext MQTT is only possible when
``MQTT_ALLOW_PLAINTEXT=true`` *and* the broker host is a loopback address
(explicitly for local tests); otherwise TLS with certificate and hostname
verification is mandatory.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping
from urllib.parse import urlparse
from uuid import UUID

from .constants import (
    CONFIG_REPUBLISH_DELAY_S,
    DISPATCH_INTERVAL_S,
    EXPIRY_INTERVAL_S,
    OFFLINE_INTERVAL_S,
)

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
DEFAULT_MQTT_PORT = 8883
DEFAULT_MQTT_CLIENT_ID = "bridge-h0"


class ConfigError(ValueError):
    """Raised when the environment is missing or unsafe for the worker."""


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _parse_bool(value: str | None, *, name: str, default: bool = False) -> bool:
    raw = _clean(value)
    if not raw:
        return default
    lowered = raw.lower()
    if lowered in {"1", "true", "yes", "on"}:
        return True
    if lowered in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{name} must be true or false")


def _parse_port(value: str | None) -> int:
    raw = _clean(value)
    if not raw:
        return DEFAULT_MQTT_PORT
    try:
        port = int(raw)
    except ValueError as exc:
        raise ConfigError("MQTT_PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise ConfigError("MQTT_PORT must be between 1 and 65535")
    return port


def _parse_delay(value: str | None, *, name: str, default: float) -> float:
    raw = _clean(value)
    if not raw:
        return default
    try:
        delay = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if not 0.0 < delay <= 60.0:
        raise ConfigError(f"{name} must be greater than 0 and at most 60 seconds")
    return delay


@dataclass(frozen=True)
class WorkerConfig:
    mqtt_host: str
    mqtt_port: int
    mqtt_username: str
    mqtt_password: str = field(repr=False)
    database_url: str = field(repr=False)
    mqtt_ca_path: str | None = None
    mqtt_allow_plaintext: bool = False
    mqtt_client_id: str = DEFAULT_MQTT_CLIENT_ID
    site_id: str | None = None
    log_level: str = "INFO"
    config_republish_delay_s: float = CONFIG_REPUBLISH_DELAY_S
    dispatch_interval_s: float = DISPATCH_INTERVAL_S
    expiry_interval_s: float = EXPIRY_INTERVAL_S
    offline_interval_s: float = OFFLINE_INTERVAL_S

    @property
    def use_tls(self) -> bool:
        """TLS stays on unless plaintext was explicitly enabled for loopback."""
        return not (self.mqtt_allow_plaintext and self.mqtt_host in LOOPBACK_HOSTS)

    def safe_summary(self) -> dict[str, object]:
        """Loggable configuration summary; never includes secrets."""
        return {
            "mqtt_host": self.mqtt_host,
            "mqtt_port": self.mqtt_port,
            "mqtt_tls": self.use_tls,
            "mqtt_client_id": self.mqtt_client_id,
            "site_id": self.site_id,
            "log_level": self.log_level,
        }

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "WorkerConfig":
        env = os.environ if environ is None else environ

        def required(name: str) -> str:
            value = _clean(env.get(name))
            if not value:
                raise ConfigError(f"{name} is required")
            return value

        mqtt_host = required("MQTT_HOST")
        if any(ch.isspace() for ch in mqtt_host):
            raise ConfigError("MQTT_HOST must not contain whitespace")
        mqtt_port = _parse_port(env.get("MQTT_PORT"))
        mqtt_username = required("MQTT_USERNAME")
        mqtt_password = required("MQTT_PASSWORD")

        database_url = required("DATABASE_URL")
        parsed_db = urlparse(database_url)
        if parsed_db.scheme not in {"postgres", "postgresql"} or not parsed_db.hostname:
            raise ConfigError("DATABASE_URL must be a postgresql:// connection URI")

        allow_plaintext = _parse_bool(
            env.get("MQTT_ALLOW_PLAINTEXT"), name="MQTT_ALLOW_PLAINTEXT", default=False
        )
        if allow_plaintext and mqtt_host not in LOOPBACK_HOSTS:
            raise ConfigError(
                "MQTT_ALLOW_PLAINTEXT is only allowed with a loopback MQTT_HOST "
                "(127.0.0.1, ::1 or localhost)"
            )

        mqtt_ca_path = _clean(env.get("MQTT_CA_PATH")) or None
        if mqtt_ca_path is not None and not os.path.isfile(mqtt_ca_path):
            raise ConfigError("MQTT_CA_PATH does not point to a readable file")

        client_id = _clean(env.get("MQTT_CLIENT_ID")) or DEFAULT_MQTT_CLIENT_ID
        if len(client_id) > 64 or any(ch.isspace() for ch in client_id):
            raise ConfigError("MQTT_CLIENT_ID must be 1-64 characters without whitespace")

        raw_site = _clean(env.get("SITE_ID"))
        site_id: str | None = None
        if raw_site:
            try:
                site_id = str(UUID(raw_site))
            except ValueError as exc:
                raise ConfigError("SITE_ID must be a UUID") from exc

        log_level = _clean(env.get("LOG_LEVEL")).upper() or "INFO"
        if log_level not in VALID_LOG_LEVELS:
            raise ConfigError("LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL")

        republish_delay = _parse_delay(
            env.get("CONFIG_REPUBLISH_DELAY_S"),
            name="CONFIG_REPUBLISH_DELAY_S",
            default=CONFIG_REPUBLISH_DELAY_S,
        )

        return cls(
            mqtt_host=mqtt_host,
            mqtt_port=mqtt_port,
            mqtt_username=mqtt_username,
            mqtt_password=mqtt_password,
            database_url=database_url,
            mqtt_ca_path=mqtt_ca_path,
            mqtt_allow_plaintext=allow_plaintext,
            mqtt_client_id=client_id,
            site_id=site_id,
            log_level=log_level,
            config_republish_delay_s=republish_delay,
        )
