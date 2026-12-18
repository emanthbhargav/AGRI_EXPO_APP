import 'package:farm_loop/core/auth/auth_repository.dart';
import 'package:farm_loop/core/data/data_repository.dart';
import 'package:farm_loop/core/models/alert.dart';
import 'package:farm_loop/core/models/command.dart';
import 'package:farm_loop/core/models/device.dart';
import 'package:farm_loop/core/models/device_state.dart';
import 'package:farm_loop/core/models/site.dart';
import 'package:farm_loop/core/models/trial.dart';
import 'package:farm_loop/core/models/user_profile.dart';
import 'package:farm_loop/core/models/water_test.dart';
import 'package:farm_loop/core/network/error_mapper.dart';
import 'package:farm_loop/core/realtime/realtime_service.dart';

import 'fixtures.dart';

/// In-memory auth fake. Defaults to a signed-out session; set
/// [sessionProfile] before pumping to start signed in.
class FakeAuthRepository implements AuthRepository {
  FakeAuthRepository({
    this.sessionProfile,
    this.validEmail = 'demo@farmloop.local',
    this.validPassword = 'test-only-password',
    UserProfile? profile,
  }) : profile =
           profile ??
           const UserProfile(
             id: 'user-test-1',
             email: 'demo@farmloop.local',
             fullName: 'Demo Farmer',
             locale: 'en',
           );

  UserProfile? sessionProfile;
  final String validEmail;
  final String validPassword;
  UserProfile profile;

  bool offline = false;
  int restoreCalls = 0;
  int signInCalls = 0;
  int signOutCalls = 0;
  String? lastEmail;

  @override
  Future<UserProfile?> restoreSession() async {
    restoreCalls++;
    return sessionProfile;
  }

  @override
  Future<UserProfile> signInWithPassword({
    required String email,
    required String password,
  }) async {
    signInCalls++;
    lastEmail = email;
    if (offline) {
      throw const AppException(AppErrorCode.offline);
    }
    if (email.trim() != validEmail || password != validPassword) {
      throw const AppException(AppErrorCode.invalidCredentials);
    }
    sessionProfile = profile;
    return profile;
  }

  @override
  Future<void> signOut() async {
    signOutCalls++;
    sessionProfile = null;
  }
}

class RequestCommandCall {
  const RequestCommandCall({
    required this.cmdId,
    required this.deviceId,
    required this.type,
    required this.target,
    required this.params,
  });

  final String cmdId;
  final String deviceId;
  final String type;
  final String? target;
  final Map<String, dynamic> params;
}

class LogWaterTestCall {
  const LogWaterTestCall({required this.siteId, required this.input});

  final String siteId;
  final WaterTestInput input;
}

/// In-memory farm data fake. Tests mutate its public fields to simulate
/// server/device changes, then call `FakeRealtimeService.emitTableChange`.
class FakeDataRepository implements DataRepository {
  FakeDataRepository({
    SiteContext? context,
    Device? device,
    DeviceConfig? config,
    DeviceStateSnapshot? stateSnapshot,
    List<Alert> alerts = const [],
    List<Command> commands = const [],
    List<WaterTest> waterTests = const [],
    Map<int, double> flowLpmByZone = const {1: 0.8, 2: 0.8},
    this.trialSummary,
    this.now = _defaultNow,
  }) : context = context ?? makeSiteContext(),
       device = device ?? makeDevice(),
       config = config ?? makeConfig(),
       stateSnapshot = stateSnapshot ?? makeStateSnapshot(),
       alerts = [...alerts],
       commands = [...commands],
       waterTests = [...waterTests],
       flowLpmByZone = {...flowLpmByZone};

  static DateTime _defaultNow() => kTestNow;

  SiteContext context;
  Device? device;
  DeviceConfig? config;
  DeviceStateSnapshot? stateSnapshot;
  List<Alert> alerts;
  List<Command> commands;
  List<WaterTest> waterTests;
  Map<int, double> flowLpmByZone;
  TrialSummary? trialSummary;

  final DateTime Function() now;

  /// When true every read/mutation throws `OFFLINE`.
  bool offline = false;

  /// Optional one-off/general failure override.
  Object? failure;

