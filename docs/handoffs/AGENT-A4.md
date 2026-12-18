# AGENT-A4 Handoff — Firmware Rev B (H0)

**Owner:** A4
**Status:** **SOFTWARE-TESTED; PHYSICAL HITL PENDING.** CPython logic suite and
syntax compile are green. No ESP32/MicroPython hardware was available, so
every BP-09 TP-01..TP-13 item is **NOT PHYSICALLY VERIFIED** (see
`docs/handoffs/firmware_hitl.md`).

## 1. Delivered paths

All writes are limited to `firmware/**` and the two A4 handoff docs below.
Frozen planning docs (`README.md`, `docs/00`–`docs/07`, `design/tokens.json`,
`blueprints/**`) and other agents' paths were not edited.

```text
firmware/
  boot.py                         # early safe direct-output assertion (GPIO16-19, 23 LOW)
  main.py                         # boot order, NVS config/mode/counters, HAL/service wiring
  secrets.example.py              # placeholders only (no real secrets)
  README.md                       # flash/provision/service commands, safety summary, gaps
  config/defaults.json            # H0 config v1, exact fields, config_hash 8a8224ba
  farmloop/
    __init__.py
    domain/                       # pure CPython-testable logic, no machine/network imports
      __init__.py, constants.py, timeutil.py, config.py, safety.py, rules.py,
      modes.py, alarms.py, counters.py, commands.py, telemetry.py, engine.py
    hal/                          # MicroPython ESP32 + MCP23017 adapters
      __init__.py, board.py, adc.py, dht11.py, ds18b20.py, float_switch.py,
      ir.py, mcp23017.py, nvs.py, outputs.py, watchdog.py
    services/                     # MicroPython services
      __init__.py, wifi_service.py, clock_service.py, mqtt_service.py,
      telemetry_service.py, command_service.py, config_service.py,
      sensors.py, control.py, provisioning.py
  tests/
    conftest.py, helpers.py
    test_ut01_soil.py .. test_ut08_config.py      # UT-01..UT-08
    test_safe_rules.py                            # named test_safe_01..15
    test_alarms.py, test_counters.py,
    test_contract_payloads.py, test_services.py   # contract/behaviour/service coverage
docs/handoffs/
  AGENT-A4.md                     # this handoff
  firmware_hitl.md                # BP-09 TP-01..TP-13 mapping, all pending human sign-off
```

## 2. Commands run and results

Environment: Windows PowerShell, working directory `D:\SIgma porject`,
`D:\python_file\python.exe` (CPython 3.14.4).

| Command | Result |
|---|---|
| `$env:PYTHONIOENCODING='utf-8'; & 'D:\python_file\python.exe' -m pytest firmware/tests -q` | **133 passed, 0 failed** in 0.99 s. Only warning: pre-existing `pytest-asyncio` deprecation about unset `asyncio_default_fixture_loop_scope` (unrelated to firmware). |
| `Get-ChildItem firmware -Recurse -Filter *.py \| ForEach-Object { & 'D:\python_file\python.exe' -m py_compile $_.FullName }` | **PY_COMPILE_OK** — every firmware `.py` file syntax-compiles under CPython. HAL/services are syntax-checked only; they require MicroPython to execute. |

Test coverage highlights:

- **UT-01..UT-08:** clearly named tests in `test_ut01_soil.py` through
  `test_ut08_config.py`.
- **SAFE-01..SAFE-15:** one clearly named `test_safe_NN_...` per rule in
  `test_safe_rules.py`, covering rain/sump/E-stop blocks, fail-safe aerator,
  maintenance-only bounded pauses, boot safe levels (fake `machine` module),
  expander fault, DHT invalid mist cutoff, manual watering under
  `SENSOR_INVALID`, run limits, cooldown/daily cap, command TTL/uniqueness,
  absence of any cistern→tank path, watchdog reboot semantics before valid
  sensors, and return-pump pause rules.
- **Contract/alarms/counters/services:** exact schema-1 fields/enums,
  sequence wraparound, payload builders, alert timings/hysteresis
  (3/5 s floats, 200/200 ms E-stop, DHT 3/3, soil 30/10 s, tank 10 s + 0.5 °C
  hysteresis, tank sensor 2 fails/15 s/3 valid, clock >30 s, expander 3 OK),
  Asia/Kolkata midnight rollover, dedupe 32-entry/TTL, IR 10 s rate limit,
  config apply/reject and ack flows, MQTT fake telemetry ordering/cadence.

## 3. Summary of implementation decisions

- **Pure domain layer:** `farmloop/domain/**` avoids `datetime` (manual civil
  date/ISO helpers in `timeutil.py`) and hardware/network imports; MicroPython
  compatibility imports (`ujson`/`uhashlib`/`uos`) fall back to CPython stdlib.
- **Config v1:** `config/defaults.json` matches docs/05 §6.1 with canonical
  SHA-256 prefix `8a8224ba`. Device boots with compiled defaults at
  `config_version=0` so backend config v1 applies cleanly; malformed structural
  input maps to `CONFIG_INVALID`, bounds/contract violations to
  `CONFIG_OUT_OF_RANGE`; storage failures preserve the previous config.
  `livestock_mode="live"` is accepted per contract but H0 defaults to `model`;
  pause commands reject `LIVESTOCK_PROTECTED` when live.
- **Relay/polarity:** K1–K4 GPIO16–19 (irrigation zones), K5 GPIO23 (mist),
  K6/K7/K8 MCP GPA0/GPA1/GPA2 (return/aerator/spare). K7 is NC: de-energised
  means aerator powered; `aerator.on` means power supplied via fail-safe path,
  not measured airflow. `boot.py` asserts LOW (active-high baseline); `main.py`
  re-applies configured `driver.active_high` after config load. MCP OLAT=0 is
  written before IODIR so boot never glitches relays.
