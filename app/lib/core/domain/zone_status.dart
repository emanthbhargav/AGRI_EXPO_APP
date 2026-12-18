import 'package:flutter/foundation.dart';

import '../models/device.dart';
import '../models/device_state.dart';

/// Card-level status of a zone (doc 02 §10.4, ZoneCard rules).
enum ZoneStatus {
  /// Authoritative state says the pump is on.
  watering,

  /// A hard safety block applies (rain low, E-stop, expander fault, daily limit).
  blocked,

  /// Soil reading invalid — never show a fake percentage.
  sensorFault,

  /// Valid reading below the zone's `on_below_pct` threshold.
  dry,

  /// Valid reading at or above the threshold.
  ok,
}

/// Reasons a manual zone run cannot be started from the app (doc 02 §10.5).
///
/// Manual runs are allowed in AUTO and MANUAL modes, and for an invalid soil
/// sensor (the farmer may water by eye). They are blocked offline, when the
/// device is offline, for viewers, in MAINTENANCE, when already running, and
/// on hard safety blocks.
enum RunBlockReason {
  none,
  offline,
  deviceOffline,
  notPermitted,
  expanderFault,
  estop,
  rainTankLow,
  dailyLimit,
  maintenance,
  modeUnknown,
  alreadyRunning,
  clockUnsynced;

  bool get isBlocked => this != RunBlockReason.none;
}

const Set<String> _hardBlockCodes = {
  'LOW_RAIN_WATER',
  'E_STOP_ENGAGED',
  'IO_EXPANDER_FAULT',
  'DAILY_LIMIT',
};

/// Derived, render-ready view of one zone. Pure function of state + config.
@immutable
class ZoneView {
  const ZoneView({
    required this.zone,
    required this.status,
    required this.moisturePct,
    required this.soilRaw,
    required this.sensorValid,
    required this.actuator,
    required this.ir,
    required this.blockedBy,
    required this.onBelowPct,
    required this.offAbovePct,
  });

  final int zone;
  final ZoneStatus status;

  /// Valid moisture percentage 0–100, or null when the sensor is invalid.
  final double? moisturePct;
  final int soilRaw;
  final bool sensorValid;
  final IrrigationActuator actuator;
  final IrReading ir;

  /// Device-reported block code (`blocked_by`), if any.
  final String? blockedBy;
  final double onBelowPct;
  final double offAbovePct;

  bool get isRunning => actuator.on;
  bool get pumpOn => actuator.on;

  /// Integer moisture for display (relative index, rounded).
  int? get moistureRounded => moisturePct?.round();

  /// True when blocked by a hard safety block (not merely sensor invalid).
  bool get isHardBlocked =>
      !actuator.on && blockedBy != null && _hardBlockCodes.contains(blockedBy);

  /// True when moisture is valid and below the configured start threshold.
  bool get isBelowThreshold => moisturePct != null && moisturePct! < onBelowPct;
}

/// Builds a [ZoneView] from the latest state and zone config.
ZoneView buildZoneView({
  required int zone,
  DeviceState? state,
  ZoneConfig? config,
}) {
  final cfg = config ?? ZoneConfig.defaults(zone);
  if (state == null) {
    return ZoneView(
      zone: zone,
      status: ZoneStatus.sensorFault,
      moisturePct: null,
      soilRaw: 0,
      sensorValid: false,
      actuator: IrrigationActuator(
        zone: zone,
        on: false,
        source: 'off',
        remainingS: 0,
        todayRuntimeS: 0,
        blockedBy: null,
      ),
      ir: IrReading(zone: zone, detected: false, valid: false),
      blockedBy: null,
      onBelowPct: cfg.onBelowPct,
      offAbovePct: cfg.offAbovePct,
    );
  }
  final soil = state.sensors.soilFor(zone);
  final actuator = state.actuators.irrigationFor(zone);
  final ir = state.sensors.irFor(zone);
  final valid = soil.valid;
  final blockedBy = actuator.blockedBy;

  ZoneStatus status;
  if (actuator.on) {
    status = ZoneStatus.watering;
  } else if (blockedBy != null && _hardBlockCodes.contains(blockedBy)) {
    status = ZoneStatus.blocked;
  } else if (!valid) {
    status = ZoneStatus.sensorFault;
  } else if (soil.pct < cfg.onBelowPct) {
    status = ZoneStatus.dry;
  } else {
    status = ZoneStatus.ok;
  }

  return ZoneView(
    zone: zone,
    status: status,
    moisturePct: valid ? soil.pct : null,
    soilRaw: soil.raw,
    sensorValid: valid,
    actuator: actuator,
    ir: ir,
    blockedBy: blockedBy,
    onBelowPct: cfg.onBelowPct,
    offAbovePct: cfg.offAbovePct,
  );
}

/// Decides whether a manual zone run may be started and, if not, why.
///
/// Priority follows the UI need: app connectivity first, then role, then
/// device safety blocks (doc 05 §4.3: expander > E-stop > low rain > ...).
RunBlockReason manualRunBlockReasonFor({
  required int zone,
  required DeviceState? state,
  required bool appOnline,
  required bool deviceOnline,
  required bool canOperate,
  ZoneConfig? zoneConfig,
}) {
  if (!appOnline) return RunBlockReason.offline;
  if (!canOperate) return RunBlockReason.notPermitted;
  if (state == null) return RunBlockReason.deviceOffline;
  if (!deviceOnline) return RunBlockReason.deviceOffline;

  final actuator = state.actuators.irrigationFor(zone);
  if (actuator.on) return RunBlockReason.alreadyRunning;

  switch (state.mode) {
    case DeviceMode.maintenance:
      return RunBlockReason.maintenance;
    case DeviceMode.unknown:
      return RunBlockReason.modeUnknown;
    case DeviceMode.auto:
    case DeviceMode.manual:
      break;
  }

  final blockedBy = actuator.blockedBy;
  final estop = state.sensors.estop;
  final sump = state.sensors.sump;
  final rain = state.sensors.rainTank;

  // IO expander fault (or invalid expander-backed sensors) blocks everything.
  if (blockedBy == 'IO_EXPANDER_FAULT' ||
      state.alarms.contains('IO_EXPANDER_FAULT') ||
      !estop.valid ||
      !sump.valid) {
    return RunBlockReason.expanderFault;
  }
  if (blockedBy == 'E_STOP_ENGAGED' || estop.engaged) {
    return RunBlockReason.estop;
  }
  // Low rain water blocks all irrigation. An unreadable float is treated
  // conservatively as low (open wire already reads low=true, valid=true).
  if (blockedBy == 'LOW_RAIN_WATER' || rain.low || !rain.valid) {
    return RunBlockReason.rainTankLow;
  }
  if (blockedBy == 'DAILY_LIMIT') {
    return RunBlockReason.dailyLimit;
  }
  if (!state.clockSynced ||
      blockedBy == 'CLOCK_UNSYNCED' ||
      state.alarms.contains('CLOCK_UNSYNCED')) {
    return RunBlockReason.clockUnsynced;
  }

  // SENSOR_INVALID only blocks automatic watering; manual runs are allowed.
  // COOLDOWN is not a hard block for an explicit manual run.
  return RunBlockReason.none;
}
