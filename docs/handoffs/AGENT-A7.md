# AGENT-A7 Handoff — Flutter Water + Trial/Insights

**Owner:** A7
**Status:** **CODE COMPLETE; STATIC ANALYSIS CLEAN** (0 errors, 0 warnings; 5 toolchain-wide deprecation infos — see §4). No runtime/widget/device verification was possible in this session because the app package currently has pre-existing compile errors outside A7 ownership (see §5).

## 1. Delivered paths

Only these paths were written:

```text
app/lib/features/water/water_screen.dart            (S-06 Water)
app/lib/features/water/log_water_test_screen.dart   (S-07 Log water test)
app/lib/features/water/water_test_detail_screen.dart(S-08 Water test detail)
app/lib/features/trial/trial_screen.dart            (S-09 Insights / trial list)
app/lib/features/trial/trial_detail_screen.dart     (S-10 Trial detail)
docs/handoffs/AGENT-A7.md                           (this file)
```

No files in `core/**`, `l10n/**`, `pubspec.yaml`, `main.dart`, `app/**`, or frozen docs `00`–`07` were edited. No packages were added. No new tests or screenshots were created (test paths are not in A7 ownership).

## 2. Public APIs (exact names other agents wire)

| File | Public API |
|---|---|
| `water_screen.dart` | `class WaterScreen extends ConsumerWidget { const WaterScreen({super.key}); }` |
| `log_water_test_screen.dart` | `class LogWaterTestScreen extends ConsumerStatefulWidget { const LogWaterTestScreen({super.key}); }` — pops with `true` on successful save |
| `water_test_detail_screen.dart` | `class WaterTestDetailScreen extends StatelessWidget { const WaterTestDetailScreen({super.key, required this.testId}); final String testId; }` |
| `trial_screen.dart` | `class InsightsScreen extends ConsumerWidget { const InsightsScreen({super.key}); }` |
| `trial_detail_screen.dart` | `class TrialDetailScreen extends StatelessWidget { const TrialDetailScreen({super.key}); }` |

Existing callers verified while analyzing/running full `lib` analysis: `AppShell` (`WaterScreen`, `InsightsScreen`), `HomeScreen._logWaterTest` (`LogWaterTestScreen`, awaits `bool`), `AlertDetailScreen` (`WaterTestDetailScreen(testId: testId)`).

## 3. Behaviours implemented

### S-06 `WaterScreen`
- `Scaffold` + `AppBar(l10n.waterTitle)` and header `StatusChip(l10n.waterModelFishBadge, variant: info)` at the top of the scroll body (deliberately not in `AppBar.actions` so 200% text scale cannot overflow the 56 dp toolbar).
- `RefreshIndicator` → `ref.read(liveDataProvider.notifier).refresh()`.
- States: first-load `Skeleton` blocks; offline-with-no-cache `EmptyState` (`offlineNoCacheTitle`/`offlineNoCacheBody` + Retry); load error `ErrorState` (`homeErrorTitle` + `localizeAppError(...).body` + support code + Retry); cached-content offline shows `AlertBanner` (`offlineHelper`).
- `SafetyNoteCard` (`waterTitle` / `waterSafetyRainNotFishReady`, `water_drop_outlined`).
- **Water sources & fish loop card** (`waterSourcesTitle`) with icon + label + detail/helper + `StatusChip` for each row:
  - Rain tank: invalid → neutral `waterStatusUnavailable`; low → critical `waterStatusLow`; else ok `waterStatusOk`.
  - Fish tank temperature: uses `state.sensors.tankWater` + `config.tankTemp` (fallback 22–30 °C, matching `LoopStrip`); text `waterFishTempWithin` / `Above` / `Below` (`formatNumber(..., maxDecimals: 1)`) or `waterFishTempUnavailable`; ok chip when within, warning chip `waterTestOutOfRange` when out of band, neutral unavailable otherwise; helper `waterFishBandHelper` always shown.
  - Sump: invalid → unavailable; low → critical `waterStatusLow`; else ok.
  - E-stop: invalid → unavailable; engaged → critical `waterStatusEngaged`; else ok.
  - Return pump: missing → unavailable; `blockedBy != null` → localized reason `localizeReason(l10n, blockedBy)` with warning for `SUMP_LOW` and critical otherwise; on → ok `waterStatusOn`; off → neutral `waterStatusOff`.
  - Aerator: missing → unavailable; paused → warning `waterStatusPaused`; on → ok `waterStatusOn`; off → neutral `waterStatusOff`.
