# AGENT-A10 (orchestrator integration) — ESP32 sensor bridge, demo auto-login, local rebuild

**Status:** software complete and tested; **hardware end-to-end link blocked by
the board's current firmware state** (see §4). Nothing committed by this
workstream's scripts; orchestrator commits as WP-10.

## 1. Delivered paths

- `services/esp32_bridge/` — `farmloop_esp32_bridge/{__init__,__main__,bridge}.py`,
  `run.py`, `tests/conftest.py`, `tests/test_bridge.py`, `README.md`.
- `scripts/run_local_demo.py` — new `--device-source simulator|esp32`,
  `--esp32-port`, `--esp32-baud` options; ESP32 mode starts the serial bridge
  instead of the simulator and waits for real-device telemetry.
- `Start_FarmLoop_ESP32.bat` — one-click local stack with the real ESP32.
- `app/lib/core/config/env.dart` — optional build-time `DEMO_EMAIL` /
  `DEMO_PASSWORD` fields and `demoAutoLoginAvailable`.
- `app/lib/features/auth/sign_in_screen.dart` — small **Sign in as demo**
  TextButton under the primary button, shown only when `DEMO_MODE=true` and
  both demo defines are non-empty; signs in through the normal auth controller.
- `app/lib/l10n/app_{en,hi,te}.arb` (+ regenerated `generated/`) — new
  `signInDemoButton` key (`Sign in as demo` / `डेमो के रूप में साइन इन करें` /
  `డెమోగా సైన్ ఇన్ చేయండి`); total 529 keys.
- `app/test/demo_login_test.dart` — 2 widget tests (button visible + signs in
  without typing; hidden without defines).
- `app/android/app/src/main/res/xml/network_security_config.xml` — added the
  current PC Wi-Fi IP `192.168.29.191` alongside `192.168.1.19`, loopback and
  emulator hosts (HTTPS still required for every other host).
- `services/esp32_bridge/README.md`, `docs/handoffs/AGENT-A10.md`.
- Updated docs: `demo_runbook.md` §0/§0.1, `deviations.md` D-17/D-18,
  `qa_report.md` §12, `bugs.md` L-12, `handoffs/README.md`,
  `ORCHESTRATION.md`, `qa/release/README.md`, `qa/release/SHA256SUMS.txt`,
  `h0_l10n_keys.md`, `i18n-review-needed.md`.

## 2. ESP32 serial bridge

The flashed Rev B firmware (`AGRI_SYNC`, observed `h0-0.1.0`, device
`fl-esp32-001`) has **no MQTT service** (`serial_cli.py`: remote MQTT is
"future"); it prints ASCII telemetry and exposes a USB serial CLI where `json`
returns the full schema-1 state snapshot and commands like `run z1 30`,
`stop all`, `mode manual`, `maint`, `pause aerator 60` control the same safety
domain functions.

`services/esp32_bridge` bridges this to the H0 MQTT contract:

- Polls `json` every 2 s, republishes schema-1 state on `.../state` (validated
  against worker `StateMessage` during live capture), publishes retained
  online status/LWT and ack messages.
- Subscribes `.../cmd`; enforces remote-contract checks the bench CLI skips
  (schema/device id, clock synced, expiry, dedupe by `cmd_id`, target/duration
  bounds, mode checks) and translates supported commands to serial CLI,
  emitting accepted/completed/rejected acks. Accepted manual runs complete from
  authoritative state (target seen on then off).
- Config messages are ignored (firmware has no serial config-apply); device
  info therefore shows firmware hash `a1b2c3d4` pending vs desired `8a8224ba`.
- Plaintext MQTT only allowed on loopback (`--plaintext-localhost`).
- Opening the CP210x port resets the ESP32 into safe MANUAL boot (outputs off,
  aerator fail-safe ON), as designed by the firmware.

## 3. Tests run

- `python -m pytest services/esp32_bridge/tests -q -W ignore` → **12 passed**
  (fake serial/MQTT harness; state parsing, status payloads, clock-sync
  rejection, expiry, device-id, duration/target, command translation,
  running→completed lifecycle, rejection passthrough, duplicate idempotency).
- `flutter analyze --no-pub` → **No issues found**.
- `flutter test --no-pub` → **33 passed** (31 existing + 2 new demo-login).
- Web rebuild `flutter build web --release` with local demo defines succeeded.
- APK rebuild `flutter build apk --release` with `SUPABASE_URL=http://192.168.29.191:54321`
  and demo defines succeeded → `qa/release/farmloop-h0-local-demo.apk`,
  60,146,756 bytes, SHA-256
  `f3688094557f7603b86d16a654bc31d70d3cdab80bc9aeaa5c122e06de0791c8`;
  manifest verified to reference `networkSecurityConfig`.
- Bridge process smoke connected to local MQTT and published online status
  accepted by the worker.

## 4. Live hardware inspection and blocker

- CP210x USB-UART on `COM3` detected; opening the port reset the board and
  showed **AGRI_SYNC (Farm Loop Rev B) firmware h0-0.1.0 device=fl-esp32-001**.
- First probe: 6 consecutive schema-1 JSON snapshots validated by
  `farmloop_worker.models.StateMessage` (same boot id):
  - `IO_EXPANDER_FAULT` active: MCP23017 not detected (`expander=not-ready/fault`);
    all zone/mist/return actuators `blocked_by=IO_EXPANDER_FAULT`; aerator
    `on=true, paused=false` (fail-safe).
  - Air sensor valid `29.0 °C`, `46–47 % RH` after warm-up; rain float OK
    (`low=false, valid=true`); IR zones valid; soil probes, sump, E-stop and
    tank temperature `valid=false` (no usable readings).
  - `clock_synced=false`, `ts_utc=null`, `day=null` (no WiFi/SNTP), so remote
    commands are rejected `CLOCK_UNSYNCED`; config hash `a1b2c3d4`.
- A stray `python -m serial.tools.miniterm COM3 115200` process held the port
  during the first bridge attempt (stopped by orchestrator). The USB device
  then dropped off the Windows bus (`CM_PROB_PHANTOM`), re-appeared, and the
  serial CLI now responds as **"D19 motor bench CLI ready. Motor is OFF."**
  (`D:\Agri_Expo_Hardware\main_motor_bench_backup.py`), i.e. the board is
  currently running the minimal bench motor firmware (D19/zone-4 only), not
  AGRI_SYNC. It has no schema-1 JSON or sensor telemetry.
- The orchestrator did **not** flash or overwrite the board's firmware (another
  bench/test session appears to be using it; flashing is a human/HITL action).
  Therefore the full app↔ESP32 live link could not be completed now. The local
  preview was left running with the **simulator** device source; once AGRI_SYNC
  is restored on the ESP32 and no serial monitor holds `COM3`, run
  `Start_FarmLoop_ESP32.bat` (or `run_local_demo.py --reset --device-source esp32`).

## 5. Known limitations

- No physical actuation/HITL sign-off: with the real board's IO expander fault
  and unsynced clock, app watering stays disabled/rejected by design. Fix the
  I2C expander/wiring and configure device time (WiFi/SNTP or local clock) to
  test real actuation safely; do not bypass firmware safety blocks.
- Local bridge cannot apply config pushes over serial (documented).
- Demo auto-login button embeds the local demo credentials into the local
  web/APK build via `--dart-define` (gitignored values, never committed); it is
  hidden when defines are absent and must not be used for cloud/production
  builds.
- APK was built/manifest-checked but not installed on a physical phone here;
  the phone must be on the same Wi-Fi and Windows Firewall must allow TCP 54321.
