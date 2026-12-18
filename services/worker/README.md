# Farm Loop H0 bridge worker

Python 3.11+ MQTT bridge between the managed MQTT broker and Postgres
(Supabase). See `docs/05-api-data-and-firmware-contract.md` and
`docs/handoffs/AGENT-A2.md`.

## Run

```bash
cd services/worker
python -m farmloop_worker --check-config
python -m farmloop_worker          # long-running; Ctrl+C / SIGTERM stops cleanly
python -m farmloop_worker --once   # one dispatch/expiry/offline tick
```

Environment (see repo `.env.example`):

| Variable | Notes |
|---|---|
| `MQTT_HOST`, `MQTT_PORT` | broker host/port; TLS 8883 by default |
| `MQTT_USERNAME`, `MQTT_PASSWORD` | bridge credentials (never logged) |
| `MQTT_CA_PATH` | optional broker CA bundle (TLS verification always on) |
| `MQTT_CLIENT_ID` | default `bridge-h0` |
| `SITE_ID` | optional site UUID filter for subscriptions |
| `DATABASE_URL` | `postgresql://...` Postgres connection URI (worker only) |
| `LOG_LEVEL` | `DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL` |
| `CONFIG_REPUBLISH_DELAY_S` | 0–60 s, default 2 |
| `MQTT_ALLOW_PLAINTEXT` | local loopback testing only (`127.0.0.1`) |

## Test

```bash
PYTHONIOENCODING=utf-8 python -m pytest services/worker/tests -q
TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55432/postgres \
  python -m pytest services/worker/tests/test_postgres_integration.py -q
```

Local proof of the full path without cloud credentials:
`python qa/local_e2e.py` (scratch DB `farmloop_e2e`, amqtt loopback broker,
worker, simulator).