- **Water quality** (`waterQualityTitle`): `PrimaryButton(key: 'waterLogTestButton')` pushes `LogWaterTestScreen`, awaits `bool`; on `true` (and `context.mounted`) shows SnackBar `waterTestSaved`. When `isOfflineProvider` is true the button is disabled (`onPressed: null`) and `waterSaveOffline` is rendered directly beneath it.
- Latest test: tests sorted newest-first from `waterTestsProvider`. Empty → Card/`EmptyState` (`waterNoTestsTitle`/`waterNoTestsBody`). Otherwise tappable Card showing `waterLatestTestTitle`, `formatAbsoluteDateTime(testedAt)`, demo chip (`waterTestDemoSeeded`) when `isDemo`, pH / Ammonia (ppm) / Nitrite (ppm) values (`formatNumber`, up to 3 decimals for ammonia/nitrite) with per-parameter `WaterTestAssessment` `StatusChip`s (`waterTestWithinRange` ok, `waterTestAboveRange`/`waterTestBelowRange` warning). Tapping opens `WaterTestDetailScreen(testId: ...)`.
- Guidance card (`waterGuidanceTitle`) appears under the latest card when `assessment.anyOutOfRange`, listing only the relevant `waterGuidancePh` / `waterGuidanceAmmonia` / `waterGuidanceNitrite` rows plus `waterGuidanceOnly`.
- Recent tests (`waterRecentTestsTitle`): up to 5 older tests (`tests.skip(1).take(5)`) shown as compact tappable rows (date, three parameter values, warning icon with semantics label when out of range, chevron) opening `WaterTestDetailScreen`.

### S-07 `LogWaterTestScreen`
- `Scaffold` + `AppBar(l10n.logTestTitle)` (automatic back), `resizeToAvoidBottomInset: true`, scrollable form (`SingleChildScrollView`, keyboard-dismiss on drag, max content width 560).
- **Date & time row** (`Key('logTestDateTime')`): defaults to `ref.read(nowProvider)()`, displays `formatAbsoluteDateTime(_testedAt)`, label/helper `logTestDateTime` / `logTestDateTimeHelper`. Tap opens `showDatePicker` (`firstDate = dateOnly(now − 7 d)`, `lastDate = dateOnly(now)`) then `showTimePicker`. If the combined pick is after now or before `now − 7 d`, it is clamped into the window and `logTestDateTimeError` is shown. Save re-validates the window.
- **Fields** (decimal keyboard, comma accepted via `,` → `.`, `double.tryParse` + `isFinite`, live validation via `AutovalidateMode.onUserInteraction` + `onChanged` setState):
  - pH (`Key('logTestPh')`): required, 0–14, helper `waterRangePh(6.5, 8.5)`.
  - Ammonia (`Key('logTestAmmonia')`): required, 0–8, helper `waterRangeMax(0.25)`.
  - Nitrite (`Key('logTestNitrite')`): required, 0–5, helper `waterRangeMax(0.25)`.
  - Temperature (`Key('logTestTemp')`): optional, 0–45 when non-empty, helper `logTestTempHelper`.
  - Notes (`Key('logTestNotes')`): optional, 3 lines, `maxLength: 500` with `MaxLengthEnforcement.none` so the custom validator can surface `logTestNotesTooLong` when > 500 characters (trimmed rune count); helper `logTestNotesHelper`.
  - Errors: `logTestRequired`, `logTestInvalidNumber`, `logTestRangeError(min, max)` (formatted via `formatNumber`).
  - Non-blocking warning preview (`_WarningPreview`, warning container + icon): `logTestOutOfRangeBelow` for pH < 6.5, `logTestOutOfRangeAbove` for pH > 8.5 / ammonia > 0.25 / nitrite > 0.25, shown only when the value is otherwise a valid in-hard-range number.
- **Save** (`Key('logTestSaveButton')`): `PrimaryButton` label `logTestSaveButton` / `logTestSaving`, disabled while `_saving` or offline, duplicate-submit guard (`if (_saving) return`), offline helper `waterSaveOffline` under the button. On save validates `testedAt` window + `Form`, builds `WaterTestInput(testedAt: _testedAt.toUtc(), ph, ammoniaPpm, nitritePpm, tempC, notes: trimmed empty → null)` and calls `ref.read(liveDataProvider.notifier).logWaterTest(input)`; on success `Navigator.of(context).pop(true)`. On failure `localizeError(l10n, error).body` (maps via `AppError`/`mapError`) is shown in an inline `Semantics(liveRegion: true)` danger box above the button, `_saving` resets, and all controller values remain intact.

