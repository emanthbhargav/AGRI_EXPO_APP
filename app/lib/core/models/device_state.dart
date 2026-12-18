import 'package:flutter/foundation.dart';

import 'json_utils.dart';

/// Device mode from `state.mode`.
enum DeviceMode {
  auto,
  manual,
  maintenance,
  unknown;

  static DeviceMode fromWire(String? value) {
    switch (value) {
      case 'AUTO':
        return DeviceMode.auto;
      case 'MANUAL':
        return DeviceMode.manual;
      case 'MAINTENANCE':
        return DeviceMode.maintenance;
      default:
        return DeviceMode.unknown;
    }
  }

  String get wire {
    switch (this) {
      case DeviceMode.auto:
        return 'AUTO';
      case DeviceMode.manual:
        return 'MANUAL';
      case DeviceMode.maintenance:
        return 'MAINTENANCE';
      case DeviceMode.unknown:
        return 'UNKNOWN';
    }
  }
}

@immutable
class SoilReading {
  const SoilReading({
    required this.zone,
    required this.raw,
    required this.pct,
    required this.valid,
  });

  final int zone;
  final int raw;
  final double pct;
  final bool valid;

  factory SoilReading.fromJson(Map<String, dynamic> json, int defaultZone) =>
      SoilReading(
        zone: asInt(json['zone'], fallback: defaultZone),
        raw: asInt(json['raw']),
        pct: asDouble(json['pct']).clamp(0, 100).toDouble(),
        valid: asBool(json['valid']),
      );

  Map<String, dynamic> toJson() => {
    'zone': zone,
    'raw': raw,
    'pct': valid ? pct : 0,
    'valid': valid,
  };
}

@immutable
class AirReading {
  const AirReading({this.tempC, this.rhPct, required this.valid});

  final double? tempC;
  final double? rhPct;
  final bool valid;

  factory AirReading.fromJson(Map<String, dynamic> json) => AirReading(
    tempC: asDoubleOrNull(json['temp_c']),
    rhPct: asDoubleOrNull(json['rh_pct']),
    valid: asBool(json['valid']),
  );

  Map<String, dynamic> toJson() => {
    'temp_c': valid ? tempC : null,
    'rh_pct': valid ? rhPct : null,
    'valid': valid,
  };
}

@immutable
class TankWaterReading {
  const TankWaterReading({this.tempC, required this.valid});

  final double? tempC;
  final bool valid;

  factory TankWaterReading.fromJson(Map<String, dynamic> json) =>
      TankWaterReading(
        tempC: asDoubleOrNull(json['temp_c']),
        valid: asBool(json['valid']),
      );

  Map<String, dynamic> toJson() => {
    'temp_c': valid ? tempC : null,
    'valid': valid,
  };
}

/// Rain tank float: `low == true` means LOW_WATER (also true on an open wire).
@immutable
class RainTankReading {
  const RainTankReading({required this.low, required this.valid});

  final bool low;
  final bool valid;

  factory RainTankReading.fromJson(Map<String, dynamic> json) =>
      RainTankReading(
        low: asBool(json['low']),
        valid: asBool(json['valid'], fallback: true),
      );

  Map<String, dynamic> toJson() => {'low': low, 'valid': valid};
}

@immutable
class SumpReading {
  const SumpReading({required this.low, required this.valid});

  final bool low;
  final bool valid;

  factory SumpReading.fromJson(Map<String, dynamic> json) => SumpReading(
    low: asBool(json['low']),
    valid: asBool(json['valid'], fallback: true),
  );

  Map<String, dynamic> toJson() => {'low': low, 'valid': valid};
}

@immutable
class EstopReading {
  const EstopReading({required this.engaged, required this.valid});

  final bool engaged;
  final bool valid;

  factory EstopReading.fromJson(Map<String, dynamic> json) => EstopReading(
    engaged: asBool(json['engaged']),
    valid: asBool(json['valid'], fallback: true),
  );

  Map<String, dynamic> toJson() => {'engaged': engaged, 'valid': valid};
}

@immutable
class IrReading {
  const IrReading({
    required this.zone,
    required this.detected,
    required this.valid,
  });

  final int zone;
  final bool detected;
  final bool valid;

  factory IrReading.fromJson(Map<String, dynamic> json, int defaultZone) =>
      IrReading(
        zone: asInt(json['zone'], fallback: defaultZone),
        detected: asBool(json['detected']),
        valid: asBool(json['valid']),
      );

