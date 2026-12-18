# Farm Loop H0 — Demo Runbook

This runbook covers (A) the local loopback verification stack (Postgres +
amqtt + worker + simulator, no cloud credentials) and (B) the cloud/device
demo path (Supabase + managed TLS MQTT + Android device/emulator).

> **Honesty note:** No cloud Supabase credentials, managed MQTT broker
> credentials, Android emulator/device, or physical Rev B rig are available in
> this environment. The local stack below was verified. The cloud steps and the
> 8-step live app journey are written from the frozen plan/contracts and are
> **unverified locally** — see `qa_report.md` for the exact unverified list.
> Never present a local/simulated step as a cloud pass.

All commands are PowerShell from the repo root `D:\SIgma porject` unless noted.
Tool paths:

```powershell
$PY = 'D:\python_file\python.exe'
$GIT = 'C:\Program Files\Git\cmd\git.exe'
$env:PATH = 'C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin;D:\tools\android-sdk\platform-tools;' + $env:PATH
$env:JAVA_HOME = 'D:\tools\jdk17'
$env:ANDROID_HOME = 'D:\tools\android-sdk'
$env:ANDROID_SDK_ROOT = 'D:\tools\android-sdk'
$env:PYTHONIOENCODING = 'utf-8'
```

Seeded IDs (deterministic):

- Site: `07361862-2d36-505b-b596-282f17a24f27` (`Farm Loop Model Farm`)
- Device: `fl-esp32-001`
- Demo account email: `demo@farmloop.local` (password supplied via
  `DEMO_PASSWORD`, never committed)
- Config: version `1`, canonical hash `8a8224ba`

---

## 0. Quick start ? one-command local full stack (PC preview + LAN Android)

No cloud account is needed. This starts PostgreSQL-backed demo data, the local
Supabase-compatible auth/REST/RPC backend, the MQTT broker, the bridge worker
and the device simulator in one command.

1. One-time setup: copy `.env.local.example` to `.env.local` and replace
   `DEMO_PASSWORD` with a local-only password (never commit `.env.local`); the
   current workspace already has a `.env.local` with the demo credentials.
   Optional local ports/DSN/JWT secret live in the same file.
2. Start the stack (PowerShell from the repo root, or double-click
   `Start_FarmLoop_Demo.bat`):

   ```powershell
   $env:PYTHONIOENCODING = 'utf-8'
   & D:\python_file\python.exe scripts\run_local_demo.py --reset
   # --reset = fresh demo database each time; omit it to keep your play data.
   # --no-browser stops the launcher opening the PC preview automatically.
   ```

   Wait for `Farm Loop local demo is running.` The launcher prints:
   - PC preview: `http://127.0.0.1:54321/` (Flutter web build served by the
     local backend)
   - LAN preview/API: `http://<PC-LAN-IP>:54321/` (currently
     `http://192.168.29.191:54321/`)
   - Demo email from `.env.local` (`demo@farmloop.local`); password is
     `DEMO_PASSWORD` from `.env.local` (never printed or committed)
   - Simulator control API `http://127.0.0.1:18765/` and logs in
     `qa/local_demo_logs/`.

   Keep this terminal/window open while using the app; `Ctrl+C` stops
   backend, simulator, worker and broker cleanly.
3. **PC preview:** open `http://127.0.0.1:54321/` in a browser and sign in with
   the demo account ? or tap the small **Sign in as demo** button under the
   Sign in button (present when the build includes `DEMO_EMAIL`/`DEMO_PASSWORD`
   dart-defines from `.env.local`, see D-18). Live device updates use the app's
   3-second polling fallback in this local preview because the local backend
   does not implement Realtime websockets (`/realtime/v1/**` returns 426; see
   D-13). The cloud Supabase path still uses Realtime + polling fallback.
