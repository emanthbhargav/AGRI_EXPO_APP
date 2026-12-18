# Farm Loop H0 — QA Report

**Author:** A8 (QA / integration / release / handoff index)
**Date:** 2026-12-18
**Scope:** Local verification of the H0 vertical slice (Flutter app, bridge
worker, simulator, firmware logic, Supabase/Postgres migrations + RLS + RPCs +
seed), secrets scan, contract mapping, golden screenshots, Android APK build
attempt, and handoff docs.

**Bottom line:** All **locally runnable** automated gates pass. Both the
Android **debug** and **release** APKs were built successfully (the release
APK uses the template's debug signing config — not store-signed; neither was
installed/run on a device; details in §5). Cloud Supabase, managed TLS MQTT +
broker ACLs, Android emulator/device live journey, physical Rev B HITL,
native Hindi/Telugu review and store signing are **UNVERIFIED** (no
credentials/device/hardware in this environment). No fake green claims are
made.

---

## 1. Environment

| Tool | Version / path |
|---|---|
| OS / shell | Windows, PowerShell; repo `D:\SIgma porject` |
| Python | `D:\python_file\python.exe` (3.14.4); `PYTHONIOENCODING=utf-8` |
| Flutter / Dart | `D:\tools\flutter\bin\flutter.bat` / `dart.bat` (Flutter 3.50.3 stable; Dart SDK per `app/pubspec.yaml` `^3.14.3`) |
| Android toolchain | JDK 17 (`D:\tools\jdk17`), Android SDK (`D:\tools\android-sdk`, platform 36, build-tools 36.0.0); Gradle 9.5.0 wrapper distribution; no emulator/device attached (`flutter devices` listed only Windows desktop, Chrome, Edge — none are supported targets for this Android-only project) |
| Local Postgres | PostgreSQL 16.2 portable server at `127.0.0.1:55432`, trust auth, user `postgres` |
| Local MQTT | `amqtt` at `D:\python_file\Scripts\amqtt.exe`; `qa/local_broker.yaml` loopback anonymous on `127.0.0.1:18883` (never for production) |
| Cloud / hardware | **Not available**: no Supabase project credentials, no managed MQTT broker, no Android emulator/device, no physical Rev B rig |

Flutter PATH used for all Flutter/Gradle commands:
`C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin;D:\tools\android-sdk\platform-tools`,
`JAVA_HOME=D:\tools\jdk17`, `ANDROID_HOME=ANDROID_SDK_ROOT=D:\tools\android-sdk`.

---

## 2. Gate results (exact commands and counts)

All commands run from repo root unless noted; logs captured under `qa/*.log`
(ignored by git via `*.log`).

