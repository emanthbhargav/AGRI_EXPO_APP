import 'package:farm_loop/core/models/alert.dart';
import 'package:farm_loop/core/models/command.dart';
import 'package:farm_loop/core/models/device.dart';
import 'package:farm_loop/core/models/device_state.dart';
import 'package:farm_loop/core/models/site.dart';
import 'package:farm_loop/core/models/site_snapshot.dart';
import 'package:farm_loop/core/models/trial.dart';
import 'package:farm_loop/core/models/water_test.dart';

/// Shared deterministic fixtures for Farm Loop widget/unit tests.
///
/// All values are synthetic test data. No real network, credentials or
/// device identifiers are used.
const String kTestSiteId = '07361862-2d36-505b-b596-282f17a24f27';
const String kTestDeviceId = 'fl-esp32-001';

/// Fixed wall clock used by tests. Device timestamps are relative to it so
/// online/stale checks are deterministic.
final DateTime kTestNow = DateTime.utc(2026, 12, 17, 12, 0, 0);

DateTime minusNow(Duration d, {DateTime? now}) => (now ?? kTestNow).subtract(d);

SiteContext makeSiteContext({
  String siteName = 'Farm Loop Model Farm',
  bool isDemo = true,
  SiteRole role = SiteRole.owner,
  String livestockMode = 'model',
}) {
  return SiteContext(
    site: Site(
      id: kTestSiteId,
      orgId: 'org-test-1',
      name: siteName,
      timezone: 'Asia/Kolkata',
      localeDefault: 'en',
      livestockMode: livestockMode,
      isDemo: isDemo,
    ),
    role: role,
  );
}

Map<String, dynamic> makeConfigRaw() => {
  'schema': 1,
  'site': {'timezone': 'Asia/Kolkata', 'livestock_mode': 'model'},
  'irrigation': {
    'manual_max_s': 60,
    'zones': [
      for (var z = 1; z <= 4; z++)
        {
          'zone': z,
          'enabled': true,
          'on_below_pct': 35,
          'off_above_pct': 55,
          'max_run_s': 8,
          'cooldown_s': 300,
          'max_runtime_per_day_s': 360,
          'calibration': {'dry_raw': 3000, 'wet_raw': 1400},
        },
    ],
  },
  'mist': {
    'enabled': true,
    'on_below_rh': 55,
    'off_above_rh': 65,
    'max_run_s': 30,
    'cooldown_s': 60,
    'max_run_per_day_s': 1200,
    'manual_max_s': 30,
  },
  'aquaponics': {
    'return_pump_mode': 'on',
    'aerator_pause_max_s': 600,
    'return_pump_pause_max_s': 600,
  },
  'tank_temp': {'min_c': 22, 'max_c': 30, 'offset_c': 0},
  'sampling': {
    'sensor_ms': 2000,
    'temp_ms': 5000,
    'state_publish_s': 5,
    'state_retain_s': 30,
  },
  'safety': {
    'command_ttl_s': 30,
    'float_debounce_ms': 3000,
    'estop_debounce_ms': 200,
  },
  'driver': {'active_high': true},
};

DeviceConfig makeConfig({
  int configVersion = 1,
  String configHash = '8a8224ba',
}) {
  return DeviceConfig(
    deviceId: kTestDeviceId,
    siteId: kTestSiteId,
    configVersion: configVersion,
    configHash: configHash,
    raw: makeConfigRaw(),
  );
}

Device makeDevice({
  DateTime? now,
  bool online = true,
  String source = 'simulator',
  DateTime? lastSeenAt,
  int? configAppliedVersion,
}) {
  final ts = now ?? kTestNow;
  return Device(
    id: kTestDeviceId,
    siteId: kTestSiteId,
    name: 'Model Farm Controller',
    hardwareRev: 'B',
    source: source,
    online: online,
    lastSeenAt: lastSeenAt ?? ts.subtract(const Duration(seconds: 2)),
    firmwareVersion: '0.1.0-h0',
    configAppliedVersion: configAppliedVersion ?? 1,
    configAppliedHash: '8a8224ba',
  );
}