4. **Android demo APK (primary mobile artifact):**
   `qa/release/farmloop-h0-local-demo.apk` is a release build configured for
   `SUPABASE_URL=http://192.168.29.191:54321` with cleartext allowed only for the
   local demo hosts (D-15/D-16). Install it with
   `adb install -r qa\release\farmloop-h0-local-demo.apk` or copy it to the
   phone. The phone must be on the **same Wi-Fi** as the PC running the stack;
   allow inbound TCP 54321 in Windows Firewall if prompted (admin PowerShell:
   `New-NetFirewallRule -DisplayName "Farm Loop local backend" -Direction Inbound -LocalPort 54321 -Protocol TCP -Action Allow`).
   If your PC's LAN IP changes, update `192.168.29.191` in
   `app/android/app/src/main/res/xml/network_security_config.xml` and rebuild
   the APK/web with the new `SUPABASE_URL` (see step 5), then restart the
   stack. The APK was built and manifest-checked but not installed on a
   physical phone in this environment.
5. **Rebuild PC web or mobile APK** (from `app/`; JDK 17 + Android SDK already
   configured here):

   ```powershell
   $env:PATH = 'C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin;D:\tools\android-sdk\platform-tools;' + $env:PATH
   $env:JAVA_HOME='D:\tools\jdk17'; $env:ANDROID_HOME='D:\tools\android-sdk'; $env:ANDROID_SDK_ROOT='D:\tools\android-sdk'
   # Optional demo auto-login button: read local-only values without printing them:
   $demo = @{}; Get-Content ..\.env.local | ForEach-Object { if ($_ -match '^([A-Za-z0-9_]+)=(.*)$') { $demo[$Matches[1]] = $Matches[2] } }
   # PC web preview (served by the local backend from app/build/web):
   flutter build web --release `
     --dart-define=SUPABASE_URL=http://127.0.0.1:54321 `
     --dart-define=SUPABASE_ANON_KEY=local-anon-key `
     --dart-define=SITE_ID=07361862-2d36-505b-b596-282f17a24f27 `
     --dart-define=DEVICE_ID=fl-esp32-001 --dart-define=DEMO_MODE=true `
     --dart-define=DEMO_EMAIL=$($demo['DEMO_EMAIL']) --dart-define=DEMO_PASSWORD=$($demo['DEMO_PASSWORD'])
   # Local-demo mobile APK (use the PC LAN IP; update network_security_config.xml if it changes):
   flutter build apk --release `
     --dart-define=SUPABASE_URL=http://192.168.29.191:54321 `
     --dart-define=SUPABASE_ANON_KEY=local-anon-key `
     --dart-define=SITE_ID=07361862-2d36-505b-b596-282f17a24f27 `
     --dart-define=DEVICE_ID=fl-esp32-001 --dart-define=DEMO_MODE=true `
     --dart-define=DEMO_EMAIL=$($demo['DEMO_EMAIL']) --dart-define=DEMO_PASSWORD=$($demo['DEMO_PASSWORD'])
   ```

   The **Sign in as demo** button is shown only when `DEMO_MODE=true` and both
   `DEMO_EMAIL`/`DEMO_PASSWORD` defines are non-empty. Omitting those defines
   (normal/cloud builds) hides the button and compiles no credentials.
6. **Trigger scenarios:** POST to the simulator control API, e.g. low rain on:
   `Invoke-RestMethod -Method Post http://127.0.0.1:18765/scenario/low-rain -ContentType application/json -Body '{}'`
   (repeat to clear; other scenarios: `sump-low`, `estop`, `tank-temp-high`,
   `reset`). If running the simulator interactively, hotkeys `w/s/e/...` work
   too.
7. **Backend only** (API + static web, without broker/worker/simulator):

   ```powershell
   & D:\python_file\python.exe services\local_backend\run.py `
     --port 54321 --dsn postgresql://postgres@127.0.0.1:55432/farmloop_demo --static-dir app/build/web
   ```

8. **Tests for the local backend:** `python -m pytest services/local_backend/tests -q`
   (22 tests; creates/drops a scratch DB, real RLS + RPCs, real Dart client
   smoke covered in `AGENT-A9.md`). Reset/reseed DB only:
   `python scripts/local_db.py reset --db farmloop_demo --admin-dsn postgresql://postgres@127.0.0.1:55432/postgres`
   then `DEMO_EMAIL=... DEMO_PASSWORD=... python scripts/seed_h0.py --local-dsn postgresql://postgres@127.0.0.1:55432/farmloop_demo`.

