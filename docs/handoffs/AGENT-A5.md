# AGENT-A5 (subagent A5b) Handoff — Flutter shell, Home/Dashboard, More/settings

**Owner:** subagent A5b (Flutter shell, Home/Dashboard, More/settings screens)
**Status:** implementation complete for owned files; `dart analyze` on owned paths reports **0 errors / 0 warnings** and only the repo-wide `package:flutter/material.dart` deprecation info (9 infos, one per file, see §4). App-wide compile is still blocked by cross-agent/core l10n call-site mismatches and pre-existing core errors outside this subagent's ownership (§5).

## 1. Delivered paths

All writes limited to the subagent A5b ownership list:

```text
app/lib/app/app_shell.dart
app/lib/features/dashboard/home_screen.dart
app/lib/features/settings/more_screen.dart
app/lib/features/settings/device_info_screen.dart
app/lib/features/settings/automations_screen.dart
app/lib/features/settings/language_screen.dart
app/lib/features/settings/appearance_screen.dart
app/lib/features/settings/help_screen.dart
app/lib/features/settings/about_screen.dart
docs/handoffs/AGENT-A5.md
```

No edits were made to `core/**`, `l10n/**`, `pubspec.yaml`, `main.dart`, `app/app.dart`, `features/auth`, `features/zones`, `features/water`, `features/alerts`, `features/trial`, or frozen docs `00`–`07`.

## 2. Delivered APIs and behavior

### `app/lib/app/app_shell.dart`
- `class AppShell extends ConsumerStatefulWidget { const AppShell({super.key}); }`
- `Scaffold` → `SafeArea(bottom: false)` → `Column` with persistent `const DemoRibbon()`, `const OfflineBanner()`, then `Expanded(child: IndexedStack(index: _index, ...))`. Child tab `Scaffold`s have transparent/background colors and their own `AppBar`; top inset is consumed once by the shell `SafeArea`.
- Tabs in order: Home, Zones, Water, Insights, More.
- `NavigationBar` destinations with `navHome/navZones/navWater/navInsights/navMore` labels and outline/filled icons (`home`, `grass`, `water_drop`, `science`, `menu_open`/`more_horiz`).
- Badges:
  - Home: 8 dp danger dot when `activeCriticalAlertsProvider.isNotEmpty`.
  - Zones: primary count `Badge(label: Text('$count'))` when `wateringZoneCountProvider > 0`.
  - Water: 8 dp danger dot when any active alert has `isWaterQualityAlert`.
- Tab state kept alive via `IndexedStack`; tab changes use `_index` state; `HomeScreen` receives `onOpenTab: (int index) => setState(...)`.

### `app/lib/features/dashboard/home_screen.dart` (S-02 Home)
- `class HomeScreen extends ConsumerWidget { const HomeScreen({super.key, required this.onOpenTab}); final ValueChanged<int> onOpenTab; }`
- Inner `Scaffold` + `AppBar`: title is site name (`siteProvider?.name ?? l10n.appName`), bell `IconButton` with tooltip `alertsBellTooltip`, semantics `alertsBellSemantics(count: activeAlertCount)` / `alertsBellSemanticsNone`, small danger dot when `activeAlertCountProvider > 0`, pushes `AlertsScreen`.
- Body header meta `Wrap`: connection/source chip (`chipOffline` neutral + cloud-off icon, `chipDemo` demo variant, `chipLive` ok + sensors icon), current mode chip (`modeAuto` ok, `modeManual` info, `modeMaintenance` warning; hidden for `DeviceMode.unknown`), and `formatLastUpdated(...)` using `tickProvider`/`nowProvider`.
- `RefreshIndicator` + always-scrollable `ListView` calling `liveDataProvider.notifier.refresh()`; content centered at max 720 dp on tablets.
- First-load skeleton (`_HomeSkeleton`) when `live.loading && snapshot == null` — header, loop card, water card and 2×2 zones blocks; no full-screen spinner; semantics label `loadingLabel`.
- No-snapshot states:
  - Non-offline `lastError` → full `ErrorState` with `homeErrorTitle`, `localizeAppError(l10n, error).body`, `supportCode`, Retry.
  - Offline (`isOfflineProvider` or offline error) → `offlineNoCacheTitle` / `offlineNoCacheBody` with Retry, wrapped in pull-to-refresh.
  - Otherwise → `homeEmptyTitle` / `homeEmptyBody` with Retry.