  int fetchSiteContextCalls = 0;
  int fetchAllCalls = 0;
  final List<RequestCommandCall> requestCommandCalls = [];
  final List<String> ackAlertCalls = [];
  final List<LogWaterTestCall> logWaterTestCalls = [];

  void _guard() {
    if (offline) {
      throw const AppError(code: AppErrorCode.offline);
    }
    final f = failure;
    if (f != null) throw f;
  }

  @override
  Future<SiteContext> fetchSiteContext(String siteId) async {
    _guard();
    fetchSiteContextCalls++;
    return context;
  }

  @override
  Future<Device?> fetchDevice(String siteId, String deviceId) async {
    _guard();
    fetchAllCalls++;
    return device;
  }

  @override
  Future<DeviceConfig?> fetchDeviceConfig(String deviceId) async {
    _guard();
    return config;
  }

  @override
  Future<DeviceStateSnapshot?> fetchLatestState(
    String siteId,
    String deviceId,
  ) async {
    _guard();
    return stateSnapshot;
  }

  @override
  Future<List<Alert>> fetchAlerts(String siteId) async {
    _guard();
    return List.of(alerts);
  }

  @override
  Future<List<Command>> fetchCommands(String siteId, String deviceId) async {
    _guard();
    return List.of(commands);
  }

  @override
  Future<List<WaterTest>> fetchWaterTests(String siteId) async {
    _guard();
    return List.of(waterTests);
  }

  @override
  Future<Map<int, double>> fetchFlowCalibrations(String siteId) async {
    _guard();
    return Map.of(flowLpmByZone);
  }

  @override
  Future<TrialSummary?> fetchTrialSummary(
    String siteId,
    String deviceId,
  ) async {
    _guard();
    return trialSummary;
  }

  @override
  Future<Command> requestCommand({
    required String cmdId,
    required String deviceId,
    required String type,
    String? target,
    required Map<String, dynamic> params,
  }) async {
    _guard();
    requestCommandCalls.add(
      RequestCommandCall(
        cmdId: cmdId,
        deviceId: deviceId,
        type: type,
        target: target,
        params: {...params},
      ),
    );
    final issued = now();
    final command = Command(
      id: cmdId,
      siteId: context.site.id,
      deviceId: deviceId,
      type: type,
      target: target,
      params: {...params},
      status: CommandStatus.pending,
      reasonCode: null,
      issuedBy: 'user-test-1',
      issuedAt: issued,
      expiresAt: issued.add(const Duration(seconds: 30)),
      sentAt: null,
      ackedAt: null,
      completedAt: null,
    );
    commands = [command, ...commands.where((c) => c.id != cmdId)];
    return command;
  }

  @override
  Future<Alert> ackAlert(String alertId) async {
    _guard();
    ackAlertCalls.add(alertId);
    final index = alerts.indexWhere((a) => a.id == alertId);
    if (index < 0) {
      throw const AppException(AppErrorCode.notFound);
    }
    final current = alerts[index];
    if (current.status != AlertStatus.open) {
      return current;
    }
    final updated = _copyAlert(
      current,
      status: AlertStatus.acknowledged,
      acknowledgedAt: now(),
      acknowledgedBy: 'user-test-1',
    );
    alerts = [...alerts]..[index] = updated;
    return updated;
  }

