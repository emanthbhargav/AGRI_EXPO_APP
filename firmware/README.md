# Farm Loop Control Unit Rev B — Firmware (H0)

MicroPython firmware for the ESP32-WROOM-32 + MCP23017 Rev B controller.
Pure-Python domain logic lives in `farmloop/domain/` (CPython-testable, no
hardware or network imports). HAL and network adapters live in
`farmloop/hal/` and `farmloop/services/`.

**Hardware status: NOT physically verified.** All HITL items in
`docs/handoffs/firmware_hitl.md` are pending a human with the rig. Do not
power pumps or the mist maker until TP-04 and TP-05 pass.

## Layout

```text
firmware/
  boot.py                 # early safe output assertion (GPIO16-19, 23 LOW)
  main.py                 # boot order + wiring of HAL/services/control loop
  secrets.example.py      # placeholders only; copy to secrets.py on device
  config/defaults.json    # H0 config v1 + config_hash 8a8224ba
  farmloop/
    domain/               # pure logic: constants, config, safety, rules,
                          # modes, alarms, counters, commands, telemetry, engine
    hal/                  # board, adc, dht11, ds18b20, float_switch, ir,
                          # mcp23017, outputs, nvs, watchdog (MicroPython)
    services/             # wifi, clock (SNTP), mqtt (TLS/LWT), telemetry,
                          # command, config, sensors, control, provisioning
  tests/                  # CPython pytest suite (UT-01..UT-08, SAFE-01..SAFE-15)
```

## CPython tests

From the repository root:

```powershell
$env:PYTHONIOENCODING='utf-8'
D:\python_file\python.exe -m pytest firmware/tests -q
Get-ChildItem firmware -Recurse -Filter *.py | ForEach-Object { & 'D:\python_file\python.exe' -m py_compile $_.FullName }
```

The tests exercise the pure domain modules plus a fake relay/MCP mapping.
HAL/service modules are syntax-checked only on CPython; they require
MicroPython.

## Requirements on the device

- ESP32-WROOM-32 (classic) with MicroPython ESP32 build that provides
  `machine`, `network`, `ssl`, `dht`, `esp32.NVS`, `uasyncio`, `ujson`.
- `umqtt.robust` (preferred) or `umqtt.simple` on the device filesystem.
  `umqtt.robust` with `clean_session=False` preserves the QoS 1 session.
- Do not use a WROVER module unless K1-K4 are moved off GPIO16/17 (see
  docs/03 section 4.3).
- TLS chain verification is always enabled (`ssl.CERT_REQUIRED`); plaintext
  MQTT is not implemented. Some ESP32 MicroPython builds cannot verify the
  TLS hostname — see Known gaps.

## Flash

```powershell
# Erase + flash MicroPython for ESP32 (version pinned by the human integrator)
esptool.py --chip esp32 erase_flash
esptool.py --chip esp32 --baud 460800 write_flash -z 0x1000 ESP32_GENERIC-<version>.bin

# Copy firmware (adjust serial port)
mpremote connect COM5 cp boot.py :boot.py
mpremote connect COM5 cp main.py :main.py
mpremote connect COM5 cp -r farmloop :farmloop
mpremote connect COM5 mkdir :config
mpremote connect COM5 cp config/defaults.json :config/defaults.json
# after provisioning secrets.py locally (never commit it):
mpremote connect COM5 cp secrets.py :secrets.py
mpremote connect COM5 reset
```

`config/defaults.json` matches docs/05 section 6.1 exactly with
`config_hash` computed over canonical JSON excluding `config_hash`. The
device boots with compiled defaults at `config_version=0`; the backend's
retained config v1 is applied and persisted to NVS on first connect.

## Provisioning (H0)

BLE/SoftAP provisioning is H1, not H0. Two H0 options:

1. **`secrets.py` on the device** — copy `secrets.example.py` to `secrets.py`,
   replace every `CHANGE_ME` value, and upload it as `/secrets.py` (the loader
   also accepts `/config/secrets.py`). Never commit the populated file.
2. **NVS via USB REPL** — write keys in the `farmloop` NVS namespace:

```python
from farmloop.services.provisioning import ProvisioningService
p = ProvisioningService()
p.write_secret("wifi_ssid", "REPLACE_ME")
p.write_secret("wifi_pass", "REPLACE_ME")
p.write_secret("mqtt_host", "REPLACE_ME")
p.write_secret("mqtt_port", "8883")
p.write_secret("mqtt_user", "dev-fl-esp32-001")
p.write_secret("mqtt_pass", "REPLACE_ME")
p.write_secret("site_id", "REPLACE_ME")
p.write_secret("device_id", "fl-esp32-001")
# optional: p.write_secret("mqtt_ca", "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n")
```