/// Builds a `device_state_latest` row for the common test scenarios.
DeviceStateSnapshot makeStateSnapshot({
  DateTime? now,
  DateTime? receivedAt,
  String source = 'simulator',
  String mode = 'AUTO',
  bool clockSynced = true,
  bool rainLow = false,
  bool rainValid = true,
  bool sumpLow = false,
  bool sumpValid = true,
  bool estopEngaged = false,
  bool estopValid = true,
  bool expanderFault = false,
  String? blockedBy,
  bool zone1On = false,
  int zone1RemainingS = 0,
  int zone1TodayRuntimeS = 90,
  int zone2TodayRuntimeS = 60,
  bool zone4Valid = false,
  double? tankTempC = 25.5,
  bool returnPumpOn = true,
  bool aeratorOn = true,
  bool aeratorPaused = false,
  List<String> alarms = const [],
}) {
  final ts = now ?? kTestNow;
  final effectiveBlockedBy =
      blockedBy ?? (expanderFault ? 'IO_EXPANDER_FAULT' : null);
  final effectiveEstopValid = estopValid && !expanderFault;
  final effectiveSumpValid = sumpValid && !expanderFault;
  final effectiveRainValid = rainValid && !expanderFault;
  final estopActive = estopEngaged || !effectiveEstopValid;
  final irrigation = <Map<String, dynamic>>[];
  for (var z = 1; z <= 4; z++) {
    final on = z == 1 && zone1On && effectiveBlockedBy == null;
    final zoneBlocked =
        effectiveBlockedBy ?? (z == 4 && !zone4Valid ? 'SENSOR_INVALID' : null);
    irrigation.add({
      'zone': z,
      'on': on,
      'source': on ? 'manual' : 'off',
      'remaining_s': on ? zone1RemainingS : 0,
      'today_runtime_s': z == 1
          ? zone1TodayRuntimeS
          : z == 2
          ? zone2TodayRuntimeS
          : 0,
      'blocked_by': on ? null : zoneBlocked,
    });
  }
  final stateJson = <String, dynamic>{
    'schema': 1,
    'source': source,
    'device_id': kTestDeviceId,
    'hardware_rev': 'B',
    'fw': '0.1.0-h0',
    'boot_id': 'boot-test-1',
    'seq': 10,
    'ts_utc': ts.subtract(const Duration(seconds: 2)).toIso8601String(),
    'uptime_ms': 123456,
    'clock_synced': clockSynced,
    'day': '2026-12-17',
    'mode': mode,
    'livestock_mode': 'model',
    'config_version': 1,
    'config_hash': '8a8224ba',
    'wifi': {'rssi_dbm': -58},
    'sensors': {
      'soil': [
        {'zone': 1, 'raw': 2300, 'pct': 28.0, 'valid': true},
        {'zone': 2, 'raw': 1900, 'pct': 47.0, 'valid': true},
        {'zone': 3, 'raw': 1600, 'pct': 61.0, 'valid': true},
        {'zone': 4, 'raw': 0, 'pct': 0.0, 'valid': zone4Valid},
      ],
      'air': {'temp_c': 27.4, 'rh_pct': 64.0, 'valid': true},
      'tank_water': {'temp_c': tankTempC, 'valid': tankTempC != null},
      'rain_tank': {'low': rainLow, 'valid': effectiveRainValid},
      'sump': {'low': sumpLow, 'valid': effectiveSumpValid},
      'estop': {'engaged': estopEngaged, 'valid': effectiveEstopValid},
      'ir': [
        {'zone': 1, 'detected': false, 'valid': true},
        {'zone': 2, 'detected': false, 'valid': true},
        {'zone': 3, 'detected': false, 'valid': true},
        {'zone': 4, 'detected': false, 'valid': true},
      ],
    },
    'actuators': {
      'irrigation': irrigation,
      'mist': {
        'on': false,
        'source': 'off',
        'remaining_s': 0,
        'today_runtime_s': 0,
        'blocked_by': estopActive ? 'E_STOP_ENGAGED' : effectiveBlockedBy,
      },
      'return_pump': {
        'on': returnPumpOn && !estopActive && !sumpLow && effectiveSumpValid,
        'source': 'auto',
        'remaining_s': 0,
        'blocked_by': estopActive
            ? 'E_STOP_ENGAGED'
            : (sumpLow ? 'SUMP_LOW' : effectiveBlockedBy),
      },
      'aerator': {
        'on': aeratorOn && !aeratorPaused,
        'paused': aeratorPaused,
        'remaining_s': 0,
      },
    },
    'alarms': alarms,
  };
  return DeviceStateSnapshot(
    state: DeviceState.fromJson(stateJson),
    receivedAt: receivedAt ?? ts.subtract(const Duration(seconds: 2)),
    deviceTs: ts.subtract(const Duration(seconds: 2)),
  );
}

