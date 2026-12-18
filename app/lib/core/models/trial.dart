import 'package:flutter/foundation.dart';

import 'json_utils.dart';

/// Trial summary returned by RPC `get_trial_summary` (doc 05 §8.5).
@immutable
class TrialSummary {
  const TrialSummary({
    required this.trial,
    required this.siteId,
    required this.deviceId,
    required this.arms,
    required this.days,
    required this.deltaLitres,
    required this.formula,
    required this.notes,
  });

  final TrialInfo trial;
  final String siteId;
  final String deviceId;
  final List<TrialArm> arms;
  final List<TrialDay> days;

  /// `sensor.estimated_litres - fixed.estimated_litres`; negative = sensor used less.
  final double? deltaLitres;
  final String formula;
  final List<String> notes;

  TrialArm? arm(String name) {
    for (final a in arms) {
      if (a.arm == name) return a;
    }
    return null;
  }

  TrialArm? get fixedArm => arm('fixed');
  TrialArm? get sensorArm => arm('sensor');

  /// True when any day in the trial is seeded/simulated history.
  bool get hasSeededHistory =>
      days.any((d) => d.fixedSource == 'seed' || d.sensorSource == 'seed');

  factory TrialSummary.fromJson(Map<String, dynamic> json) => TrialSummary(
    trial: TrialInfo.fromJson(asMap(json['trial'])),
    siteId: asString(json['site_id']),
    deviceId: asString(json['device_id']),
    arms: asList(json['arms'])
        .map((e) => TrialArm.fromJson(asMap(e)))
        .toList(growable: false),
    days: asList(json['days'])
        .map((e) => TrialDay.fromJson(asMap(e)))
        .toList(growable: false),
    deltaLitres: asDoubleOrNull(json['delta_litres']),
    formula: asString(json['formula']),
    notes: asList(json['notes']).map((e) => asString(e)).toList(),
  );

  Map<String, dynamic> toJson() => {
    'trial': trial.toJson(),
    'site_id': siteId,
    'device_id': deviceId,
    'arms': arms.map((e) => e.toJson()).toList(),
    'days': days.map((e) => e.toJson()).toList(),
    'delta_litres': deltaLitres,
    'formula': formula,
    'notes': notes,
  };
}

@immutable
class TrialInfo {
  const TrialInfo({
    required this.id,
    required this.name,
    required this.crop,
    required this.startDate,
    required this.endDate,
    required this.status,
    required this.isDemo,
  });

  final String id;
  final String name;
  final String? crop;
  final DateTime? startDate;
  final DateTime? endDate;

  /// `draft`, `running`, `completed`.
  final String status;
  final bool isDemo;

  factory TrialInfo.fromJson(Map<String, dynamic> json) => TrialInfo(
    id: asString(json['id']),
    name: asString(json['name']),
    crop: asStringOrNull(json['crop']),
    startDate: asDateOnlyOrNull(json['start_date']),
    endDate: asDateOnlyOrNull(json['end_date']),
    status: asString(json['status'], fallback: 'running'),
    isDemo: asBool(json['is_demo']),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'name': name,
    'crop': crop,
    'start_date': startDate == null ? null : dateOnly(startDate!),
    'end_date': endDate == null ? null : dateOnly(endDate!),
    'status': status,
    'is_demo': isDemo,
  };
}

@immutable
class TrialArm {
  const TrialArm({
    required this.arm,
    required this.zone,
    required this.flowLpm,
    required this.schedule,
    required this.thresholds,
    required this.runtimeS,
    required this.estimatedLitres,
    required this.historySeedS,
    required this.liveTodayS,
  });

  /// `fixed` or `sensor`.
  final String arm;
  final int zone;
  final double? flowLpm;

  /// Fixed arm schedule: `{"slots": ["06:00", ...], "duration_s": 15}`.
  final Map<String, dynamic>? schedule;

  /// Sensor arm thresholds: `{"on_below_pct": 35, "off_above_pct": 55}`.
  final Map<String, dynamic>? thresholds;
  final int runtimeS;
  final double? estimatedLitres;
  final int historySeedS;
  final int liveTodayS;

  bool get isFixed => arm == 'fixed';
  bool get isSensor => arm == 'sensor';

  List<String> get scheduleSlots =>
      asList(schedule?['slots']).map((e) => asString(e)).toList();
  int? get scheduleDurationS => asIntOrNull(schedule?['duration_s']);
  double? get onBelowPct => asDoubleOrNull(thresholds?['on_below_pct']);
  double? get offAbovePct => asDoubleOrNull(thresholds?['off_above_pct']);

  factory TrialArm.fromJson(Map<String, dynamic> json) => TrialArm(
    arm: asString(json['arm']),
    zone: asInt(json['zone']),
    flowLpm: asDoubleOrNull(json['flow_lpm']),
    schedule: json['schedule'] is Map ? asMap(json['schedule']) : null,
    thresholds: json['thresholds'] is Map ? asMap(json['thresholds']) : null,
    runtimeS: asInt(json['runtime_s']),
    estimatedLitres: asDoubleOrNull(json['estimated_litres']),
    historySeedS: asInt(json['history_seed_s']),
    liveTodayS: asInt(json['live_today_s']),
  );

  Map<String, dynamic> toJson() => {
    'arm': arm,
    'zone': zone,
    'flow_lpm': flowLpm,
    'schedule': schedule,
    'thresholds': thresholds,
    'runtime_s': runtimeS,
    'estimated_litres': estimatedLitres,
    'history_seed_s': historySeedS,
    'live_today_s': liveTodayS,
  };
}

@immutable
class TrialDay {
  const TrialDay({
    required this.day,
    required this.fixedRuntimeS,
    required this.sensorRuntimeS,
    required this.fixedLitres,
    required this.sensorLitres,
    required this.fixedSource,
    required this.sensorSource,
  });

  /// Local site date (`YYYY-MM-DD`).
  final String day;
  final int fixedRuntimeS;
  final int sensorRuntimeS;
  final double? fixedLitres;
  final double? sensorLitres;

  /// `seed`, `simulator` or `device`.
  final String fixedSource;
  final String sensorSource;

  bool get isTodaySeeded => fixedSource == 'seed' || sensorSource == 'seed';

  factory TrialDay.fromJson(Map<String, dynamic> json) => TrialDay(
    day: asString(json['day']),
    fixedRuntimeS: asInt(json['fixed_runtime_s']),
    sensorRuntimeS: asInt(json['sensor_runtime_s']),
    fixedLitres: asDoubleOrNull(json['fixed_litres']),
    sensorLitres: asDoubleOrNull(json['sensor_litres']),
    fixedSource: asString(json['fixed_source'], fallback: 'seed'),
    sensorSource: asString(json['sensor_source'], fallback: 'seed'),
  );

  Map<String, dynamic> toJson() => {
    'day': day,
    'fixed_runtime_s': fixedRuntimeS,
    'sensor_runtime_s': sensorRuntimeS,
    'fixed_litres': fixedLitres,
    'sensor_litres': sensorLitres,
    'fixed_source': fixedSource,
    'sensor_source': sensorSource,
  };
}
