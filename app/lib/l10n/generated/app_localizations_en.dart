// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appName => 'Farm Loop';

  @override
  String get tagline => 'See your water. Grow with less.';

  @override
  String versionFooter({required String version, required String build}) {
    return 'v$version ($build)';
  }

  @override
  String get demoBuildFooter => 'Demo build';

  @override
  String get languageButton => 'English · हिन्दी · తెలుగు';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageHindi => 'हिन्दी';

  @override
  String get languageTelugu => 'తెలుగు';

  @override
  String get actionRetry => 'Retry';

  @override
  String get actionCancel => 'Cancel';

  @override
  String get actionBack => 'Back';

  @override
  String get actionClose => 'Close';

  @override
  String get actionView => 'View';

  @override
  String get actionSeeAll => 'See all';

  @override
  String get actionSignOut => 'Sign out';

  @override
  String get actionOk => 'OK';

  @override
  String get actionRefresh => 'Refresh';

  @override
  String get actionSave => 'Save';

  @override
  String get loadingLabel => 'Loading…';

  @override
  String get placeholderComingSoon => 'Coming soon';

  @override
  String get placeholderBody =>
      'This screen will be available in the next update of this demo build.';

  @override
  String get navHome => 'Home';

  @override
  String get navZones => 'Zones';

  @override
  String get navWater => 'Water';

  @override
  String get navInsights => 'Insights';

  @override
  String get navMore => 'More';

  @override
  String get chipLive => 'Live';

  @override
  String get chipDemo => 'Demo';

  @override
  String get chipOffline => 'Offline';

  @override
  String get modeAuto => 'Auto';

  @override
  String get modeManual => 'Manual';

  @override
  String get modeMaintenance => 'Maintenance';

  @override
  String get timeJustNow => 'just now';

  @override
  String timeSecondsAgo({required int count}) {
    return '$count s ago';
  }

  @override
  String timeMinutesAgo({required int count}) {
    return '$count min ago';
  }

  @override
  String timeHoursAgo({required int count}) {
    return '$count h ago';
  }

  @override
  String timeDaysAgo({required int count}) {
    return '$count d ago';
  }

  @override
  String get timeUnknown => 'unknown time';

  @override
  String lastUpdatedLabel({required String age}) {
    return 'Last updated $age';
  }

  @override
  String sourceLabel({required String source}) {
    return 'Source: $source';
  }

  @override
  String get sourceDevice => 'Device';

  @override
  String get sourceSimulator => 'Simulator (demo)';

  @override
  String get sourceSeed => 'Seeded demo data';

  @override
  String get sourceWorker => 'Backend';

  @override
  String get sourceRpc => 'Water test check';

  @override
  String get signInEmailLabel => 'Email';

  @override
  String get signInEmailHint => 'farmer@example.com';

  @override
  String get signInPasswordLabel => 'Password';

  @override
  String get signInShowPassword => 'Show password';

  @override
  String get signInHidePassword => 'Hide password';

  @override
  String get signInButton => 'Sign in';

  @override
  String get signInSigningIn => 'Signing in…';

  @override
  String get signInDemoButton => 'Sign in as demo';

  @override
  String get signInEmailRequired => 'Enter your email address.';

  @override
  String get signInEmailInvalid => 'Enter a valid email address.';

  @override
  String get signInPasswordRequired => 'Enter your password.';

  @override
  String get signInInvalidCredentialsTitle => 'Could not sign in';

  @override
  String get signInInvalidCredentialsBody => 'Email or password is incorrect.';

  @override
  String get signInNetworkTitle => 'Could not reach Farm Loop';

  @override
  String get signInNetworkBody => 'Check your connection and try again.';

  @override
  String get signInLanguageSheetTitle => 'Language';

  @override
  String get configErrorTitle => 'App isn\'t configured';

  @override
  String configErrorBody({required String missing}) {
    return 'This build is missing required settings: $missing.';
  }

  @override
  String get configErrorHint =>
      'Rebuild with --dart-define for SUPABASE_URL, SUPABASE_ANON_KEY and SITE_ID.';

  @override
  String get demoRibbonSimulated => 'Demo — simulated device';

  @override
  String get demoRibbonSeeded => 'Demo — seeded data';

  @override
  String offlineBanner({required String age}) {
    return 'Offline — last updated $age';
  }

  @override
  String get offlineBannerNoData => 'Offline — no saved data yet';

  @override
  String staleBanner({required String age}) {
    return 'Last updated $age — readings may be out of date';
  }

  @override
  String get offlineHelper =>
      'You\'re offline. You can view the last update, but pump controls need a connection.';

  @override
  String get offlineNoCacheTitle => 'No saved data yet';

  @override
  String get offlineNoCacheBody =>
      'Connect to the internet to load your farm for the first time.';

  @override
  String get refreshFailed => 'Couldn\'t refresh. Showing the last saved data.';

  @override
  String get reconnecting => 'Reconnecting…';

  @override
  String get alertsTitle => 'Alerts';

  @override
  String get alertsBellTooltip => 'Alerts';

  @override
  String get alertsBellSemanticsNone => 'Alerts, none open';

  @override
  String alertsBellSemantics({required int count}) {
    return 'Alerts, $count open';
  }

  @override
  String get homeLoopTitle => 'Your farm loop';

  @override
  String get loopWaterTitle => 'Water';

  @override
  String get loopFishTitle => 'Fish';

  @override
  String get loopWasteTitle => 'Waste';

  @override
  String get loopWaterOk => 'Tank OK';

  @override
  String get loopWaterLow => 'Tank low';

  @override
  String get loopUnavailable => 'Unavailable';

  @override
  String loopFishOk({required String temp}) {
    return '$temp °C · model fish';
  }

  @override
  String loopFishTooWarm({required String temp}) {
    return '$temp °C · too warm';
  }

  @override
  String loopFishTooCool({required String temp}) {
    return '$temp °C · too cool';
  }

  @override
  String get loopWasteOk => 'Composting';

  @override
  String loopStripSemantics({required String title, required String status}) {
    return '$title: $status';
  }

  @override
  String get homeAlertsAllClear => 'All clear';

  @override
  String get homeWarningsOne => '1 warning';

  @override
  String homeWarningsCount({required int count}) {
    return '$count warnings';
  }

  @override
  String get homeWaterTodayTitle => 'Water used today';

  @override
  String get estimatedLabel => 'Estimated';

  @override
  String get homePumpTime => 'Pump time';

  @override
  String get homeWaterNotCalibrated => 'Not calibrated';

  @override
  String get homeWaterMethodNote =>
      'Estimated water = pump run time × measured flow rate.';

  @override
  String pumpTimeValue({required int minutes, required int seconds}) {
    return '$minutes min $seconds s';
  }

  @override
  String pumpTimeHoursMinutes({required int hours, required int minutes}) {
    return '$hours h $minutes min';
  }

  @override
  String litresValue({required String litres}) {
    return '$litres L';
  }

  @override
  String get homeZonesTitle => 'Zones';

  @override
  String get homeQuickActionsTitle => 'Quick actions';

  @override
  String get quickActionWaterZone => 'Water a zone';

  @override
  String get quickActionLogWaterTest => 'Log water test';

  @override
  String get quickActionViewTrial => 'View trial';

  @override
  String get homeEmptyTitle => 'No farm data yet';

  @override
  String get homeEmptyBody => 'Connect to the internet and pull to refresh.';

  @override
  String get homeErrorTitle => 'Couldn\'t load farm data';

  @override
  String get zonesTitle => 'Zones';

  @override
  String get zonesHelper =>
      'Soil moisture is a relative index from each probe\'s dry/wet calibration.';

  @override
  String get zonesPausedBanner => 'Irrigation paused — rain tank is low.';

  @override
  String zoneName({required int zone}) {
    return 'Zone $zone';
  }

  @override
  String get zoneStatusOk => 'OK';

  @override
  String get zoneStatusDry => 'Dry';

  @override
  String get zoneStatusWatering => 'Watering';

  @override
  String get zoneStatusBlocked => 'Blocked';

  @override
  String get zoneStatusSensorUnavailable => 'Sensor unavailable';

  @override
  String get zoneBlockedRainLow => 'Blocked — rain tank low';

  @override
  String get zoneBlockedEstop => 'Blocked — emergency stop engaged';

  @override
  String get zoneBlockedExpander => 'Blocked — control expander fault';

  @override
  String get zoneBlockedDailyLimit => 'Blocked — daily limit reached';

  @override
  String get zoneBlockedGeneric => 'Blocked';

  @override
  String get zoneMoistureLabel => 'Soil moisture';

  @override
  String zoneThresholdWaterBelow({required int onBelow}) {
    return 'Water below $onBelow%';
  }

  @override
  String zoneThresholdStopAt({required int offAbove}) {
    return 'Stop at $offAbove%';
  }

  @override
  String zoneThresholdSemantics({
    required int zone,
    required int pct,
    required int onBelow,
    required int offAbove,
  }) {
    return 'Zone $zone soil moisture $pct percent. Water below $onBelow, stop at $offAbove.';
  }

  @override
  String zoneSensorRaw({required int raw}) {
    return 'Raw reading $raw';
  }

  @override
  String get zoneSensorInvalidHelper =>
      'Reading is invalid. Automatic watering for this zone is paused.';

  @override
  String get zonePumpCardTitle => 'Pump';

  @override
  String get zoneStateLabel => 'State';

  @override
  String zonePumpRunning({required int remaining}) {
    return 'Running — $remaining s left';
  }

  @override
  String get zoneWaitingForDevice => 'Waiting for device…';

  @override
  String get zoneRunTodayLabel => 'Runtime today';

  @override
  String get zoneEstLitresLabel => 'Estimated litres today';

  @override
  String get zoneWaterNow => 'Water now';

  @override
  String get zoneStop => 'Stop';

  @override
  String get zoneStopAll => 'Stop watering';

  @override
  String get zoneStopRequested => 'Stop requested — waiting for device';

  @override
  String get zoneCalibrationTitle => 'Soil calibration (read-only)';

  @override
  String get zoneCalibrationDry => 'Dry raw value';

  @override
  String get zoneCalibrationWet => 'Wet raw value';

  @override
  String get zoneIrTitle => 'Motion sensor';

  @override
  String get zoneIrNoMotion => 'No motion detected';

  @override
  String get zoneIrMotion => 'Motion detected — informational only';

  @override
  String get zoneIrInvalid => 'Motion sensor unavailable';

  @override
  String get zoneRulesTitle => 'Automatic rule';

  @override
  String zoneRuleOnBelow({required int onBelow}) {
    return 'Water when moisture is below $onBelow%';
  }

  @override
  String zoneRuleOffAbove({required int offAbove}) {
    return 'Stop at $offAbove%';
  }

  @override
  String zoneRuleMaxRun({required int maxRunS}) {
    return 'Maximum run $maxRunS s';
  }

  @override
  String zoneRuleCooldown({required int cooldownS}) {
    return 'Cooldown $cooldownS s';
  }

  @override
  String zoneRuleDaily({required int dailyS}) {
    return 'Daily limit $dailyS s';
  }

  @override
  String zoneRunSheetTitle({required int zone}) {
    return 'Water Zone $zone';
  }

  @override
  String zoneRunSheetContext({required int pct, required int onBelow}) {
    return 'Soil moisture $pct% · Auto threshold: water below $onBelow%';
  }

  @override
  String zoneRunSheetContextNoSensor({required int onBelow}) {
    return 'Soil moisture unavailable · Auto threshold: water below $onBelow%';
  }

  @override
  String get runDurationLabel => 'Duration';

  @override
  String runDurationSeconds({required int seconds}) {
    return '$seconds s';
  }

  @override
  String runSheetHelper({required int max}) {
    return 'Pump stops automatically when the time ends. Maximum manual run is $max seconds.';
  }

  @override
  String runSheetStart({required int seconds}) {
    return 'Start watering for $seconds s';
  }

  @override
  String get runSheetBlockedRainLow =>
      'Rain tank is low — watering is disabled.';

  @override
  String get runSheetBlockedEstop =>
      'Emergency stop is engaged — watering is disabled.';

  @override
  String get runSheetBlockedExpander =>
      'Control expander fault — watering is disabled.';

  @override
  String get runSheetBlockedOffline =>
      'You\'re offline — watering needs a connection.';

  @override
  String get runSheetBlockedDeviceOffline =>
      'The device is offline — watering is unavailable until it reconnects.';

  @override
  String get runSheetBlockedMaintenance =>
      'Maintenance mode — manual watering is unavailable.';

  @override
  String get runSheetBlockedModeUnknown =>
      'Device mode is unavailable — watering is disabled.';

  @override
  String get runSheetBlockedAlreadyRunning => 'This zone is already running.';

  @override
  String get runSheetBlockedNotPermitted =>
      'You don\'t have permission to water.';

  @override
  String get runSheetBlockedClock =>
      'Controller time is not synchronised — watering is disabled.';

  @override
  String get runSheetBlockedDailyLimit =>
      'Daily limit reached — watering is disabled.';

  @override
  String get runSheetSensorInvalidNote =>
      'Soil sensor reading is unavailable. Manual watering is still allowed — water by eye.';

  @override
  String get commandSending => 'Sending…';

  @override
  String get commandCompleted => 'Completed';

  @override
  String get commandRejectedTitle => 'Pump didn\'t start';

  @override
  String get commandFailedTitle => 'Action failed';

  @override
  String get commandTimedOut => 'Timed out — check device';

  @override
  String get commandPumpNotStartedRainLow =>
      'Pump didn\'t start: the rain tank is low.';

  @override
  String commandRejectedReason({required String reason}) {
    return 'Pump didn\'t start: $reason.';
  }

  @override
  String get commandStopped => 'Stopped';

  @override
  String commandModePending({required String mode}) {
    return 'Switching to $mode…';
  }

  @override
  String commandModeChanged({required String mode}) {
    return 'Mode changed to $mode';
  }

  @override
  String get commandGenericFailure => 'The action didn\'t complete. Try again.';

  @override
  String get reasonLowRainWater => 'Rain tank is low';

  @override
  String get reasonSumpLow => 'Sump is low';

  @override
  String get reasonEstop => 'Emergency stop is engaged';

  @override
  String get reasonExpanderFault => 'Control expander fault';

  @override
  String get reasonDhtInvalid => 'Air sensor unavailable';

  @override
  String get reasonSensorInvalid => 'Soil sensor unavailable';

  @override
  String get reasonDeviceOffline => 'Device is offline';

  @override
  String get reasonCommandExpired => 'Command expired';

  @override
  String get reasonClockUnsynced => 'Time not synchronised';

  @override
  String get reasonAlreadyRunning => 'Already running';

  @override
  String get reasonModeNotAllowed => 'Not allowed in this mode';

  @override
  String get reasonDurationExceedsLimit => 'Too long for manual run';

  @override
  String get reasonInvalidParams => 'Invalid request';

  @override
  String get reasonCompletionTimeout => 'Device did not confirm completion';

  @override
  String get reasonLivestockProtected =>
      'Disabled while live stock is configured';

  @override
  String get reasonDailyLimit => 'Daily limit reached';

  @override
  String get reasonCooldown => 'Cooling down';

  @override
  String get reasonGeneric => 'Something went wrong';

  @override
  String get errOfflineTitle => 'You\'re offline';

  @override
  String get errOfflineBody =>
      'Check your connection and try again. Saved data is still available.';

  @override
  String get errUnauthenticatedTitle => 'Session expired';

  @override
  String get errUnauthenticatedBody => 'Sign in again to continue.';

  @override
  String get errForbiddenTitle => 'Not allowed';

  @override
  String get errForbiddenBody => 'You don\'t have permission for this action.';

  @override
  String get errNotFoundTitle => 'Not available';

  @override
  String get errNotFoundBody =>
      'This record is no longer available. Refresh and try again.';

  @override
  String get errConflictTitle => 'Something changed';

  @override
  String get errConflictBody =>
      'The data changed before your action finished. Refresh and try again.';

  @override
  String get errValidationTitle => 'Check the details';

  @override
  String get errValidationBody =>
      'Some values are not valid. Check the form and try again.';

  @override
  String get errWaterTestRangeTitle => 'Value out of range';

  @override
  String get errWaterTestRangeBody =>
      'Check the test values: pH 0–14, ammonia 0–8 ppm, nitrite 0–5 ppm.';

  @override
  String get errDeviceOfflineTitle => 'Device is offline';

  @override
  String get errDeviceOfflineBody =>
      'The device is offline. Controls are unavailable until it reconnects.';

  @override
  String get errLivestockProtectedTitle => 'Disabled for live stock';

  @override
  String get errLivestockProtectedBody =>
      'This action is disabled while live stock is configured.';

  @override
  String get errCommandExpiredTitle => 'Command expired';

  @override
  String get errCommandExpiredBody =>
      'The device did not receive the request in time. Check the connection and try again.';

  @override
  String get errRateLimitedTitle => 'Too many requests';

  @override
  String get errRateLimitedBody => 'Wait a moment and try again.';

  @override
  String get errInternalTitle => 'Something went wrong';

  @override
  String errInternalBody({required String code}) {
    return 'Try again. If this keeps happening, contact support with code $code.';
  }

  @override
  String get errEmailNotConfirmedTitle => 'Email not confirmed';

  @override
  String get errEmailNotConfirmedBody =>
      'This account\'s email is not confirmed yet. Ask your farm administrator for help.';

  @override
  String errDurationBody({required int max}) {
    return 'Manual watering is limited to $max seconds.';
  }

  @override
  String get errModeNotAllowedBody =>
      'This action isn\'t allowed in the device\'s current mode.';

  @override
  String get errAlreadyRunningBody =>
      'This zone or actuator is already running.';

  @override
  String get errClockBody =>
      'Scheduled watering is paused until the controller gets the time.';

  @override
  String get errReasonGenericBody =>
      'Try again. If it keeps happening, check the connection to the device.';

  @override
  String get errUnknownTitle => 'Something went wrong';

  @override
  String get errUnknownBody => 'Please try again.';

  @override
  String supportCodeLabel({required String code}) {
    return 'Support code: $code';
  }

  @override
  String get alertsFilterAll => 'All';

  @override
  String get alertsFilterOpen => 'Open';

  @override
  String get alertsFilterCritical => 'Critical';

  @override
  String get alertsFilterWarning => 'Warning';

  @override
  String get alertsFilterResolved => 'Resolved';

  @override
  String get alertsEmptyTitle => 'No alerts';

  @override
  String get alertsEmptyBody =>
      'Your farm is steady. New alerts will appear here.';

  @override
  String get alertStatusOpen => 'Open';

  @override
  String get alertStatusAcknowledged => 'Acknowledged';

  @override
  String get alertStatusResolved => 'Resolved';

  @override
  String get alertSeverityCritical => 'Critical';

  @override
  String get alertSeverityWarning => 'Warning';

  @override
  String get alertSeverityInfo => 'Info';

  @override
  String get alertDetailTitle => 'Alert details';

  @override
  String alertOpenedAt({required String time}) {
    return 'Opened $time';
  }

  @override
  String alertResolvedAt({required String time}) {
    return 'Resolved $time';
  }

  @override
  String get alertAcknowledgedByYou =>
      'Acknowledged by you · waiting for condition to clear';

  @override
  String get alertAcknowledgeButton => 'Acknowledge';

  @override
  String get alertAcknowledgedToast => 'Alert acknowledged';

  @override
  String get alertWhatHappened => 'What happened';

  @override
  String get alertWhatSystemDid => 'What the system did';

  @override
  String get alertWhatToDo => 'What to do';

  @override
  String get alertContextTitle => 'Details';

  @override
  String alertContextZone({required int zone}) {
    return 'Zone $zone';
  }

  @override
  String alertContextValue({required String value}) {
    return 'Measured value: $value';
  }

  @override
  String alertContextRange({required String min, required String max}) {
    return 'Expected range: $min–$max';
  }

  @override
  String alertContextLimit({required String max}) {
    return 'Limit: $max';
  }

  @override
  String get alertCheckPowerWifi => 'Check power and Wi-Fi at the control box.';

  @override
  String get alertViewWaterTest => 'View water test';

  @override
  String get alertViewAlert => 'View alert';

  @override
  String get alertGuidanceOnly =>
      'Guidance only — follow your local extension or test-kit instructions.';

  @override
  String alertMoreAlerts({required int count}) {
    return '+$count more';
  }

  @override
  String get alertLowRainWaterTitle => 'Rain tank is low';

  @override
  String get alertLowRainWaterBody =>
      'Irrigation is paused to protect the pump. Refill the rain tank.';

  @override
  String get alertLowRainWaterSystemDid =>
      'All irrigation was stopped and new watering requests are rejected until the tank is refilled.';

  @override
  String get alertLowRainWaterWhatToDo =>
      'Refill the rain tank. Irrigation resumes when the float reads OK for 5 seconds.';

  @override
  String get alertSumpLowTitle => 'Sump is low';

  @override
  String get alertSumpLowBody =>
      'The return pump is paused to protect it. Check the aquaponics sump water level.';

  @override
  String get alertSumpLowSystemDid =>
      'The return pump was stopped to protect it from running dry.';

  @override
  String get alertSumpLowWhatToDo =>
      'Check the aquaponics sump water level. The return pump resumes when the float reads OK for 5 seconds.';

  @override
  String get alertEstopTitle => 'Emergency stop is engaged';

  @override
  String get alertEstopBody =>
      'Pumps and mist maker are stopped. Aerator remains on. Release the stop and check the system before restarting.';

  @override
  String get alertEstopSystemDid =>
      'Pumps, mist and the return pump are stopped. The aerator stays on.';

  @override
  String get alertEstopWhatToDo =>
      'Release the emergency stop and check the system before restarting.';

  @override
  String get alertDeviceOfflineTitle => 'Device is offline';

  @override
  String get alertDeviceOfflineBody =>
      'Check power and Wi-Fi at the control box. Live controls are unavailable until it reconnects.';

  @override
  String get alertDeviceOfflineSystemDid =>
      'Live controls are disabled until the controller reconnects.';

  @override
  String get alertDeviceOfflineWhatToDo =>
      'Check power and Wi-Fi at the control box.';

  @override
  String get alertSoilSensorFaultTitle => 'Soil sensor unavailable';

  @override
  String alertSoilSensorFaultBody({required int zone}) {
    return 'Zone $zone moisture reading is invalid. Automatic watering for this zone is paused.';
  }

  @override
  String get alertSoilSensorFaultBodyAny =>
      'One or more zone moisture readings are invalid. Automatic watering for those zones is paused.';

  @override
  String get alertSoilSensorFaultSystemDid =>
      'Automatic watering for the affected zone is paused. Manual watering is still allowed.';

  @override
  String get alertSoilSensorFaultWhatToDo =>
      'Check the soil probe connection. Readings resume when the sensor is valid again.';

  @override
  String get alertDhtFaultTitle => 'Air sensor unavailable';

  @override
  String get alertDhtFaultBody =>
      'Mist automation is paused because air temperature and humidity cannot be read.';

  @override
  String get alertDhtFaultSystemDid => 'Mist automation is paused.';

  @override
  String get alertDhtFaultWhatToDo =>
      'Check the air sensor connection in the control box.';

  @override
  String get alertTankTempHighTitle => 'Fish tank is too warm';

  @override
  String alertTankTempHighBody({required String value, required String max}) {
    return 'Tank is $value °C — above your $max °C range. Check shade and aeration.';
  }

  @override
  String get alertTankTempLowTitle => 'Fish tank is too cool';

  @override
  String alertTankTempLowBody({required String value, required String min}) {
    return 'Tank is $value °C — below your $min °C range. Check the range for your fish.';
  }

  @override
  String get alertTankTempSystemDid =>
      'A warning was raised. There is no automatic heating or cooling.';

  @override
  String get alertTankTempWhatToDo =>
      'Check shade, aeration and the safe temperature range for your fish.';

  @override
  String get alertTankTempSensorFaultTitle => 'Fish tank sensor unavailable';

  @override
  String get alertTankTempSensorFaultBody =>
      'Tank temperature cannot be read. Temperature warnings are paused.';

  @override
  String get alertTankTempSensorFaultSystemDid =>
      'Temperature warnings are paused.';

  @override
  String get alertTankTempSensorFaultWhatToDo =>
      'Check the tank temperature sensor connection.';

  @override
  String get alertIoExpanderFaultTitle => 'Control expander fault';

  @override
  String get alertIoExpanderFaultBody =>
      'Return-pump control is unavailable. Aerator remains fail-safe on. Check the control box wiring.';

  @override
  String get alertIoExpanderFaultSystemDid =>
      'All pumps and mist are blocked. The aerator stays on through its fail-safe wiring.';

  @override
  String get alertIoExpanderFaultWhatToDo =>
      'Check the control box wiring and the I²C expander connection.';

  @override
  String get alertClockUnsyncedTitle => 'Time not synchronised';

  @override
  String get alertClockUnsyncedBody =>
      'Scheduled watering is paused until the controller gets the time.';

  @override
  String get alertClockUnsyncedSystemDid =>
      'Scheduled watering is paused and commands are rejected.';

  @override
  String get alertClockUnsyncedWhatToDo =>
      'Check the controller\'s network connection so it can get the time.';

  @override
  String get alertWaterPhTitle => 'pH outside your range';

  @override
  String alertWaterPhBody({
    required String value,
    required String min,
    required String max,
  }) {
    return 'Measured $value — your range is $min–$max. Check with your test kit and local guidance.';
  }

  @override
  String get alertWaterAmmoniaTitle => 'Ammonia outside your range';

  @override
  String alertWaterAmmoniaBody({required String value, required String max}) {
    return 'Measured $value ppm — your limit is $max ppm. Follow local extension guidance before adding fish.';
  }

  @override
  String get alertWaterNitriteTitle => 'Nitrite outside your range';

  @override
  String alertWaterNitriteBody({required String value, required String max}) {
    return 'Measured $value ppm — your limit is $max ppm. Follow local extension guidance before adding fish.';
  }

  @override
  String get alertWaterSystemDid =>
      'A water-quality warning was recorded with this test. No water was added to the fish tank.';

  @override
  String get alertUnknownTitle => 'Alert';

  @override
  String get alertUnknownBody =>
      'An alert was raised for your farm. Open it for details.';

  @override
  String get alertUnknownSystemDid => 'The alert was recorded.';

  @override
  String get alertUnknownWhatToDo => 'Check the farm status and try again.';

  @override
  String get waterTitle => 'Water';

  @override
  String get waterModelFishBadge => 'Model fish';

  @override
  String get waterSafetyRainNotFishReady =>
      'Rainwater is not fish-ready. Test it before any use with fish. This app will not top up the fish tank automatically.';

  @override
  String get waterSourcesTitle => 'Water sources & fish loop';

  @override
  String get waterRainTank => 'Rain tank';

  @override
  String get waterFishTankTemp => 'Fish tank temperature';

  @override
  String waterFishTempWithin({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · within $min–$max °C';
  }

  @override
  String waterFishTempAbove({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · above $min–$max °C';
  }

  @override
  String waterFishTempBelow({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · below $min–$max °C';
  }

  @override
  String get waterFishTempUnavailable => 'Temperature unavailable';

  @override
  String get waterFishBandHelper =>
      'Indicative for model fish — set range for your species.';

  @override
  String get waterSump => 'Sump';

  @override
  String get waterEstop => 'Emergency stop';

  @override
  String get waterReturnPump => 'Return pump';

  @override
  String get waterAerator => 'Aerator';

  @override
  String get waterStatusOk => 'OK';

  @override
  String get waterStatusLow => 'Low';

  @override
  String get waterStatusEngaged => 'Engaged';

  @override
  String get waterStatusOn => 'On';

  @override
  String get waterStatusOff => 'Off';

  @override
  String get waterStatusPaused => 'Paused for maintenance';

  @override
  String get waterStatusUnavailable => 'Unavailable';

  @override
  String get waterQualityTitle => 'Water quality';

  @override
  String get waterLatestTestTitle => 'Latest test';

  @override
  String get waterNoTestsTitle => 'No water tests yet';

  @override
  String get waterNoTestsBody => 'Log your first test to start a record.';

  @override
  String get waterRecentTestsTitle => 'Recent tests';

  @override
  String get waterTestSaved => 'Water test saved.';

  @override
  String get waterSaveOffline =>
      'Connect to the internet to save a water test.';

  @override
  String get waterGuidanceTitle => 'What to do';

  @override
  String get waterGuidanceOnly =>
      'Guidance only — follow your local extension or test-kit instructions.';

  @override
  String get waterTestDemoSeeded => 'Demo — seeded';

  @override
  String get waterLogTestAction => 'Log water test';

  @override
  String waterRangePh({required String min, required String max}) {
    return 'Your range: $min–$max';
  }

  @override
  String waterRangeMax({required String max}) {
    return 'Your limit: $max or lower';
  }

  @override
  String get waterTestDetailTitle => 'Water test';

  @override
  String get waterTestDetailsTitle => 'Test details';

  @override
  String get waterTestRecordedAt => 'Recorded';

  @override
  String get waterTestYourRange => 'Your range';

  @override
  String get waterTestPh => 'pH';

  @override
  String get waterTestAmmonia => 'Ammonia';

  @override
  String get waterTestNitrite => 'Nitrite';

  @override
  String get waterTestTemp => 'Temperature';

  @override
  String get waterTestWithinRange => 'Within range';

  @override
  String get waterTestAboveRange => 'Above your range';

  @override
  String get waterTestBelowRange => 'Below your range';

  @override
  String get waterTestOutOfRange => 'Out of range';

  @override
  String get waterGuidancePh =>
      'pH is outside 6.5–8.5. Retest and follow your local extension or test-kit instructions.';

  @override
  String get waterGuidanceAmmonia =>
      'Ammonia is above 0.25 ppm. Follow local extension guidance before adding fish.';

  @override
  String get waterGuidanceNitrite =>
      'Nitrite is above 0.25 ppm. Follow local extension guidance before adding fish.';

  @override
  String get waterTestNotFound => 'This water test is no longer available.';

  @override
  String get logTestTitle => 'Log water test';

  @override
  String get logTestDateTime => 'Date & time';

  @override
  String get logTestDateTimeHelper =>
      'Within the last 7 days and not in the future.';

  @override
  String get logTestDateTimeError =>
      'Choose a time within the last 7 days and not in the future.';

  @override
  String get logTestPickDateTime => 'Choose date and time';

  @override
  String get logTestPhLabel => 'pH';

  @override
  String get logTestAmmoniaLabel => 'Ammonia (ppm)';

  @override
  String get logTestNitriteLabel => 'Nitrite (ppm)';

  @override
  String get logTestTempLabel => 'Temperature (°C, optional)';

  @override
  String get logTestTempHelper => 'Optional. Allowed range: 0–45 °C.';

  @override
  String get logTestNotesLabel => 'Notes (optional)';

  @override
  String get logTestNotesHelper => 'Up to 500 characters.';

  @override
  String get logTestRequired => 'This field is required.';

  @override
  String get logTestInvalidNumber => 'Enter a number.';

  @override
  String logTestRangeError({required String min, required String max}) {
    return 'Enter a value between $min and $max.';
  }

  @override
  String get logTestOutOfRangeAbove =>
      'This will be flagged as above your range.';

  @override
  String get logTestOutOfRangeBelow =>
      'This will be flagged as below your range.';

  @override
  String get logTestSaveButton => 'Save test';

  @override
  String get logTestSaving => 'Saving…';

  @override
  String get logTestNotesTooLong => 'Notes must be 500 characters or fewer.';

  @override
  String get insightsTitle => 'Insights';

  @override
  String get trialListTitle => 'Water trial';

  @override
  String get trialStatusRunning => 'Running';

  @override
  String get trialStatusCompleted => 'Completed';

  @override
  String get trialStatusDraft => 'Draft';

  @override
  String trialContextDays({required int historyDays}) {
    return '$historyDays days + today';
  }

  @override
  String get trialSeededChip => 'Demo — seeded history';

  @override
  String get trialDetailTitle => 'Trial';

  @override
  String get trialCardOpen => 'Open trial';

  @override
  String get trialArmFixed => 'Fixed-time';

  @override
  String get trialArmSensor => 'Sensor-based';

  @override
  String get trialScheduleTitle => 'Schedule';

  @override
  String trialScheduleValue({required int durationS, required String times}) {
    return '$durationS s at $times';
  }

  @override
  String get trialThresholdsTitle => 'Thresholds';

  @override
  String trialThresholdsValue({required int onBelow, required int offAbove}) {
    return '$onBelow% / $offAbove%';
  }

  @override
  String get trialFlowLabel => 'Flow';

  @override
  String trialFlowValue({required String lpm}) {
    return '$lpm L/min';
  }

  @override
  String get trialFlowNotCalibrated => 'Not calibrated';

  @override
  String get trialRuntimeLabel => 'Total runtime';

  @override
  String get trialEstimatedLitres => 'Estimated litres';

  @override
  String get trialHistoryLabel => 'Seeded history';

  @override
  String get trialTodayLive => 'Live today';

  @override
  String get trialTodayTitle => 'Today\'s runtime';

  @override
  String get trialTodaySeededNote => 'Today\'s runtime uses seeded values.';

  @override
  String get trialStartDateLabel => 'Start date';

  @override
  String get trialEndDateLabel => 'End date';

  @override
  String trialDeltaLess({required String litres}) {
    return 'Sensor arm used $litres L less so far (Estimated)';
  }

  @override
  String trialDeltaMore({required String litres}) {
    return 'Sensor arm used $litres L more so far (Estimated)';
  }

  @override
  String get trialDeltaSame =>
      'Both arms used about the same so far (Estimated)';

  @override
  String get trialDeltaUnavailable => 'Add flow calibration to compare litres.';

  @override
  String get trialMethodNote =>
      'Estimated water = pump run time × measured flow rate (L/min). This short trial compares two small beds; it does not prove yield differences.';

  @override
  String get trialLimitationsTitle => 'Limitations';

  @override
  String get trialLimitationsBody =>
      'Small sample, one site, weather variation, runtime-based estimate. This is not yield advice.';

  @override
  String get trialNoTrialTitle => 'No trial yet';

  @override
  String get trialNoTrialBody =>
      'A trial will appear here when one is set up for this farm.';

  @override
  String get moreTitle => 'More';

  @override
  String get roleLabel => 'Role';

  @override
  String get roleOwner => 'Owner';

  @override
  String get roleOperator => 'Operator';

  @override
  String get roleViewer => 'Viewer';

  @override
  String get moreDeviceInfo => 'Device info';

  @override
  String get moreDeviceInfoSubtitle => 'Controller, firmware and connection';

  @override
  String get moreAutomations => 'Automations';

  @override
  String get moreAutomationsSubtitle => 'Thresholds and limits (read-only)';

  @override
  String get moreLanguage => 'Language';

  @override
  String get moreLanguageSubtitle => 'App language';

  @override
  String get moreAppearance => 'Appearance';

  @override
  String get moreAppearanceSubtitle => 'Light or dark theme';

  @override
  String get moreHelpSafety => 'Help & safety';

  @override
  String get moreHelpSafetySubtitle => 'Safety notes and how watering works';

  @override
  String get moreAbout => 'About';

  @override
  String get moreAboutSubtitle => 'App version and environment';

  @override
  String get moreSignOut => 'Sign out';

  @override
  String moreDemoFooter({
    required String version,
    required String environment,
  }) {
    return 'Version $version · $environment';
  }

  @override
  String get moreEnvironmentDemo => 'Demo environment';

  @override
  String get appearanceTitle => 'Appearance';

  @override
  String get appearanceSystem => 'Use device setting';

  @override
  String get appearanceLight => 'Light';

  @override
  String get appearanceDark => 'Dark';

  @override
  String get signOutConfirmTitle => 'Sign out of Farm Loop?';

  @override
  String get signOutConfirmBody =>
      'Cached farm data on this phone will be cleared. You will need to sign in again.';

  @override
  String get signOutConfirmButton => 'Sign out';

  @override
  String get signOutStayButton => 'Stay signed in';

  @override
  String get deviceInfoTitle => 'Device info';

  @override
  String get deviceInfoName => 'Device name';

  @override
  String get deviceInfoId => 'Device ID';

  @override
  String get deviceInfoHardwareRev => 'Hardware revision';

  @override
  String get deviceInfoFirmware => 'Firmware';

  @override
  String get deviceInfoSource => 'Data source';

  @override
  String get deviceInfoConnection => 'Connection';

  @override
  String get deviceInfoOnline => 'Online';

  @override
  String get deviceInfoOffline => 'Offline';

  @override
  String get deviceInfoLastSeen => 'Last seen';

  @override
  String get deviceInfoSignal => 'Wi-Fi signal';

  @override
  String deviceInfoSignalValue({required int dbm}) {
    return '$dbm dBm';
  }

  @override
  String get deviceInfoNotReported => 'Not reported';

  @override
  String get deviceInfoConfigVersion => 'Applied config version';

  @override
  String get deviceInfoConfigHash => 'Applied config hash';

  @override
  String get deviceInfoLatestConfigVersion => 'Latest config version';

  @override
  String get deviceInfoConfigApplied => 'Applied';

  @override
  String get deviceInfoConfigPending => 'Waiting for device';

  @override
  String get deviceInfoReadOnlyNote =>
      'This information is read-only in this release.';

  @override
  String get deviceInfoNoDevice => 'No device information is available yet.';

  @override
  String get automationsTitle => 'Automations';

  @override
  String get automationsNote =>
      'Editing is coming in the pilot release. The device is running these rules locally.';

  @override
  String get automationsIrrigationTitle => 'Irrigation';

  @override
  String get automationsIrrigationExplain =>
      'Zones water automatically when soil moisture drops below the start level and stop at the stop level.';

  @override
  String get automationsMistTitle => 'Mist';

  @override
  String get automationsMistExplain =>
      'Mist runs when air humidity is low. It pauses if the air sensor fails.';

  @override
  String get automationsAquaponicsTitle => 'Aquaponics';

  @override
  String get automationsAquaponicsExplain =>
      'The return pump and aerator keep the fish loop running. The aerator is wired to stay on if power or control fails.';

  @override
  String get automationsTankTempTitle => 'Fish tank temperature';

  @override
  String get automationsTankTempExplain =>
      'Temperature is monitored for warnings only. There is no automatic heating or cooling.';

  @override
  String get automationsSamplingTitle => 'Sampling';

  @override
  String get automationsSamplingExplain =>
      'How often the controller reads sensors and publishes its state.';

  @override
  String get automationsSafetyTitle => 'Safety';

  @override
  String get automationsSafetyExplain =>
      'Safety limits applied on the controller before any command runs.';

  @override
  String automationsManualMax({required int seconds}) {
    return 'Manual run maximum: $seconds s';
  }

  @override
  String automationsZoneRule({
    required int zone,
    required int onBelow,
    required int offAbove,
  }) {
    return 'Zone $zone: water below $onBelow%, stop at $offAbove%';
  }

  @override
  String automationsLimits({
    required int maxRunS,
    required int cooldownS,
    required int dailyS,
  }) {
    return 'Max $maxRunS s per run · cooldown $cooldownS s · daily limit $dailyS s';
  }

  @override
  String automationsCalibration({required int dry, required int wet}) {
    return 'Calibration: dry $dry · wet $wet (raw)';
  }

  @override
  String automationsMistRule({required int onBelow, required int offAbove}) {
    return 'Mist when humidity is below $onBelow% and stop above $offAbove%';
  }

  @override
  String automationsMistManualMax({required int seconds}) {
    return 'Manual mist maximum: $seconds s';
  }

  @override
  String get automationsReturnPumpModeOn =>
      'Return pump: always on, protected by the sump float';

  @override
  String automationsAeratorPauseMax({required int seconds}) {
    return 'Aerator pause maximum: $seconds s (maintenance only)';
  }

  @override
  String automationsReturnPauseMax({required int seconds}) {
    return 'Return pump pause maximum: $seconds s (maintenance only)';
  }

  @override
  String automationsTankTempRange({required String min, required String max}) {
    return 'Safe band: $min–$max °C';
  }

  @override
  String automationsTankTempOffset({required String offset}) {
    return 'Sensor offset: $offset °C';
  }

  @override
  String automationsSamplingSensors({required int ms}) {
    return 'Sensors every $ms ms';
  }

  @override
  String automationsSamplingTemp({required int ms}) {
    return 'Tank temperature every $ms ms';
  }

  @override
  String automationsSamplingPublish({required int s}) {
    return 'State published every $s s';
  }

  @override
  String automationsSamplingRetain({required int s}) {
    return 'Retained state every $s s';
  }

  @override
  String automationsSafetyTtl({required int s}) {
    return 'Commands expire after $s s';
  }

  @override
  String automationsSafetyFloat({required int ms}) {
    return 'Low-water debounce: $ms ms';
  }

  @override
  String automationsSafetyEstop({required int ms}) {
    return 'Emergency-stop debounce: $ms ms';
  }

  @override
  String get automationsUnavailable =>
      'Automation settings are not available yet.';

  @override
  String get languageTitle => 'Language';

  @override
  String get languageHelper => 'More languages coming later.';

  @override
  String languageChanged({required String language}) {
    return 'Language changed to $language';
  }

  @override
  String get helpTitle => 'Help & safety';

  @override
  String get helpRainTitle => 'Rainwater is not fish-ready';

  @override
  String get helpRainBody =>
      'Rainwater is collected from the roof and stored in the rain tank. Test it before any use with fish. The app never tops up the fish tank automatically.';

  @override
  String get helpModelFishTitle => 'Model fish only';

  @override
  String get helpModelFishBody =>
      'This farm is set up for model fish. Do not add live fish until aeration monitoring, backup power and a redesigned emergency stop are in place.';

  @override
  String get helpEstimatedTitle => 'Estimated water use';

  @override
  String get helpEstimatedBody =>
      'Water use is estimated from pump run time × measured flow rate (L/min). It is not a flow-meter measurement.';

  @override
  String get helpEstopTitle => 'Emergency stop and power loss';

  @override
  String get helpEstopBody =>
      'The emergency stop cuts pumps, mist and the return pump. The aerator stays powered. If the controller loses power or connection, it keeps its own safety rules and automation locally.';

  @override
  String get helpOfflineTitle => 'When you\'re offline';

  @override
  String get helpOfflineBody =>
      'You can view the last saved data, but pump controls and saving water tests need a connection. Commands are never queued for later.';

  @override
  String get helpIrrigationTitle => 'How automatic watering works';

  @override
  String get helpIrrigationBody =>
      'The controller waters a zone when soil moisture falls below the start level and stops at the stop level. Low rain water, an engaged emergency stop or a control fault blocks irrigation.';

  @override
  String get aboutTitle => 'About Farm Loop';

  @override
  String get aboutDescription =>
      'Farm Loop helps you watch water, soil and fish on your farm, and water only when it is needed.';

  @override
  String get aboutVersionLabel => 'Version';

  @override
  String get aboutEnvironmentLabel => 'Environment';

  @override
  String get aboutH0Note =>
      'This is the H0 24-hour vertical slice — a demo build, not the full commercial product.';

  @override
  String get aboutFontsNote =>
      'Fonts: Manrope, Inter, Noto Sans Devanagari and Noto Sans Telugu (SIL Open Font License).';
}