- Cached/content state renders immediately. Body order: header meta → `const StaleBanner()` → `const CriticalAlertBanner()` → hero Farm Loop card (`RoundedRectangleBorder` radius `AppRadius.xlAll` with token outline; `SectionHeader(homeLoopTitle)` + `LoopStrip` with Water/Fish taps → tab 2, Waste tap → `HelpScreen`) → alerts summary card (`alertCountLabel` with active non-critical count; tap → `AlertsScreen`) → Water today card → Zones preview → Quick actions → Last updated/source caption.
- Water today card: `MetricTile` (`homeWaterTodayTitle`, value `formatLitres(...)` or `homeWaterNotCalibrated`, `estimated` chip only when litres available, tabular `context.metricMediumStyle`), pump time row (`homePumpTime` + `formatRuntime(l10n, totalRuntimeS)` with tabular `context.metricSmallStyle`), `homeWaterMethodNote` caption.
- Zones preview: `SectionHeader(homeZonesTitle, trailing: See all → tab 1)`; 2-column `Row` pairs (`Expanded` `ZoneCard(view, showChevron: false)`) with intrinsic heights (no `childAspectRatio`); tap pushes `ZoneDetailScreen(zone: view.zone)`.
- Quick actions: `SecondaryButton`s — Water a zone → tab 1; Log water test → push `LogWaterTestScreen`, await `true` → SnackBar `waterTestSaved` (offline save disabled by the log screen); View trial → tab 3.
- Footer: `formatLastUpdated(...)` and `sourceLabel(source: ...)` using simulator → `sourceSimulator`, device → `sourceDevice`, else `sourceSeed`; offline shows `chipOffline` as source text.
- No actuation controls on Home.

### `app/lib/features/settings/more_screen.dart` (S-13)
- `class MoreScreen extends ConsumerWidget { const MoreScreen({super.key}); }`, AppBar `moreTitle`, pull-to-refresh.
- Profile card: display name (`profile.displayName`, fallbacks site name → `appName`), email when present, role chip (`roleOwner/roleOperator/roleViewer`, info for owner/operator, neutral for viewer) only when role known.
- Card list of `ListTile` rows (`_SettingsRow`) with icon, title, subtitle, chevron: Device info → `DeviceInfoScreen`; Automations → `AutomationsScreen`; Language (trailing current `AppLanguage.nativeName`) → `LanguageScreen`; Appearance → `AppearanceScreen`; Help & safety → `HelpScreen`; About → `AboutScreen`.
- Destructive-styled outlined sign-out button, disabled while `authControllerProvider.submitting`; calls `showConfirmSheet(...)` with `signOutConfirmTitle/Body/Button/StayButton`, `destructive: true`, `icon: Icons.logout`; on confirm calls `authControllerProvider.notifier.signOut()` (notifier captured before await).
- Footer: `moreDemoFooter(version: config.appVersion, environment: config.environmentLabel)`, monospace build hash when non-empty, `moreEnvironmentDemo` chip when `config.demoMode`.

### `app/lib/features/settings/device_info_screen.dart` (S-14)
- `class DeviceInfoScreen extends ConsumerWidget`; AppBar `deviceInfoTitle` (automatic back); pull-to-refresh.
- Watches `deviceProvider`, `deviceStateProvider`, `deviceConfigProvider`, `deviceOnlineProvider`, `tickProvider`, `deviceDataAgeProvider`, `isStaleProvider`, `isOfflineProvider`, `nowProvider`.
- Stale warning `AlertBanner` when stale and not app-offline, built from `deviceDataAgeProvider` + `staleBanner(age: ...)`.
- Null device → `EmptyState` with `Icons.sensors_off`, `deviceInfoTitle`, `deviceInfoNoDevice`, Retry.
- Device card `InfoRow`s: name, id (monospace), hardware revision (raw value; `Not reported` when empty), firmware (`state.fw` → `device.firmwareVersion` → `deviceInfoNotReported`), source (`sourceSimulator` if device or state is simulator else `sourceDevice`), connection row with `StatusChip` (`deviceInfoOnline` ok / `deviceInfoOffline` neutral), last seen (`formatRelativeTime` + newline + `formatAbsoluteDateTime`), Wi-Fi signal (`deviceInfoSignalValue(dbm: rssi)` or `deviceInfoNotReported`).
- Config card: applied config version, applied config hash (monospace or not reported), latest config version + status chip (`deviceInfoConfigApplied` ok when applied version equals `config.configVersion`, otherwise `deviceInfoConfigPending` warning; chip hidden when no config). `_ChippedInfoRow` stacks value row + chip so 200% text cannot squeeze/overflow `InfoRow`.
- `deviceInfoReadOnlyNote` caption at bottom.