  @override
  Future<WaterTestResult> logWaterTest({
    required String siteId,
    required WaterTestInput input,
  }) async {
    _guard();
    logWaterTestCalls.add(LogWaterTestCall(siteId: siteId, input: input));
    final ts = now();
    final testId = 'wt-new-${logWaterTestCalls.length}';
    final test = WaterTest(
      id: testId,
      siteId: siteId,
      testedAt: input.testedAt,
      ph: input.ph,
      ammoniaPpm: input.ammoniaPpm,
      nitritePpm: input.nitritePpm,
      tempC: input.tempC,
      notes: input.notes,
      isDemo: context.site.isDemo,
      createdBy: 'user-test-1',
      createdAt: ts,
    );
    final newAlerts = <Alert>[];
    void addAlert({
      required String code,
      required double value,
      required String boundKey,
      required double bound,
      double? minBound,
    }) {
      final contextMap = <String, dynamic>{
        'test_id': testId,
        'value': value,
        boundKey: bound,
        'min': ?minBound,
      };
      newAlerts.add(
        makeAlert(
          id: 'alert-$testId-$code',
          code: code,
          severity: AlertSeverity.warning,
          status: AlertStatus.open,
          source: 'rpc',
          deviceId: null,
          openedAt: ts,
          context: contextMap,
          dedupeKey: 'water:$testId:$code',
        ),
      );
    }

    if (input.ph < WaterQualityDefaults.phMin) {
      addAlert(
        code: 'WATER_PH_OUT_OF_RANGE',
        value: input.ph,
        boundKey: 'max',
        bound: WaterQualityDefaults.phMax,
        minBound: WaterQualityDefaults.phMin,
      );
    } else if (input.ph > WaterQualityDefaults.phMax) {
      addAlert(
        code: 'WATER_PH_OUT_OF_RANGE',
        value: input.ph,
        boundKey: 'max',
        bound: WaterQualityDefaults.phMax,
        minBound: WaterQualityDefaults.phMin,
      );
    }
    if (input.ammoniaPpm > WaterQualityDefaults.ammoniaMaxPpm) {
      addAlert(
        code: 'WATER_AMMONIA_OUT_OF_RANGE',
        value: input.ammoniaPpm,
        boundKey: 'max',
        bound: WaterQualityDefaults.ammoniaMaxPpm,
      );
    }
    if (input.nitritePpm > WaterQualityDefaults.nitriteMaxPpm) {
      addAlert(
        code: 'WATER_NITRITE_OUT_OF_RANGE',
        value: input.nitritePpm,
        boundKey: 'max',
        bound: WaterQualityDefaults.nitriteMaxPpm,
      );
    }

    // The RPC resolves previous active water-quality alerts on a new test.
    alerts = [
      for (final a in alerts)
        if (a.isActive && a.isWaterQualityAlert)
          _copyAlert(
            a,
            status: AlertStatus.resolved,
            resolvedAt: ts,
            resolutionNote: 'new_test_logged',
          )
        else
          a,
      ...newAlerts,
    ];
    waterTests = [test, ...waterTests.where((t) => t.id != testId)]
      ..sort((a, b) => b.testedAt.compareTo(a.testedAt));
    return WaterTestResult(test: test, alerts: newAlerts);
  }
}

Alert _copyAlert(
  Alert a, {
  AlertStatus? status,
  DateTime? acknowledgedAt,
  String? acknowledgedBy,
  DateTime? resolvedAt,
  String? resolutionNote,
}) {
  return Alert(
    id: a.id,
    siteId: a.siteId,
    deviceId: a.deviceId,
    code: a.code,
    severity: a.severity,
    status: status ?? a.status,
    source: a.source,
    dedupeKey: a.dedupeKey,
    openedAt: a.openedAt,
    lastSeenAt: a.lastSeenAt,
    acknowledgedAt: acknowledgedAt ?? a.acknowledgedAt,
    acknowledgedBy: acknowledgedBy ?? a.acknowledgedBy,
    resolvedAt: resolvedAt ?? a.resolvedAt,
    resolutionNote: resolutionNote ?? a.resolutionNote,
    context: a.context,
  );
}

/// Realtime fake: records subscriptions and lets tests emit table changes.
class FakeRealtimeService implements RealtimeService {
  int subscribeCalls = 0;
  int unsubscribeCalls = 0;
  String? lastSiteId;
  bool subscribed = false;
  bool healthy = true;

  void Function(String table)? _onTableChange;
  void Function(bool healthy)? _onHealth;

  @override
  void subscribeSite({
    required String siteId,
    required void Function(String table) onTableChange,
    required void Function(bool healthy) onHealth,
  }) {
    subscribeCalls++;
    lastSiteId = siteId;
    subscribed = true;
    _onTableChange = onTableChange;
    _onHealth = onHealth;
    onHealth(healthy);
  }

  void emitTableChange(String table) {
    if (!subscribed) return;
    _onTableChange?.call(table);
  }

  void emitHealth(bool value) {
    healthy = value;
    if (!subscribed) return;
    _onHealth?.call(value);
  }

  @override
  Future<void> unsubscribe() async {
    unsubscribeCalls++;
    subscribed = false;
    _onTableChange = null;
    _onHealth = null;
  }
}