  Map<String, dynamic> toJson() => {
    'zone': zone,
    'detected': detected,
    'valid': valid,
  };
}

@immutable
class Sensors {
  const Sensors({
    required this.soil,
    required this.air,
    required this.tankWater,
    required this.rainTank,
    required this.sump,
    required this.estop,
    required this.ir,
  });

  final List<SoilReading> soil;
  final AirReading air;
  final TankWaterReading tankWater;
  final RainTankReading rainTank;
  final SumpReading sump;
  final EstopReading estop;
  final List<IrReading> ir;

  static const Sensors empty = Sensors(
    soil: [
      SoilReading(zone: 1, raw: 0, pct: 0, valid: false),
      SoilReading(zone: 2, raw: 0, pct: 0, valid: false),
      SoilReading(zone: 3, raw: 0, pct: 0, valid: false),
      SoilReading(zone: 4, raw: 0, pct: 0, valid: false),
    ],
    air: AirReading(valid: false),
    tankWater: TankWaterReading(valid: false),
    rainTank: RainTankReading(low: false, valid: false),
    sump: SumpReading(low: false, valid: false),
    estop: EstopReading(engaged: false, valid: false),
    ir: [
      IrReading(zone: 1, detected: false, valid: false),
      IrReading(zone: 2, detected: false, valid: false),
      IrReading(zone: 3, detected: false, valid: false),
      IrReading(zone: 4, detected: false, valid: false),
    ],
  );

  factory Sensors.fromJson(Map<String, dynamic> json) {
    final soilList = asList(json['soil']);
    final soilByZone = <int, SoilReading>{};
    for (var i = 0; i < soilList.length; i++) {
      final r = SoilReading.fromJson(asMap(soilList[i]), i + 1);
      if (r.zone >= 1 && r.zone <= 4) soilByZone[r.zone] = r;
    }
    final irList = asList(json['ir']);
    final irByZone = <int, IrReading>{};
    for (var i = 0; i < irList.length; i++) {
      final r = IrReading.fromJson(asMap(irList[i]), i + 1);
      if (r.zone >= 1 && r.zone <= 4) irByZone[r.zone] = r;
    }
    final airJson = asMap(json['air']);
    final tankJson = asMap(json['tank_water']);
    final rainJson = asMap(json['rain_tank']);
    final sumpJson = asMap(json['sump']);
    final estopJson = asMap(json['estop']);
    return Sensors(
      soil: [
        for (var z = 1; z <= 4; z++)
          soilByZone[z] ?? SoilReading(zone: z, raw: 0, pct: 0, valid: false),
      ],
      air: airJson.isEmpty
          ? const AirReading(valid: false)
          : AirReading.fromJson(airJson),
      tankWater: tankJson.isEmpty
          ? const TankWaterReading(valid: false)
          : TankWaterReading.fromJson(tankJson),
      rainTank: rainJson.isEmpty
          ? const RainTankReading(low: false, valid: false)
          : RainTankReading.fromJson(rainJson),
      sump: sumpJson.isEmpty
          ? const SumpReading(low: false, valid: false)
          : SumpReading.fromJson(sumpJson),
      estop: estopJson.isEmpty
          ? const EstopReading(engaged: false, valid: false)
          : EstopReading.fromJson(estopJson),
      ir: [
        for (var z = 1; z <= 4; z++)
          irByZone[z] ?? IrReading(zone: z, detected: false, valid: false),
      ],
    );
  }

  SoilReading soilFor(int zone) {
    if (zone >= 1 && zone <= soil.length) return soil[zone - 1];
    return SoilReading(zone: zone, raw: 0, pct: 0, valid: false);
  }

  IrReading irFor(int zone) {
    if (zone >= 1 && zone <= ir.length) return ir[zone - 1];
    return IrReading(zone: zone, detected: false, valid: false);
  }

  Map<String, dynamic> toJson() => {
    'soil': soil.map((e) => e.toJson()).toList(),
    'air': air.toJson(),
    'tank_water': tankWater.toJson(),
    'rain_tank': rainTank.toJson(),
    'sump': sump.toJson(),
    'estop': estop.toJson(),
    'ir': ir.map((e) => e.toJson()).toList(),
  };
}

/// Shared actuator fields.
@immutable
class ActuatorBase {
  const ActuatorBase({
    required this.on,
    required this.source,
    required this.remainingS,
    required this.blockedBy,
  });

