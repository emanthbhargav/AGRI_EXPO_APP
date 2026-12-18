import '../models/device.dart';
import '../models/site_snapshot.dart';

/// Device is considered online only when `devices.online == true` AND
/// `last_seen_at` is less than 90 seconds old (doc 05 §9, command eligibility).
const Duration kDeviceOnlineWindow = Duration(seconds: 90);

/// Readings older than this while the device is expected online are stale
/// (doc 01 FR-DASH-02: "last_seen_at older than 30 s while online expected").
const Duration kStaleAfter = Duration(seconds: 30);

/// Offline if `last_seen_at` older than 90 s even if realtime is quiet.
bool isDeviceOnline(Device? device, DateTime now) {
  if (device == null) return false;
  if (!device.online) return false;
  final lastSeen = device.lastSeenAt;
  if (lastSeen == null) return false;
  return now.difference(lastSeen) < kDeviceOnlineWindow;
}

/// Age of the newest known device evidence (state received_at or last_seen).
Duration? deviceDataAge(SiteSnapshot? snapshot, DateTime now) {
  if (snapshot == null) return null;
  final receivedAt = snapshot.stateSnapshot?.receivedAt;
  final lastSeen = snapshot.device?.lastSeenAt;
  DateTime? newest;
  if (receivedAt != null) newest = receivedAt;
  if (lastSeen != null && (newest == null || lastSeen.isAfter(newest))) {
    newest = lastSeen;
  }
  if (newest == null) return null;
  final age = now.difference(newest);
  return age.isNegative ? Duration.zero : age;
}

/// True when the device should be online but its data is old.
bool isStateStale(
  SiteSnapshot? snapshot,
  DateTime now, {
  bool deviceOnline = false,
}) {
  if (snapshot?.stateSnapshot == null) return false;
  if (!deviceOnline) return false;
  final age = deviceDataAge(snapshot, now);
  if (age == null) return false;
  return age > kStaleAfter;
}

/// What kind of demo data is on screen. Live and demo data are never mixed:
/// any demo/simulated/seed source turns on the ribbon.
enum DemoKind {
  none,

  /// Device or state comes from the simulator (or a simulator-sourced alert).
  simulated,

  /// Site is flagged `is_demo` or seeded rows (water tests, trial) are present.
  seeded;

  bool get isDemo => this != DemoKind.none;
}

/// Computes the demo kind from a snapshot. Never returns `none` when any
/// demo/simulated/seed marker is present.
DemoKind computeDemoKind(SiteSnapshot? snapshot) {
  if (snapshot == null) return DemoKind.none;
  final state = snapshot.deviceState;
  final simulated =
      snapshot.device?.isSimulator == true ||
      state?.isSimulator == true ||
      snapshot.alerts.any((a) => a.source == 'simulator');
  if (simulated) return DemoKind.simulated;

  final seeded =
      snapshot.site.isDemo ||
      snapshot.waterTests.any((t) => t.isDemo) ||
      snapshot.trialSummary?.trial.isDemo == true ||
      snapshot.trialSummary?.hasSeededHistory == true;
  if (seeded) return DemoKind.seeded;
  return DemoKind.none;
}
