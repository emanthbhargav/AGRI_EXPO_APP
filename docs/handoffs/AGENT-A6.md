# AGENT-A6 Handoff — Flutter Zones + Alerts (H0)

**Owner:** A6
**Status:** **CODE COMPLETE; STATIC ANALYSIS CLEAN** (0 errors, 0 warnings, 0 infos in owned paths). No runtime/widget/device verification was possible because other agents' files still have compile errors (see §5). A6 files are aligned with the repo-wide l10n named-placeholder regeneration (`l10n.yaml use-named-parameters: true`) and the `package:material_ui/material_ui.dart` migration.

## 1. Delivered paths

Only these paths were written (nothing in `core/**`, `l10n/**`, `pubspec.yaml`, `main.dart`, `app/**`, frozen docs, or other agents' feature folders was edited):

```text
app/lib/features/zones/zones_screen.dart            (S-03 Zones list)
app/lib/features/zones/zone_detail_screen.dart      (S-04 Zone detail)
app/lib/features/zones/run_sheet.dart               (S-05 Run sheet)
app/lib/features/alerts/alerts_screen.dart          (S-11 Alerts list)
app/lib/features/alerts/alert_detail_screen.dart    (S-12 Alert detail)
app/lib/features/alerts/critical_alert_banner.dart   (persistent critical banner)
docs/handoffs/AGENT-A6.md                           (this file)
```

No packages were added; no test/screenshot files were created (test paths are not in A6 ownership).

## 2. Public APIs (exact names other agents wire)

| File | Public API |
|---|---|
| `zones_screen.dart` | `class ZonesScreen extends ConsumerWidget { const ZonesScreen({super.key}); }` |
| `zone_detail_screen.dart` | `class ZoneDetailScreen extends ConsumerStatefulWidget { const ZoneDetailScreen({super.key, required this.zone}); final int zone; }` |
| `run_sheet.dart` | `Future<void> showRunSheet(BuildContext context, {required int zone})`; also exports `String? runBlockMessage(AppLocalizations l10n, RunBlockReason reason)` shared by zone detail and run sheet |
| `critical_alert_banner.dart` | `class CriticalAlertBanner extends ConsumerWidget { const CriticalAlertBanner({super.key}); }` |
| `alerts_screen.dart` | `class AlertsScreen extends ConsumerWidget { const AlertsScreen({super.key}); }` |
| `alert_detail_screen.dart` | `class AlertDetailScreen extends ConsumerStatefulWidget { const AlertDetailScreen({super.key, required this.alertId}); final String alertId; }`; also exports reusable `AlertSeverityBadge` and `AlertStatusChip` widgets used by the alerts list |

Existing callers checked: `app/app_shell.dart` uses `const ZonesScreen()`; `home_screen.dart` uses `const CriticalAlertBanner()`, `const AlertsScreen()` and `ZoneDetailScreen(zone: zone)`; `alert_detail_screen.dart` pushes `WaterTestDetailScreen(testId: ...)` from A7 (file present; signature matched).

## 3. Behaviours implemented

### S-03 `ZonesScreen`
- `Scaffold` (`context.colors.background`) + `AppBar` with `l10n.zonesTitle` (height grows with text scale); body wrapped in `RefreshIndicator` calling `liveDataProvider.notifier.refresh()`.
- Top-to-bottom: `CriticalAlertBanner` (if any active critical alert), persistent critical inline `AlertBanner` with `l10n.zonesPausedBanner` when `activeAlertsProvider` has `LOW_RAIN_WATER` or device rain float is low/invalid, helper `l10n.zonesHelper`, four `ZoneCard`s in order 1–4 from `zoneViewsProvider`. Tapping a card pushes `ZoneDetailScreen(zone: z.zone)`.
- States: first-load skeleton cards when `liveDataProvider.loading && snapshot == null`; cached data renders immediately; offline/no-cache shows `ErrorState` (`offlineNoCacheTitle`/`offlineNoCacheBody` or localized `lastError`) with Retry; no dead ends.

### S-04 `ZoneDetailScreen`
- `AppBar` with automatic back + `l10n.zoneName(zone: widget.zone)`; content scrollable, max width 720 on medium/expanded, pull-to-refresh.
- **Moisture card**: status chip (same icon+label mapping as `ZoneCard`), large `metricLarge` moisture (`'—'` when invalid, never a fake %), `ThresholdBar` with `zoneThresholdSemantics`, `zoneThresholdWaterBelow(onBelow:)` / `zoneThresholdStopAt(offAbove:)`, `zoneSensorRaw(raw:)`, and `zoneSensorInvalidHelper` in warning colour when invalid. Moisture semantics include the percentage.
- **Pump card**:
  - Latest command = `latestCommandFor(commands.where(type in run_actuator/stop_actuator), target: 'irrigation.zone.N')`; `commandUiStatus(..., actuatorOn: view.isRunning, now: ...)` (never shows Running before authoritative `actuatorOn`).
  - States: `commandSending` while RPC submitting/pending/sent; `zoneWaitingForDevice` for accepted-but-not-on or while running with stale data; `zonePumpRunning(remaining:)` + `LinearProgressIndicator` (`remaining / last run duration`) only while authoritative running and not stale; `commandCompleted` / `commandStopped` terminal; rejected/failed/expired uses `localizeAppError`/`localizeReason` copy (e.g. `commandPumpNotStartedRainLow`, `commandRejectedReason`, `errCommandExpiredBody`, `commandGenericFailure`); idle shows localized Off status.
  - Stop button when running or awaiting run/stop (`stopZone(zone)`), disabled with loading while stop is requested/submitting; Water now otherwise (`showRunSheet`). When `manualRunBlockReasonFor` is blocked, Water now is disabled and the matching `runSheetBlocked*` reason is rendered directly beneath it.
  - `zoneRunTodayLabel` + `formatRuntime`; `zoneEstLitresLabel` + `formatLitres`/`homeWaterNotCalibrated`; `Estimated` chip beside litres when flow is calibrated.
- **Mode card** (`zoneStateLabel`): Auto/Manual options (48 dp pill buttons, selected highlighted, semantics selected); Maintenance/unknown shown as non-interactive status chip + helper. Changing mode opens `showConfirmSheet`, then `setMode`; options disabled with visible reason when offline/not operator/device offline; in-flight guard via `submittingKeys` + local pending state, pending text `commandModePending`, SnackBar `commandModeChanged` on success or localized error body on failure.
- **Calibration card** (`zoneCalibrationTitle`, dry/wet raw from config with defaults), **IR card** (`zoneIrTitle`, `zoneIrInvalid` / `zoneIrMotion` / `zoneIrNoMotion`), **Rules card** (`zoneRulesTitle` with `zoneRuleOnBelow`, `zoneRuleOffAbove`, `zoneRuleMaxRun`, `zoneRuleCooldown`, `zoneRuleDaily`).
- Loading skeleton when `loading && snapshot == null`; offline/no-data `ErrorState` with Retry.

### S-05 Run sheet (`run_sheet.dart`)
- `showRunSheet` opens a scroll-controlled `BaseSheet` (`zoneRunSheetTitle(zone:)`), context line `zoneRunSheetContext(pct:, onBelow:)` or `zoneRunSheetContextNoSensor(onBelow:)`.
- Duration `ChoiceChip`s 10 s / 30 s / 60 s (`runDurationSeconds(seconds:)`, 30 s preselected); helper `runSheetHelper(max: config?.manualMaxS ?? 60)`.
- Block callout using `manualRunBlockReasonFor` + `runBlockMessage` (critical tone for safety blocks, warning for connectivity/permission/mode); sensor-invalid `SafetyNoteCard` with `runSheetSensorInvalidNote` when `ZoneStatus.sensorFault`.
- Primary `runSheetStart(seconds: selected)` disabled when blocked/offline/submitting; double-tap prevention from local synchronous `_submitting` + controller `submittingKeys` guard. On success the sheet pops (zone screen reflects authoritative lifecycle); on error the sheet pops and a SnackBar shows `localizeError(...).body`. Never displays Running itself.
- Secondary `actionCancel` (disabled while submitting).

### Persistent `CriticalAlertBanner`
- Watches `activeCriticalAlertsProvider`; returns `SizedBox.shrink()` when empty. Otherwise shows `AlertBanner(tone: critical)` with `alertCopyFor` title + `whatHappened`, action `actionView` (and whole-banner tap) pushing `AlertDetailScreen(alertId)`; shows `alertMoreAlerts(count:)` when more critical alerts exist. Not dismissible.

### S-11 `AlertsScreen`
- `AppBar` (automatic back) + `alertsTitle`; local filter chips All / Open / Critical / Warning / Resolved using `alertsFilter*` keys; filtering: Open = open or acknowledged (`isActive`), Critical/Warning = severity, Resolved = status resolved.
- Sorted newest first by `openedAt` (nulls last). Rows: `AlertSeverityBadge` (icon + semantic label), `alertCopyFor` title (wraps, never truncated), zone context `alertContextZone(zone:)` when present in context, relative opened time `formatRelativeTime`, `AlertStatusChip` (`alertStatusOpen`/`Acknowledged`/`Resolved`); resolved rows dimmed with `Opacity(0.78)` plus secondary title colour but remain readable; whole card taps through to `AlertDetailScreen`.
- Empty/no-match: scrollable `EmptyState(icon: Icons.verified_outlined, title: alertsEmptyTitle, body: alertsEmptyBody)` inside `RefreshIndicator`. First-load skeleton; offline/no-cache error state with Retry; cached alerts remain visible offline.

### S-12 `AlertDetailScreen`
- Reactive lookup in `alertsProvider` by id; missing → `ErrorState(errNotFoundTitle/errNotFoundBody)` with Retry; first-load skeleton while snapshot loading.
- Header card: large `AlertSeverityBadge` + `headlineSmall` title, `AlertStatusChip`, `alertOpenedAt(time:)` and (when resolved) `alertResolvedAt(time:)`; acknowledged banner with `alertAcknowledgedByYou` when status acknowledged.
- Sections card: `alertWhatHappened` / `alertWhatSystemDid` / `alertWhatToDo` from `alertCopyFor`; `AlertBanner(info)` with `alertGuidanceOnly` when `copy.isGuidanceOnly`.
- Context card (`alertContextTitle`, hidden if context has no displayable values): zones via `alertContextZone(zone:)`, measured value (`value` or `temp_c`) via `alertContextValue(value: formatNumber(...))`, range (`min`/`min_c` + `max`/`max_c`) via `alertContextRange(min:, max:)`, or limit (`max`/`max_c`) via `alertContextLimit(max:)`; tolerant of missing keys.
- Actions: water-quality alert with `testId` → `SecondaryButton(alertViewWaterTest)` pushing `WaterTestDetailScreen(testId)`; `DEVICE_OFFLINE` → non-action info container with `alertCheckPowerWifi`; open alert + `canOperateProvider` → `PrimaryButton(alertAcknowledgeButton)`, disabled/loading while submitting, calls `liveDataProvider.notifier.ackAlert(id)`, SnackBar `alertAcknowledgedToast` on success or `localizeError(...).body` on failure. Never resolves locally; reactive snapshot update flips status to acknowledged and hides the button.

### Cross-cutting quality
- Material 3 via `package:material_ui/material_ui.dart` + tokens only (`context.colors`, `AppSpacing`, `AppRadius`, `AppType`, `AppIconSizes`, `AppLayout`); no raw hex colours, no TODOs, no dead buttons, no hard-coded user-facing sentences (only punctuation/unit symbols like `—`, `%`, ` · ` as separators; numbers via formatters).
- Light/dark safe via tokens; icon + text for every status; AppBar heights scale with `textScalerOf` and titles wrap; chips in `Wrap`; no fixed-height boxes around text; buttons/chips/min touch targets ≥ 48 dp; semantic keys on interactive/stateful elements (`zoneCard-N`, `zoneDetailMoisture`, `zoneDetailWaterNowButton`, `zoneDetailStopButton`, `zoneDetailModeAuto/Manual`, `runSheet*`, `criticalAlertBanner`, `alertsFilter-*`, `alertRow-id`, `alertAcknowledgeButton`, `alertViewWaterTestButton`, etc.).
- Riverpod 2.6 (`ConsumerWidget`/`ConsumerStatefulWidget`); `mounted` checks after every `await`; `ScaffoldMessenger`/`Navigator` captured before awaits where needed.

## 4. Commands run and results

From `D:\SIgma porject\app` with PATH prepended (`C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin`):

```text
> flutter analyze --no-pub lib/features/zones lib/features/alerts
Analyzing 2 items...
No issues found! (ran in 5.7s)
```

- `dart analyze lib/features/zones lib/features/alerts` also returns **No issues found!**.
- Full `flutter analyze --no-pub` was also run for cross-file signature checks. It reports **no diagnostics in A6 files**; remaining diagnostics are in other agents' files (see §5).

## 5. Cross-agent issues / requests (not edited by A6)

1. **Remaining l10n placeholder-convention errors outside A6 ownership (blocking app compile).** The repo-wide l10n regeneration (Dec 18 10:14, `l10n.yaml use-named-parameters: true`) switched generated getters to named parameters; A6 files were converted to named and are clean. Other files still call the old positional API and currently fail analyze: `features/trial/trial_detail_screen.dart`, `features/trial/trial_screen.dart`, `features/water/log_water_test_screen.dart`, `features/water/water_screen.dart`, `features/water/water_test_detail_screen.dart`. Also check `features/dashboard/home_screen.dart` and `features/settings/*` for named/positional mismatches and `package:flutter/material.dart` imports (below).
2. **`flutter/material.dart` vs `material_ui` migration is incomplete outside A6 ownership.** `pubspec.yaml` now depends on `material_ui: ^1.14.0` and `core/**` plus A6 files import `package:material_ui/material_ui.dart`. Several `features/settings/*` screens (and `home_screen.dart`) still import `package:flutter/material.dart`, producing `deprecated_member_use` infos and a real `ThemeMode` type mismatch error in `features/settings/appearance_screen.dart` (Flutter `ThemeMode` vs `material_ui` `ThemeMode`). They need the same import migration.
3. **Other remaining errors/infos observed in full analyze (outside A6):** `test/widget_test.dart` still references the removed template `MyApp`; `main.dart:21` uses deprecated `anonKey` (replacement `publishableKey`).
4. **Mode-confirm microcopy gap (l10n frozen):** ARB has no dedicated strings for the mode-change confirmation sheet. A6 used existing localized copy: title `commandModePending(mode: targetLabel)`, body `automationsIrrigationExplain`, confirm label = target mode label, cancel `actionCancel`. Requested keys for native review/H1: a mode-confirm title, separate Auto/Manual consequence copy (e.g. "Manual pauses automatic irrigation and mist; return pump and aerator stay protected"), and a confirm label.
5. **Minor string reuse (no missing keys):** `waterStatusOff` is used for idle pump state on zone detail and `loopUnavailable` for unknown mode label; a dedicated zone-off key could be added later if desired.
6. **Zones rain-low duplication is intentional:** when `LOW_RAIN_WATER` is the only active critical alert, `CriticalAlertBanner` and the required inline `zonesPausedBanner` callout both render (brief explicitly allowed this order).

## 6. Limitations / not verified

- **No runtime/widget/golden/device tests** for A6 screens: adding tests is outside A6 ownership, and `flutter test`/app launch cannot currently succeed until the compile errors in §5.1–§5.3 are resolved. Verification is static analysis + code review only.
- No screenshots captured; 200% text scaling, Hindi/Telugu script rendering, dark theme, and real device touch targets were reviewed in code only.
- Mode confirmation copy uses the generic automation explanation because the ARB has no mode-specific keys (§5.4); it does state the mode label in the title/confirm button but does not specifically say "automatic watering is paused" in manual mode.
- Alert context values only display numeric `value`/`temp_c` and `min`/`max` aliases; arbitrary extra context keys are intentionally ignored so raw/internal IDs are never shown.
- `AlertDetailScreen` shows the acknowledged banner only for status `acknowledged`; resolved alerts show resolved time (the backend does not expose a friendly acknowledger name, and raw `acknowledged_by` UUIDs are intentionally not shown).
- H1 features intentionally absent: maintenance mode entry/exit, config editing, alert ignore/resolve action, notification push.
