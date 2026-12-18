# Agent A2 handoff — H0 MQTT bridge worker

Status: **COMPLETE** (unit tests + real Postgres integration + local
worker↔simulator↔amqtt↔Postgres E2E verified; cloud TLS broker unverified).

The A2 subagent hit the free-usage limit after finishing code and tests but
before writing this handoff/README. The orchestrator verified the files, ran
the full suite including real Postgres integration, ran the local E2E harness,
and wrote this handoff.

## Delivered paths

- `services/worker/pyproject.toml` — package `farmloop-worker`, deps paho-mqtt,
  psycopg[binary], pydantic; dev pytest/pytest-asyncio.
- `services/worker/README.md` — run/config notes.
- `services/worker/farmloop_worker/`
  - `__main__.py`, `app.py` — CLI (`--check-config`, `--once`) and
    `WorkerRuntime` (paho network thread + scheduler thread; graceful stop).
  - `config.py` — strict env config; verified TLS by default; plaintext only
    when `MQTT_ALLOW_PLAINTEXT=true` **and** host is loopback.
  - `transport.py` — paho-mqtt v2 `CallbackAPIVersion.VERSION2`, clean_session
    false, username/password auth, `ssl.CERT_REQUIRED` + hostname check, QoS 1
    subscriptions to the 5 device channels, reconnect backoff, publish wait.
  - `topics.py` — topic builder/parser for `farmloop/v1/sites/{site}/devices/{device}/{channel}`,
    canonical UUID site check, device-id regex.
  - `models.py` — pydantic contract models for state, status, events, ack,
    config_ack, cmd envelope and config (schema 1).
  - `config.py` + `config_sync.py` — config hash/validation, desired vs
    applied sync, `config_ack` handling, republish after divergence delay.
  - `ingest.py` — state/status/events/ack/config_ack handlers: seq/boot
    handling, alarm→alert reconcile with dedupe keys `device:{device_id}:{code}`,
    LWT fresh-state window (5 s), `DEVICE_OFFLINE`, daily counters/actuator
    events, command completion/rejection/timeout.
  - `commands.py`, `alerts.py`, `engine.py`, `state_machine.py`, `registry.py`,
    `sweepers.py` — command dispatch/expiry (30 s TTL, duration+30 s completion
    grace), alert open/ack/resolve catalog, offline sweeper + config resync.
  - `repository.py` / `postgres_repository.py` — repository boundary and real
    psycopg implementation (per-thread connections, transactions, TLS default
    in `DATABASE_URL` — plaintext local only via local DSN; secret never
    logged, `WorkerConfig.safe_summary()` redacts password/DB URL).
  - `timeutil.py`, `serialize.py`, `constants.py`, `logging_setup.py`.
- `services/worker/tests/` — 14 test modules + fakes/fixtures, including
  `test_postgres_integration.py` (creates/drops a scratch DB, applies
  `supabase/migrations/0001_schema.sql`, runs `PostgresRepository` +
  `WorkerEngine`).
- `docs/handoffs/AGENT-A2.md` — this file.

## Configuration (env)

Required: `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`,
`DATABASE_URL` (`postgresql://...`), optional `SITE_ID` (UUID; restricts ingest
to one site), `MQTT_CA_PATH`, `MQTT_CLIENT_ID` (default `bridge-h0`),
`LOG_LEVEL`, `CONFIG_REPUBLISH_DELAY_S` (0–60, default 2). Local testing only:
`MQTT_ALLOW_PLAINTEXT=true` with `MQTT_HOST=127.0.0.1` (rejected for any
non-loopback host).

Deviation request (additive, documented in `docs/handoffs/deviations.md`):
worker uses direct Postgres (`DATABASE_URL` via psycopg, TLS enforced by the
connection string in production) instead of a Supabase service-role REST
client, so the same repository works against cloud Postgres and the local
test harness. Service-role/database credentials stay worker-only.

## Verification (run from repo root)

```powershell
$env:PYTHONIOENCODING='utf-8'
& D:\python_file\python.exe -m pytest services\worker\tests -q
# 202 passed, 8 skipped (integration skipped without TEST_DATABASE_URL)

$env:TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55432/postgres'
& D:\python_file\python.exe -m pytest services\worker\tests\test_postgres_integration.py -q
# 8 passed (real Postgres scratch DB + migrations)
```

- Local end-to-end via `qa/local_e2e.py` (amqtt loopback + worker + simulator +
  Postgres): telemetry ingest, config sync v1/`8a8224ba`, run_actuator 10 s
  accepted→running→completed with counters, low-rain critical alert + blocked
  state + forced command rejected `LOW_RAIN_WATER` (device ack), alert resolved
  on clear, and `DEVICE_OFFLINE` on graceful shutdown all passed.

## Known gaps / unverified

- Real managed MQTT broker over TLS 8883 with per-device ACLs and cloud
  Supabase Postgres were not reachable from the build environment; only
  loopback plaintext (explicit opt-in) + local Postgres were exercised.
- Worker HTTP API is out of H0 scope.
- `maintenance_timeout` event path is not implemented (H1 maintenance UI is out
  of H0).
