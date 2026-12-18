import 'package:flutter/foundation.dart';

import '../../l10n/generated/app_localizations.dart';
import '../models/alert.dart';
import '../utils/formatters.dart';

/// Localized copy for one alert code (doc 05 §11 catalog, doc 02 §14 copy
/// map). Unknown codes fall back to neutral "Alert" copy — never raw text.
@immutable
class AlertCopy {
  const AlertCopy({
    required this.title,
    required this.whatHappened,
    required this.whatSystemDid,
    required this.whatToDo,
    this.isGuidanceOnly = false,
  });

  final String title;
  final String whatHappened;
  final String whatSystemDid;
  final String whatToDo;

  /// Water-quality guidance must carry the "guidance only" note.
  final bool isGuidanceOnly;
}

AlertCopy alertCopyFor(AppLocalizations l10n, Alert alert) {
  final code = alert.code;
  final ctx = alert.context;
  switch (code) {
    case 'LOW_RAIN_WATER':
      return AlertCopy(
        title: l10n.alertLowRainWaterTitle,
        whatHappened: l10n.alertLowRainWaterBody,
        whatSystemDid: l10n.alertLowRainWaterSystemDid,
        whatToDo: l10n.alertLowRainWaterWhatToDo,
      );
    case 'SUMP_LOW':
      return AlertCopy(
        title: l10n.alertSumpLowTitle,
        whatHappened: l10n.alertSumpLowBody,
        whatSystemDid: l10n.alertSumpLowSystemDid,
        whatToDo: l10n.alertSumpLowWhatToDo,
      );
    case 'E_STOP_ENGAGED':
      return AlertCopy(
        title: l10n.alertEstopTitle,
        whatHappened: l10n.alertEstopBody,
        whatSystemDid: l10n.alertEstopSystemDid,
        whatToDo: l10n.alertEstopWhatToDo,
      );
    case 'DEVICE_OFFLINE':
      return AlertCopy(
        title: l10n.alertDeviceOfflineTitle,
        whatHappened: l10n.alertDeviceOfflineBody,
        whatSystemDid: l10n.alertDeviceOfflineSystemDid,
        whatToDo: l10n.alertDeviceOfflineWhatToDo,
      );
    case 'SOIL_SENSOR_FAULT':
      final zones = alert.contextZones;
      final body = zones.length == 1
          ? l10n.alertSoilSensorFaultBody(zone: zones.first)
          : l10n.alertSoilSensorFaultBodyAny;
      return AlertCopy(
        title: l10n.alertSoilSensorFaultTitle,
        whatHappened: body,
        whatSystemDid: l10n.alertSoilSensorFaultSystemDid,
        whatToDo: l10n.alertSoilSensorFaultWhatToDo,
      );
    case 'DHT_FAULT':
    case 'DHT_INVALID':
      return AlertCopy(
        title: l10n.alertDhtFaultTitle,
        whatHappened: l10n.alertDhtFaultBody,
        whatSystemDid: l10n.alertDhtFaultSystemDid,
        whatToDo: l10n.alertDhtFaultWhatToDo,
      );
    case 'TANK_TEMP_HIGH':
      final value = formatNumber(
        _num(ctx['temp_c']) ?? _num(ctx['value']),
        maxDecimals: 1,
      );
      final max = formatNumber(
        _num(ctx['max_c']) ?? _num(ctx['max']),
        maxDecimals: 1,
      );
      return AlertCopy(
        title: l10n.alertTankTempHighTitle,
        whatHappened: l10n.alertTankTempHighBody(value: value, max: max),
        whatSystemDid: l10n.alertTankTempSystemDid,
        whatToDo: l10n.alertTankTempWhatToDo,
      );
    case 'TANK_TEMP_LOW':
      final value = formatNumber(
        _num(ctx['temp_c']) ?? _num(ctx['value']),
        maxDecimals: 1,
      );
      final min = formatNumber(
        _num(ctx['min_c']) ?? _num(ctx['min']),
        maxDecimals: 1,
      );
      return AlertCopy(
        title: l10n.alertTankTempLowTitle,
        whatHappened: l10n.alertTankTempLowBody(value: value, min: min),
        whatSystemDid: l10n.alertTankTempSystemDid,
        whatToDo: l10n.alertTankTempWhatToDo,
      );
    case 'TANK_TEMP_SENSOR_FAULT':
      return AlertCopy(
        title: l10n.alertTankTempSensorFaultTitle,
        whatHappened: l10n.alertTankTempSensorFaultBody,
        whatSystemDid: l10n.alertTankTempSensorFaultSystemDid,
        whatToDo: l10n.alertTankTempSensorFaultWhatToDo,
      );
    case 'IO_EXPANDER_FAULT':
      return AlertCopy(
        title: l10n.alertIoExpanderFaultTitle,
        whatHappened: l10n.alertIoExpanderFaultBody,
        whatSystemDid: l10n.alertIoExpanderFaultSystemDid,
        whatToDo: l10n.alertIoExpanderFaultWhatToDo,
      );
    case 'CLOCK_UNSYNCED':
      return AlertCopy(
        title: l10n.alertClockUnsyncedTitle,
        whatHappened: l10n.alertClockUnsyncedBody,
        whatSystemDid: l10n.alertClockUnsyncedSystemDid,
        whatToDo: l10n.alertClockUnsyncedWhatToDo,
      );
    case 'WATER_PH_OUT_OF_RANGE':
      return AlertCopy(
        title: l10n.alertWaterPhTitle,
        whatHappened: l10n.alertWaterPhBody(
          value: formatNumber(_num(ctx['value']), maxDecimals: 2),
          min: formatNumber(_num(ctx['min']) ?? 6.5, maxDecimals: 1),
          max: formatNumber(_num(ctx['max']) ?? 8.5, maxDecimals: 1),
        ),
        whatSystemDid: l10n.alertWaterSystemDid,
        whatToDo: l10n.waterGuidancePh,
        isGuidanceOnly: true,
      );
    case 'WATER_AMMONIA_OUT_OF_RANGE':
      return AlertCopy(
        title: l10n.alertWaterAmmoniaTitle,
        whatHappened: l10n.alertWaterAmmoniaBody(
          value: formatNumber(_num(ctx['value']), maxDecimals: 3),
          max: formatNumber(_num(ctx['max']) ?? 0.25, maxDecimals: 2),
        ),
        whatSystemDid: l10n.alertWaterSystemDid,
        whatToDo: l10n.waterGuidanceAmmonia,
        isGuidanceOnly: true,
      );
    case 'WATER_NITRITE_OUT_OF_RANGE':
      return AlertCopy(
        title: l10n.alertWaterNitriteTitle,
        whatHappened: l10n.alertWaterNitriteBody(
          value: formatNumber(_num(ctx['value']), maxDecimals: 3),
          max: formatNumber(_num(ctx['max']) ?? 0.25, maxDecimals: 2),
        ),
        whatSystemDid: l10n.alertWaterSystemDid,
        whatToDo: l10n.waterGuidanceNitrite,
        isGuidanceOnly: true,
      );
    default:
      return AlertCopy(
        title: l10n.alertUnknownTitle,
        whatHappened: l10n.alertUnknownBody,
        whatSystemDid: l10n.alertUnknownSystemDid,
        whatToDo: l10n.alertUnknownWhatToDo,
      );
  }
}

num? _num(Object? value) {
  if (value is num) return value;
  if (value is String) return num.tryParse(value);
  return null;
}