### 0.1 Real ESP32 sensors instead of the simulator

The ESP32 on USB (CP210x `COM3`) is supported as the device source through the
serial bridge `services/esp32_bridge/`:

```powershell
# Simulator is replaced by the real ESP32 (AGRI_SYNC Rev B firmware required):
& D:\python_file\python.exe scripts\run_local_demo.py --reset --device-source esp32 --esp32-port COM3
# or double-click Start_FarmLoop_ESP32.bat
```

How it works: the bridge opens `COM3` at 115200 baud, polls the firmware's
schema-1 `json` snapshot every 2 s, publishes it to MQTT (`state`/`status`),
forwards app `cmd` messages to the firmware serial CLI and publishes contract
`ack`s (clock-sync, expiry, device-id, dedupe and duration/target checks are
enforced by the bridge; firmware safety blocks always apply). The app itself
still talks only to the local backend. Keep other serial monitors closed so
only the bridge owns `COM3`. Opening the port resets the ESP32 into safe boot
(pumps/mist/return off, aerator fail-safe on).

**Hardware state observed 2026-12-18 on the attached board (AGRI_SYNC
`h0-0.1.0`, device `fl-esp32-001`):** schema-1 JSON was read and validated by
the worker models; live air sensor `29.0 ?C / 46?47 % RH`, rain float OK, IR
valid; **`IO_EXPANDER_FAULT` active** (MCP23017 not detected: all pumps, mist
and return blocked; aerator ON fail-safe), soil/sump/E-stop/tank sensors
invalid; clock `unsynced` (no WiFi/SNTP) so remote commands are rejected
`CLOCK_UNSYNCED`. Later the board was found running a minimal **D19 motor bench
CLI** instead of AGRI_SYNC, so app sensor-link verification had to wait for the
AGRI_SYNC firmware to be restored. The local preview was left running with the
simulator device source meanwhile. See `services/esp32_bridge/README.md` and
`docs/handoffs/AGENT-A10.md`.

---

## A. Local verification stack (no cloud required)

Prerequisites: local PostgreSQL 16 running on `127.0.0.1:55432` (trust auth,
user `postgres`; portable server under `D:\tools\pgsql`, data dir
`C:\Users\user\AppData\Local\Temp\opencode\pgdata`), Python packages
(`psycopg`, `paho-mqtt`, `pydantic`, `httpx`, `pytest`, `pytest-asyncio`) and
`amqtt` CLI at `D:\python_file\Scripts\amqtt.exe`. Outbound internet is not
needed once packages are installed.

### A1. Create/reset and seed the local database

```powershell
# Choose a local-only password that is not a template placeholder
# (never commit it; do not reuse a real password).
$env:DEMO_EMAIL = 'demo@farmloop.local'
$env:DEMO_PASSWORD = 'local-demo-only-<random>'

# Fresh schema + bootstrap roles + migrations 0001-0004
& $PY scripts\local_db.py reset --db farmloop --admin-dsn postgresql://postgres@127.0.0.1:55432/postgres

# Deterministic, idempotent seed (org, site, user, device, config v1, flows,
# seeded A/B trial with 7 days history, 3 demo water tests + warning alert)
& $PY scripts\seed_h0.py --local-dsn postgresql://postgres@127.0.0.1:55432/farmloop
```

Other DB lifecycle commands: `local_db.py init --db farmloop` (create if
missing + migrations), `local_db.py apply --db farmloop` (migrations only).
`seed_h0.py` is safe to re-run; it preserves live device state / today's live
runtime rows.

Note: local DSN mode writes `auth.users` directly (pgcrypto bcrypt). Plain
local Postgres (Section A) has no auth/REST server on its own; for the real
app UI use Section 0's local backend (`services/local_backend`, which provides
GoTrue-subset auth, PostgREST-style reads/RPCs with real RLS, and serves the
Flutter web build). The Section 0 backend has no Realtime websocket (polling
fallback) and is for local demo use only; cloud Supabase remains the
production path.

### A2. Start the local MQTT broker (loopback only)

