import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/user_profile.dart';
import 'app_providers.dart';
import 'auth_controller.dart';

/// Supported app languages (doc 02 §7.1): English, Hindi, Telugu.
enum AppLanguage {
  en('en', 'English', Locale('en')),
  hi('hi', 'हिन्दी', Locale('hi')),
  te('te', 'తెలుగు', Locale('te'));

  const AppLanguage(this.code, this.nativeName, this.locale);

  final String code;

  /// Native name, always shown in its own script on the language screen.
  final String nativeName;
  final Locale locale;

  static AppLanguage fromCode(String? code) {
    final normalized = code?.trim().toLowerCase();
    for (final language in AppLanguage.values) {
      if (language.code == normalized) return language;
    }
    return AppLanguage.en;
  }
}

const String localePrefsKey = 'farmloop.locale';

/// Persisted language selection; applies immediately (no restart).
class LocaleController extends Notifier<AppLanguage> {
  @override
  AppLanguage build() {
    final prefs = ref.read(sharedPreferencesProvider);
    final stored = prefs.getString(localePrefsKey);
    if (stored != null) return AppLanguage.fromCode(stored);
    // First run: follow the signed-in profile locale if one was provided.
    final profile = ref.watch(currentProfileProvider);
    return AppLanguage.fromCode(profile?.locale);
  }

  Future<void> setLanguage(AppLanguage language) async {
    if (state == language) return;
    state = language;
    try {
      await ref
          .read(sharedPreferencesProvider)
          .setString(localePrefsKey, language.code);
    } catch (_) {
      // Selection still applies for this session even if persistence fails.
    }
  }
}

final localeControllerProvider =
    NotifierProvider<LocaleController, AppLanguage>(LocaleController.new);

/// Currently selected language.
final appLanguageProvider = Provider<AppLanguage>((ref) {
  return ref.watch(localeControllerProvider);
});

const String themeModePrefsKey = 'farmloop.theme_mode';

/// Appearance preference (system / light / dark), persisted locally.
class ThemeModeController extends Notifier<ThemeMode> {
  @override
  ThemeMode build() {
    final stored = ref
        .read(sharedPreferencesProvider)
        .getString(themeModePrefsKey);
    return _fromName(stored);
  }

  static ThemeMode _fromName(String? value) {
    switch (value) {
      case 'light':
        return ThemeMode.light;
      case 'dark':
        return ThemeMode.dark;
      default:
        return ThemeMode.system;
    }
  }

  Future<void> setMode(ThemeMode mode) async {
    if (state == mode) return;
    state = mode;
    final name = switch (mode) {
      ThemeMode.light => 'light',
      ThemeMode.dark => 'dark',
      ThemeMode.system => 'system',
    };
    try {
      await ref
          .read(sharedPreferencesProvider)
          .setString(themeModePrefsKey, name);
    } catch (_) {
      // Keep the in-session selection.
    }
  }
}

final themeModeControllerProvider =
    NotifierProvider<ThemeModeController, ThemeMode>(ThemeModeController.new);

/// Convenience for tests/widgets that need a profile display name fallback.
String profileDisplayName(UserProfile? profile) => profile?.displayName ?? '';
