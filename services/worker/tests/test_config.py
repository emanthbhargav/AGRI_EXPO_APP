"""Configuration validation, TLS defaults and secret redaction."""

from __future__ import annotations

import pytest

from farmloop_worker.config import ConfigError, WorkerConfig
from fixtures import SITE_ID

DATABASE_URL = "postgresql://postgres:super-secret-db-password@db.example.test:5432/postgres"
MQTT_PASSWORD = "super-secret-mqtt-password"


def base_env(tmp_path) -> dict[str, str]:
    ca = tmp_path / "broker-ca.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\nstub\n-----END CERTIFICATE-----\n", encoding="utf-8")
    return {
        "MQTT_HOST": "broker.example.test",
        "MQTT_PORT": "8883",
        "MQTT_USERNAME": "bridge-h0",
        "MQTT_PASSWORD": MQTT_PASSWORD,
        "MQTT_CA_PATH": str(ca),
        "DATABASE_URL": DATABASE_URL,
        "SITE_ID": SITE_ID,
        "LOG_LEVEL": "info",
    }


def test_from_env_parses_tls_config(tmp_path):
    config = WorkerConfig.from_env(base_env(tmp_path))
    assert config.mqtt_host == "broker.example.test"
    assert config.mqtt_port == 8883
    assert config.mqtt_username == "bridge-h0"
    assert config.mqtt_password == MQTT_PASSWORD
    assert config.database_url == DATABASE_URL
    assert config.mqtt_ca_path == str(tmp_path / "broker-ca.pem")
    assert config.mqtt_allow_plaintext is False
    assert config.use_tls is True
    assert config.mqtt_client_id == "bridge-h0"
    assert config.site_id == SITE_ID
    assert config.log_level == "INFO"
    assert config.config_republish_delay_s == 2.0


def test_default_port_is_8883_and_system_ca_allowed(tmp_path):
    env = base_env(tmp_path)
    env.pop("MQTT_PORT")
    env.pop("MQTT_CA_PATH")
    env.pop("SITE_ID")
    env.pop("LOG_LEVEL")
    config = WorkerConfig.from_env(env)
    assert config.mqtt_port == 8883
    assert config.mqtt_ca_path is None
    assert config.use_tls is True
    assert config.site_id is None
    assert config.log_level == "INFO"


@pytest.mark.parametrize(
    "missing", ["MQTT_HOST", "MQTT_USERNAME", "MQTT_PASSWORD", "DATABASE_URL"]
)
def test_missing_required_env_fails_fast(tmp_path, missing):
    env = base_env(tmp_path)
    env.pop(missing)
    with pytest.raises(ConfigError) as excinfo:
        WorkerConfig.from_env(env)
    assert missing in str(excinfo.value)


def test_blank_required_env_is_missing(tmp_path):
    env = base_env(tmp_path)
    env["MQTT_PASSWORD"] = "   "
    with pytest.raises(ConfigError, match="MQTT_PASSWORD"):
        WorkerConfig.from_env(env)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_plaintext_allowed_only_with_explicit_opt_in_on_loopback(tmp_path, host):
    env = base_env(tmp_path)
    env.update({"MQTT_HOST": host, "MQTT_PORT": "1883", "MQTT_ALLOW_PLAINTEXT": "true"})
    env.pop("MQTT_CA_PATH")
    config = WorkerConfig.from_env(env)
    assert config.mqtt_allow_plaintext is True
    assert config.use_tls is False


def test_plaintext_opt_in_rejected_for_non_loopback_host(tmp_path):
    env = base_env(tmp_path)
    env["MQTT_ALLOW_PLAINTEXT"] = "true"
    with pytest.raises(ConfigError, match="MQTT_ALLOW_PLAINTEXT"):
        WorkerConfig.from_env(env)


def test_tls_is_default_for_loopback_without_opt_in(tmp_path):
    env = base_env(tmp_path)
    env["MQTT_HOST"] = "127.0.0.1"
    config = WorkerConfig.from_env(env)
    assert config.mqtt_allow_plaintext is False
    assert config.use_tls is True


def test_invalid_plaintext_flag_value_rejected(tmp_path):
    env = base_env(tmp_path)
    env["MQTT_ALLOW_PLAINTEXT"] = "maybe"
    with pytest.raises(ConfigError, match="MQTT_ALLOW_PLAINTEXT"):
        WorkerConfig.from_env(env)


@pytest.mark.parametrize("port", ["0", "65536", "abc", "-1"])
def test_invalid_port_rejected(tmp_path, port):
    env = base_env(tmp_path)
    env["MQTT_PORT"] = port
    with pytest.raises(ConfigError, match="MQTT_PORT"):
        WorkerConfig.from_env(env)


def test_missing_ca_file_rejected(tmp_path):
    env = base_env(tmp_path)
    env["MQTT_CA_PATH"] = str(tmp_path / "does-not-exist.pem")
    with pytest.raises(ConfigError, match="MQTT_CA_PATH"):
        WorkerConfig.from_env(env)


@pytest.mark.parametrize(
    "url", ["mysql://user:pw@host/db", "not-a-url", "postgresql:///nohost"]
)
def test_database_url_must_be_postgres_uri(tmp_path, url):
    env = base_env(tmp_path)
    env["DATABASE_URL"] = url
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        WorkerConfig.from_env(env)


def test_invalid_site_id_rejected_and_blank_site_id_is_none(tmp_path):
    env = base_env(tmp_path)
    env["SITE_ID"] = "not-a-uuid"
    with pytest.raises(ConfigError, match="SITE_ID"):
        WorkerConfig.from_env(env)

    env["SITE_ID"] = "  "
    assert WorkerConfig.from_env(env).site_id is None


def test_site_id_is_canonicalized(tmp_path):
    env = base_env(tmp_path)
    env["SITE_ID"] = SITE_ID.upper()
    assert WorkerConfig.from_env(env).site_id == SITE_ID.lower()


def test_invalid_log_level_rejected(tmp_path):
    env = base_env(tmp_path)
    env["LOG_LEVEL"] = "LOUD"
    with pytest.raises(ConfigError, match="LOG_LEVEL"):
        WorkerConfig.from_env(env)


@pytest.mark.parametrize("value", ["0", "-1", "61", "abc"])
def test_invalid_republish_delay_rejected(tmp_path, value):
    env = base_env(tmp_path)
    env["CONFIG_REPUBLISH_DELAY_S"] = value
    with pytest.raises(ConfigError, match="CONFIG_REPUBLISH_DELAY_S"):
        WorkerConfig.from_env(env)


def test_client_id_override_and_validation(tmp_path):
    env = base_env(tmp_path)
    env["MQTT_CLIENT_ID"] = "bridge-h0-worker1"
    assert WorkerConfig.from_env(env).mqtt_client_id == "bridge-h0-worker1"

    env["MQTT_CLIENT_ID"] = "bad client id"
    with pytest.raises(ConfigError, match="MQTT_CLIENT_ID"):
        WorkerConfig.from_env(env)


def test_secrets_are_not_in_repr_or_safe_summary(tmp_path):
    config = WorkerConfig.from_env(base_env(tmp_path))
    rendered = repr(config)
    assert MQTT_PASSWORD not in rendered
    assert DATABASE_URL not in rendered
    assert "super-secret" not in rendered
    summary = config.safe_summary()
    rendered_summary = repr(summary)
    assert MQTT_PASSWORD not in rendered_summary
    assert DATABASE_URL not in rendered_summary
    assert summary["mqtt_host"] == "broker.example.test"
    assert summary["mqtt_tls"] is True