```powershell
# Terminal 1 — anonymous plaintext loopback broker on 127.0.0.1:18883
& 'D:\python_file\Scripts\amqtt.exe' -c qa\local_broker.yaml
```

`qa/local_broker.yaml` is anonymous and loopback-only. Never bind it to a
non-loopback interface. Production is TLS 8883 with certificate + hostname
verification and per-device/bridge ACLs.

### A3. Start the bridge worker

```powershell
# Terminal 2
cd D:\SIgma porject\services\worker
$env:PYTHONIOENCODING = 'utf-8'
$env:MQTT_HOST = '127.0.0.1'
$env:MQTT_PORT = '18883'
$env:MQTT_USERNAME = 'local-demo'
$env:MQTT_PASSWORD = 'local-demo-not-a-secret'
$env:MQTT_ALLOW_PLAINTEXT = 'true'   # allowed only because host is 127.0.0.1
$env:DATABASE_URL = 'postgresql://postgres@127.0.0.1:55432/farmloop'
$env:SITE_ID = '07361862-2d36-505b-b596-282f17a24f27'
$env:LOG_LEVEL = 'INFO'
& 'D:\python_file\python.exe' -m farmloop_worker --check-config
& 'D:\python_file\python.exe' -m farmloop_worker
```

`--check-config` prints a safe summary (secrets redacted). The worker needs
outbound MQTT/Postgres only; no inbound ports. `Ctrl+C` stops cleanly.

### A4. Start the device simulator

```powershell
# Terminal 3 (repo root)
$env:PYTHONIOENCODING = 'utf-8'
# Ensure no bridge credentials leak into the simulator device session:
Remove-Item Env:MQTT_USERNAME,Env:MQTT_PASSWORD,Env:MQTT_DEVICE_USERNAME,Env:MQTT_DEVICE_PASSWORD -ErrorAction SilentlyContinue
& $PY tools\simulator\farmloop_sim.py `
  --host 127.0.0.1 --port 18883 --plaintext-localhost `
  --site-id 07361862-2d36-505b-b596-282f17a24f27 --device-id fl-esp32-001 `
  --mode MANUAL --control-port 18765 --tick-ms 100
```

`--mode MANUAL` keeps pumps off at boot until commanded. Plaintext is accepted
only with `--plaintext-localhost` on `127.0.0.1`.

Interactive hotkeys (type and press Enter):

| Key | Effect |
|---|---|
| `w` | Toggle rain tank low (press once = low; press again = refill; 5 s stable clear debounce) |
| `s` | Toggle sump low |
| `e` | Toggle E-stop |
| `f` | Toggle DHT fault |
| `p` | Toggle soil zone 3 fault |
| `o` | Toggle IO expander fault |
| `t` / `T` | Tank temperature -1 °C / +1 °C |
| `c` | Toggle clock sync |
| `status` | Print full state JSON + scenario status |
| `q` | Quit (publishes retained offline status so worker opens `DEVICE_OFFLINE`) |

Optional localhost-only HTTP control API (when `--control-port` is set):

```powershell
Invoke-RestMethod http://127.0.0.1:18765/status
Invoke-RestMethod -Method Post http://127.0.0.1:18765/scenario/low-rain   # toggle
Invoke-RestMethod -Method Post http://127.0.0.1:18765/scenario/reset
# Other names: sump-low, estop, dht-fault, soil-fault, expander-fault,
# clock-unsynced, tank-temp-high, tank-temp-low, rain
```

This API is a QA/demo aid only; it is not part of the device contract — MQTT
remains the contract.

### A5. Automated local end-to-end check (~35 s)

```powershell
# Stop any manual stack first so ports 18883/18765 are free.
& $PY qa\local_e2e.py
```

It resets/seeds scratch DB `farmloop_e2e`, starts its own amqtt broker, worker
and simulator on `127.0.0.1:18883` / control `18765`, and asserts 8 checks:
broker, telemetry ingest + config sync, command accept/running state, command
completed + counters, low-water alert + block, forced command rejected
`LOW_RAIN_WATER`, low-water alert resolves after refill, `DEVICE_OFFLINE` on
graceful shutdown. Exit 0 only if all pass. See `qa/gate_local_e2e.log` for the
latest captured run.

### A6. Seed lookup SQL (trial / site / water tests)

Use any Postgres client/psycopg (no `psql` required; example with Python):

```powershell
& $PY -c "import psycopg; c=psycopg.connect('postgresql://postgres@127.0.0.1:55432/farmloop'); print(c.execute(\"select id,name,status,is_demo from trials where site_id='07361862-2d36-505b-b596-282f17a24f27'\").fetchall())"
```

Equivalent SQL:

```sql
select id, name, status, start_date, end_date, is_demo
from public.trials
where site_id = '07361862-2d36-505b-b596-282f17a24f27';

