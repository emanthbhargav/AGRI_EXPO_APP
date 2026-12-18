import '../models/alert.dart';
import '../models/command.dart';
import '../models/device.dart';
import '../models/device_state.dart';
import '../models/site.dart';
import '../models/trial.dart';
import '../models/water_test.dart';

/// Read/write boundary for farm data (doc 05 §9).
///
/// Every method throws [AppError] (see `network/error_mapper.dart`) on failure
/// so callers can localize the error without seeing raw transport text.
abstract class DataRepository {
  /// Site row + the signed-in user's role for that site.
  Future<SiteContext> fetchSiteContext(String siteId);

  Future<Device?> fetchDevice(String siteId, String deviceId);

  Future<DeviceConfig?> fetchDeviceConfig(String deviceId);

  Future<DeviceStateSnapshot?> fetchLatestState(String siteId, String deviceId);

  /// Open + acknowledged alerts, plus resolved alerts from the last 30 days.
  /// Ordered newest first, limit 50.
  Future<List<Alert>> fetchAlerts(String siteId);

  /// Commands for the device, newest first, limit 50.
  Future<List<Command>> fetchCommands(String siteId, String deviceId);

  /// Water tests, newest first, limit 50.
  Future<List<WaterTest>> fetchWaterTests(String siteId);

  /// Latest flow calibration per zone (L/min). Zones without a calibration
  /// are absent from the map.
  Future<Map<int, double>> fetchFlowCalibrations(String siteId);

  /// Latest trial summary for the site via `get_trial_summary`, or null when
  /// the site has no trial yet.
  Future<TrialSummary?> fetchTrialSummary(String siteId, String deviceId);

  /// Calls `request_command` with a client-generated UUID v4 `cmdId`.
  Future<Command> requestCommand({
    required String cmdId,
    required String deviceId,
    required String type,
    String? target,
    required Map<String, dynamic> params,
  });

  /// Calls `ack_alert`; never resolves an alert.
  Future<Alert> ackAlert(String alertId);

  /// Calls `log_water_test`.
  Future<WaterTestResult> logWaterTest({
    required String siteId,
    required WaterTestInput input,
  });
}
