# H0 Orchestration Notes

**Owner:** lead orchestrator (this session).
**Status:** implementation + local verification complete (2026-12-18). All locally runnable gates pass: Flutter analyze clean + 33 widget/unit tests; 86 DB/RLS/RPC tests (+1 cloud skip); worker 202 unit + 8 real-Postgres integration; simulator 145; firmware 133; local E2E 8/8 checks; secrets scan clean; debug + debug-signed release APKs built. Cloud Supabase, managed TLS MQTT/ACLs, Android device/emulator live demo, physical Rev B HITL and native Hindi/Telugu review remain **UNVERIFIED** — see `docs/handoffs/qa_report.md`. Planning docs `docs/00`–`docs/07`, `design/tokens.json`, and `blueprints/**` are frozen; do not edit them. Record any unavoidable deviation in `docs/handoffs/deviations.md`.

## 1. Environment facts (verified 2026-12-18)

| Tool | Status |
|---|---|
| Python | `D:\python_file\python.exe` (3.14.4), pip works, internet available |
| Git | `C:\Program Files\Git\cmd\git.exe` (2.56.1) — not on PATH |
| Flutter / Dart | `D:\tools\flutter` stable 3.50.3 / Dart 3.14.3 (`flutter doctor` Android toolchain green) |
| JDK | portable Temurin 17 at `D:\tools\jdk17` (`JAVA_HOME`) |
| Android SDK | `D:\tools\android-sdk` platform android-36, build-tools 36.0.0, platform-tools; licenses accepted |
| Node / npm | not installed; do not depend on it |
| Docker / Supabase CLI | not installed; cloud Supabase credentials are NOT available |
| Postgres | portable local server at `D:\tools\pgsql` on port 55432 (databases `farmloop`, `farmloop_e2e`) |
| MQTT | local test broker via `amqtt` (`qa/local_broker.yaml`, loopback plaintext); cloud broker credentials are NOT available |

**Consequence:** H0 software is built against the frozen contracts. Local Postgres and a local MQTT broker are the verification path. Cloud Supabase/MQTT/physical hardware remain **human-owned and unverified**. Never fake a live cloud pass.

## 2. Shared rules for every agent

1. Read `README.md`, `docs/06-24h-agent-execution-plan.md`, and the docs named in your brief.
2. Write only in your owned paths. Do not edit another agent's files. Do not edit frozen planning docs.
3. No secrets in code, docs, logs, screenshots, or commits. Use environment variables and `.env` (gitignored).
4. Every agent finishes with `docs/handoffs/AGENT-<id>.md`: status, delivered paths, commands run + results, known gaps, requests, and anything unverified.
5. Run the tests you can run. If a tool is missing, say so explicitly; do not claim a pass.
6. Contract schema 1 is frozen. Any change needs `docs/handoffs/deviations.md` and orchestrator approval.
7. Prefer small, readable modules and deterministic tests over codegen or extra dependencies.
8. Demo/simulated data must always be labelled; the app must never show "Running" before authoritative device state.

## 3. Local verification stack

- Postgres data dir: `C:\Users\user\AppData\Local\Temp\opencode\pgdata` (not in repo).
- Postgres port: `55432`, databases `farmloop` / `farmloop_e2e`, user `postgres` (trust auth local only).
- Local MQTT: `127.0.0.1:18883` via `qa/local_broker.yaml` (loopback plaintext + anonymous auth, test only). Production contract is TLS 8883; never ship plaintext.
- Python deps installed: `pytest`, `pytest-asyncio`, `paho-mqtt` 2.2, `psycopg[binary]` 3.3, `pydantic`, `httpx`, `amqtt` 0.12.2.
- End-to-end local proof: `python qa/local_e2e.py` (scratch DB, amqtt, worker, simulator).

## 4. Build sequence / delegation

1. A1 platform/database: migrations, RLS, RPCs, seed, local Postgres tests — **complete** (86 passed, 1 cloud skip).
2. A2 bridge worker: ingest/commands/alerts/config/sweeper + tests — **complete** (202 passed; +8 real Postgres integration).
3. A3 simulator: real MQTT contract + scenarios + tests/fixtures — **complete** (145 passed).
4. A4 firmware: pure logic + CPython tests + MicroPython HAL/services — **complete** (133 passed; physical HITL pending).
5. A5 Flutter foundation (core, design system, l10n, auth, cache, realtime, models, providers) — **complete**; A5b shell/Home/More/device/automations/language/help/about — **complete**.
6. A6 Zones list/detail/RunSheet + Alerts list/detail/ack/banner — **complete**.
7. A7 Water/Log test/test detail + Insights trial list/detail — **complete**.
8. A8 QA: Flutter tests, contract mapping, secrets scan, local E2E, APK, screenshots, QA report, runbook, deviations, handoff index — **complete** (31 Flutter tests passed, analyze clean, debug + release APKs built, CT mapping 12 PASS / 3 PARTIAL / 1 UNVERIFIED).
9. Orchestrator integration: cross-cutting compile fixes (`material_ui`, l10n named params, core providers/theme, sign-in), seeded local DB, local E2E pass, final commit + honesty pass.

## 5. Toolchain notes (for future sessions)

- Flutter 3.50 deprecates `package:flutter/material.dart`; the app depends on `material_ui: ^1.14.0` and imports `package:material_ui/material_ui.dart`. `Supabase.initialize` uses `publishableKey` (formerly `anonKey`).
- `l10n.yaml` sets `use-named-parameters: true`; after editing ARB files run `flutter gen-l10n`.
- Local scratch DB seed requires `DEMO_EMAIL` and `DEMO_PASSWORD` env vars; `qa/local_e2e.py` generates an ephemeral password and resets `farmloop_e2e`.
- On Windows, child processes for local E2E need URI-format `DATABASE_URL` (`postgresql://...`), not libpq keyword format.
- **Local full stack (right-now demo):** `python scripts/run_local_demo.py --reset` (or `Start_FarmLoop_Demo.bat`) starts local backend/Postgres/amqtt/worker/simulator; PC web preview at `http://127.0.0.1:54321/`; LAN API `http://192.168.1.19:54321/`; `.env.local` (gitignored) holds the demo email/password/JWT secret; `.env.local.example` is the committed template.
- **PC preview** is Flutter web (`app/web/`, `app/build/web`); native Windows `.exe` requires Visual Studio C++ workload (not installed). Local preview uses the app's 3 s polling fallback (local backend has no Realtime websocket).
- **Android local demo APK:** `qa/release/farmloop-h0-local-demo.apk` (release, debug-signed, LAN URL `http://192.168.29.191:54321`, includes small Sign in as demo button from local defines); `network_security_config.xml` permits cleartext only for `192.168.29.191`, `192.168.1.19`, `127.0.0.1`, `localhost`, `10.0.2.2`; cloud builds stay HTTPS-only. If the LAN IP changes, update that file, the URL defines and rebuild.
- **ESP32 on COM3 (CP210x):** AGRI_SYNC serial bridge `services/esp32_bridge/` (12 tests) + `scripts/run_local_demo.py --device-source esp32` + `Start_FarmLoop_ESP32.bat`. Live probe read 6 valid schema-1 states (`IO_EXPANDER_FAULT`, air 29 ?C/46 % RH, clock unsynced); the board later showed the minimal D19 motor bench CLI and was not reflashed by the orchestrator. Restore AGRI_SYNC firmware and close serial monitors (e.g. miniterm) before running the ESP32 mode. **Do not flash hardware without human confirmation.**