### `app/lib/features/settings/automations_screen.dart` (S-15)
- `class AutomationsScreen extends ConsumerWidget`; AppBar `automationsTitle`; pull-to-refresh.
- Null `deviceConfigProvider` → `EmptyState` (`automationsTitle` / `automationsUnavailable`, tune icon, Retry).
- Non-dismissible water-container note card with `automationsNote`.
- Read-only `_AutomationSection` cards with icon, title, explanation, bullet lines:
  - Irrigation: `automationsManualMax(seconds: config.manualMaxS)`; per zone `automationsZoneRule(zone:, onBelow: .round(), offAbove: .round())`, `automationsLimits(maxRunS:, cooldownS:, dailyS:)`, `automationsCalibration(dry:, wet:)`.
  - Mist: `automationsMistRule(onBelow:, offAbove:)`, `automationsMistManualMax(seconds:)`, `automationsLimits(...)`.
  - Aquaponics: `automationsReturnPumpModeOn`, `automationsAeratorPauseMax(seconds:)`, `automationsReturnPauseMax(seconds:)`.
  - Fish tank temperature: `automationsTankTempRange(min:, max:)` (`formatNumber(..., maxDecimals: 1)`), `automationsTankTempOffset(offset:)`.
  - Sampling: `automationsSamplingSensors(ms:)`, `automationsSamplingTemp(ms:)`, `automationsSamplingPublish(s:)`, `automationsSamplingRetain(s:)`.
  - Safety: `automationsSafetyTtl(s:)`, `automationsSafetyFloat(ms:)`, `automationsSafetyEstop(ms:)`.
- No edit controls or dead buttons.

### `app/lib/features/settings/language_screen.dart` (S-16)
- `class LanguageScreen extends ConsumerWidget`; AppBar `languageTitle`; helper `languageHelper`; `LanguageTile` for `AppLanguage.values` from `localeControllerProvider`, selected check and disabled tap no-op when unchanged.
- On change awaits `localeControllerProvider.notifier.setLanguage(language)`; captures `ScaffoldMessenger` before await, checks `context.mounted`, then shows SnackBar `languageChanged(language: language.nativeName)` resolved from the post-change context (new locale). Applies immediately offline.

### `app/lib/features/settings/appearance_screen.dart`
- `class AppearanceScreen extends ConsumerWidget`; AppBar `appearanceTitle`; custom `_ThemeModeTile` (InkWell, radio icon + check, semantics `selected`/`inMutuallyExclusiveGroup`/`button`) for `ThemeMode.system/light/dark` with `appearanceSystem/appearanceLight/appearanceDark`; calls `themeModeControllerProvider.notifier.setMode(mode)`. No deprecated `Radio` groupValue APIs.

### `app/lib/features/settings/help_screen.dart` (S-17)
- `class HelpScreen extends ConsumerWidget`; AppBar `helpTitle`; scrollable always-visible cards with icon + title + body for rain, model fish, estimated water, E-stop/power loss, offline, and automatic irrigation. No contact placeholder.

### `app/lib/features/settings/about_screen.dart`
- `class AboutScreen extends ConsumerWidget`; AppBar `aboutTitle`; `LoopMark(size: 72)` via `../../app/loop_mark.dart`; `appName`; `aboutDescription`; card with `InfoRow` version (`config.versionLabel`) and environment (`config.environmentLabel`); `aboutH0Note`; `aboutFontsNote`.

## 3. Commands run and results

Working directory `D:\SIgma porject\app`, PATH prepended with `C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin`.

| Command | Result |
|---|---|
| `dart format lib/app/app_shell.dart lib/features/dashboard lib/features/settings` | Formatted 9 files |
| `dart analyze lib/app/app_shell.dart lib/features/dashboard lib/features/settings` | **0 errors, 0 warnings, 9 infos** — all 9 are the repo-wide `deprecated_member_use` info for `package:flutter/material.dart` at line 1 of each owned file (see §4). |
| `dart analyze lib` (cross-file check) | Fails on files outside ownership: l10n named-vs-positional call sites in core/A6/A7 and pre-existing core errors (see §5). No diagnostics in the owned files other than the 9 `material.dart` infos. |

