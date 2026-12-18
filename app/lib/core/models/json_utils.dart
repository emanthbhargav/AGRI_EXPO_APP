/// Defensive JSON coercion helpers shared by hand-written model parsers.
///
/// Parsers never throw on missing or mistyped fields: a missing device field
/// must surface as "unavailable" in the UI, not crash the dashboard.
library;

Map<String, dynamic> asMap(dynamic value) {
  if (value is Map) {
    return value.map((key, val) => MapEntry(key.toString(), val));
  }
  return const <String, dynamic>{};
}

List<dynamic> asList(dynamic value) => value is List ? value : const [];

String asString(dynamic value, {String fallback = ''}) {
  if (value is String) return value;
  if (value == null) return fallback;
  return value.toString();
}

String? asStringOrNull(dynamic value) {
  if (value is String) return value;
  if (value == null) return null;
  return value.toString();
}

double? asDoubleOrNull(dynamic value) {
  if (value is num) return value.toDouble();
  if (value is String) return double.tryParse(value.trim());
  return null;
}

double asDouble(dynamic value, {double fallback = 0}) =>
    asDoubleOrNull(value) ?? fallback;

int? asIntOrNull(dynamic value) {
  if (value is int) return value;
  if (value is num) return value.toInt();
  if (value is String) {
    final trimmed = value.trim();
    return int.tryParse(trimmed) ?? double.tryParse(trimmed)?.toInt();
  }
  return null;
}

int asInt(dynamic value, {int fallback = 0}) => asIntOrNull(value) ?? fallback;

bool asBool(dynamic value, {bool fallback = false}) {
  if (value is bool) return value;
  if (value is num) return value != 0;
  if (value is String) {
    final lower = value.toLowerCase();
    if (lower == 'true' || lower == '1') return true;
    if (lower == 'false' || lower == '0') return false;
  }
  return fallback;
}

DateTime? asDateTimeOrNull(dynamic value) {
  if (value == null) return null;
  if (value is DateTime) return value;
  if (value is String && value.trim().isNotEmpty) {
    return DateTime.tryParse(value.trim());
  }
  return null;
}

/// Parses a `YYYY-MM-DD` date string into a local date (no time component).
DateTime? asDateOnlyOrNull(dynamic value) {
  if (value == null) return null;
  if (value is DateTime) return DateTime(value.year, value.month, value.day);
  if (value is String) {
    final datePart = value.split('T').first.trim();
    final parsed = DateTime.tryParse(datePart);
    if (parsed != null) return DateTime(parsed.year, parsed.month, parsed.day);
  }
  return null;
}

/// Serialises a DateTime as a UTC ISO-8601 string (or null).
String? isoOrNull(DateTime? value) => value?.toUtc().toIso8601String();

/// Serialises a local date as `YYYY-MM-DD`.
String dateOnly(DateTime value) {
  final m = value.month.toString().padLeft(2, '0');
  final d = value.day.toString().padLeft(2, '0');
  return '${value.year.toString().padLeft(4, '0')}-$m-$d';
}
