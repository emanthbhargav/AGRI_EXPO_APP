# Farm Loop ESP32 USB-serial bridge (H0)

Bridges a real ESP32 running **AGRI_SYNC (Farm Loop Rev B) firmware** to the
Farm Loop H0 MQTT contract, so the app displays real sensor state instead of
simulator data. The app still never talks to the device or MQTT directly:

```
Flutter app -> local backend -> Postgres -> worker -> MQTT -> esp32_bridge -> USB serial (COM3) -> ESP32
```

## What the firmware exposes

The AGRI_SYNC firmware on the ESP32 (confirmed `h0-0.1.0`, device
`fl-esp32-001`) prints telemetry on USB serial at 115200 baud and provides a
service CLI. The bridge uses:

- `json` -> one line containing the full **schema-1 state snapshot** (validated
  against the worker's `StateMessage`), polled every 2 s.
- Local bench commands (`run z1 30`, `stop z1|mist|all`, `mode auto|manual`,
  `maint`, `exit-maint`, `pause aerator|return <sec>`) for worker commands.
  The bridge itself re-enforces the remote contract checks the bench CLI
  intentionally skips: schema/device id, **clock synced** (all commands are
  rejected `CLOCK_UNSYNCED` while the ESP32 time is unsynchronised),
  `expires_at` (`COMMAND_EXPIRED`), dedupe by `cmd_id`, duration/target/mode
  validation. The firmware still enforces safety blocks and actuation rules.

The bridge publishes `state`, `status` (retained online + LWT offline) and
`ack`; it subscribes to `cmd`. Config pushes are ignored because the serial
firmware has no config-apply command, so device info will show the firmware's
own config hash (`a1b2c3d4`) as applied and the seeded desired config
(`8a8224ba`) as pending.

## Run

One-command local stack with the ESP32 as the device source (from repo root):

```powershell
python scripts/run_local_demo.py --reset --device-source esp32 --esp32-port COM3
# or double-click Start_FarmLoop_ESP32.bat
```

Bridge only (with the local backend/worker/broker already running):

```powershell
python services/esp32_bridge/run.py `
  --port COM3 --baud 115200 `
  --site-id 07361862-2d36-505b-b596-282f17a24f27 --device-id fl-esp32-001 `
  --mqtt-host 127.0.0.1 --mqtt-port 18883 --plaintext-localhost
```

Opening the CP210x port resets the ESP32; the firmware boots into safe MANUAL
mode (pumps/mist/return off, aerator fail-safe on) and starts reporting. Keep
other serial monitors (e.g. `miniterm`) closed: only one reader should own the
port. Plaintext MQTT is restricted to `127.0.0.1` (local demo broker); do not
expose the local broker/backend to untrusted networks.

## Test

```powershell
$env:PYTHONIOENCODING='utf-8'
& D:\python_file\python.exe -m pytest services\esp32_bridge\tests -q -W ignore   # 12 passed
```

Tests cover state parsing, status payloads, clock-sync rejection, expiry,
device-id checks, duration/target validation, serial command translation,
accepted->completed lifecycle from authoritative state, rejection passthrough
(`REJECTED IO_EXPANDER_FAULT` etc.) and duplicate-command idempotency, with a
fake serial/MQTT harness (no hardware needed).

## Known hardware notes (observed 2026-12-18 with the attached board)

- ESP32 on CP210x `COM3` ran `AGRI_SYNC (Farm Loop Rev B) firmware h0-0.1.0`,
  device `fl-esp32-001`, schema-1 JSON validated by the worker models.
- Live readings: air `29.0 °C / 46–47 % RH`, rain float OK, IR zones valid;
  **`IO_EXPANDER_FAULT`** active (MCP23017 not detected on I2C; all pumps/mist/
  return blocked; aerator ON fail-safe); soil probes/sump/E-stop/tank temp
  reported invalid until wiring/fault is fixed. Clock was `unsynced` (no
  WiFi/SNTP), so remote commands would be rejected `CLOCK_UNSYNCED` even after
  the expander fault is resolved.
- The USB device later dropped off the bus (`COM3` phantom) during testing;
  reconnect the cable and run the launcher again. The launcher fails with a
  clear timeout if no ESP32 telemetry arrives; use the simulator launcher for a
  software-only preview.
