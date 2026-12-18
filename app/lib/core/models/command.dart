import 'package:flutter/foundation.dart';

import 'json_utils.dart';

enum CommandStatus {
  pending,
  sent,
  accepted,
  completed,
  rejected,
  failed,
  expired,
  unknown;

  static CommandStatus fromWire(String? value) {
    switch (value) {
      case 'pending':
        return CommandStatus.pending;
      case 'sent':
        return CommandStatus.sent;
      case 'accepted':
        return CommandStatus.accepted;
      case 'completed':
        return CommandStatus.completed;
      case 'rejected':
        return CommandStatus.rejected;
      case 'failed':
        return CommandStatus.failed;
      case 'expired':
        return CommandStatus.expired;
      default:
        return CommandStatus.unknown;
    }
  }

  String get wire => name;

  bool get isTerminal =>
      this == CommandStatus.completed ||
      this == CommandStatus.rejected ||
      this == CommandStatus.failed ||
      this == CommandStatus.expired;

  bool get isInFlight =>
      this == CommandStatus.pending ||
      this == CommandStatus.sent ||
      this == CommandStatus.accepted;
}

/// Row from `commands` (doc 05 §7/§8.2).
@immutable
class Command {
  const Command({
    required this.id,
    required this.siteId,
    required this.deviceId,
    required this.type,
    required this.target,
    required this.params,
    required this.status,
    required this.reasonCode,
    required this.issuedBy,
    required this.issuedAt,
    required this.expiresAt,
    required this.sentAt,
    required this.ackedAt,
    required this.completedAt,
  });

  final String id;
  final String siteId;
  final String deviceId;

  /// `run_actuator`, `stop_actuator`, `stop_irrigation`, `set_mode`, ...
  final String type;
  final String? target;
  final Map<String, dynamic> params;
  final CommandStatus status;
  final String? reasonCode;
  final String? issuedBy;
  final DateTime? issuedAt;
  final DateTime? expiresAt;
  final DateTime? sentAt;
  final DateTime? ackedAt;
  final DateTime? completedAt;

  int? get durationS => asIntOrNull(params['duration_s']);
  String? get modeParam => asStringOrNull(params['mode']);

  /// Busy key: target if present, otherwise the command type
  /// (e.g. `irrigation.zone.1`, `mode`).
  String get busyKey {
    if (type == 'set_mode') return 'mode';
    if (type == 'stop_irrigation') return 'irrigation.all';
    return target ?? type;
  }

  factory Command.fromJson(Map<String, dynamic> json) => Command(
    id: asString(json['id']),
    siteId: asString(json['site_id']),
    deviceId: asString(json['device_id']),
    type: asString(json['type']),
    target: asStringOrNull(json['target']),
    params: asMap(json['params']),
    status: CommandStatus.fromWire(asStringOrNull(json['status'])),
    reasonCode: asStringOrNull(json['reason_code']),
    issuedBy: asStringOrNull(json['issued_by']),
    issuedAt: asDateTimeOrNull(json['issued_at']),
    expiresAt: asDateTimeOrNull(json['expires_at']),
    sentAt: asDateTimeOrNull(json['sent_at']),
    ackedAt: asDateTimeOrNull(json['acked_at']),
    completedAt: asDateTimeOrNull(json['completed_at']),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'site_id': siteId,
    'device_id': deviceId,
    'type': type,
    'target': target,
    'params': params,
    'status': status.wire,
    'reason_code': reasonCode,
    'issued_by': issuedBy,
    'issued_at': isoOrNull(issuedAt),
    'expires_at': isoOrNull(expiresAt),
    'sent_at': isoOrNull(sentAt),
    'acked_at': isoOrNull(ackedAt),
    'completed_at': isoOrNull(completedAt),
  };
}