| # | Gate / command | CWD | Exit | Result | Evidence log |
|---|---|---|---|---|---|
| 1 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe -m pytest supabase/tests -q` | repo root | 0 | **86 passed, 1 skipped** in 20.37 s. The 1 skipped test is `test_seed_cloud_idempotent_smoke` (no real Supabase credentials). Repeat via contract runner: 86 passed, 1 skipped (17.12 s; 36.79 s under concurrent build load). | `qa/gate_supabase.log` |
| 2 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe -m pytest services/worker/tests -q` | repo root | 0 | **202 passed, 8 skipped** in 0.70 s (the 8 integration tests skip cleanly without `TEST_DATABASE_URL`) | `qa/gate_worker.log` |
| 3 | `$env:TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55432/postgres'; & D:\python_file\python.exe -m pytest services/worker/tests/test_postgres_integration.py -q` | repo root | 0 | **8 passed** in 4.23 s against real local Postgres scratch DB + migrations. Full worker suite with `TEST_DATABASE_URL` set: **210 passed** in 15.03 s (`qa/gate_worker_with_db.log`). | `qa/gate_worker_integration.log`, `qa/gate_worker_with_db.log` |
| 4 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe -m pytest tools/simulator/tests -q` | repo root | 0 | **145 passed** in 0.45 s | `qa/gate_simulator.log` |
| 5 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe -m pytest firmware/tests -q` | repo root | 0 | **133 passed** in 0.51 s (CPython logic suite; HAL/services syntax only; physical HITL pending) | `qa/gate_firmware.log` |
| 6 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe qa/local_e2e.py` | repo root | 0 | **PASS all 8 checks** (~31 s): `broker`, `telemetry_ingest_and_config_sync`, `command_accept_and_running_state`, `command_completed_and_counters`, `low_water_alert_and_block`, `forced_command_rejected_low_water`, `low_water_alert_resolves`, `device_offline_alert`. Real local amqtt + worker + simulator + Postgres path; 10 s run example. | `qa/gate_local_e2e.log` |
| 7 | `flutter analyze --no-pub` | `app/` | 0 | **No issues found!** (after replacing stale `widget_test.dart`, fixing fakes lints, adding tests/integration/golden capture) | `qa/flutter_analyze.log` |
| 8 | `flutter test --no-pub` | `app/` | 0 | **31 passed** (see §3 for file breakdown; deterministic fakes, no network, 360x800 logical) | `qa/flutter_test.log` |
| 9 | `flutter test --no-pub --update-goldens test/golden_capture.dart` | `app/` | 0 | **4 golden captures passed** (`qa/screenshots/home_en.png`, `home_hi.png`, `home_te.png`, `home_low_water_en.png`, 360x800); optional capture entrypoint, not part of default `flutter test` | `qa/golden_capture.log` |
| 10 | `flutter test --no-pub integration_test/h0_journey_test.dart` | `app/` | **1** | **Not executed — no supported device**. Flutter reported "No supported devices connected" (Windows/Chrome/Edge are not supported by this Android-only project; no Android emulator/device attached). The test file compiles (`flutter analyze --no-pub` clean) and uses local fakes only; it is not claimed as run. | `qa/integration_test.log` |
| 11 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe qa/check_no_secrets.py` | repo root | 0 | **Scanned 298 text files; No secrets found. OK** (final count/result re-run after all docs added; see §6) | console / re-run |
| 12 | `$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe qa/run_contract_tests.py` | repo root | 0 | Ran all four pytest suites (exit 0 each) and printed CT-01..CT-16 mapping: **PASS=12, PARTIAL=3, UNVERIFIED=1** | `qa/run_contract_tests.log` |
| 13 | `flutter build apk --debug` | `app/` | 0 | **Built** `app/build/app/outputs/flutter-apk/app-debug.apk` (290.7 s after env workarounds); copied to `qa/release/farmloop-h0-debug.apk` — **169,792,197 bytes**, SHA-256 `e560a6606a9149f5bf484ff7ad372c816305a113ffbb130e9cffd6f28fbaf154`. See §5. | `qa/apk_debug_build.log` |
| 14 | `flutter build apk --release` | `app/` | 0 | **Built** `app/build/app/outputs/flutter-apk/app-release.apk` (304.3 s; MaterialIcons tree-shaken 1.6 MB -> 13 KB); copied to `qa/release/farmloop-h0-release.apk` — **60,146,068 bytes (57.36 MiB)**, SHA-256 `4d1b39efbc9d9a47e35800c2aeac490fc4959da1485ede7259b8ed3d4eb4d099`. Signed with the **debug signing config** per `android/app/build.gradle.kts` (not store-signed). See §5. | `qa/apk_release_build.log` |

Notes / exactness:
- The `pytest` runs emit a pre-existing `pytest-asyncio` deprecation warning
  (`asyncio_default_fixture_loop_scope` unset); it does not affect results.
- `qa/run_contract_tests.py` default reruns the four pytest suites (fast, ~20 s);
  `--no-run` prints only the mapping; `--with-e2e` adds `qa/local_e2e.py`;
  `--with-flutter` adds `flutter analyze`/`flutter test`.
- The contract test run and the gate runs overlap in what they execute; counts
  were identical on repeat runs (except normal wall-time variation).
- `test_seed_cloud_idempotent_smoke` is intentionally skipped locally because
  cloud credentials are absent; it is **not** reported as passed.

---

## 3. Flutter test suite (app/test/**) — 31 tests, fakes/no network

Deterministic fixtures/fakes live in `app/test/helpers/`
(`fixtures.dart`, `fakes.dart`, `test_app.dart`). Tests pump the real
`FarmLoopApp` in a `ProviderScope` with overrides for `AppConfig`,
`SharedPreferences` (mock), `AuthRepository`, `DataRepository`,
`RealtimeService`, fixed `nowProvider`, and `pollingIntervalProvider`/
`tickIntervalProvider` = null (no timers). Surface is 360x800 logical.