select id, tested_at, ph, ammonia_ppm, nitrite_ppm, is_demo
from public.water_tests
where site_id = '07361862-2d36-505b-b596-282f17a24f27'
order by tested_at desc;
```

### A7. Reset / reseed

```powershell
& $PY scripts\local_db.py reset --db farmloop --admin-dsn postgresql://postgres@127.0.0.1:55432/postgres
& $PY scripts\seed_h0.py --local-dsn postgresql://postgres@127.0.0.1:55432/farmloop
# or idempotent reseed only (no drop):
& $PY scripts\seed_h0.py --local-dsn postgresql://postgres@127.0.0.1:55432/farmloop
```

For the scratch E2E DB, `python qa\local_e2e.py` resets it every run (or pass
`--no-reset` to reuse).

---

## B. Cloud / device demo mode (requires human-owned credentials — UNVERIFIED locally)

Fill a local `.env` (copy `.env.example`; never commit it) or export the
variables in each terminal:

| Variable | Used by | Notes |
|---|---|---|
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Flutter app, seed | Public anon/publishable key only; RLS protects data |
| `SUPABASE_SERVICE_ROLE_KEY` | `scripts/seed_h0.py` cloud mode only | Secret; **never** in app or logs |
| `DATABASE_URL` | Worker / seed cloud | Cloud Postgres URI with TLS (`sslmode=require` for pooler); worker/seed only |
| `MQTT_HOST`, `MQTT_PORT=8883`, `MQTT_CA_PATH` | Worker, simulator | Managed broker TLS 8883; cert + hostname verification always on |
| `MQTT_USERNAME`, `MQTT_PASSWORD` | Worker | Bridge credential with wildcard subscribe / command+config publish ACL |
| `MQTT_DEVICE_USERNAME`, `MQTT_DEVICE_PASSWORD` | Simulator (or firmware) | Device credential restricted to `fl-esp32-001` topics |
| `DEMO_EMAIL`, `DEMO_PASSWORD` | Seed, demo team | Use a non-placeholder password; share only within demo team |
| `SITE_ID` | Worker, simulator, app `--dart-define`, seed override | `07361862-2d36-505b-b596-282f17a24f27` |
| `DEVICE_ID` | Simulator, app `--dart-define` | `fl-esp32-001` |
| `DEMO_MODE=true` | App `--dart-define` | Shows "Demo build" footer; Demo ribbon still driven by data source |
| `DEMO_EMAIL`, `DEMO_PASSWORD` | App sign-in | Seeded owner account |

1. **Apply migrations** to the cloud Postgres (Supabase SQL editor or CLI):
   `supabase/migrations/0001_schema.sql`, `0002_rls_helpers_policies.sql`,
   `0003_rpcs.sql`, `0004_realtime_publication.sql` in order.
2. **Seed** (cloud mode, uses Admin API + PostgREST with service-role key;
   keep the key only in this shell/`.env`):
   ```powershell
   $env:PYTHONIOENCODING='utf-8'
   $env:SUPABASE_URL='https://<project>.supabase.co'
   $env:SUPABASE_SERVICE_ROLE_KEY='<service-role key>'
   $env:DEMO_EMAIL='demo@farmloop.local'
   $env:DEMO_PASSWORD='<demo password>'
   & $PY scripts\seed_h0.py
   ```
   Ensure the demo user's email is confirmed (the seed script does this in
   cloud mode). Site UUID override via `SITE_ID` if needed.
3. **Worker** (cloud env, TLS 8883; do NOT set `MQTT_ALLOW_PLAINTEXT`):
   ```powershell
   cd services\worker
   $env:MQTT_HOST='<broker host>'; $env:MQTT_PORT='8883'
   $env:MQTT_USERNAME='bridge-h0'; $env:MQTT_PASSWORD='<bridge password>'
   $env:MQTT_CA_PATH='<path to broker CA .pem>'
   $env:DATABASE_URL='postgresql://postgres:<password>@<host>:5432/postgres?sslmode=require'
   $env:SITE_ID='07361862-2d36-505b-b596-282f17a24f27'
   & $PY -m farmloop_worker --check-config
   & $PY -m farmloop_worker
   ```
   The worker host needs outbound access only (a laptop or free-tier worker
   with no inbound ports is acceptable; keep it awake for the demo).
4. **Simulator** (cloud device credentials; TLS default):
   ```powershell
   $env:MQTT_HOST='<broker host>'; $env:MQTT_PORT='8883'
   $env:MQTT_CA_PATH='<broker CA .pem>'
   $env:MQTT_DEVICE_USERNAME='dev-fl-esp32-001'; $env:MQTT_DEVICE_PASSWORD='<device password>'
   & $PY tools\simulator\farmloop_sim.py `
     --site-id 07361862-2d36-505b-b596-282f17a24f27 --device-id fl-esp32-001 --mode MANUAL
   ```
   (Do not pass `--plaintext-localhost` for cloud.)
