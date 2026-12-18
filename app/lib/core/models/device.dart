import 'package:flutter/foundation.dart';

import 'json_utils.dart';

/// Device row from `devices` (doc 05 §8.2).
@immutable
class Device {
  const Device({
    required this.id,
    required this.siteId,
    required this.name,
    required this.hardwareRev,
    required this.source,
    required this.online,
    required this.lastSeenAt,
    required this.firmwareVersion,
    required this.configAppliedVersion,
    required this.configAppliedHash,
  });

  final String id;
  final String siteId;
  final String name;
  final String hardwareRev;

  /// `device` or `simulator`.
  final String source;
  final bool online;
  final DateTime? lastSeenAt;
  final String? firmwareVersion;
  final int? configAppliedVersion;
  final String? configAppliedHash;

  bool get isSimulator => source == 'simulator';

  factory Device.fromJson(Map<String, dynamic> json) => Device(
    id: asString(json['id']),
    siteId: asString(json['site_id']),
    name: asString(json['name'], fallback: 'Controller'),
    hardwareRev: asString(json['hardware_rev'], fallback: 'B'),
    source: asString(json['source'], fallback: 'simulator'),
    online: asBool(json['online']),
    lastSeenAt: asDateTimeOrNull(json['last_seen_at']),
    firmwareVersion: asStringOrNull(json['firmware_version']),
    configAppliedVersion: asIntOrNull(json['config_applied_version']),
    configAppliedHash: asStringOrNull(json['config_applied_hash']),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'site_id': siteId,
    'name': name,
    'hardware_rev': hardwareRev,
    'source': source,
    'online': online,
    'last_seen_at': isoOrNull(lastSeenAt),
    'firmware_version': firmwareVersion,
    'config_applied_version': configAppliedVersion,
    'config_applied_hash': configAppliedHash,
  };
}

/// Per-zone rule values from `device_configs.config.irrigation.zones[]`.
@immutable
class ZoneConfig {
  const ZoneConfig({
    required this.zone,
    required this.enabled,
    required this.onBelowPct,
    required this.offAbovePct,
    required this.maxRunS,
    required this.cooldownS,
    required this.maxRuntimePerDayS,
    required this.dryRaw,
    required this.wetRaw,
  });

  final int zone;
  final bool enabled;
  final double onBelowPct;
  final double offAbovePct;
  final int maxRunS;
  final int cooldownS;
  final int maxRuntimePerDayS;
  final int dryRaw;
  final int wetRaw;

  /// H0 default from doc 05 §6.1, used only when a config field is missing.
  factory ZoneConfig.defaults(int zone) => ZoneConfig(
    zone: zone,
    enabled: true,
    onBelowPct: 35,
    offAbovePct: 55,
    maxRunS: 8,
    cooldownS: 300,
    maxRuntimePerDayS: 360,
    dryRaw: 3000,
    wetRaw: 1400,
  );

  factory ZoneConfig.fromJson(Map<String, dynamic> json, int index) {
    final d = ZoneConfig.defaults(index);
    final cal = asMap(json['calibration']);
    return ZoneConfig(
      zone: asInt(json['zone'], fallback: index),
      enabled: asBool(json['enabled'], fallback: d.enabled),
      onBelowPct: asDouble(json['on_below_pct'], fallback: d.onBelowPct),
      offAbovePct: asDouble(json['off_above_pct'], fallback: d.offAbovePct),
      maxRunS: asInt(json['max_run_s'], fallback: d.maxRunS),
      cooldownS: asInt(json['cooldown_s'], fallback: d.cooldownS),
      maxRuntimePerDayS: asInt(
        json['max_runtime_per_day_s'],
        fallback: d.maxRuntimePerDayS,
      ),
      dryRaw: asInt(cal['dry_raw'], fallback: d.dryRaw),
      wetRaw: asInt(cal['wet_raw'], fallback: d.wetRaw),
    );
  }
}

@immutable
class MistConfig {
  const MistConfig({
    required this.enabled,
    required this.onBelowRh,
    required this.offAboveRh,
    required this.maxRunS,
    required this.cooldownS,
    required this.maxRuntimePerDayS,
    required this.manualMaxS,
  });

  final bool enabled;
  final double onBelowRh;
  final double offAboveRh;
  final int maxRunS;
  final int cooldownS;
  final int maxRuntimePerDayS;
  final int manualMaxS;

  factory MistConfig.fromJson(Map<String, dynamic> json) => MistConfig(
    enabled: asBool(json['enabled'], fallback: true),
    onBelowRh: asDouble(json['on_below_rh'], fallback: 55),
    offAboveRh: asDouble(json['off_above_rh'], fallback: 65),
    maxRunS: asInt(json['max_run_s'], fallback: 30),
    cooldownS: asInt(json['cooldown_s'], fallback: 60),
    maxRuntimePerDayS: asInt(json['max_runtime_per_day_s'], fallback: 1200),
    manualMaxS: asInt(json['manual_max_s'], fallback: 30),
  );
}

@immutable
class AquaponicsConfig {
  const AquaponicsConfig({
    required this.returnPumpMode,
    required this.aeratorPauseMaxS,
    required this.returnPumpPauseMaxS,
  });

  final String returnPumpMode;
  final int aeratorPauseMaxS;
  final int returnPumpPauseMaxS;