  final bool on;

  /// `off`, `auto`, `manual`, `maintenance`.
  final String source;
  final int remainingS;

  /// Highest-priority block code (doc 05 §4.2/4.3), or null.
  final String? blockedBy;

  bool get isBlocked => blockedBy != null;

  Map<String, dynamic> actuatorJson() => {
    'on': on,
    'source': source,
    'remaining_s': remainingS,
    'blocked_by': blockedBy,
  };
}

@immutable
class IrrigationActuator extends ActuatorBase {
  const IrrigationActuator({
    required this.zone,
    required super.on,
    required super.source,
    required super.remainingS,
    required this.todayRuntimeS,
    required super.blockedBy,
  });

  final int zone;
  final int todayRuntimeS;

  factory IrrigationActuator.fromJson(
    Map<String, dynamic> json,
    int defaultZone,
  ) {
    final on = asBool(json['on']);
    final source = asString(json['source'], fallback: on ? 'manual' : 'off');
    return IrrigationActuator(
      zone: asInt(json['zone'], fallback: defaultZone),
      on: on,
      source: source,
      remainingS: asInt(json['remaining_s']).clamp(0, 3600),
      todayRuntimeS: asInt(json['today_runtime_s']).clamp(0, 86400),
      blockedBy: asStringOrNull(json['blocked_by']),
    );
  }

  Map<String, dynamic> toJson() => {
    'zone': zone,
    ...actuatorJson(),
    'today_runtime_s': todayRuntimeS,
  };
}

@immutable
class MistActuator extends ActuatorBase {
  const MistActuator({
    required super.on,
    required super.source,
    required super.remainingS,
    required this.todayRuntimeS,
    required super.blockedBy,
  });

  final int todayRuntimeS;

  factory MistActuator.fromJson(Map<String, dynamic> json) {
    final on = asBool(json['on']);
    return MistActuator(
      on: on,
      source: asString(json['source'], fallback: on ? 'manual' : 'off'),
      remainingS: asInt(json['remaining_s']).clamp(0, 3600),
      todayRuntimeS: asInt(json['today_runtime_s']).clamp(0, 86400),
      blockedBy: asStringOrNull(json['blocked_by']),
    );
  }

  Map<String, dynamic> toJson() => {
    ...actuatorJson(),
    'today_runtime_s': todayRuntimeS,
  };
}

@immutable
class ReturnPumpActuator extends ActuatorBase {
  const ReturnPumpActuator({
    required super.on,
    required super.source,
    required super.remainingS,
    required super.blockedBy,
  });

  factory ReturnPumpActuator.fromJson(Map<String, dynamic> json) {
    final on = asBool(json['on']);
    return ReturnPumpActuator(
      on: on,
      source: asString(json['source'], fallback: on ? 'auto' : 'off'),
      remainingS: asInt(json['remaining_s']).clamp(0, 3600),
      blockedBy: asStringOrNull(json['blocked_by']),
    );
  }

  Map<String, dynamic> toJson() => actuatorJson();
}

@immutable
class AeratorActuator {
  const AeratorActuator({
    required this.on,
    required this.paused,
    required this.remainingS,
  });

  final bool on;
  final bool paused;
  final int remainingS;

  factory AeratorActuator.fromJson(Map<String, dynamic> json) =>
      AeratorActuator(
        on: asBool(json['on']),
        paused: asBool(json['paused']),
        remainingS: asInt(json['remaining_s']).clamp(0, 3600),
      );

  Map<String, dynamic> toJson() => {
    'on': on,
    'paused': paused,
    'remaining_s': remainingS,
  };
}

@immutable
class Actuators {
  const Actuators({
    required this.irrigation,
    required this.mist,
    required this.returnPump,
    required this.aerator,
  });

  final List<IrrigationActuator> irrigation;
  final MistActuator mist;
  final ReturnPumpActuator returnPump;
  final AeratorActuator aerator;