### S-08 `WaterTestDetailScreen`
- `Scaffold` + `AppBar(l10n.waterTestDetailTitle)` (automatic back). Body is a `Consumer` watching `waterTestsProvider`; resolves `testId`. Missing → `ErrorState(title: l10n.waterTestNotFound, body: l10n.errNotFoundBody)`.
- Header card: `waterTestRecordedAt` label, `formatAbsoluteDateTime(testedAt)`, demo chip `waterTestDemoSeeded` when `isDemo`, and warning chip `waterTestOutOfRange` when any parameter is out of range.
- Details card (`waterTestDetailsTitle`): `_TestResultRow` blocks for pH (`waterTestPh`), Ammonia (ppm) (`logTestAmmoniaLabel`), Nitrite (ppm) (`logTestNitriteLabel`), each with `formatNumber` value, range (`waterRangePh(6.5, 8.5)` / `waterRangeMax(0.25)`), and status `StatusChip` (`waterTestWithinRange` ok; `waterTestAboveRange` / `waterTestBelowRange` warning). Optional temperature row when `tempC != null` (`waterTestTemp`, °C). Notes section under `logTestNotesLabel` when trimmed notes are non-empty.
- Guidance card when `assessment.anyOutOfRange`: `waterGuidanceTitle` + relevant `waterGuidancePh/Ammonia/Nitrite` + `waterGuidanceOnly`.

### S-09 `InsightsScreen` (trial list)
- `Scaffold` + `AppBar(l10n.insightsTitle)` + `RefreshIndicator` → refresh. States: skeleton while first load; offline-no-cache empty/retry; error `ErrorState` + retry; cached-data offline `AlertBanner` (`offlineHelper`). When a snapshot exists: `SectionHeader(l10n.trialListTitle)`, then trial card or `EmptyState(trialNoTrialTitle, trialNoTrialBody)` when `trialSummaryProvider` is null.
- Trial card: `trial.name`, crop, dates `formatShortDate(startDate) – formatShortDate(endDate)`, status chip (`running` → info `trialStatusRunning` with play icon; `completed` → ok `trialStatusCompleted`; `draft` → neutral `trialStatusDraft`), two arm pills (`trialArmFixed` soil accent / `trialArmSensor` water accent), seeded chip `trialSeededChip` when `hasSeededHistory || trial.isDemo`, context line `trialContextDays(historyDays)`, and `trialCardOpen` affordance. Whole card is tappable (including the `trialCardOpen` text) and pushes `TrialDetailScreen`. No "New trial" button.
- `historyDays = summary.days.length > 1 ? summary.days.length - 1 : 0` (the RPC `days` array includes today, so the seeded 8-row response shows "7 days + today" per doc 02 §10.9). The brief's literal `days.length` would have displayed "8 days + today".

### S-10 `TrialDetailScreen`
- `Scaffold` + `AppBar(l10n.trialDetailTitle)`; body `Consumer` watching `trialSummaryProvider` and `siteProvider`. Null summary → scrollable centred `EmptyState(trialNoTrialTitle, trialNoTrialBody)` with a `SecondaryButton` Back action.
- Header card: trial name, status chip, seeded chip (`trialSeededChip`) when `hasSeededHistory || trial.isDemo`, crop (eco icon), site name from `siteProvider` when available (place icon), start/end date blocks (`trialStartDateLabel` / `trialEndDateLabel` + `formatShortDate`).
- Comparison cards (`_ArmComparisonCard`): side-by-side `Row` of two `Expanded` cards when `MediaQuery.sizeOf(context).width >= 400`, stacked otherwise. Each card: soil/water accent icon circle (`Icons.schedule` / `Icons.sensors`), `trialArmFixed` / `trialArmSensor`, `zoneName(arm.zone)`, fixed schedule (`trialScheduleTitle` + `trialScheduleValue(durationS, slots.join(', '))`, `—` fallback when missing), sensor thresholds (`trialThresholdsTitle` + `trialThresholdsValue(onBelow.round(), offAbove.round())`, `—` fallback), `trialFlowLabel` + `trialFlowValue(lpm.toStringAsFixed(1))` or `trialFlowNotCalibrated`, `trialRuntimeLabel` + `formatRuntime`, `trialEstimatedLitres` + `formatLitres` or `homeWaterNotCalibrated`, and `StatusChip(l10n.estimatedLabel, variant: estimated)` beside the litres value whenever litres are shown.
- Today's runtime card (`trialTodayTitle` + `trialTodayLive`): `LayoutBuilder` horizontal bars (12 dp track, fixed arm soil, sensor arm water) scaled to `max(fixed.liveTodayS, sensor.liveTodayS)` with `formatRuntime` labels; bar visuals are `ExcludeSemantics` and the labels carry the values. Warning note `trialTodaySeededNote` shown when the latest day row has source `seed`/`simulator` on either arm (or `isTodaySeeded`). Below a divider: `trialHistoryLabel` with each arm's `historySeedS` via `formatRuntime`.
- Delta card: `StatusChip(estimatedLabel, estimated)` plus delta text from `summary.deltaLitres` — null → `trialDeltaUnavailable`; `isNegligibleDelta` → `trialDeltaSame`; negative → `trialDeltaLess(oneDecimal(abs))`; positive → `trialDeltaMore(oneDecimal(abs))`.
- Always-visible `SafetyNoteCard` (`estimatedLabel` / `trialMethodNote`, calculator icon) and Limitations card (`trialLimitationsTitle` + `trialLimitationsBody`). No export / add-observation / H1 placeholders.

