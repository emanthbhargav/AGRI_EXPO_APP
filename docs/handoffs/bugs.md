# Bug Log — QA / Integration

**Status:** No open P0/P1 bugs found within the locally testable H0 software
scope. No safety-contract violation or cross-tenant leak was found in the
local suites. Cloud, real-device and physical-rig paths remain **unverified**
(see `qa_report.md`), not "passed".

## Bugs found and fixed during QA / integration

| ID | Severity | Area | Steps / evidence | Expected vs actual | Status / fix |
|---|---|---|---|---|---|
| BUG-01 | P1 (build/test gate) | Flutter tests | `flutter analyze --no-pub` reported `error - The name 'MyApp' isn't a class` at `app/test/widget_test.dart:16`. | `flutter analyze` should report no issues and `flutter test` should run real H0 tests. Actual: stale Flutter template test broke the gate. | **Fixed** by A8: replaced `app/test/widget_test.dart` and added the full deterministic widget/unit suite under `app/test/`. `flutter analyze --no-pub` = No issues found; `flutter test` = 31 passed (see qa_report). |
| BUG-02 | P2 (localization UX) | Language screen | On `More -> Language`, switch English -> Hindi: AppBar/title rebuilds in Hindi immediately, but the confirmation SnackBar displayed **English** "Language changed to हिन्दी" because `AppLocalizations.of(context)` was resolved before the locale rebuild frame. Reproduced by `app/test/language_test.dart` while asserting the snackbar uses the new locale. | Confirmation feedback should use the selected language immediately (no restart). | **Fixed** by A8 in `app/lib/features/settings/language_screen.dart`: resolve confirmation copy via `lookupAppLocalizations(language.locale)` for the selected language. Covered by `app/test/language_test.dart`. |

### Cross-cutting integration fixes made outside A8 ownership (by orchestrator, verified by A8)

These were already fixed before the A8 test run and were verified by
`flutter analyze --no-pub` / `flutter test`:

- `material_ui: ^1.14.0` adopted across `app/lib` and tests (Flutter 3.50 deprecation of `package:flutter/material.dart`).
- `l10n.yaml` `use-named-parameters: true` + regenerated `app_localizations*.dart`; all callers aligned.
- `main.dart` Supabase init switched from deprecated `anonKey` to `publishableKey`.
- Pre-existing core compile issues from A5/A6/A7 handoffs (imports, `SnackBarThemeData.actionTextStyle`, `library` directive order, sign-in loop mark import / `l10n` scope).

## Known limitations / P2 / H1 items (not open safety defects)

| ID | Severity | Item | Notes / workaround |
|---|---|---|---|
| L-01 | P2 | Mode-change confirmation copy uses generic automation explanation | Frozen ARB has no dedicated mode-confirmation keys (A6 handoff §5.4). Confirm button names target mode; sheet body is generic irrigation automation text. Request dedicated keys for native review/H1. |
| L-02 | P3 | Duplicate offline copy on Water and Insights tabs | Global `OfflineBanner` (shell) plus in-body offline `AlertBanner` on Water/Insights (A7 handoff §6). Cosmetic only; offline controls/helpers still correct. |
| L-03 | P3 | Device info hardware revision shows raw `B` not `Rev B` | No l10n key for prefix; label "Hardware revision" provides context (A5 handoff §4). |
| L-04 | P2 (pending human) | Hindi/Telugu copy not reviewed by a native speaker | All 528 keys agent-drafted; see `docs/handoffs/i18n-review-needed.md` (D-08). Includes possible placeholder spacing/style polish in some Telugu strings. Layout at 360 dp was verified overflow-free in widget tests. |
| L-05 | P2 / H1 | H1 features intentionally absent | No offline outbox for water tests, trial creation/observation/export, config editing, maintenance-mode UI, push notifications, BLE provisioning, OTA, flow sensor, live-stock mode, alert resolve/ignore. App never queues commands offline. |
| L-06 | P2 | Android release APK is debug-signed (not store-signed) | Template default in `android/app/build.gradle.kts`; debug and release APKs were built successfully, but no store signing key was provisioned (must not be committed). Store signing pending human. |
| L-07 | P2 (unverified) | Cloud Supabase deploy/RLS live/Realtime, managed TLS MQTT + broker ACLs, Android emulator live demo, physical Rev B HITL TP-01..TP-13 | No cloud credentials, managed broker or Android device/hardware are available in this environment. See `qa_report.md` unverified list. |
| L-08 | P3 | `integration_test/h0_journey_test.dart` not executed | Entrypoint compiles (analyze clean) and uses local fakes only; no supported Android device/emulator was connected (only Windows/Chrome, unsupported by this project). Automated local protocol E2E is `qa/local_e2e.py`; the live 8-step cloud/emulator journey remains unverified. |
| L-09 | P3 | Golden screenshots limited to Home en/hi/te + low-water | Captured via widget-test goldens, not emulator; PNGs gitignored. Other screens not captured; see `qa/screenshots/README.md`. |
| L-10 | P3 | `go_router` dependency unused | Kept in `pubspec.yaml` from template plan; navigation uses MaterialApp gate + Navigator/IndexedStack (D-03). No runtime impact. |
| L-11 | P3 (local preview only) | Local backend has no Realtime websocket; browser console shows failed `/realtime/v1/websocket` handshake (HTTP 426) every ~2 s while the app uses its 3-second polling fallback. | Expected for local demo (D-13); live data still updates within ~3 s. Cloud Supabase Realtime path is unchanged and remains unverified live. No user-facing error. |
| L-12 | P2 (hardware/HITL) | Real ESP32 currently running D19 motor bench CLI instead of AGRI_SYNC; earlier AGRI_SYNC boot reported `IO_EXPANDER_FAULT` (MCP23017 missing) and unsynced clock, and soil/sump/E-stop/tank sensors invalid. | Bridge + app path ready (`Start_FarmLoop_ESP32.bat`); restore AGRI_SYNC firmware, fix I2C expander/wiring and sync clock before real sensor/actuation testing. Do not bypass safety blocks. Local preview currently uses simulator source. |