| File | Tests | Coverage |
|---|---|---|
| `widget_test.dart` | 1 | App boot smoke: configured app with no session shows Sign in; restore called once (replaces stale template test that referenced `MyApp`). |
| `sign_in_test.dart` | 5 | Required-field/email-format validation; invalid credentials (`INVALID_CREDENTIALS`) localized error and stays signed out; successful sign-in lands on Home with site name + **Demo — simulated device** ribbon; seeded (non-simulator) site shows **Demo — seeded data** ribbon; missing config shows configuration error screen. |
| `home_test.dart` | 2 | Low-water critical banner, alerts summary (`1 warning`), banner -> Alert detail, summary card/bell -> Alerts, quick actions (Water a zone / View trial / Log water test) and all 5 bottom-nav tabs navigate; water-today estimated litres (2.0 L with **Estimated** chip). |
| `zones_run_test.dart` | 4 | Zones list shows 4 zones + dry/OK/sensor-unavailable states; `LOW_RAIN_WATER` shows paused callout + all zones **Blocked — rain tank low** + Zone detail disabled Water now with reason; full 30 s run lifecycle: select 10 -> 30 s, Start -> **one** `request_command(type=run_actuator,target=irrigation.zone.1,params={duration_s:30},cmd_id=UUIDv4)`, never Running before authoritative `on:true` (Sending -> accepted+off = Waiting for device -> state on = Running/30 s left/progress/Stop -> remaining 25 s -> completed+off = Completed, Water now returns), RPC call count stays 1; offline run sheet blocked reason with no command. |
| `water_test.dart` | 2 | Log water test form required errors, hard-range (`0..14`) and non-number errors, non-blocking out-of-range preview, save calls `logWaterTest` once with parsed values, pops true, Water shows **Water test saved.** SnackBar, latest test assessment + guidance, raised `WATER_PH_OUT_OF_RANGE` warning alert visible in Alerts; seeded demo test card/detail. |
| `alerts_test.dart` | 2 | Filters All/Open/Critical/Warning/Resolved with exact row sets; Alert detail ack calls `ackAlert('a2')` once, flips to **Acknowledged**, shows acknowledged banner, no resolve (`resolvedAt == null`), toast; water alert **View water test** deep-links to Water test detail with recorded/out-of-range/notes. |
| `trial_test.dart` | 1 | Insights seeded trial card (name/crop/arms/seeded chip/`7 days + today`); Trial detail has ≥3 **Estimated** labels, method note, limitations, delta text “Sensor arm used 2.3 L less so far (Estimated)”, seeded-history chip/note, zone labels; asserts no winner language (`winner|winning|wins|won|proven|outperform|best arm`). |
| `language_test.dart` | 1 | More -> Language: English -> Hindi -> Telugu updates visible AppBar title and SnackBar immediately without restart, persists `farmloop.locale` in SharedPreferences (`hi`, then `te`), fresh app scope restores Telugu from prefs. |
| `offline_test.dart` | 2 | Pre-populated `SiteCache` + repository throwing `OFFLINE`: cached Home + `Offline — last updated 4 min ago` banner + Offline chip; Zone run disabled with offline reason; Water Log button disabled + offline helper; Log form Save disabled + helper, tapping does not submit/log; no command or water-test queued; offline with no cache shows `No saved data yet` empty state. |
| `more_sign_out_test.dart` | 1 | Cache exists after load; More -> Sign out confirmation; Cancel keeps session/cache; Confirm calls `signOut` once, clears `farmloop.cache.v1.*` keys, unsubscribes realtime, pops to Sign in, removes shell/Demo ribbon. |
| `i18n_layout_test.dart` | 2 | Hindi and Telugu at 360 dp across Home, Zones list/detail, Water, Log water test form, Insights/Trial detail, Alerts list/Alert detail, More list: renders localized strings with **no layout overflow exceptions**. |
| `domain_test.dart` | 8 | Pure logic: command lifecycle (Running only with authoritative `actuatorOn`; pending/sent/completed/rejected/expired mapping; latest command + busy keys); flow estimates (`runtime × flow / 60`, delta -2.3, water today 2.0 L); safety/status derivation (low rain, E-stop, offline, role, blocked zone); demo kind; water-test assessment. |

Additional capture entrypoint (not counted in 31): `app/test/golden_capture.dart`
(4 golden renders, see §7). Integration entrypoint:
`app/integration_test/h0_journey_test.dart` (compiles; **not executed** because
no supported device — see §8).

Real bugs found/fixed in `app/lib/**` during QA (details in `bugs.md`):
- **BUG-02 (P2):** Language switch confirmation SnackBar rendered in the
  previous locale because `AppLocalizations.of(context)` resolved before the
  rebuild frame; fixed in `app/lib/features/settings/language_screen.dart`
  using `lookupAppLocalizations(language.locale)`. Covered by
  `language_test.dart`.
- **BUG-01 (P1 gate):** stale `app/test/widget_test.dart` referencing `MyApp`
  broke `flutter analyze`; replaced by real test suite.

---

## 4. Contract checklist CT-01..CT-16 (doc 05 §14)

Runner/mapping: `python qa/run_contract_tests.py` (`qa/run_contract_tests.py`,
output `qa/run_contract_tests.log`). Summary: **PASS=12, PARTIAL=3,
UNVERIFIED=1**. Specific test IDs/methods are printed by the script and
recorded below in summary form.