  static const Actuators empty = Actuators(
    irrigation: [
      IrrigationActuator(
        zone: 1,
        on: false,
        source: 'off',
        remainingS: 0,
        todayRuntimeS: 0,
        blockedBy: null,
      ),
      IrrigationActuator(
        zone: 2,
        on: false,
        source: 'off',
        remainingS: 0,
        todayRuntimeS: 0,
        blockedBy: null,
      ),
      IrrigationActuator(
        zone: 3,
        on: false,
        source: 'off',
        remainingS: 0,
        todayRuntimeS: 0,
        blockedBy: null,
      ),
      IrrigationActuator(
        zone: 4,
        on: false,
        source: 'off',
        remainingS: 0,
        todayRuntimeS: 0,
        blockedBy: null,
      ),
    ],
    mist: MistActuator(
      on: false,
      source: 'off',
      remainingS: 0,
      todayRuntimeS: 0,
      blockedBy: null,
    ),
    returnPump: ReturnPumpActuator(
      on: false,
      source: 'off',
      remainingS: 0,
      blockedBy: null,
    ),
    aerator: AeratorActuator(on: false, paused: false, remainingS: 0),
  );

  factory Actuators.fromJson(Map<String, dynamic> json) {
    final irrList = asList(json['irrigation']);
    final irrByZone = <int, IrrigationActuator>{};
    for (var i = 0; i < irrList.length; i++) {
      final a = IrrigationActuator.fromJson(asMap(irrList[i]), i + 1);
      if (a.zone >= 1 && a.zone <= 4) irrByZone[a.zone] = a;
    }
    final mistJson = asMap(json['mist']);
    final returnJson = asMap(json['return_pump']);
    final aeratorJson = asMap(json['aerator']);
    return Actuators(
      irrigation: [
        for (var z = 1; z <= 4; z++)
          irrByZone[z] ??
              IrrigationActuator(
                zone: z,
                on: false,
                source: 'off',
                remainingS: 0,
                todayRuntimeS: 0,
                blockedBy: null,
              ),
      ],
      mist: mistJson.isEmpty
          ? const MistActuator(
              on: false,
              source: 'off',
              remainingS: 0,
              todayRuntimeS: 0,
              blockedBy: null,
            )
          : MistActuator.fromJson(mistJson),
      returnPump: returnJson.isEmpty
          ? const ReturnPumpActuator(
              on: false,
              source: 'off',
              remainingS: 0,
              blockedBy: null,
            )
          : ReturnPumpActuator.fromJson(returnJson),
      aerator: aeratorJson.isEmpty
          ? const AeratorActuator(on: false, paused: false, remainingS: 0)
          : AeratorActuator.fromJson(aeratorJson),
    );
  }

  IrrigationActuator irrigationFor(int zone) {
    if (zone >= 1 && zone <= irrigation.length) return irrigation[zone - 1];
    return IrrigationActuator(
      zone: zone,
      on: false,
      source: 'off',
      remainingS: 0,
      todayRuntimeS: 0,
      blockedBy: null,
    );
  }

  /// Any irrigation zone or mist currently running (authoritative state).
  bool get anyIrrigationOrMistOn => irrigation.any((z) => z.on) || mist.on;

  double get totalIrrigationRuntimeTodayS =>
      irrigation.fold<double>(0, (sum, z) => sum + z.todayRuntimeS);

  Map<String, dynamic> toJson() => {
    'irrigation': irrigation.map((e) => e.toJson()).toList(),
    'mist': mist.toJson(),
    'return_pump': returnPump.toJson(),
    'aerator': aerator.toJson(),
  };
}

/// Parsed `state` snapshot (doc 05 §4) from `device_state_latest.state`.
///
/// Every field is parsed defensively. Missing fields keep safe neutral
/// defaults so the UI shows "Unavailable" rather than inventing readings.
@immutable
class DeviceState {
  const DeviceState({
    required this.schema,
    required this.source,
    required this.deviceId,
    required this.hardwareRev,
    required this.fw,
    required this.bootId,
    required this.seq,
    required this.tsUtc,
    required this.uptimeMs,
    required this.clockSynced,
    required this.day,
    required this.mode,
    required this.livestockMode,
    required this.configVersion,
    required this.configHash,
    required this.wifiRssiDbm,
    required this.sensors,
    required this.actuators,
    required this.alarms,
  });

  final int schema;

  /// `device` or `simulator`.
  final String source;
  final String deviceId;
  final String hardwareRev;
  final String fw;
  final String bootId;
  final int seq;
  final DateTime? tsUtc;
  final int uptimeMs;
  final bool clockSynced;
  final String? day;
  final DeviceMode mode;
  final String livestockMode;
  final int configVersion;
  final String configHash;
  final int? wifiRssiDbm;
  final Sensors sensors;
  final Actuators actuators;

