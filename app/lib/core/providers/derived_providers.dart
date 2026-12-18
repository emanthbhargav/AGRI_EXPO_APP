import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/flow_estimates.dart';
import '../domain/freshness.dart';
import '../domain/zone_status.dart';
import '../models/alert.dart';
import '../models/command.dart';
import '../models/device.dart';
import '../models/device_state.dart';
import '../models/site.dart';
import '../models/site_snapshot.dart';
import '../models/trial.dart';
import '../models/water_test.dart';
import 'app_providers.dart';
import 'live_data_controller.dart';

/// Whole snapshot (null until cache/server data exists).
final snapshotProvider = Provider<SiteSnapshot?>((ref) {
  return ref.watch(liveDataProvider.select((s) => s.snapshot));
});

final siteContextProvider = Provider<SiteContext?>((ref) {
  return ref.watch(snapshotProvider)?.context;
});

final siteProvider = Provider<Site?>(
  (ref) => ref.watch(siteContextProvider)?.site,
);

final siteRoleProvider = Provider<SiteRole>((ref) {
  return ref.watch(siteContextProvider)?.role ?? SiteRole.unknown;
});

/// True for owner/operator (UI hides controls for viewers; server enforces).
final canOperateProvider = Provider<bool>((ref) {
  return ref.watch(siteRoleProvider).canOperate;
});

final deviceProvider = Provider<Device?>((ref) {
  return ref.watch(snapshotProvider)?.device;
});

final deviceConfigProvider = Provider<DeviceConfig?>((ref) {
  return ref.watch(snapshotProvider)?.config;
});

final deviceStateSnapshotProvider = Provider<DeviceStateSnapshot?>((ref) {
  return ref.watch(snapshotProvider)?.stateSnapshot;
});

final deviceStateProvider = Provider<DeviceState?>((ref) {
  return ref.watch(snapshotProvider)?.deviceState;
});

final alertsProvider = Provider<List<Alert>>((ref) {
  return ref.watch(snapshotProvider)?.alerts ?? const [];
});

/// Alerts whose condition has not cleared (open or acknowledged), newest
/// first. Acknowledging does not remove an alert from this list.
final activeAlertsProvider = Provider<List<Alert>>((ref) {
  return ref.watch(alertsProvider).where((a) => a.isActive).toList();
});

/// Active critical alerts (drive the global critical banner + bell dot).
final activeCriticalAlertsProvider = Provider<List<Alert>>((ref) {
  return ref
      .watch(activeAlertsProvider)
      .where((a) => a.severity == AlertSeverity.critical)
      .toList();
});

/// Count shown on the alerts bell / "warnings" chip.
final activeAlertCountProvider = Provider<int>((ref) {
  return ref.watch(activeAlertsProvider).length;
});

final commandsProvider = Provider<List<Command>>((ref) {
  return ref.watch(snapshotProvider)?.commands ?? const [];
});

final waterTestsProvider = Provider<List<WaterTest>>((ref) {
  return ref.watch(snapshotProvider)?.waterTests ?? const [];
});

final trialSummaryProvider = Provider<TrialSummary?>((ref) {
  return ref.watch(snapshotProvider)?.trialSummary;
});

final flowLpmByZoneProvider = Provider<Map<int, double>>((ref) {
  return ref.watch(snapshotProvider)?.flowLpmByZone ?? const {};
});

/// Demo source of the current screen data. Never `none` while any
/// demo/simulated/seed marker is present.
final demoKindProvider = Provider<DemoKind>((ref) {
  return computeDemoKind(ref.watch(snapshotProvider));
});

final isDemoProvider = Provider<bool>((ref) {
  return ref.watch(demoKindProvider).isDemo;
});

final isOfflineProvider = Provider<bool>((ref) {
  return ref.watch(liveDataProvider.select((s) => s.isOffline));
});

/// Device online = `online == true` and `last_seen_at` < 90 s old. Rebuilds on
/// every clock tick.
final deviceOnlineProvider = Provider<bool>((ref) {
  ref.watch(tickProvider);
  final now = ref.watch(nowProvider)();
  return isDeviceOnline(ref.watch(deviceProvider), now);
});

/// Age of the newest device evidence (state received_at or last_seen).
final deviceDataAgeProvider = Provider<Duration?>((ref) {
  ref.watch(tickProvider);
  final now = ref.watch(nowProvider)();
  return deviceDataAge(ref.watch(snapshotProvider), now);
});

/// True when the device is online but its data is older than 30 s.
final isStaleProvider = Provider<bool>((ref) {
  ref.watch(tickProvider);
  final now = ref.watch(nowProvider)();
  return isStateStale(
    ref.watch(snapshotProvider),
    now,
    deviceOnline: ref.watch(deviceOnlineProvider),
  );
});

/// "Water used today" summary (estimated litres from runtime × flow).
final waterTodayProvider = Provider<WaterTodaySummary>((ref) {
  return computeWaterToday(
    ref.watch(deviceStateProvider),
    ref.watch(flowLpmByZoneProvider),
  );
});

/// Render-ready view of zones 1–4.
final zoneViewsProvider = Provider<List<ZoneView>>((ref) {
  final state = ref.watch(deviceStateProvider);
  final config = ref.watch(deviceConfigProvider);
  return [
    for (var zone = 1; zone <= 4; zone++)
      buildZoneView(zone: zone, state: state, config: config?.zone(zone)),
  ];
});

/// Optional Zones tab badge: number of zones currently watering.
final wateringZoneCountProvider = Provider<int>((ref) {
  return ref.watch(zoneViewsProvider).where((z) => z.isRunning).length;
});