| CT | Status | Evidence (specific passing tests) / caveat |
|---|---|---|
| CT-01 State schema validation | **PASS** | `services/worker/tests/test_models.py::test_golden_state_parses_and_serializes`, `test_state_missing_required_field_rejected`, `test_state_invalid_scalar_values_rejected`, `test_on_true_with_block_or_off_source_rejected`; `test_simulator_fixtures_compat.py::test_state_fixture_validates_against_state_model`; `firmware/tests/test_contract_payloads.py::test_state_snapshot_has_exact_contract_fields_and_enums`. |
| CT-02 State invariants | **PASS** | `test_models.py::test_low_water_invariant_rejects_running_or_unblocked_irrigation`, `test_estop_invariant_requires_actuation_off_and_blocked`, `test_aerator_off_only_during_maintenance_pause_on_model_site`; `tools/simulator/tests/test_state_engine.py::test_stress_all_states_remain_valid_through_combined_scenarios`; `firmware/tests/test_contract_payloads.py::test_state_invariants_hold_across_all_actuator_block_states`. |
| CT-03 Status/LWT | **PARTIAL** | Local E2E covers simulator online + config sync + graceful shutdown opening `DEVICE_OFFLINE`; worker units cover online/LWT/workersweeper (`test_status_ingest.py::test_status_online_marks_device_online_and_resolves_offline_alert`, `test_lwt_after_stale_window_marks_offline_with_worker_alert`, `test_shutdown_offline_always_processed_even_when_fresh`). **Not covered:** abrupt-kill broker LWT timeout + restart resolution end-to-end (unit-only). |
| CT-04 Command happy path | **PASS** | `qa/local_e2e.py` pending -> sent -> accepted -> state on -> completed + runtime counters + events using a **10 s** run (contract example uses 30 s); 30 s/limits covered by `tools/simulator/tests/test_commands.py::test_run_actuator_happy_path_accepted_started_completed`, `services/worker/tests/test_ack.py::test_ack_accepted_then_completed`, `test_postgres_integration.py::test_dispatcher_and_ack_state_machine_against_postgres`, and Flutter `zones_run_test.dart` (30 s UI lifecycle). |
| CT-05 Command expiry | **PASS** | `tools/simulator/tests/test_commands.py::test_command_expiry_and_ttl_boundary`; `services/worker/tests/test_sweepers.py::test_expiry_expires_pending_and_sent_but_not_accepted`, `test_engine_tick_expires_before_dispatch_so_expired_never_published`; `firmware/tests/test_ut06_commands.py::test_ut06_command_expiry_boundary_and_no_execution`; `test_safe_rules.py::test_safe_12_...`. |
| CT-06 Idempotency | **PASS** | `supabase/tests/test_request_command.py::test_duplicate_cmd_id_same_issuer_device_is_idempotent` (+ conflict test); `services/worker/tests/test_ack.py::test_ack_retries_are_idempotent_and_never_regress_terminal`; `tools/simulator/tests/test_commands.py::test_duplicate_cmd_id_resends_last_ack_without_reexecuting`; `firmware/tests/test_ut06_commands.py::test_ut06_duplicate_cmd_id_is_not_re_executed`. |
| CT-07 Low-water block | **PASS** | Local E2E `low_water_alert_and_block`, `forced_command_rejected_low_water`, `low_water_alert_resolves`; simulator scenarios (`test_rain_low_debounce_alarm_and_stable_clear`, `test_rain_low_interrupts_running_irrigation_with_failed_ack`); firmware `test_ut03_rain_block.py` (5) + `test_safe_01_...`; Flutter `zones_run_test.dart` blocked UI. |
| CT-08 Sump/E-stop/expander | **PASS** | Simulator scenarios `test_sump_low_debounce_stops_return_pump_and_resumes_on_clear`, `test_estop_200ms_both_ways_blocks_all_but_aerator`, `test_expander_fault_immediate_failsafe_and_release`; worker invariant tests for E-stop/sump; firmware `test_ut04_blocks.py` (4) + `test_safe_02..07`; Flutter domain test for E-stop block + localized reason copy. |
| CT-09 Aerator pause boundaries | **PASS** | `firmware/tests/test_ut05_aerator.py` (8 tests), `test_safe_rules.py::test_safe_04_...`; simulator `test_enter_and_exit_maintenance_and_pause_commands`, `test_set_mode_maintenance_alias_and_livestock_protection`; Supabase `test_pause_commands_rejected_when_livestock_mode_live` + `test_pause_duration_bounds`; worker `test_aerator_off_only_during_maintenance_pause_on_model_site`. |
| CT-10 Config validation | **PASS** | Simulator `test_config.py` (hash/validation, apply version+1 ack/retained, stale/conflict); worker `test_config_sync.py::test_is_in_sync_requires_version_and_hash_match`, `test_config_ack.py::test_config_ack_applied_in_sync_updates_device_and_cancels_republish`, rejected ack tests; firmware `test_ut08_config.py` (8); Supabase `test_config_v1_matches_contract_hash`. |
| CT-11 Water test RPC | **PASS** | `supabase/tests/test_log_water_test.py` (range/required/notes validation, pH/ammonia/nitrite alerts, resolve previous active water alerts); Flutter `water_test.dart` form validation/preview/save + alert list. |
| CT-12 Trial summary math | **PASS** | `supabase/tests/test_get_trial_summary.py::test_doc_example_totals_shape_and_formula`, `test_live_today_rows_mixed_sources_and_positive_delta`, `test_litres_round_before_delta_and_half_up`, `test_missing_flow_lpm_returns_null_litres`; Flutter `domain_test.dart` (flow/delta) + `trial_test.dart` (Estimated labels, method note, limitations, no winner language). |
| CT-13 Tenant isolation | **PARTIAL** | Supabase two-tenant/RLS matrix passes (`test_rls.py::test_outsider_sees_zero_rows_on_every_table`, `test_tenant_b_never_sees_tenant_a_rows`, `test_direct_insert_update_delete_denied_on_every_table`, `test_anon_cannot_select_or_call_anything`, RPC denials). **Unverified:** live cloud Realtime channel delivery isolation (hosted Supabase Realtime unavailable locally). |
| CT-14 Role checks | **PASS** | `test_rls.py::test_request_command_denies_outsider_viewer_and_other_tenant`, `test_ack_alert_denies_outsider_and_viewer`, `test_log_water_test_denies_outsider_viewer_and_other_tenant`, `test_get_trial_summary_membership_and_viewer_read`; `test_migrations.py::test_all_h0_tables_exist_and_no_h1_tables`, `test_function_execute_privileges` (only the four H0 RPCs; no H1 admin actions). |
| CT-15 Broker ACL | **UNVERIFIED** | No managed MQTT broker credentials available; local `amqtt` config is anonymous loopback only and enforces no per-device/bridge ACLs. Only worker TLS/plaintext opt-in config unit tests exist (`services/worker/tests/test_config.py`). Not faked as pass. |
| CT-16 App offline | **PARTIAL** | **PASS local:** `app/test/offline_test.dart` (cached content + OfflineBanner + disabled run/log controls with reasons + no queued/submitted command + no-cache empty state), `more_sign_out_test.dart` (cache cleared), plus `domain_test.dart` demo kind; **UNVERIFIED:** live cloud network loss / Realtime disconnect-reconnect/refetch against Supabase. |

