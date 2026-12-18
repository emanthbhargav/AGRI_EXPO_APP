import 'package:intl/intl.dart';

import '../../l10n/generated/app_localizations.dart';

/// Maps a duration to the localized "x ago" string (doc 02 copy rules).
String formatRelativeTime(AppLocalizations l10n, DateTime? time, DateTime now) {
  if (time == null) return l10n.timeUnknown;
  var diff = now.difference(time);
  if (diff.isNegative) diff = Duration.zero;
  if (diff.inSeconds < 5) return l10n.timeJustNow;
  if (diff.inSeconds < 60) return l10n.timeSecondsAgo(count: diff.inSeconds);
  if (diff.inMinutes < 60) return l10n.timeMinutesAgo(count: diff.inMinutes);
  if (diff.inHours < 24) return l10n.timeHoursAgo(count: diff.inHours);
  return l10n.timeDaysAgo(count: diff.inDays);
}

/// "Last updated 4 min ago" label, or `null` when no timestamp is known.
String formatLastUpdated(
  AppLocalizations l10n,
  DateTime? time,
  DateTime now, {
  String? prefix,
}) {
  final age = formatRelativeTime(l10n, time, now);
  return l10n.lastUpdatedLabel(age: age);
}

/// Formats pump runtime as "1 min 48 s" / "2 h 5 min" (localized units).
String formatRuntime(AppLocalizations l10n, int totalSeconds) {
  final seconds = totalSeconds < 0 ? 0 : totalSeconds;
  if (seconds < 60) {
    return l10n.pumpTimeValue(minutes: 0, seconds: seconds);
  }
  if (seconds < 3600) {
    return l10n.pumpTimeValue(minutes: seconds ~/ 60, seconds: seconds % 60);
  }
  return l10n.pumpTimeHoursMinutes(
    hours: seconds ~/ 3600,
    minutes: (seconds % 3600) ~/ 60,
  );
}

/// Formats estimated litres with the localized "L" unit, e.g. "4.2 L".
String formatLitres(AppLocalizations l10n, double litres) {
  return l10n.litresValue(litres: litres.toStringAsFixed(1));
}

/// Formats a context number for alert details/water tests, trimming trailing
/// zeros (e.g. 7.20 -> 7.2, 0.250 -> 0.25, 24.0 -> 24).
String formatNumber(num? value, {int maxDecimals = 2}) {
  if (value == null) return '—';
  final fixed = value.toStringAsFixed(maxDecimals);
  if (!fixed.contains('.')) return fixed;
  var trimmed = fixed.replaceFirst(RegExp(r'0+$'), '');
  if (trimmed.endsWith('.')) {
    trimmed = trimmed.substring(0, trimmed.length - 1);
  }
  return trimmed;
}

/// Absolute local date + time for device info / water tests.
/// Example: `17 Dec 2026, 14:05`.
String formatAbsoluteDateTime(DateTime? value) {
  if (value == null) return '—';
  final local = value.toLocal();
  return DateFormat('d MMM y, HH:mm').format(local);
}

/// Short date for trial day rows: `17 Dec`.
String formatShortDate(DateTime? value) {
  if (value == null) return '—';
  return DateFormat('d MMM').format(value.toLocal());
}