- **Safety blocks:** priority order `IO_EXPANDER_FAULT`, `E_STOP_ENGAGED`,
  `LOW_RAIN_WATER`, `SUMP_LOW`, `SENSOR_INVALID`, `DHT_INVALID`,
  `DAILY_LIMIT`, `COOLDOWN`. Hard blocks apply immediately; alarm edges use
  the catalog debounce. `SENSOR_INVALID` blocks AUTO irrigation only; manual
  watering remains allowed unless another safety block applies (SAFE-09).
- **Commands:** 30 s TTL, synced-clock requirement, per-boot dedupe cache
  (32 entries, 10 min), unique command constraints; unknown types/targets and
  malformed payloads return the frozen rejection codes. `stop_irrigation`
  never touches return pump/aerator; `stop_actuator` is limited to
  `RUN_TARGETS`. Pause commands are MAINTENANCE + model only, 60–600 s,
  auto-resume on expiry/exit/fault; cancel-pause on leaving maintenance.
  Actuator `completed` events/acks only on genuine completion; safety
  interruption yields `failed` ack without `actuator.completed`.
- **Boot semantics:** `record_boot` emits `boot` (`data.reset_cause`); stored
  `MAINTENANCE` is never restored (boots `MANUAL`, emits
  `maintenance.aborted_on_boot` and `mode.changed` source `boot`); valid stored
  `AUTO`/`MANUAL` restored; initial state has no actuation before valid sensor
  samples and control-loop readiness. Watchdog is 30 s and fed only at the end
  of the successful control cycle; counters persist at most every 60 s and on
  stop, with local-midnight rollover.
- **IR:** informational only, never actuates; rising edge emits
  `ir.detected {zone, rate_limited:false}` with 10 s per-zone rate limit.
- **Services:** 100 ms cooperative asyncio loop; bit-banged DS18B20 1-Wire with
  CRC8; MQTT over TLS via `umqtt.robust`/`umqtt.simple` with
  `ssl.CERT_REQUIRED` and optional CA; no plaintext fallback; Wi-Fi
  non-blocking reconnect with 2–30 s backoff; SNTP plausibility year ≥2025;
  telemetry publishes retained state on dirty/30 s cadence, periodic state each
  5 s, and preserves event ordering across publish failures; NVS provisioning
  with CRC-protected blobs; secrets are never logged/published.

## 4. Known gaps and limitations

- **No physical verification of any kind.** All TP-01..TP-13 items are open
  in `docs/handoffs/firmware_hitl.md`; no 24-hour soak was run.
- **No MicroPython toolchain/device execution.** `hal/**` and `services/**`
  were reviewed and CPython syntax-compiled, but not executed on ESP32
  MicroPython. API assumptions include `machine`, `network`, `ssl`, `dht`,
  `esp32.NVS`, `uasyncio`, `ujson`, `umqtt.robust`/`simple`; device firmware
  version and TLS stack need confirmation by the human integrator.
- **TLS hostname verification:** chain verification (`CERT_REQUIRED`) is
  enabled, but some ESP32 MicroPython builds do not verify the TLS hostname.
  Confirm on the chosen build before pilot; do not add plaintext fallback.
- **Blocking risk:** MQTT connect/TLS handshake runs inside the cooperative
  loop and may briefly block it; the 30 s watchdog is the backstop. Wi-Fi
  association itself is non-blocking.
- **DS18B20** bit-banged timing and accuracy require TP-10 hardware check.
- **Active-low driver boards:** `boot.py` baseline is LOW; hardware pulldowns
  and wiring must match docs/03 §6.2; `main.py` switches polarity after config
  load.
- **No OTA, no BLE/SoftAP provisioning** in H0 (NVS or `secrets.py` only).
- **Aerator** has no airflow/current feedback; `aerator.on` only indicates
  fail-safe power path. **Live-stock mode** is contract-accepted but not a
  readiness claim; do not stock fish.
- **Optional maintenance timeout** (`mode.changed` source
  `maintenance_timeout`) is not implemented in H0; docs/03 §8.1 marks it
  optional and exit/reboot/expiry paths are implemented.
- **H0 service CLI/toggle:** firmware exposes MQTT commands and REPL
  provisioning helpers; there is no H0 physical "toggle each relay"
  service-CLI command (TP-05 bench procedure needs a controlled harness/REPL
  per BP-09 safety mantra).

## 5. Open requests for orchestrator / human integrator

1. **Execute physical HITL** on the real ESP32-WROOM-32 + MCP23017 Rev B rig
   using `docs/handoffs/firmware_hitl.md`; record pass/fail and sign each TP.
   Do not connect pumps/mist until TP-04 and TP-05 pass.
2. **Confirm device MicroPython build capabilities** (`umqtt.robust` with
   `clean_session=False`, `ssl.CERT_REQUIRED`/CA support and hostname
   verification, `esp32.NVS`, `uasyncio`) and provision real Wi-Fi/MQTT
   credentials plus broker CA without committing secrets.
3. **Run a 24 h soak** (TP-13) with Wi-Fi/broker/power interruptions and
   verify counters persist every 60 s/on stop and no watchdog reset loop.
4. **Interoperability:** optional end-to-end check of firmware payloads
   against worker/simulator contract fixtures (A2/A3/A8) using a local TLS
   broker; no cloud credentials were available in this environment.