---

## 5. Android APK build

**Command (from `app/`):**

```powershell
$env:PATH = 'C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin;D:\tools\android-sdk\platform-tools;' + $env:PATH
$env:JAVA_HOME='D:\tools\jdk17'; $env:ANDROID_HOME='D:\tools\android-sdk'; $env:ANDROID_SDK_ROOT='D:\tools\android-sdk'
flutter build apk --debug
```

**Result: debug APK built successfully (exit 0).**

| Field | Value |
|---|---|
| Build output | `app/build/app/outputs/flutter-apk/app-debug.apk` |
| Release artifact | `qa/release/farmloop-h0-debug.apk` (gitignored `*.apk`) |
| Size | **169,792,197 bytes** (161.93 MiB) |
| SHA-256 | `e560a6606a9149f5bf484ff7ad372c816305a113ffbb130e9cffd6f28fbaf154` |
| Checksum file | `qa/release/SHA256SUMS.txt` |
| Flutter output | `Running Gradle task 'assembleDebug'... 290.7s` / `√ Built build\app\outputs\flutter-apk\app-debug.apk` |
| Build log | `qa/apk_debug_build.log` |

**Build environment notes (no repo source changes for these):**

1. First attempt failed before Gradle started: the Gradle wrapper's Java
   download from `services.gradle.org` → GitHub release assets timed out
   (`java.net.ConnectException: Connection timed out`), while `curl.exe` could
   reach it. The Gradle 9.5.0-all distribution was downloaded with `curl.exe`
   into the existing `~/.gradle/wrapper/dists/...` cache directory (outside the
   repo), extracted, and marked `.ok`; retry then used the cached distribution.
2. Gradle auto-installed missing SDK components into
   `D:\tools\android-sdk` (NDK 28.2 / `android-ndk-r28c`, Android SDK Platform
   35, CMake 3.22.1); licenses were already accepted.