### Cross-cutting quality
- Tokens only (`context.colors`, `AppSpacing`, `AppRadius`, `AppType`, `AppIconSizes`, `AppLayout`); no raw hex, no `Color(...)`, no TODOs, no dead buttons, no hard-coded sentences (only punctuation/unit symbols `°C`, `—`, `–`, `, ` as separators; numbers formatted via `formatNumber`/`oneDecimal`/`formatRuntime`/`formatAbsoluteDateTime`/`formatShortDate`).
- Light/dark safe via tokens; `StatusChip`/pills are icon + text (never colour-only); no fixed-height boxes around text; label/value pairs use `Wrap` where needed so 200% text scale wraps rather than overflows; all tappables are at least 48 dp high (`ConstrainedBox(minHeight: 48)` on compact test rows, `PrimaryButton`/`SecondaryButton`/`InkWell` cards).
- All user-facing strings come from `AppLocalizations.of(context)` (generated getters).
- Riverpod 2.6 (`ConsumerWidget`, `ConsumerStatefulWidget`, `Consumer`); `mounted`/`context.mounted` checked after every `await` before using `BuildContext`.

## 4. Commands run and results

From `app/` with PATH prepended (`C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin`):

```text
> dart analyze lib/features/water lib/features/trial
Analyzing water, trial...
   info - lib\features\trial\trial_detail_screen.dart:3:1 - 'package:flutter/material.dart' is deprecated and shouldn't be used. Use package:material_ui/material_ui.dart instead. ...
   info - lib\features\trial\trial_screen.dart:1:1 - (same)
   info - lib\features\water\log_water_test_screen.dart:1:1 - (same)
   info - lib\features\water\water_screen.dart:1:1 - (same)
   info - lib\features\water\water_test_detail_screen.dart:1:1 - (same)
5 issues found.
```

- **0 errors, 0 warnings.** The 5 infos are the Flutter 3.50.3 `package:flutter/material.dart` deprecation (replacement `package:material_ui/material_ui.dart` is not a dependency in `pubspec.yaml`/`.dart_tool/package_config.json`). The same info is reported for `lib/core/**` and `lib/features/auth/sign_in_screen.dart`; switching would require a pubspec change and is outside A7 ownership, so `material.dart` was kept for consistency with all core widgets/screens.
- All errors from the first analyze pass in A7 files were fixed: generated l10n placeholder getters are **positional** (see §5.1), so the 16 placeholder calls in A7 files were switched from named to positional after inspecting `app_localizations.dart`; one unused local (`c` in `_SourcesCard`) was removed.
- Full `dart analyze lib` was also run for cross-file signature checks. It reports no diagnostics in A7 files other than the 5 `material.dart` infos above, and confirms `AppShell`, `HomeScreen` and `AlertDetailScreen` call the A7 public APIs with compatible signatures. All other reported diagnostics are in `core/**`, `app/**` or `lib/l10n/generated/**` (outside A7 ownership — §5).

## 5. Cross-agent issues / requests (not edited by A7)

