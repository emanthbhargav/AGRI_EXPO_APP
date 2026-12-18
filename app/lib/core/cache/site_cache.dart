import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../models/site_snapshot.dart';

/// H0 offline cache: the whole site snapshot as one JSON document in
/// [SharedPreferences], keyed by site id.
///
/// Deviation from doc 01 §12.4: Drift is deferred for H0; SharedPreferences
/// JSON gives the same behaviour (load cache first, offline read-only, clear
/// on sign-out) without a code-generation dependency. Documented in
/// `docs/handoffs/AGENT-A5.md`.
class SiteCache {
  SiteCache(this._prefs);

  final SharedPreferences _prefs;

  static const String keyPrefix = 'farmloop.cache.v1.';

  static String keyFor(String siteId) => '$keyPrefix$siteId';

  /// Reads the cached snapshot for [siteId]. Returns null when absent or
  /// corrupt — a corrupt cache must never crash the app.
  SiteSnapshot? read(String siteId) {
    final raw = _prefs.getString(keyFor(siteId));
    if (raw == null || raw.isEmpty) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map) return null;
      return SiteSnapshot.fromJson(
        decoded.map((key, value) => MapEntry(key.toString(), value)),
      );
    } catch (_) {
      return null;
    }
  }

  /// Serialises [snapshot] and stores it under its site id.
  Future<bool> write(SiteSnapshot snapshot) async {
    try {
      final encoded = jsonEncode(snapshot.toJson());
      return await _prefs.setString(keyFor(snapshot.site.id), encoded);
    } catch (_) {
      return false;
    }
  }

  Future<bool> remove(String siteId) => _prefs.remove(keyFor(siteId));

  /// Clears all cached farm data (used on sign-out). Locale/theme preferences
  /// are intentionally kept.
  Future<void> clear() async {
    final keys = _prefs
        .getKeys()
        .where((key) => key.startsWith(keyPrefix))
        .toList(growable: false);
    for (final key in keys) {
      await _prefs.remove(key);
    }
  }

  DateTime? savedAt(String siteId) => read(siteId)?.savedAt;
}