3. Next attempt failed during plugin Kotlin compilation:
   `Could not close incremental caches ... class-fq-name-to-source.tab,
   source-to-classes.tab, internal-name-to-source.tab`
   (`shared_preferences_android` and `url_launcher_android`). This is a
   Windows Kotlin incremental-cache/toolchain issue, not an app source error.
   Workaround applied only in the **user-level**
   `C:\Users\user\.gradle\gradle.properties` (outside the repo):
   `kotlin.incremental=false` and
   `kotlin.compiler.execution.strategy=in-process`. Build then succeeded.
4. **APK not installed or launched on a device/emulator** — no Android device
   is attached. APK build success is verified by Gradle/Flutter exit 0 and
   artifact existence/hash only. Debug builds are signed with the local debug
   keystore; no release/store signing key exists in the repo.

### Release APK attempt (not store-signed)

`flutter build apk --release` (same environment) **succeeded** in 304.3 s:

| Field | Value |
|---|---|
| Build output | `app/build/app/outputs/flutter-apk/app-release.apk` |
| Release artifact | `qa/release/farmloop-h0-release.apk` (gitignored `*.apk`) |
| Size | **60,146,068 bytes** (57.36 MiB; Flutter reported `57.4MB`) |
| SHA-256 | `4d1b39efbc9d9a47e35800c2aeac490fc4959da1485ede7259b8ed3d4eb4d099` |
| Signing | **Debug signing config** (`signingConfig = signingConfigs.getByName("debug")` in `android/app/build.gradle.kts`) — not store-signed; no key committed |
| Build log | `qa/apk_release_build.log` |
| Device verification | **Not installed/run on a device or emulator** — none attached |

Both APKs were built with default/empty `--dart-define` values; without real
`SUPABASE_URL`/`SUPABASE_ANON_KEY`/`SITE_ID` defines the app shows the
configuration error screen. Rebuild with `--dart-define` flags (see
`demo_runbook.md` §B) for a configured demo install.

---

## 6. Secrets scan / no-secrets verification

- `python qa/check_no_secrets.py` scans the repo working tree text files
  (skipping `.git`, `.dart_tool`, `build`, `__pycache__`, `.pytest_cache`,
  binaries/fonts/images/APK) for: `.env*` secret files (except
  `.env.example`), `*.pem`/`*.key`/`*.jks`/`*.keystore`/`secrets.py`, PEM
  private-key blocks, JWT-like tokens (flagging `service_role` JWTs), AWS/GitHub
  token patterns, the removed planted local demo password (literal is not
  repeated in docs), and non-placeholder literal values for sensitive keys
  outside tests/fixtures/docs/QA. `.env.example` placeholders and
  test/fixture values are exempt.
- Final result: **Scanned 298 text files; No secrets found. OK** (exit 0;
  re-run after any edits to confirm).
- Self-test: a temporary file containing a fake `service_role` JWT and the
  planted password was detected (exit 1, 2 findings) and removed; the scanner
  itself does not contain the contiguous planted string.
- No `.env`, keystore, PEM or service-role key exists in the working tree; no
  APK or signing key is committed (`.gitignore` covers `.env`, APK/AAB,
  screenshots, build dirs, `secrets.py`).

---

## 7. Screenshots (golden renders — no emulator)

- Captured with `flutter test --no-pub --update-goldens test/golden_capture.dart`
  from `app/`; source `app/test/golden_capture.dart`; output
  `qa/screenshots/home_en.png`, `home_hi.png`, `home_te.png`,
  `home_low_water_en.png` (360x800 logical, real bundled Manrope/Inter/Noto
  Devanagari/Noto Telugu fonts + Material Icons loaded via `FontLoader`).
- **Honest label:** these are widget-test golden renders, **not** Android
  emulator/device screenshots. PNGs are gitignored; `qa/screenshots/README.md`
  documents method/files.
- i18n overflow check at 360 dp: `app/test/i18n_layout_test.dart` visits core
  screens in Hindi and Telugu with no layout overflow exceptions.

---

## 8. Integration test entrypoint & live 8-step journey

- `app/integration_test/h0_journey_test.dart` added as a concise end-to-end
  UI-flow regression entrypoint using local fakes (sign-in -> Zones 30 s run
  lifecycle -> low-water block/clear -> log out-of-range water test -> alert
  acknowledge -> trial checks -> language switch). It compiles cleanly under
  `flutter analyze --no-pub`.
- Attempting `flutter test --no-pub integration_test/h0_journey_test.dart`
  failed with **"No supported devices connected"** (only Windows/Chrome/Edge
  are present; the project only has an Android platform, and no emulator/device
  is available). It was **not run**; do not treat it as executed evidence.