  /// Active device alarm codes (deduplicated); backend alerts are separate.
  final List<String> alarms;

  bool get isSimulator => source == 'simulator';
  bool get isModelLivestock => livestockMode != 'live';

  factory DeviceState.fromJson(Map<String, dynamic> json) {
    final wifi = asMap(json['wifi']);
    final alarmList = asList(json['alarms'])
        .map((e) => asString(e))
        .where((e) => e.isNotEmpty)
        .toSet()
        .toList();
    return DeviceState(
      schema: asInt(json['schema'], fallback: 1),
      source: asString(json['source'], fallback: 'device'),
      deviceId: asString(json['device_id']),
      hardwareRev: asString(json['hardware_rev'], fallback: 'B'),
      fw: asString(json['fw'], fallback: ''),
      bootId: asString(json['boot_id']),
      seq: asInt(json['seq']),
      tsUtc: asDateTimeOrNull(json['ts_utc']),
      uptimeMs: asInt(json['uptime_ms']),
      clockSynced: asBool(json['clock_synced']),
      day: asStringOrNull(json['day']),
      mode: DeviceMode.fromWire(asStringOrNull(json['mode'])),
      livestockMode: asString(json['livestock_mode'], fallback: 'model'),
      configVersion: asInt(json['config_version']),
      configHash: asString(json['config_hash']),
      wifiRssiDbm: asIntOrNull(wifi['rssi_dbm']),
      sensors: Sensors.fromJson(asMap(json['sensors'])),
      actuators: Actuators.fromJson(asMap(json['actuators'])),
      alarms: alarmList,
    );
  }

  Map<String, dynamic> toJson() => {
    'schema': schema,
    'source': source,
    'device_id': deviceId,
    'hardware_rev': hardwareRev,
    'fw': fw,
    'boot_id': bootId,
    'seq': seq,
    'ts_utc': isoOrNull(tsUtc),
    'uptime_ms': uptimeMs,
    'clock_synced': clockSynced,
    'day': day,
    'mode': mode.wire,
    'livestock_mode': livestockMode,
    'config_version': configVersion,
    'config_hash': configHash,
    'wifi': {'rssi_dbm': wifiRssiDbm},
    'sensors': sensors.toJson(),
    'actuators': actuators.toJson(),
    'alarms': alarms,
  };

  /// Authoritative on/off for a command target (`irrigation.zone.N`, `mist`,
  /// `return_pump`, `aerator`). Unknown targets return false.
  bool isTargetOn(String target) {
    if (target.startsWith('irrigation.zone.')) {
      final zone = int.tryParse(target.split('.').last);
      if (zone == null) return false;
      return actuators.irrigationFor(zone).on;
    }
    switch (target) {
      case 'mist':
        return actuators.mist.on;
      case 'return_pump':
        return actuators.returnPump.on;
      case 'aerator':
        return actuators.aerator.on;
      default:
        return false;
    }
  }
}

/// Row from `device_state_latest` with parsed state + receive timestamps.
@immutable
class DeviceStateSnapshot {
  const DeviceStateSnapshot({
    required this.state,
    required this.receivedAt,
    required this.deviceTs,
  });

  final DeviceState state;
  final DateTime receivedAt;
  final DateTime? deviceTs;

  factory DeviceStateSnapshot.fromRow(Map<String, dynamic> row) {
    final state = DeviceState.fromJson(asMap(row['state']));
    return DeviceStateSnapshot(
      state: state,
      receivedAt:
          asDateTimeOrNull(row['received_at']) ??
          asDateTimeOrNull(row['device_ts']) ??
          DateTime.fromMillisecondsSinceEpoch(0, isUtc: true),
      deviceTs: asDateTimeOrNull(row['device_ts']) ?? state.tsUtc,
    );
  }

  factory DeviceStateSnapshot.fromJson(Map<String, dynamic> json) =>
      DeviceStateSnapshot(
        state: DeviceState.fromJson(asMap(json['state'])),
        receivedAt:
            asDateTimeOrNull(json['received_at']) ??
            DateTime.fromMillisecondsSinceEpoch(0, isUtc: true),
        deviceTs: asDateTimeOrNull(json['device_ts']),
      );

  Map<String, dynamic> toJson() => {
    'state': state.toJson(),
    'received_at': isoOrNull(receivedAt),
    'device_ts': isoOrNull(deviceTs),
  };
}