5. **Flutter app** build/run (from `app/`):
   ```powershell
   cd D:\SIgma porject\app
   flutter pub get
   flutter analyze --no-pub
   flutter test --no-pub
   flutter build apk --debug
   # copy artifact (if build succeeds):
   Copy-Item build\app\outputs\flutter-apk\app-debug.apk ..\qa\release\farmloop-h0-debug.apk
   flutter run -d <android-device-or-emulator-id> `
     --dart-define=SUPABASE_URL=https://<project>.supabase.co `
     --dart-define=SUPABASE_ANON_KEY=<anon/publishable key> `
     --dart-define=SITE_ID=07361862-2d36-505b-b596-282f17a24f27 `
     --dart-define=DEVICE_ID=fl-esp32-001 `
     --dart-define=DEMO_MODE=true
   ```
   The APK can also be installed on a phone with the same `--dart-define`
   values baked in at build time (`flutter build apk --debug --dart-define=...`).
   See `qa/release/SHA256SUMS.txt` / `qa_report.md` for the artifact status and
   checksums. Never commit signing keys or `.env`.

---

## C. 8-step H0 demo journey (live app; unverified locally without cloud/device)

Setup: simulator, broker and worker running (Section B), app signed in on an
Android device/emulator, phone/laptop on power, fallback screenshots/report
ready in case connectivity fails.

