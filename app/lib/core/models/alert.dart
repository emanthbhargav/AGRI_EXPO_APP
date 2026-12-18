import 'package:flutter/foundation.dart';

import 'json_utils.dart';

enum AlertSeverity {
  critical,
  warning,
  info,
  unknown;

  static AlertSeverity fromWire(String? value) {
    switch (value) {
      case 'critical':
        return AlertSeverity.critical;
      case 'warning':
        return AlertSeverity.warning;
      case 'info':
        return AlertSeverity.info;
      default:
        return AlertSeverity.unknown;
    }
  }

  String get wire => name;
}

enum AlertStatus {
  open,
  acknowledged,
  resolved,
  unknown;

  static AlertStatus fromWire(String? value) {
    switch (value) {
      case 'open':
        return AlertStatus.open;
      case 'acknowledged':
        return AlertStatus.acknowledged;
      case 'resolved':
        return AlertStatus.resolved;
      default:
        return AlertStatus.unknown;
    }
  }

  String get wire => name;

  /// Open or acknowledged: condition not yet cleared.
  bool get isActive =>
      this == AlertStatus.open || this == AlertStatus.acknowledged;
}

/// Row from `alerts` (doc 05 §8.2, catalog §11).
@immutable
class Alert {
  const Alert({
    required this.id,
    required this.siteId,
    required this.deviceId,
    required this.code,
    required this.severity,
    required this.status,
    required this.source,
    required this.dedupeKey,
    required this.openedAt,
    required this.lastSeenAt,
    required this.acknowledgedAt,
    required this.acknowledgedBy,
    required this.resolvedAt,
    required this.resolutionNote,
    required this.context,
  });

  final String id;
  final String siteId;
  final String? deviceId;
  final String code;
  final AlertSeverity severity;
  final AlertStatus status;

  /// `device`, `simulator`, `worker` or `rpc`.
  final String source;
  final String dedupeKey;
  final DateTime? openedAt;
  final DateTime? lastSeenAt;
  final DateTime? acknowledgedAt;
  final String? acknowledgedBy;
  final DateTime? resolvedAt;
  final String? resolutionNote;
  final Map<String, dynamic> context;

  bool get isActive => status.isActive;
  bool get isResolved => status == AlertStatus.resolved;
  bool get isCritical => severity == AlertSeverity.critical;
  bool get isWarning => severity == AlertSeverity.warning;

  bool get isWaterQualityAlert =>
      code == 'WATER_PH_OUT_OF_RANGE' ||
      code == 'WATER_AMMONIA_OUT_OF_RANGE' ||
      code == 'WATER_NITRITE_OUT_OF_RANGE';

  String? get testId => asStringOrNull(context['test_id']);

  /// Zone numbers referenced by the alert context (for `SOIL_SENSOR_FAULT`).
  List<int> get contextZones {
    final zones = <int>{};
    final list = asList(context['zones']);
    for (final z in list) {
      final i = asIntOrNull(z);
      if (i != null) zones.add(i);
    }
    final single = asIntOrNull(context['zone']);
    if (single != null) zones.add(single);
    final sorted = zones.toList()..sort();
    return sorted;
  }

  double? contextDouble(String key) => asDoubleOrNull(context[key]);
  int? contextInt(String key) => asIntOrNull(context[key]);
  String? contextString(String key) => asStringOrNull(context[key]);

  factory Alert.fromJson(Map<String, dynamic> json) => Alert(
    id: asString(json['id']),
    siteId: asString(json['site_id']),
    deviceId: asStringOrNull(json['device_id']),
    code: asString(json['code']),
    severity: AlertSeverity.fromWire(asStringOrNull(json['severity'])),
    status: AlertStatus.fromWire(asStringOrNull(json['status'])),
    source: asString(json['source'], fallback: 'worker'),
    dedupeKey: asString(json['dedupe_key']),
    openedAt: asDateTimeOrNull(json['opened_at']),
    lastSeenAt: asDateTimeOrNull(json['last_seen_at']),
    acknowledgedAt: asDateTimeOrNull(json['acknowledged_at']),
    acknowledgedBy: asStringOrNull(json['acknowledged_by']),
    resolvedAt: asDateTimeOrNull(json['resolved_at']),
    resolutionNote: asStringOrNull(json['resolution_note']),
    context: asMap(json['context']),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'site_id': siteId,
    'device_id': deviceId,
    'code': code,
    'severity': severity.wire,
    'status': status.wire,
    'source': source,
    'dedupe_key': dedupeKey,
    'opened_at': isoOrNull(openedAt),
    'last_seen_at': isoOrNull(lastSeenAt),
    'acknowledged_at': isoOrNull(acknowledgedAt),
    'acknowledged_by': acknowledgedBy,
    'resolved_at': isoOrNull(resolvedAt),
    'resolution_note': resolutionNote,
    'context': context,
  };
}
