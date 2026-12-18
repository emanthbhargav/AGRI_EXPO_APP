import 'package:flutter/foundation.dart';

import 'alert.dart';
import 'json_utils.dart';

/// H0 default water-quality targets (doc 05 §8.5 `log_water_test`).
abstract final class WaterQualityDefaults {
  static const double phMin = 6.5;
  static const double phMax = 8.5;
  static const double ammoniaMaxPpm = 0.25;
  static const double nitriteMaxPpm = 0.25;
}

enum ParameterStatus {
  inRange,
  below,
  above;

  bool get isOutOfRange => this != ParameterStatus.inRange;
}

/// Assessment of one logged test against the H0 thresholds.
@immutable
class WaterTestAssessment {
  const WaterTestAssessment({
    required this.ph,
    required this.ammonia,
    required this.nitrite,
  });

  final ParameterStatus ph;
  final ParameterStatus ammonia;
  final ParameterStatus nitrite;

  bool get anyOutOfRange =>
      ph.isOutOfRange || ammonia.isOutOfRange || nitrite.isOutOfRange;

  factory WaterTestAssessment.of(WaterTest test) {
    final phStatus = test.ph < WaterQualityDefaults.phMin
        ? ParameterStatus.below
        : test.ph > WaterQualityDefaults.phMax
        ? ParameterStatus.above
        : ParameterStatus.inRange;
    final ammoniaStatus = test.ammoniaPpm > WaterQualityDefaults.ammoniaMaxPpm
        ? ParameterStatus.above
        : ParameterStatus.inRange;
    final nitriteStatus = test.nitritePpm > WaterQualityDefaults.nitriteMaxPpm
        ? ParameterStatus.above
        : ParameterStatus.inRange;
    return WaterTestAssessment(
      ph: phStatus,
      ammonia: ammoniaStatus,
      nitrite: nitriteStatus,
    );
  }
}

/// Row from `water_tests` (doc 05 §8.2).
@immutable
class WaterTest {
  const WaterTest({
    required this.id,
    required this.siteId,
    required this.testedAt,
    required this.ph,
    required this.ammoniaPpm,
    required this.nitritePpm,
    required this.tempC,
    required this.notes,
    required this.isDemo,
    required this.createdBy,
    required this.createdAt,
  });

  final String id;
  final String siteId;
  final DateTime testedAt;
  final double ph;
  final double ammoniaPpm;
  final double nitritePpm;
  final double? tempC;
  final String? notes;

  /// True for seeded demo rows; shown as "Demo — seeded".
  final bool isDemo;
  final String? createdBy;
  final DateTime? createdAt;

  WaterTestAssessment get assessment => WaterTestAssessment.of(this);

  factory WaterTest.fromJson(Map<String, dynamic> json) {
    final testedAt =
        asDateTimeOrNull(json['tested_at']) ??
        asDateTimeOrNull(json['created_at']) ??
        DateTime.fromMillisecondsSinceEpoch(0, isUtc: true);
    return WaterTest(
      id: asString(json['id']),
      siteId: asString(json['site_id']),
      testedAt: testedAt,
      ph: asDouble(json['ph']),
      ammoniaPpm: asDouble(json['ammonia_ppm']),
      nitritePpm: asDouble(json['nitrite_ppm']),
      tempC: asDoubleOrNull(json['temp_c']),
      notes: asStringOrNull(json['notes']),
      isDemo: asBool(json['is_demo']),
      createdBy: asStringOrNull(json['created_by']),
      createdAt: asDateTimeOrNull(json['created_at']),
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'site_id': siteId,
    'tested_at': isoOrNull(testedAt),
    'ph': ph,
    'ammonia_ppm': ammoniaPpm,
    'nitrite_ppm': nitritePpm,
    'temp_c': tempC,
    'notes': notes,
    'is_demo': isDemo,
    'created_by': createdBy,
    'created_at': isoOrNull(createdAt),
  };
}

/// Input for the `log_water_test` RPC.
@immutable
class WaterTestInput {
  const WaterTestInput({
    required this.testedAt,
    required this.ph,
    required this.ammoniaPpm,
    required this.nitritePpm,
    this.tempC,
    this.notes,
  });

  final DateTime testedAt;
  final double ph;
  final double ammoniaPpm;
  final double nitritePpm;
  final double? tempC;
  final String? notes;
}

/// Result of `log_water_test`: the inserted test + any alerts it raised.
@immutable
class WaterTestResult {
  const WaterTestResult({required this.test, required this.alerts});

  final WaterTest test;
  final List<Alert> alerts;
}

/// Latest flow calibration per zone (`flow_calibrations`), L/min.
@immutable
class FlowCalibration {
  const FlowCalibration({
    required this.zone,
    required this.lPerMin,
    required this.measuredAt,
    required this.isDemo,
  });

  final int zone;
  final double lPerMin;
  final DateTime? measuredAt;
  final bool isDemo;

  factory FlowCalibration.fromJson(Map<String, dynamic> json) =>
      FlowCalibration(
        zone: asInt(json['zone']),
        lPerMin: asDouble(json['l_per_min']),
        measuredAt: asDateTimeOrNull(json['measured_at']),
        isDemo: asBool(json['is_demo']),
      );
}