- The real **8-step H0 journey** against cloud Supabase + managed MQTT +
  worker + simulator + Android emulator/device is **UNVERIFIED**. The local
  equivalent protocol path is covered by `qa/local_e2e.py` (worker/simulator/
  Postgres only, not the Flutter app/cloud auth/realtime).

---

## 9. Explicitly UNVERIFIED items (not failures hidden, not green)

1. **Cloud Supabase deploy/migrations/seed/RLS live/Realtime websocket:**
   no cloud project credentials; local Postgres migrations/RLS/RPC/seed tests
   passed, cloud seed smoke test skipped. Live Realtime filter isolation,
   PostgREST/Auth behavior, and cloud worker connectivity unverified.
2. **Managed MQTT TLS 8883 + broker ACLs (CT-15):** no managed broker
   credentials; only local anonymous loopback plaintext broker tested. Worker/
   simulator TLS config code is unit-tested only.
3. **Android emulator/device live demo + 8-step manual journey:** no Android
   emulator/device attached; `integration_test` could not execute; debug and
   release APKs were built but **not installed/launched** on a device (see §5).
4. **Physical Rev B hardware/HITL TP-01..TP-13:** no rig/hardware; firmware
   logic tests (133) pass under CPython, HAL/services syntax-checked only;
   `docs/handoffs/firmware_hitl.md` is pending human sign-off.
5. **Native Hindi/Telugu review:** all translations agent-drafted; pending
   native review (`docs/handoffs/i18n-review-needed.md`); layout checked at
   360 dp via widget tests/goldens.
6. **Store/release signing:** release APK was built but uses the debug signing
   config; no store key provisioned or committed.
7. **Cloud worker free-tier deployment:** worker runs locally and in tests;
   no hosted worker deployed (laptop/worker runbook provided).
8. **Cloud-dependent parts of CT-03/CT-04/CT-13/CT-16:** abrupt LWT broker
   timeout E2E, 30 s run on cloud path (10 s local E2E; 30 s unit/widget
   tested), live Realtime tenant isolation, live offline/reconnect recovery.

---

## 10. Open bugs / limitations

- **No open P0/P1 bugs** found in the locally testable software scope.
- Fixed during QA: BUG-01 stale `widget_test.dart` (P1 gate), BUG-02 language
  switch SnackBar old locale (P2) — see `docs/handoffs/bugs.md`.
- Known P2/H1 limitations and unverified list: `docs/handoffs/bugs.md` and §9
  above; deviations: `docs/handoffs/deviations.md`.

---

## 11. Addendum (orchestrator, 2026-12-18) ? local full backend, PC web preview, local-demo mobile APK

Added after the initial QA report to make the complete app runnable **right
now** without cloud credentials:

| Item | Result |
|---|---|
| Local Supabase-compatible backend (`services/local_backend/`, A9) | **22 passed** (`python -m pytest services/local_backend/tests -q -W ignore`, scratch DB, real RLS + RPCs). Auth (GoTrue subset), PostgREST-style reads + 4 H0 RPCs, static hosting, CORS; no Realtime websocket (returns 426 ? app 3 s polling fallback). Real Dart `SupabaseClient` smoke + full-stack launcher smoke passed (A9 handoff). |
| One-command stack launcher | `scripts/run_local_demo.py` (+ `Start_FarmLoop_Demo.bat`) starts DB reset/seed, local backend (`0.0.0.0:54321`), amqtt (`127.0.0.1:18883`), worker, simulator (`127.0.0.1:18765`). Live-started for this addendum; device online + telemetry + config sync confirmed. |
| PC preview build (Flutter web) | `flutter build web --release` succeeded; served by the local backend at `http://127.0.0.1:54321/`. Served page loads full app (title `Farm Loop`), no runtime errors besides the documented expected failed WebSocket handshake (426 ? polling). |
| Live browser verification (real app + real local backend/Postgres/worker/MQTT/simulator) | **Passed:** sign-in (`demo@farmloop.local`); Home live state + amber Demo ribbon; Zones list + Zone detail; Run sheet 10 s ? Running with countdown ? Completed, runtime 0 min 10 s + 0.1 L Estimated, command row `completed` in DB with worker/simulator via MQTT; low-rain scenario ? critical banner + loop Tank low + zones Blocked + DB alert open; clear ? alert resolved + block cleared; Log water test pH 8.9/ammonia 0.10/nitrite 0.05 ? saved via `log_water_test`, new row `is_demo=true`, `WATER_PH_OUT_OF_RANGE` open (previous resolved), "Water test saved." SnackBar; Insights trial list + detail showing fixed vs sensor arms with live runtime updated (12 min 25 s / 9 min 20 s) and Estimated labels; English ? Hindi switch with localized SnackBar and back to English. |
| Flutter re-checks after web/error_mapper changes | `flutter analyze --no-pub` ? **No issues found**; `flutter test --no-pub` ? **31 passed**. |
| Local-demo mobile APK (primary mobile artifact) | `qa/release/farmloop-h0-local-demo.apk`, release build (debug signing config), 60,146,716 bytes, SHA-256 `c92e35379dcea9f82717392e303c85a9cc61772dd5760dd1190ee349352583aa`; built with `SUPABASE_URL=http://192.168.1.19:54321`, `SUPABASE_ANON_KEY=local-anon-key`, seeded site/device, `DEMO_MODE=true`; manifest verified to use `networkSecurityConfig` (cleartext only for local demo hosts; HTTPS otherwise). **Not installed/run on a physical phone** here. |
| Secrets scan | Re-run after all changes: **324 text files scanned; no secrets found** (`.env.local` is local-only/gitignored and skipped; `.env.local.example` placeholders allowed). |
| New deviations | D-13 local backend/launcher, D-14 PC preview via Flutter web, D-15 Android cleartext policy limited to local demo hosts, D-16 local-demo APK ? see `deviations.md`. |

