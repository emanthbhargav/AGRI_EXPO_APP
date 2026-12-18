# Farm Loop H0 — Handoff Index

**Prepared by:** A8 (QA, integration, release, handoff index); updated by
orchestrator for the local full backend, PC web preview and local-demo APK.
**Date:** 2026-12-18
**Frozen plan:** `README.md`, `docs/00`–`docs/07`, `design/tokens.json`,
`blueprints/**` were not edited. Contract schema 1, MQTT topics, alert codes,
RPC names and safety rules are unchanged. Deviations are recorded in
[`deviations.md`](deviations.md).

## Current status (honest summary)

| Area | Status |
|---|---|
| DB migrations / RLS / RPCs / local seed | **Verified locally** — `pytest supabase/tests -q`: 86 passed, 1 skipped (cloud seed smoke skipped, no creds) |
| Bridge worker | **Verified locally** — 202 passed, 8 skipped without DB env; 8/8 real-Postgres integration tests passed with `TEST_DATABASE_URL` |
| Simulator | **Verified locally** — 145 passed |
| Firmware Rev B logic | **Software-tested only** — 133 CPython tests passed; HAL/services syntax-checked; **physical HITL TP-01..TP-13 pending** |
| Local E2E (amqtt + worker + simulator + Postgres) | **PASS 8/8 checks** via `python qa/local_e2e.py` |
| Flutter app analyze / tests | **Clean** — `flutter analyze --no-pub`: No issues found; `flutter test --no-pub`: **31 passed** (fakes/no network, 360x800) |
| Flutter i18n layout (hi/te, 360 dp) | **No overflow exceptions** — `app/test/i18n_layout_test.dart` |
| Golden screenshots (widget-test renders, not emulator) | Home en/hi/te + low-water en captured at 360x800; see `qa/screenshots/README.md` |
| Local full backend (`services/local_backend/`) + one-command stack | **Verified locally** ? 22 backend tests passed; `scripts/run_local_demo.py` starts DB+backend+amqtt+worker+simulator |
| PC preview build (Flutter web) | **Built & live-verified in browser** ? served at `http://127.0.0.1:54321/`; sign-in, Home, 10 s watering, low-rain alert/block/resolve, water test, trial, EN?HI switch passed (3 s polling fallback; no Realtime websocket locally) |
| Local-demo mobile APK | **Built & manifest-verified, not installed on a phone** ? `qa/release/farmloop-h0-local-demo.apk`, 60,146,756 bytes, SHA-256 `f3688094557f7603b86d16a654bc31d70d3cdab80bc9aeaa5c122e06de0791c8`; target `http://192.168.1.19:54321` (same Wi-Fi) |
| Contract checklist CT-01..CT-16 | **PASS=12, PARTIAL=3 (CT-03, CT-13, CT-16), UNVERIFIED=1 (CT-15)** — `qa/run_contract_tests.py` |
| Secrets scan | **No secrets found** (`qa/check_no_secrets.py`) |
| Android APK | **Debug and release APKs built** (release is debug-signed; not installed on a device). Debug: `qa/release/farmloop-h0-debug.apk`, 169,792,197 bytes, SHA-256 `e560a6606a9149f5bf484ff7ad372c816305a113ffbb130e9cffd6f28fbaf154`. Release: `qa/release/farmloop-h0-release.apk`, 60,146,068 bytes, SHA-256 `4d1b39efbc9d9a47e35800c2aeac490fc4959da1485ede7259b8ed3d4eb4d099`. See [`qa_report.md`](qa_report.md) §5 and `qa/release/`. |
| Cloud Supabase / managed MQTT / Android device / physical rig | **UNVERIFIED** — no credentials/device/hardware available (not faked) |

## Handoff documents

