# Farm Loop H0 device simulator

Pure-Python simulator of the Rev B MQTT contract (schema 1). It never talks to
the app directly: the app talks to Supabase, the worker bridges Supabase ↔
MQTT, and this simulator acts as the device. See
`docs/handoffs/AGENT-A3.md`.

## Run (interactive, local broker)

```powershell
D:\python_file\python.exe tools\simulator\farmloop_sim.py `
  --host 127.0.0.1 --port 18883 --plaintext-localhost `
  --site-id <SITE_UUID> --device-id fl-esp32-001 `
  --mode MANUAL --control-port 18765
```

`--mode` defaults to `MANUAL` so pumps stay off at boot. Without MQTT settings
the CLI runs local-only.

Hotkeys: `w` rain tank low, `s` sump low, `e` E-stop, `f` DHT fault,
`p` soil zone 3 fault, `o` IO expander fault, `t`/`T` tank temp ±1 °C,
`c` toggle clock sync, `status`, `q` quit (publishes retained offline status).

HTTP control API (127.0.0.1 only): `GET /status`,
`POST /scenario/<name>` where name is `low-rain`, `sump-low`, `estop`,
`dht-fault`, `soil-fault`, `expander-fault`, `clock-unsynced`,
`tank-temp-high`, `tank-temp-low`, `reset`.

## MQTT / TLS

Cloud env vars: `MQTT_HOST`, `MQTT_PORT` (8883), `MQTT_CA_PATH`,
`MQTT_DEVICE_USERNAME`/`MQTT_DEVICE_PASSWORD` (fallback
`MQTT_USERNAME`/`MQTT_PASSWORD`), `SITE_ID`, `DEVICE_ID`. TLS with
certificate + hostname verification is the default. Plaintext requires
`--plaintext-localhost` and is allowed only for `127.0.0.1`.

## Test

```powershell
$env:PYTHONIOENCODING='utf-8'
& D:\python_file\python.exe -m pytest tools\simulator\tests -q   # 145 passed
```

Golden fixtures live in `tools/simulator/fixtures/` (regenerate with
`scripts/make_fixtures.py`).
