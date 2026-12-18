import 'package:flutter/foundation.dart';

import 'alert.dart';
import 'command.dart';
import 'device.dart';
import 'device_state.dart';
import 'json_utils.dart';
import 'site.dart';
import 'trial.dart';
import 'water_test.dart';

/// Complete, cacheable view of one site (H0 has one active site).
///
/// Stored in SharedPreferences as JSON keyed by site id. This replaces the
/// Drift cache tables from doc 01 §12.4 for H0 (see handoff deviations).
@immutable
class SiteSnapshot {
  const SiteSnapshot({
    required this.context,
    required this.device,
    required this.config,
    required this.stateSnapshot,
    required this.alerts,
    required this.commands,
    required this.waterTests,
    required this.trialSummary,
    required this.flowLpmByZone,
    required this.savedAt,
  });

  final SiteContext context;
  final Device? device;
  final DeviceConfig? config;
  final DeviceStateSnapshot? stateSnapshot;
  final List<Alert> alerts;
  final List<Command> commands;
  final List<WaterTest> waterTests;
  final TrialSummary? trialSummary;
  final Map<int, double> flowLpmByZone;
  final DateTime savedAt;

  Site get site => context.site;
  SiteRole get role => context.role;
  DeviceState? get deviceState => stateSnapshot?.state;

  SiteSnapshot copyWith({
    SiteContext? context,
    Device? device,
    DeviceConfig? config,
    DeviceStateSnapshot? stateSnapshot,
    List<Alert>? alerts,
    List<Command>? commands,
    List<WaterTest>? waterTests,
    TrialSummary? trialSummary,
    Map<int, double>? flowLpmByZone,
    DateTime? savedAt,
  }) {
    return SiteSnapshot(
      context: context ?? this.context,
      device: device ?? this.device,
      config: config ?? this.config,
      stateSnapshot: stateSnapshot ?? this.stateSnapshot,
      alerts: alerts ?? this.alerts,
      commands: commands ?? this.commands,
      waterTests: waterTests ?? this.waterTests,
      trialSummary: trialSummary ?? this.trialSummary,
      flowLpmByZone: flowLpmByZone ?? this.flowLpmByZone,
      savedAt: savedAt ?? this.savedAt,
    );
  }

  factory SiteSnapshot.fromJson(Map<String, dynamic> json) {
    final flows = <int, double>{};
    final flowMap = asMap(json['flow_lpm_by_zone']);
    flowMap.forEach((key, value) {
      final zone = int.tryParse(key);
      final lpm = asDoubleOrNull(value);
      if (zone != null && lpm != null) flows[zone] = lpm;
    });
    final trialJson = json['trial_summary'];
    final stateJson = json['state_snapshot'];
    final deviceJson = json['device'];
    final configJson = json['config'];
    return SiteSnapshot(
      context: SiteContext.fromJson(asMap(json['context'])),
      device: deviceJson is Map ? Device.fromJson(asMap(deviceJson)) : null,
      config: configJson is Map
          ? DeviceConfig.fromJson(asMap(configJson))
          : null,
      stateSnapshot: stateJson is Map
          ? DeviceStateSnapshot.fromJson(asMap(stateJson))
          : null,
      alerts: asList(json['alerts'])
          .map((e) => Alert.fromJson(asMap(e)))
          .toList(growable: false),
      commands: asList(json['commands'])
          .map((e) => Command.fromJson(asMap(e)))
          .toList(growable: false),
      waterTests: asList(json['water_tests'])
          .map((e) => WaterTest.fromJson(asMap(e)))
          .toList(growable: false),
      trialSummary: trialJson is Map
          ? TrialSummary.fromJson(asMap(trialJson))
          : null,
      flowLpmByZone: flows,
      savedAt:
          asDateTimeOrNull(json['saved_at']) ??
          DateTime.fromMillisecondsSinceEpoch(0, isUtc: true),
    );
  }

  Map<String, dynamic> toJson() => {
    'context': context.toJson(),
    'device': device?.toJson(),
    'config': config?.toJson(),
    'state_snapshot': stateSnapshot?.toJson(),
    'alerts': alerts.map((e) => e.toJson()).toList(),
    'commands': commands.map((e) => e.toJson()).toList(),
    'water_tests': waterTests.map((e) => e.toJson()).toList(),
    'trial_summary': trialSummary?.toJson(),
    'flow_lpm_by_zone': {
      for (final entry in flowLpmByZone.entries)
        entry.key.toString(): entry.value,
    },
    'saved_at': isoOrNull(savedAt),
  };
}