1. **l10n generated code is stale and the placeholder-argument convention is inconsistent across the repo (blocking app compile).**
   - `lib/l10n/generated/` timestamps (Dec 17 19:06) predate the ARB edits (Dec 17 19:11). Generated getters are missing keys now in `app_en.arb` and used by core — e.g. `pumpTimeValue`, `pumpTimeHoursMinutes`, `litresValue` are absent (`formatters.dart` fails to resolve them), and `commandRejectedReason`, `errDurationBody`, `alertWaterPhBody`, etc. are missing/mismatched.
   - Flutter `gen-l10n` defaults to **positional** placeholder parameters (`String waterRangePh(String min, String max)`), which is what the current `generated/app_localizations.dart` exposes. A7 code matches that current generated API. However `core/l10n/alert_copy.dart`, `core/network/localized_error.dart`, `core/widgets/loop_strip.dart`, `core/widgets/banners.dart` (partly), `core/utils/formatters.dart` (partly), `app/app.dart`, and `features/dashboard/home_screen.dart` call placeholder getters with **named** arguments, while `core/widgets/zone_card.dart`, `features/zones/zone_detail_screen.dart`, and A7 files use positional. `dart analyze lib` currently fails on these named-vs-positional errors.
   - **Request to orchestrator/A5:** pick one convention, add it to `l10n.yaml` if named is desired (`use-named-parameters: true`), regenerate with `flutter gen-l10n`, and align callers. If `use-named-parameters: true` + regeneration is chosen, the A7 call sites needing conversion from positional → named are: `water_screen.dart` (`waterFishTempWithin/Above/Below`), `log_water_test_screen.dart` (`logTestRangeError` ×2, `waterRangePh`, `waterRangeMax` ×2), `water_test_detail_screen.dart` (`waterRangePh`, `waterRangeMax` ×2), `trial_screen.dart` (`trialContextDays`), `trial_detail_screen.dart` (`trialDeltaLess`, `trialDeltaMore`, `trialScheduleValue`, `trialThresholdsValue`, `trialFlowValue`, `zoneName`). If default positional + regeneration is chosen, A7 files need no changes but the named calls in core/home must be converted.
2. **Other existing compile errors observed in `dart analyze lib` (outside A7 ownership, not touched):**
   - `core/providers/app_providers.dart`: undefined `SupabaseConfig` (`authRepositoryProvider`, `dataRepositoryProvider`, `realtimeServiceProvider`).
   - `core/auth/auth_repository.dart`, `core/data/supabase_data_repository.dart`, `core/realtime/realtime_service.dart`: undefined `SupabaseClient` (supabase package not resolving in current package config / dependency state).
   - `core/theme/app_theme.dart`: `SnackBarThemeData.actionTextStyle` is not a defined named parameter in this Flutter version.
   - `core/theme/tokens.dart`: `library;` directive appears after the doc comment/import? (`library_directive_not_first`).
   - `core/l10n/alert_copy.dart`, `core/network/localized_error.dart`, `core/utils/formatters.dart`, `core/widgets/loop_strip.dart`, `app/app.dart` placeholder-call errors per §5.1.
3. **`package:flutter/material.dart` deprecation info** appears across core/auth/features on Flutter 3.50.3; replacing it with `package:material_ui/material_ui.dart` requires a pubspec/package-config change outside A7 ownership (and template `widget_test.dart` references `material_ui`/`MyApp`). Left consistent with core.
4. **No core/l10n change was required for A7 UI logic**, only the regeneration/argument-convention fix above so the app can compile.

## 6. Limitations / not verified

- **No runtime/widget/golden/device test execution** for A7 screens: adding test files is outside A7 ownership, and `flutter test`/app launch currently cannot succeed while the existing core/l10n compile errors in §5 are unresolved. Verification is static analysis + code review only.
- No screenshots captured (`docs/handoffs/screenshots/` not in A7 ownership; app cannot run yet).
- S-06 `WaterScreen` and S-09 `InsightsScreen` show an in-body offline `AlertBanner` when offline; `AppShell` also renders the global `OfflineBanner`. If the duplicated offline copy is undesired in the shell, the two `AlertBanner` blocks can be dropped with no functional loss (the disabled Log button + `waterSaveOffline` helper still satisfy the offline rules for Water).
- S-06 recent-tests list excludes the latest test (shown in the summary card) to avoid duplicating it; if a product decision wants the latest row repeated in "Recent tests", change `tests.skip(1)` to `tests` in `water_screen.dart`.
- S-06 header badge is at the top of the scroll body rather than in `AppBar.actions` to guarantee 200% text-scale / long Telugu+Hindi label safety inside the 56 dp toolbar.
- Log water screen clamps an out-of-window/future date-time pick to the nearest valid bound and shows `logTestDateTimeError`; saving then uses the clamped valid time after re-validating the window.
- H1 features intentionally absent: water-test edit/delete, "See all" tests, offline outbox for tests, trial creation, add observation, export, maintenance pause controls, flow calibration.
- Date/time pickers rely on `GlobalMaterialLocalizations` delegates configured in `app/lib/app/app.dart` (present); no custom picker theming beyond inherited app theme.