  factory AquaponicsConfig.fromJson(Map<String, dynamic> json) =>
      AquaponicsConfig(
        returnPumpMode: asString(json['return_pump_mode'], fallback: 'on'),
        aeratorPauseMaxS: asInt(json['aerator_pause_max_s'], fallback: 600),
        returnPumpPauseMaxS: asInt(
          json['return_pump_pause_max_s'],
          fallback: 600,
        ),
      );
}

@immutable
class TankTempConfig {
  const TankTempConfig({
    required this.minC,
    required this.maxC,
    required this.offsetC,
  });

  final double minC;
  final double maxC;
  final double offsetC;

  factory TankTempConfig.fromJson(Map<String, dynamic> json) => TankTempConfig(
    minC: asDouble(json['min_c'], fallback: 22),
    maxC: asDouble(json['max_c'], fallback: 30),
    offsetC: asDouble(json['offset_c'], fallback: 0),
  );
}

@immutable
class SamplingConfig {
  const SamplingConfig({
    required this.sensorMs,
    required this.tempMs,
    required this.statePublishS,
    required this.stateRetainS,
  });

  final int sensorMs;
  final int tempMs;
  final int statePublishS;
  final int stateRetainS;

  factory SamplingConfig.fromJson(Map<String, dynamic> json) => SamplingConfig(
    sensorMs: asInt(json['sensor_ms'], fallback: 2000),
    tempMs: asInt(json['temp_ms'], fallback: 5000),
    statePublishS: asInt(json['state_publish_s'], fallback: 5),
    stateRetainS: asInt(json['state_retain_s'], fallback: 30),
  );
}

@immutable
class SafetyConfig {
  const SafetyConfig({
    required this.commandTtlS,
    required this.floatDebounceMs,
    required this.estopDebounceMs,
  });

  final int commandTtlS;
  final int floatDebounceMs;
  final int estopDebounceMs;

  factory SafetyConfig.fromJson(Map<String, dynamic> json) => SafetyConfig(
    commandTtlS: asInt(json['command_ttl_s'], fallback: 30),
    floatDebounceMs: asInt(json['float_debounce_ms'], fallback: 3000),
    estopDebounceMs: asInt(json['estop_debounce_ms'], fallback: 200),
  );
}

/// Desired device configuration (`device_configs` row + typed views).
///
/// [raw] is the frozen `config` jsonb from doc 05 §6. Typed getters fall back
/// to H0 defaults when a field is missing so read-only screens never crash;
/// values shown are always the desired config, and device info shows the
/// separately applied `config_applied_version/hash` from the device row.
@immutable
class DeviceConfig {
  const DeviceConfig({
    required this.deviceId,
    required this.siteId,
    required this.configVersion,
    required this.configHash,
    required this.raw,
  });

  final String deviceId;
  final String siteId;
  final int configVersion;
  final String configHash;
  final Map<String, dynamic> raw;

  factory DeviceConfig.fromJson(Map<String, dynamic> row) {
    final rawOuter = row['config'];
    final raw = rawOuter is Map
        ? asMap(rawOuter)
        : (row.containsKey('irrigation') || row.containsKey('schema'))
        ? row
        : const <String, dynamic>{};
    return DeviceConfig(
      deviceId: asString(row['device_id']),
      siteId: asString(row['site_id']),
      configVersion: asInt(
        row['config_version'],
        fallback: asInt(raw['config_version'], fallback: 1),
      ),
      configHash: asString(
        row['config_hash'],
        fallback: asString(raw['config_hash']),
      ),
      raw: raw,
    );
  }

  Map<String, dynamic> toJson() => {
    'device_id': deviceId,
    'site_id': siteId,
    'config_version': configVersion,
    'config_hash': configHash,
    'config': raw,
  };

  int get schema => asInt(raw['schema'], fallback: 1);
  String get timezone =>
      asString(asMap(raw['site'])['timezone'], fallback: 'Asia/Kolkata');
  String get livestockMode =>
      asString(asMap(raw['site'])['livestock_mode'], fallback: 'model');

  Map<String, dynamic> get _irrigation => asMap(raw['irrigation']);
  int get manualMaxS => asInt(_irrigation['manual_max_s'], fallback: 60);

  List<ZoneConfig> get zones {
    final list = asList(_irrigation['zones']);
    final parsed = <int, ZoneConfig>{};
    for (var i = 0; i < list.length; i++) {
      final z = ZoneConfig.fromJson(asMap(list[i]), i + 1);
      if (z.zone >= 1 && z.zone <= 4) parsed[z.zone] = z;
    }
    return [for (var i = 1; i <= 4; i++) parsed[i] ?? ZoneConfig.defaults(i)];
  }

  ZoneConfig zone(int zone) {
    final all = zones;
    if (zone >= 1 && zone <= all.length) return all[zone - 1];
    return ZoneConfig.defaults(zone);
  }

  MistConfig get mist => MistConfig.fromJson(asMap(raw['mist']));
  AquaponicsConfig get aquaponics =>
      AquaponicsConfig.fromJson(asMap(raw['aquaponics']));
  TankTempConfig get tankTemp =>
      TankTempConfig.fromJson(asMap(raw['tank_temp']));
  SamplingConfig get sampling =>
      SamplingConfig.fromJson(asMap(raw['sampling']));
  SafetyConfig get safety => SafetyConfig.fromJson(asMap(raw['safety']));
  bool get driverActiveHigh =>
      asBool(asMap(raw['driver'])['active_high'], fallback: true);
}
