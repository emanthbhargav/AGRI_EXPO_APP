# Agent A3 handoff — H0 device simulator

Status: **COMPLETE** (145 unit tests + local MQTT/worker/Postgres E2E
verified; cloud broker TLS unverified).

The A3 subagent hit the free-usage limit after finishing code, fixtures and
tests but before writing README/handoff. The orchestrator verified the files,
ran the suite, exercised the simulator against the real local broker + worker
in `qa/local_e2e.py`, and wrote this handoff.

## Delivered paths

- `tools/simulator/farmloop_sim.py` — entrypoint.
- `tools/simulator/README.md` — usage notes.
- `tools/simulator/simcore/`
  - `engine.py` — pure `SimulatorEngine` implementing schema 1: state
    snapshots (sensors, actuators, alarms, mode, config_version/hash, day,
    counters), AUTO rules (soil 35/55, mist 55/65 with 30 s max, daily limits),
    manual 10–60 s runs, TTL/dedupe/limits, priority blocks
    (`IO_EXPANDER_FAULT` > `E_STOP_ENGAGED` > `LOW_RAIN_WATER` > `SUMP_LOW` >
    `DAILY_LIMIT` > `SENSOR_INVALID` > `COOLDOWN`), 5 s float debounce up
    / stable clear, 200 ms E-stop, aerator fail-safe ON / pause semantics
    (maintenance+model only, 60–600 s), E-stop cuts pumps/mist/return, model
    fish never live, command/config acks and event emission.
  - `state.py` — build state payload/fixtures helpers.
  - `config.py` — H0 default config + canonical hash (`8a8224ba`), validation
    for incoming `config` messages, config ack building.
  - `mqtt_adapter.py` — paho-mqtt v2 adapter: publishes retained status/state,
    LWT (`online:false`, reason `lwt`), subscribes `cmd` + `config`, TLS by
    default with CA/hostname verification; plaintext only with explicit
    `--plaintext-localhost` on `127.0.0.1`.
  - `cli.py` — interactive CLI + hotkeys (`w` rain low, `s` sump, `e` E-stop,
    `f` DHT fault, `p` soil fault, `o` expander fault, `t/T` tank temp, `c`
    clock, `status`, `q`), `--once`, `--mode MANUAL|AUTO` (default MANUAL so
    pumps stay off at boot), `--offline`, `--tick-ms`.
  - `control_api.py` — optional localhost-only HTTP control API
    (`GET /status`, `POST /scenario/<name>`: `low-rain`/`rain`, `sump-low`,
    `estop`, `dht-fault`, `soil-fault`, `expander-fault`, `clock-unsynced`,
    `tank-temp-high`, `tank-temp-low`, `reset`).
- `tools/simulator/fixtures/` — golden JSON fixtures for state, status online,
  LWT offline, command, ack accepted, config, config_ack applied, alarm event.
- `tools/simulator/scripts/make_fixtures.py` — regenerates fixtures.
- `tools/simulator/tests/` — `test_commands.py`, `test_config.py`,
  `test_scenarios.py`, `test_state_engine.py`.
- `docs/handoffs/AGENT-A3.md` — this file.

## Usage

```powershell
# local demo with the local broker + seeded site (device offline if no worker):
D:\python_file\python.exe tools\simulator\farmloop_sim.py `
  --host 127.0.0.1 --port 18883 --plaintext-localhost `
  --site-id 07361862-2d36-505b-b596-282f17a24f27 `
  --device-id fl-esp32-001 --mode MANUAL --control-port 18765
# trigger low rain:  curl -X POST http://127.0.0.1:18765/scenario/low-rain
```

Cloud/production settings come from env (`MQTT_HOST`, `MQTT_PORT` 8883,
`MQTT_CA_PATH`, `MQTT_DEVICE_USERNAME`/`MQTT_DEVICE_PASSWORD` or
`MQTT_USERNAME`/`MQTT_PASSWORD`, `SITE_ID`, `DEVICE_ID`). Plaintext is refused
everywhere except explicit `127.0.0.1` opt-in.

## Verification

```powershell
$env:PYTHONIOENCODING='utf-8'
& D:\python_file\python.exe -m pytest tools\simulator\tests -q
# 145 passed
```

- Cross-check: `services/worker/tests/test_simulator_fixtures_compat.py` loads
  these fixtures through worker pydantic models (passes).
- Local E2E `qa/local_e2e.py`: live telemetry at seq 3, config sync applied
  v1/`8a8224ba`, 10 s manual run completed, low-rain debounce opened
  `LOW_RAIN_WATER` alert and blocked zone, forced command rejected
  `LOW_RAIN_WATER`, clear resolved alert after 5 s debounce, graceful `q`
  shutdown produced retained offline status → `DEVICE_OFFLINE` alert.

## Known gaps / unverified

- No real broker TLS handshake or per-device ACL enforcement tested (local
  anonymous loopback only).
- Simulator is not intended to represent physical sensor noise/failure modes
  beyond the H0 scenarios.
- Physical rig behaviour remains A4/HITL (unverified).