NVS values take precedence over `secrets.py`. Secrets are stored as
CRC-protected blobs and are never logged or published.

## Service commands (USB REPL / `mpremote`)

```powershell
mpremote connect COM5 repl
```

```python
# Device is running under main.py; Ctrl-C interrupts it (watchdog resets if
# control loop stops feeding it). Use Ctrl-D to soft reboot.
# Provisioning helpers:
from farmloop.services.provisioning import ProvisioningService
p = ProvisioningService()
p.is_provisioned()
p.load_settings()          # keys/values; do not paste output into logs
p.erase_all()

# Inspect config/defaults on CPython:
#   from farmloop.domain.config import default_config
```

Normal operation is via MQTT/TLS (`farmloop/v1/sites/<site>/devices/<id>/…`):
`state`, `status`, `events`, `ack`, `config_ack` outbound; `cmd`, `config`
inbound. Commands: `set_mode`, `run_actuator`, `stop_actuator`,
`stop_irrigation`, `enter_maintenance`, `exit_maintenance`, `pause_aerator`,
`pause_return_pump`. Commands expire after 30 s (`COMMAND_EXPIRED`) and are
rejected while the clock is unsynchronised (`CLOCK_UNSYNCED`).

## Safety summary implemented in logic

- Relay map K1-K4 GPIO16-19 (irrigation zones 1-4), K5 GPIO23 (mist),
  K6 MCP GPA0 (return pump), K7 MCP GPA1 (aerator, NC: de-energised = ON),
  K8 MCP GPA2 (spare). MCP23017 at 0x20, SDA21/SCL22; GPB0 sump low,
  GPB1 E-stop sense (HIGH = fault/low/engaged, fail-safe).
- `LOW_RAIN_WATER` blocks all irrigation (auto and manual).
- `SUMP_LOW` blocks return pump; `E_STOP_ENGAGED` and `IO_EXPANDER_FAULT`
  block irrigation, mist, return and spare; aerator remains fail-safe ON.
- `DHT_INVALID` blocks mist immediately (auto and manual).
- `SENSOR_INVALID` blocks automatic irrigation only; manual watering remains
  allowed when no other block applies.
- Aerator/return-pump pauses only in `MAINTENANCE`, `livestock_mode=model`,
  60-600 s, auto-resume on expiry/exit/fault; rejected when `live`.
- Daily runtime counters roll over at Asia/Kolkata local midnight
  (UTC+05:30, no DST) and persist to NVS at most every 60 s and on stop.
- Watchdog 30 s fed only by the control loop after sampling, control, relay
  drive and telemetry have run; boot outputs inactive and mode MANUAL unless
  a valid stored AUTO/MANUAL exists (stored MAINTENANCE is never restored).

## Known gaps / not verified

- **No physical hardware verification.** HITL checklist
  (`docs/handoffs/firmware_hitl.md`) is pending for every TP item.
- **TLS hostname verification:** chain verification (`CERT_REQUIRED`) is
  implemented; some ESP32 MicroPython builds lack hostname checking. Confirm
  on the chosen build before pilot; do not fall back to plaintext.
- **MQTT connect/reconnect** runs from the cooperative loop and a TLS
  handshake can briefly block the loop; the 30 s watchdog is the backstop.
  Wi-Fi association itself is non-blocking with 2-30 s backoff.
- **DS18B20** uses a bit-banged 1-Wire driver with CRC8; timing must be
  verified on hardware (TP-10). 12-bit conversion waits 750 ms asynchronously.
- **`boot.py` polarity:** it asserts LOW (active-high baseline) before config
  is loaded. An active-low driver board needs hardware pulldowns reworked per
  docs/03 section 6.2; `main.py` applies `driver.active_high` as soon as
  config is loaded.
- **No OTA, no BLE provisioning** in H0 (H1/H2).
- **No airflow/current feedback** for the aerator: `aerator.on` means power
  is supplied via the fail-safe path, not measured airflow.
- **No live-stock readiness:** live mode only rejects pauses; do not stock
  fish (docs/03 section 14.1).
- `tools/simulator`, worker, DB and app are owned by other agents; firmware
  tests are self-contained CPython tests.