| Document | Owner | Contents |
|---|---|---|
| [`AGENT-A1.md`](AGENT-A1.md) | A1 | DB migrations, RLS, RPCs, local Postgres test harness, seed script/local CLI |
| [`AGENT-A2.md`](AGENT-A2.md) | A2/orchestrator | MQTT bridge worker, config sync, alerts, sweepers, tests |
| [`AGENT-A3.md`](AGENT-A3.md) | A3/orchestrator | Device simulator, scenarios, fixtures, CLI/control API |
| [`AGENT-A4.md`](AGENT-A4.md) | A4 | Firmware Rev B pure logic, HAL/services, tests, HITL mapping |
| [`AGENT-A5.md`](AGENT-A5.md) | A5b | Flutter core/auth/cache/realtime/l10n, shell, Home, More/settings |
| [`AGENT-A6.md`](AGENT-A6.md) | A6 | Flutter Zones list/detail/Run sheet, Alerts list/detail/banners |
| [`AGENT-A7.md`](AGENT-A7.md) | A7 | Flutter Water, Log water test, water test detail, Insights/Trial |
| [`AGENT-A9.md`](AGENT-A9.md) | A9 | Local Supabase-compatible backend (auth + PostgREST subset + RPCs + static hosting) and one-command demo launcher |
| [`AGENT-A10.md`](AGENT-A10.md) | orchestrator | ESP32 USB-serial bridge, live hardware probe, demo auto-login button, rebuilt web/APK |
| [`ORCHESTRATION.md`](ORCHESTRATION.md) | orchestrator | Orchestration notes/environment (orchestrator-owned; not edited by A8) |
| [`qa_report.md`](qa_report.md) | A8 | Full gate table, exact commands/counts, CT results, APK/SHA, secrets scan, UNVERIFIED list |
| [`deviations.md`](deviations.md) | A8 | Deviations D-01..D-12 (direct Postgres worker, SharedPreferences cache, navigation, `material_ui`, loopback plaintext opt-in, local seed mode, named l10n args, native review pending, simulator control API, golden screenshots, debug signing, `publishableKey`) |
| [`bugs.md`](bugs.md) | A8 | Bugs found/fixed (BUG-01 stale test, BUG-02 locale SnackBar) and known P2/H1 limitations; no open P0/P1 |
| [`demo_runbook.md`](demo_runbook.md) | A8 | Local stack setup/seed/broker/worker/simulator, Cloud env, Flutter build/run, 8-step demo journey, hotkeys, reset/reseed, fallback |
| [`i18n-review-needed.md`](i18n-review-needed.md) | A5 | Hindi/Telugu strings pending native review (D-08) |
| [`h0_l10n_keys.md`](h0_l10n_keys.md) | A5 | H0 localization key inventory |
| [`firmware_hitl.md`](firmware_hitl.md) | A4 | BP-09 TP-01..TP-13 mapping; all physical checks pending human sign-off |
| [`qa/screenshots/README.md`](../../qa/screenshots/README.md) | A8 | Screenshot capture method (widget-test goldens, not emulator), files list |
| `qa/release/` | A8 | APK artifact (if built; gitignored) + `SHA256SUMS.txt` + build notes |
| `qa/run_contract_tests.py` | A8 | Executable contract mapping/runner for docs/05 §14 |
| `qa/check_no_secrets.py` | A8 | Repository secrets scanner |
| `qa/local_e2e.py` · `qa/local_broker.yaml` | A8/orchestrator | Local loopback end-to-end harness and local broker config |

## Implementation summary

- **Backend (`supabase/`, `scripts/`)**: 16 H0 tables, RLS enabled on all,
  four security-definer RPCs (`request_command`, `ack_alert`,
  `log_water_test`, `get_trial_summary`), Realtime publication for the four
  tables, idempotent deterministic seed (product/site IDs, config v1 hash
  `8a8224ba`, seeded trial history 735 s/560 s -> 9.8 L/7.5 L, delta -2.3 L,
  3 demo water tests + warning alert). Local `scripts/local_db.py` and
  `scripts/seed_h0.py --local-dsn` plus cloud Admin API mode.
- **Worker (`services/worker/`)**: Python MQTT<->Postgres bridge (direct
  `DATABASE_URL`/psycopg per D-01), TLS by default, strict schema-1 pydantic
  models, state/status/event/ack/config_ack ingest, alert reconciliation,
  command dispatch/expiry/completion timeouts, offline sweeper, config sync,
  LWT/offline handling.
- **Simulator (`tools/simulator/`)**: real MQTT contract, schema-1 state
  engine with AUTO/MANUAL/MAINTENANCE rules and safety blocks, interactive
  hotkeys/scenarios (`w` low rain, `s` sump, `e` E-stop, `f` DHT, `p` soil,
  `o` expander, `t/T` temp, `c` clock, `status`, `q`), optional localhost HTTP
  control API for QA/demo (D-09), fixtures.
- **Firmware (`firmware/`)**: ESP32 + MCP23017 Rev B MicroPython source with
  pure CPython-testable logic, HAL/services, safe-boot/fail-safe aerator,
  rain/sump/E-stop/expander blocks, bounded manual runs, config validation,
  contract payload builders, HITL checklist.