No `flutter pub get`, `flutter test`, `flutter build`, or screenshot capture was run (the app does not currently compile due to the outside-ownership errors in §5; no test files/reference screenshots were in A5b ownership).

## 4. Known limitations / notes

- **`package:flutter/material.dart` deprecation info:** Flutter 3.50.3 marks `package:flutter/material.dart` deprecated in favor of `package:material_ui/material_ui.dart`, which is not present in this SDK/pub cache. All 33 Dart files under `app/lib` currently carry this info. Not suppressed locally to stay consistent with the rest of the repo; resolving it requires an orchestrator-level migration/dependency decision.
- **Hardware revision formatting:** `deviceInfoHardwareRev` shows the raw revision value (e.g. `B`) rather than `Rev B`, because there is no localized l10n key for the prefix and hard-coded user-facing English was avoided. The label “Hardware revision” already provides context; add a key if the `Rev` prefix is required in all three languages.
- **Mode chip for unknown mode** is hidden rather than guessed; H0 device state normally reports `AUTO`.
- **Sign-out button** is disabled while `authControllerProvider.submitting` and the AuthGate handles navigation back to Sign in once `status` becomes `signedOut`.
- **l10n key convention:** generated `app_localizations.dart` was regenerated at 10:14:55 after `l10n.yaml` added `use-named-parameters: true`. All owned l10n placeholder calls use named arguments matching the regenerated `AppLocalizations` API.

## 5. Cross-agent issues / requests (not edited)

1. **l10n named-parameter migration left many callers stale.** `app/l10n.yaml` now has `use-named-parameters: true` and generated getters require named arguments (e.g. `timeSecondsAgo(count: ...)`, `zoneName(zone: ...)`, `alertMoreAlerts(count: ...)`). The owned files match this. Still-positional callers outside ownership include:
   - `core/utils/formatters.dart` (`timeSecondsAgo/...`, `lastUpdatedLabel`, `pumpTimeValue` is named but `timeSecondsAgo` etc. are positional), `core/widgets/banners.dart` (`offlineBanner`, `staleBanner`), `core/widgets/primitives.dart` (`supportCodeLabel`), `core/widgets/zone_card.dart` (`zoneName`, `homeWarningsCount`), `core/widgets/loop_strip.dart`/`zone_card.dart` (verify remaining).
   - `features/alerts/**` (e.g. `alert_detail_screen.dart`, `alerts_screen.dart`, `critical_alert_banner.dart`), `features/zones/**` (`zone_detail_screen.dart`, `run_sheet.dart`), `features/water/**` (`water_screen.dart`, `water_test_detail_screen.dart`), `features/trial/**` (`trial_screen.dart`, `trial_detail_screen.dart`).
   These need conversion to named args (or a deliberate repo-wide decision to revert `l10n.yaml` and the named callers).
2. **Pre-existing core compile errors outside A5b ownership** (observed via `dart analyze lib`):
   - `core/providers/app_providers.dart` references `SupabaseConfig` without importing it (it is declared in `core/providers/auth_controller.dart`).
   - `core/providers/auth_controller.dart` imports `package:supabase_flutter/supabase_flutter.dart show Supabase` but uses `SupabaseClient` on line 16 (needs `show Supabase, SupabaseClient` or full import).
   - `core/theme/app_theme.dart` passes `actionTextStyle:` to `SnackBarThemeData`, which is not a supported named parameter in this Flutter version.
   - `core/theme/tokens.dart` has `library;` after `import 'package:flutter/material.dart';` (`library_directive_not_first`).
   - `features/auth/sign_in_screen.dart` imports `../app/loop_mark.dart` (resolves to `features/app/loop_mark.dart`; should be `../../app/loop_mark.dart`), and `_openLanguageSheet` references `l10n` which is not in scope there (it defines `sheetL10n`).
3. **Cross-agent APIs consumed as contracted and now present:** `ZonesScreen`, `WaterScreen`, `LogWaterTestScreen` (pops `true`), `InsightsScreen`, `AlertsScreen`, `AlertDetailScreen`, `CriticalAlertBanner`, `ZoneDetailScreen(zone:)` all resolved against their delivered definitions during `dart analyze`. No signature mismatches were found in the owned files.