**Still UNVERIFIED (unchanged):** cloud Supabase deploy/seed/live RLS/Realtime
websocket, managed MQTT TLS 8883 + broker ACLs (CT-15), physical-phone
install/run of the local-demo APK, live-cloud 8-step journey, physical Rev B
HITL TP-01..TP-13, native Hindi/Telugu review, store signing, hosted worker.
The local full-stack live check used loopback devices and local Postgres; it
does not count as a cloud or physical-rig pass.

---

## 12. Addendum 2 (orchestrator, 2026-12-18) ? ESP32 bridge, demo auto-login, rebuilt PC/APK

| Item | Result |
|---|---|
| ESP32 serial bridge (`services/esp32_bridge/`) | **12 passed** (`pytest services/esp32_bridge/tests -q -W ignore`). Bridges AGRI_SYNC USB serial `json`/CLI to H0 MQTT state/status/ack + cmd; enforces clock-sync/expiry/dedupe/duration checks. |
| Real ESP32 probe (COM3 CP210x) | **Serial read verified** with AGRI_SYNC Rev B `h0-0.1.0` device `fl-esp32-001`: 6 schema-1 JSON snapshots validated by worker `StateMessage`; air `29.0 ?C / 46?47 % RH`, rain OK, IR valid; **IO_EXPANDER_FAULT active** (expander not detected; all pumps/mist/return blocked; aerator ON fail-safe); soil/sump/E-stop/tank invalid; clock unsynced. **App?ESP32 end-to-end live link NOT completed:** the board later re-enumerated running the minimal D19 motor bench CLI (`main_motor_bench_backup.py`, no sensor telemetry), so the bridge could not publish real states. No firmware was flashed by the orchestrator. Local preview left on simulator source. |
| Demo auto-login button | Added on sign-in when local demo defines set (`DEMO_EMAIL`/`DEMO_PASSWORD` via dart-define from gitignored `.env.local`); hidden otherwise. New l10n key `signInDemoButton` (en/hi/te) ? 529 keys. `flutter analyze --no-pub`: **No issues found**; `flutter test --no-pub`: **33 passed** (31 + 2 new). |
| Rebuilt PC web preview | `flutter build web --release` succeeded with local demo defines; served by local backend at `http://127.0.0.1:54321/`. |
| Rebuilt local-demo APK | `qa/release/farmloop-h0-local-demo.apk` (final rebuild with current LAN IP `192.168.29.191`), 60,146,756 bytes, SHA-256 `f3688094557f7603b86d16a654bc31d70d3cdab80bc9aeaa5c122e06de0791c8`; LAN URL `http://192.168.29.191:54321` (current Wi-Fi IP; network security config includes 192.168.29.191, 192.168.1.19, loopback, emulator); manifest verified `networkSecurityConfig`. Not installed on a physical phone here. |
| New deviations | D-17 ESP32 serial bridge, D-18 demo auto-login button ? see `deviations.md`; hardware details in `docs/handoffs/AGENT-A10.md` and `services/esp32_bridge/README.md`. |

**Still UNVERIFIED:** full app UI driven by live ESP32 telemetry (board currently on
bench firmware; AGRI_SYNC restoration is human/HITL), physical-phone APK install/run,
cloud Supabase/MQTT/ACLs, physical Rev B HITL, native Hindi/Telugu review, store signing.