Alert makeAlert({
  required String id,
  String code = 'LOW_RAIN_WATER',
  AlertSeverity severity = AlertSeverity.critical,
  AlertStatus status = AlertStatus.open,
  String source = 'worker',
  String? deviceId = kTestDeviceId,
  DateTime? openedAt,
  DateTime? acknowledgedAt,
  DateTime? resolvedAt,
  Map<String, dynamic> context = const {},
  String? dedupeKey,
  String? resolutionNote,
}) {
  final opened = openedAt ?? minusNow(const Duration(minutes: 5));
  return Alert(
    id: id,
    siteId: kTestSiteId,
    deviceId: deviceId,
    code: code,
    severity: severity,
    status: status,
    source: source,
    dedupeKey: dedupeKey ?? 'device:${deviceId ?? 'site'}:$code',
    openedAt: opened,
    lastSeenAt: opened,
    acknowledgedAt: acknowledgedAt,
    acknowledgedBy: acknowledgedAt == null ? null : 'user-test-1',
    resolvedAt: resolvedAt,
    resolutionNote: resolutionNote,
    context: context,
  );
}

Alert makeLowRainAlert({
  String id = 'alert-low-rain',
  AlertStatus status = AlertStatus.open,
  DateTime? now,
  String source = 'simulator',
}) {
  return makeAlert(
    id: id,
    code: 'LOW_RAIN_WATER',
    severity: AlertSeverity.critical,
    status: status,
    source: source,
    openedAt: minusNow(const Duration(minutes: 5), now: now),
  );
}

Alert makeWaterPhAlert({
  String id = 'alert-water-ph',
  String testId = 'wt-water-1',
  AlertStatus status = AlertStatus.open,
  double value = 8.9,
  DateTime? now,
  String source = 'rpc',
}) {
  return makeAlert(
    id: id,
    code: 'WATER_PH_OUT_OF_RANGE',
    severity: AlertSeverity.warning,
    status: status,
    source: source,
    deviceId: null,
    openedAt: minusNow(const Duration(hours: 2), now: now),
    context: {'test_id': testId, 'value': value, 'min': 6.5, 'max': 8.5},
    dedupeKey: 'water:$testId:WATER_PH_OUT_OF_RANGE',
  );
}

Command makeCommand({
  required String id,
  String type = 'run_actuator',
  String? target = 'irrigation.zone.1',
  Map<String, dynamic> params = const {'duration_s': 30},
  CommandStatus status = CommandStatus.pending,
  String? reasonCode,
  String? issuedBy = 'user-test-1',
  DateTime? issuedAt,
  DateTime? expiresAt,
  DateTime? sentAt,
  DateTime? ackedAt,
  DateTime? completedAt,
}) {
  final issued = issuedAt ?? kTestNow;
  return Command(
    id: id,
    siteId: kTestSiteId,
    deviceId: kTestDeviceId,
    type: type,
    target: target,
    params: params,
    status: status,
    reasonCode: reasonCode,
    issuedBy: issuedBy,
    issuedAt: issued,
    expiresAt: expiresAt ?? issued.add(const Duration(seconds: 30)),
    sentAt: sentAt,
    ackedAt: ackedAt,
    completedAt: completedAt,
  );
}