- **Flutter app (`app/`)**: Material 3 tokens/theme, English/Hindi/Telugu l10n
  (528 keys), auth gate/sign-in, Home dashboard with Demo ribbon/offline
  banner/alerts summary/loop/water today/zones preview/quick actions, Zones
  list + detail + run sheet with authoritative command lifecycle, Alerts list
  with filters + detail/acknowledge/deep-link, Water sources + Log water test
  form + test detail, Insights trial card + detail with Estimated labels/method
  note/limitations, More/settings (Device info, Automations read-only,
  Language, Appearance, Help & safety, About, Sign out confirm clearing cache),
  SharedPreferences JSON offline cache (D-02), Realtime subscription with
  debounced refresh and 3 s polling fallback.
- **Flutter tests (`app/test/`)**: 31 deterministic widget/unit tests using
  fakes only; plus 4 golden captures and 2 i18n overflow tests; integration
  entrypoint compiles but could not run (no Android device).

## How to run all tests (from repo root `D:\SIgma porject`)

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$PY = 'D:\python_file\python.exe'

# Python suites (local Postgres expected at 127.0.0.1:55432 for supabase tests)
& $PY -m pytest supabase/tests -q                              # 86 passed, 1 skipped (cloud)
& $PY -m pytest services/worker/tests -q                       # 202 passed, 8 skipped
$env:TEST_DATABASE_URL = 'postgresql://postgres@127.0.0.1:55432/postgres'
& $PY -m pytest services/worker/tests/test_postgres_integration.py -q   # 8 passed
Remove-Item Env:TEST_DATABASE_URL
& $PY -m pytest tools/simulator/tests -q                       # 145 passed
& $PY -m pytest firmware/tests -q                              # 133 passed

# Local full backend tests (scratch DB; 22 passed)
& $PY -m pytest services/local_backend/tests -q
& $PY -m pytest services/esp32_bridge/tests -q -W ignore     # 12 passed

# Local end-to-end (starts amqtt/worker/simulator on 18883/18765; ~35 s)
& $PY qa/local_e2e.py                                          # 8/8 checks PASS

# One-command full local demo stack (PC web preview + LAN phone; Ctrl+C stops)
& $PY scripts/run_local_demo.py --reset

# QA scripts
& $PY qa/check_no_secrets.py                                   # No secrets found
& $PY qa/run_contract_tests.py                                 # CT-01..16 mapping + suites
#   --no-run for mapping only, --with-e2e to also run local_e2e,
#   --with-flutter to also run Flutter analyze/test

# Flutter (app/)
$env:PATH = 'C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin;D:\tools\android-sdk\platform-tools;' + $env:PATH
$env:JAVA_HOME='D:\tools\jdk17'; $env:ANDROID_HOME='D:\tools\android-sdk'; $env:ANDROID_SDK_ROOT='D:\tools\android-sdk'
cd app
flutter analyze --no-pub                                      # No issues found
flutter test --no-pub                                         # 31 passed
flutter test --no-pub --update-goldens test/golden_capture.dart  # 4 golden renders (optional)
flutter build apk --debug                                     # see qa_report.md §5
```

## Artifact locations

- **QA report:** `docs/handoffs/qa_report.md`
- **Deviations:** `docs/handoffs/deviations.md`
- **Bugs / limitations:** `docs/handoffs/bugs.md`
- **Demo runbook:** `docs/handoffs/demo_runbook.md`
- **Contract mapping/runner:** `qa/run_contract_tests.py` (log `qa/run_contract_tests.log`)
- **Secrets scanner:** `qa/check_no_secrets.py`
- **Golden screenshots:** `qa/screenshots/` (+ `README.md`; PNGs gitignored)
- **APK / checksums / release notes:** `qa/release/` (see `qa_report.md` §5; APK is gitignored)
- **Gate logs:** `qa/gate_*.log`, `qa/flutter_analyze.log`, `qa/flutter_test.log`,
  `qa/apk_debug_build.log` (logs are gitignored)

## UNVERIFIED (requires human-owned credentials/hardware)

Cloud Supabase deploy/migrations/seed/RLS live/Realtime websocket; managed
MQTT TLS 8883 and broker ACLs (CT-15); Android emulator/device live demo and
the 8-step manual journey; APK install/run on a device; physical Rev B HITL
TP-01..TP-13; native Hindi/Telugu review; store/release signing; hosted worker
deployment; live cloud offline/reconnect behavior. Details in
[`qa_report.md`](qa_report.md) §9. No cloud or physical pass is claimed.
