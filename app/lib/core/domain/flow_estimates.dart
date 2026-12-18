import 'dart:math' as math;

import 'package:flutter/foundation.dart';

import '../models/device_state.dart';

/// Water-use estimation (locked decision: pump runtime × measured flow rate).
///
/// `estimated_litres = runtime_s * flow_lpm / 60`, rounded to one decimal.
/// Always labelled "Estimated" / "అంచనా" / "अनुमानित" in the UI — it is not a
/// flow-meter measurement (doc 02 §10.9, doc 05 §8.5).
double roundToOneDecimal(num value) {
  final scaled = value * 10;
  final rounded = scaled >= 0 ? scaled.round() : -((-scaled).round());
  return rounded / 10;
}

/// Estimated litres for one runtime/flow pair. Returns null when flow is
/// unknown or non-positive (caller shows "Not calibrated").
double? estimateLitres(num runtimeS, num? flowLpm) {
  if (flowLpm == null || flowLpm <= 0) return null;
  if (runtimeS <= 0) return 0;
  return roundToOneDecimal(runtimeS * flowLpm / 60);
}

/// Site-level "water used today" summary derived from authoritative state
/// (`today_runtime_s`) and the latest per-zone flow calibrations.
@immutable
class WaterTodaySummary {
  const WaterTodaySummary({
    required this.totalRuntimeS,
    required this.estimatedLitres,
    required this.hasFlowCalibration,
    required this.hasUncalibratedRuntime,
    required this.calibratedZoneCount,
  });

  /// Sum of `today_runtime_s` across irrigation zones 1–4.
  final int totalRuntimeS;

  /// Estimated litres summed over zones with a flow calibration, rounded to
  /// one decimal. Null when no zone has a flow calibration.
  final double? estimatedLitres;

  /// True if at least one zone has a positive flow calibration.
  final bool hasFlowCalibration;

  /// True if a zone without a flow calibration ran today, so the litres
  /// figure excludes some runtime (shown with the method note).
  final bool hasUncalibratedRuntime;
  final int calibratedZoneCount;
}

WaterTodaySummary computeWaterToday(
  DeviceState? state,
  Map<int, double> flowLpmByZone,
) {
  if (state == null) {
    return const WaterTodaySummary(
      totalRuntimeS: 0,
      estimatedLitres: null,
      hasFlowCalibration: false,
      hasUncalibratedRuntime: false,
      calibratedZoneCount: 0,
    );
  }
  var totalRuntimeS = 0.0;
  var rawLitres = 0.0;
  var calibratedZones = 0;
  var uncalibratedRuntime = false;
  for (final zone in state.actuators.irrigation) {
    final runtime = zone.todayRuntimeS;
    totalRuntimeS += runtime;
    final flow = flowLpmByZone[zone.zone];
    if (flow != null && flow > 0) {
      calibratedZones++;
      rawLitres += runtime * flow / 60;
    } else if (runtime > 0) {
      uncalibratedRuntime = true;
    }
  }
  return WaterTodaySummary(
    totalRuntimeS: totalRuntimeS.round(),
    estimatedLitres: calibratedZones > 0 ? roundToOneDecimal(rawLitres) : null,
    hasFlowCalibration: calibratedZones > 0,
    hasUncalibratedRuntime: uncalibratedRuntime,
    calibratedZoneCount: calibratedZones,
  );
}

/// Estimated litres for one zone today, or null when flow is not calibrated.
double? zoneLitresToday(IrrigationActuator actuator, double? flowLpm) =>
    estimateLitres(actuator.todayRuntimeS, flowLpm);

/// Trial delta wording helper: absolute difference in litres, one decimal.
double absDeltaLitres(double deltaLitres) =>
    roundToOneDecimal(deltaLitres.abs());

/// True when the delta is effectively zero at one-decimal precision.
bool isNegligibleDelta(double? deltaLitres) =>
    deltaLitres == null || deltaLitres.abs() < 0.05;

/// Formats a double to one decimal place without intl (used in pure tests).
String oneDecimal(num value) {
  final r = roundToOneDecimal(value);
  return r.toStringAsFixed(1);
}

/// Convenience for computing sensor-arm delta when only raw runtimes/flows
/// are known (mirrors the backend RPC: sensor - fixed).
double? computeDeltaLitres({
  required int fixedRuntimeS,
  required double? fixedFlowLpm,
  required int sensorRuntimeS,
  required double? sensorFlowLpm,
}) {
  final fixed = estimateLitres(fixedRuntimeS, fixedFlowLpm);
  final sensor = estimateLitres(sensorRuntimeS, sensorFlowLpm);
  if (fixed == null || sensor == null) return null;
  return roundToOneDecimal(sensor - fixed);
}

/// Kept for formula display in tests: maximum of two values, safe for zero.
double maxDouble(double a, double b) => math.max(a, b);