WaterTest makeWaterTest({
  required String id,
  DateTime? testedAt,
  double ph = 7.2,
  double ammoniaPpm = 0.1,
  double nitritePpm = 0.05,
  double? tempC = 24.5,
  String? notes,
  bool isDemo = false,
  DateTime? now,
}) {
  final ts = testedAt ?? minusNow(const Duration(hours: 1), now: now);
  return WaterTest(
    id: id,
    siteId: kTestSiteId,
    testedAt: ts,
    ph: ph,
    ammoniaPpm: ammoniaPpm,
    nitritePpm: nitritePpm,
    tempC: tempC,
    notes: notes,
    isDemo: isDemo,
    createdBy: 'user-test-1',
    createdAt: ts,
  );
}

TrialSummary makeTrialSummary({DateTime? now}) {
  final ts = now ?? kTestNow;
  final start = DateTime(
    ts.year,
    ts.month,
    ts.day,
  ).subtract(const Duration(days: 7));
  final end = DateTime(ts.year, ts.month, ts.day).add(const Duration(days: 7));
  String dayString(DateTime d) {
    final m = d.month.toString().padLeft(2, '0');
    final day = d.day.toString().padLeft(2, '0');
    return '${d.year}-$m-$day';
  }

  final sensorHistory = [80, 90, 60, 100, 75, 85, 70];
  final days = <TrialDay>[
    for (var i = 0; i < 7; i++)
      TrialDay(
        day: dayString(start.add(Duration(days: i))),
        fixedRuntimeS: 105,
        sensorRuntimeS: sensorHistory[i],
        fixedLitres: 1.4,
        sensorLitres: (sensorHistory[i] * 0.8 / 60 * 10).round() / 10,
        fixedSource: 'seed',
        sensorSource: 'seed',
      ),
    TrialDay(
      day: dayString(DateTime(ts.year, ts.month, ts.day)),
      fixedRuntimeS: 0,
      sensorRuntimeS: 0,
      fixedLitres: 0,
      sensorLitres: 0,
      fixedSource: 'simulator',
      sensorSource: 'simulator',
    ),
  ];

  return TrialSummary(
    trial: TrialInfo(
      id: 'trial-water-1',
      name: 'Water trial - fixed vs sensor',
      crop: 'Spinach (model bed)',
      startDate: start,
      endDate: end,
      status: 'running',
      isDemo: true,
    ),
    siteId: kTestSiteId,
    deviceId: kTestDeviceId,
    arms: const [
      TrialArm(
        arm: 'fixed',
        zone: 1,
        flowLpm: 0.8,
        schedule: {
          'slots': ['06:00', '18:00'],
          'duration_s': 15,
        },
        thresholds: null,
        runtimeS: 735,
        estimatedLitres: 9.8,
        historySeedS: 735,
        liveTodayS: 0,
      ),
      TrialArm(
        arm: 'sensor',
        zone: 2,
        flowLpm: 0.8,
        schedule: null,
        thresholds: {'on_below_pct': 35, 'off_above_pct': 55},
        runtimeS: 560,
        estimatedLitres: 7.5,
        historySeedS: 560,
        liveTodayS: 0,
      ),
    ],
    days: days,
    deltaLitres: -2.3,
    formula: 'estimated_litres = runtime_s * flow_lpm / 60',
    notes: const ['Seeded demo history for H0.'],
  );
}

SiteSnapshot makeSnapshot({
  SiteContext? context,
  Device? device,
  DeviceConfig? config,
  DeviceStateSnapshot? stateSnapshot,
  List<Alert> alerts = const [],
  List<Command> commands = const [],
  List<WaterTest> waterTests = const [],
  TrialSummary? trialSummary,
  Map<int, double> flowLpmByZone = const {1: 0.8, 2: 0.8},
  DateTime? savedAt,
}) {
  return SiteSnapshot(
    context: context ?? makeSiteContext(),
    device: device ?? makeDevice(),
    config: config ?? makeConfig(),
    stateSnapshot: stateSnapshot ?? makeStateSnapshot(),
    alerts: alerts,
    commands: commands,
    waterTests: waterTests,
    trialSummary: trialSummary,
    flowLpmByZone: flowLpmByZone,
    savedAt: savedAt ?? kTestNow,
  );
}