| Step | Exact action | Expected on screen |
|---|---|---|
| 1 | Open app / sign in with the seeded demo account | Home title `Farm Loop Model Farm`; amber ribbon **`Demo — simulated device`**; live state updated a few seconds ago; loop card, Home quick actions visible. |
| 2 | Tap bottom **Zones** tab -> tap **Zone 1** card -> **Water now** -> choose **30 s** -> **Start watering for 30 s** | Sheet closes; pump status shows **Sending.** -> **Waiting for device.** only after accept while state is still off -> **Running — N s left** with progress bar and **Stop** once the simulator's authoritative state has zone 1 `on:true` -> **Completed** after 30 s; runtime/litres update. Never shows Running before authoritative on. |
| 3 | In the simulator terminal press `w` (or `Invoke-RestMethod -Method Post http://127.0.0.1:18765/scenario/low-rain` on local stack) | Within ~3 s (after debounce + realtime/poll) a critical banner appears: **Rain tank is low** / irrigation paused; Zones list shows **Irrigation paused — rain tank is low.** and all four cards **Blocked — rain tank low**; Zone detail **Water now** disabled with reason **Rain tank is low — watering is disabled.**; any running irrigation stops; forced command is rejected `LOW_RAIN_WATER`. |
| 4 | Press `w` again (or POST `/scenario/low-rain` again) to refill | After ~5 s stable float clear, `LOW_RAIN_WATER` alert resolves; blocked state clears; manual watering re-enabled. |
| 5 | Bottom **Water** tab -> **Log water test**; enter pH `8.9`, ammonia `0.10`, nitrite `0.05` (optional temp/notes); **Save test** | Form validation passes; preview warns pH above range; returns to Water with **Water test saved.** SnackBar; latest test card shows **Out of range** / **Above your range** for pH and guidance card. Home bell/alert summary shows 1 warning; **Alerts** list shows warning **pH outside your range**. |
| 6 | Bottom **Insights** tab -> tap the trial **Water trial - fixed vs sensor** (or seeded trial name from DB) | Trial card shows Fixed-time vs Sensor-based arms, **Demo — seeded history** chip, **7 days + today**. Detail shows each arm's flow/runtime/estimated litres with **Estimated** chips, delta text (e.g. “Sensor arm used 2.3 L less so far (Estimated)”), method note, limitations, seeded-history note; no winner/yield claims. |
| 7 | Bottom **More** tab -> **Language** -> tap **हिन्दी**, then **తెలుగు** | Titles, tabs, cards, alerts, buttons and SnackBar update immediately without restart; language persists after app restart; no overflow at 360 dp width. Return to **English** via the same screen. |
| 8 | Turn off Wi-Fi/mobile data on the phone (or enable airplane mode) and pull to refresh | Cached dashboard stays visible with **Offline — last updated …** banner and **Offline** chip; Zone run controls disabled with offline reason; **Log water test** disabled with helper text; no command is queued or later replayed; no fake success. Reconnect and pull to refresh to restore live updates. |

Optional extra check (Alerts acknowledge): **Home bell -> Alert row** (e.g.
water pH warning) -> **Acknowledge** -> status becomes **Acknowledged** and the
banner says acknowledged pending condition clear; alert is not resolved. For
water-quality alerts **View water test** opens the test detail.

### What works on the local stack vs what needs cloud credentials

- **Local full stack verified live (Section 0):** browser sign-in; Home with
  live telemetry + Demo ribbon; Zones/Zone detail; 10 s manual watering
  request ? worker ? MQTT ? simulator ? state ? completed with updated runtime
  and Estimated litres; low-rain critical banner + blocked zones + alert
  resolve after clear; Log water test via RPC saving and raising a pH warning
  alert (resolving the earlier water alert); Insights trial detail with live
  today runtime and Estimated labels; English ? Hindi switch; 3-second polling
  refresh. Protocol-level E2E (`qa/local_e2e.py`) passed 8/8; backend pytest
  suite 22 passed; all Python suites and 31 Flutter widget/unit tests pass.
- **Needs cloud Supabase + managed broker + real Android device (UNVERIFIED
  here):** cloud Supabase deploy/live RLS/Realtime websocket; managed MQTT TLS
  8883 + broker ACLs; physical-phone install/run of the local-demo APK (built
  and manifest-checked only); live cloud 30 s run and offline/reconnect
  against Supabase; abrupt LWT broker timeout E2E. See `qa_report.md` ?9 and
  the addendum for the exact list.
- **Needs physical rig + human (UNVERIFIED):** TP-01..TP-13 in
  `firmware_hitl.md`.

---

## D. Fallback when there is no internet / cloud fails

- Never fake a live step. State plainly: “The simulator/worker/cloud isn't
  responding; here are the automated test results and cached/demo views.”
- **App already loaded once:** cached snapshot is shown with
  **Offline — last updated …** banner, read-only data, disabled run/log
  controls, no queued commands. This is a truthful degraded demo, not a live
  control pass.
- **App has no cache / cannot sign in:** offline empty state
  (`No saved data yet`) or sign-in network message. Show
  `qa/screenshots/` golden renders, `qa_report.md`, and run
  `python qa\local_e2e.py` / `pytest` suites live as evidence instead.
- **Worker/broker unavailable:** the simulator can run local-only (control API
  still works) and the worker can be restarted; the app will show stale/offline
  data rather than inventing state.
- If a P0 safety-contract defect appears, stop the demo; do not bypass safety
  blocks or edit frozen contracts to make a step pass.
