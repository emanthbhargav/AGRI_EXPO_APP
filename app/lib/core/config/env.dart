import 'package:flutter/foundation.dart';

/// Runtime configuration supplied with `--dart-define` (never secrets beyond
/// the Supabase anon/publishable key, which is public by design and guarded by
/// RLS). The service-role key must never reach the app (doc 05 §13).
///
/// ```text
/// flutter run \
///   --dart-define=SUPABASE_URL=https://<project>.supabase.co \
///   --dart-define=SUPABASE_ANON_KEY=<anon key> \
///   --dart-define=SITE_ID=<site uuid> \
///   --dart-define=DEVICE_ID=fl-esp32-001 \
///   --dart-define=DEMO_MODE=true
/// ```
///
/// Any value can also be injected directly (tests, tooling) via the
/// constructor or [AppConfig.fromMap].
@immutable
class AppConfig {
  const AppConfig({
    required this.supabaseUrl,
    required this.supabaseAnonKey,
    required this.siteId,
    this.deviceId = defaultDeviceId,
    this.demoMode = false,
    this.demoEmail = '',
    this.demoPassword = '',
    this.appVersion = defaultAppVersion,
    this.environment = defaultEnvironment,
    this.buildHash = '',
  });

  static const String defaultDeviceId = 'fl-esp32-001';
  static const String defaultAppVersion = '0.1.0';
  static const String defaultEnvironment = 'H0';

  final String supabaseUrl;
  final String supabaseAnonKey;

  /// Active site UUID (H0: the seeded Farm Loop Model Farm).
  final String siteId;
  final String deviceId;

  /// Demo build flag: shows the "Demo build" footer on sign-in (never shows
  /// credentials). Demo data itself is always labelled from data sources.
  final bool demoMode;
  final String appVersion;

  /// Optional local-demo auto-login credentials, supplied only through
  /// `--dart-define=DEMO_EMAIL=... --dart-define=DEMO_PASSWORD=...` for local
  /// demo builds (never committed). When empty or when [demoMode] is false no
  /// demo sign-in button is shown.
  final String demoEmail;
  final String demoPassword;

  /// Build flavour label shown in About / More footer (e.g. `H0`).
  final String environment;
  final String buildHash;

  /// True when the small "Sign in as demo" button may be shown.
  bool get demoAutoLoginAvailable =>
      demoMode &&
      demoEmail.trim().isNotEmpty &&
      demoPassword.isNotEmpty;

  /// Reads compile-time `--dart-define` values.
  factory AppConfig.fromEnvironment() {
    return const AppConfig(
      supabaseUrl: String.fromEnvironment('SUPABASE_URL'),
      supabaseAnonKey: String.fromEnvironment('SUPABASE_ANON_KEY'),
      siteId: String.fromEnvironment('SITE_ID'),
      deviceId: String.fromEnvironment(
        'DEVICE_ID',
        defaultValue: defaultDeviceId,
      ),
      demoMode: bool.fromEnvironment('DEMO_MODE'),
      demoEmail: String.fromEnvironment('DEMO_EMAIL'),
      demoPassword: String.fromEnvironment('DEMO_PASSWORD'),
      appVersion: String.fromEnvironment(
        'APP_VERSION',
        defaultValue: defaultAppVersion,
      ),
      environment: String.fromEnvironment(
        'APP_ENV',
        defaultValue: defaultEnvironment,
      ),
      buildHash: String.fromEnvironment('BUILD_HASH'),
    );
  }

  factory AppConfig.fromMap(Map<String, String> values) {
    return AppConfig(
      supabaseUrl: values['SUPABASE_URL'] ?? '',
      supabaseAnonKey: values['SUPABASE_ANON_KEY'] ?? '',
      siteId: values['SITE_ID'] ?? '',
      deviceId: values['DEVICE_ID'] ?? defaultDeviceId,
      demoMode: values['DEMO_MODE'] == 'true',
      demoEmail: values['DEMO_EMAIL'] ?? '',
      demoPassword: values['DEMO_PASSWORD'] ?? '',
      appVersion: values['APP_VERSION'] ?? defaultAppVersion,
      environment: values['APP_ENV'] ?? defaultEnvironment,
      buildHash: values['BUILD_HASH'] ?? '',
    );
  }

  bool get _urlValid {
    final uri = Uri.tryParse(supabaseUrl.trim());
    return uri != null &&
        (uri.scheme == 'https' || uri.scheme == 'http') &&
        uri.host.isNotEmpty;
  }

  bool get _keyValid => supabaseAnonKey.trim().isNotEmpty;

  bool get _siteIdValid => siteId.trim().isNotEmpty;

  /// Names of required defines that are missing/invalid (never values).
  List<String> get missingOrInvalidKeys => [
    if (!_urlValid) 'SUPABASE_URL',
    if (!_keyValid) 'SUPABASE_ANON_KEY',
    if (!_siteIdValid) 'SITE_ID',
  ];

  bool get isConfigured => missingOrInvalidKeys.isEmpty;

  String get effectiveDeviceId =>
      deviceId.trim().isEmpty ? defaultDeviceId : deviceId.trim();

  String get versionLabel => 'v$appVersion ($environment)';

  /// Non-secret environment label for About / More footer.
  String get environmentLabel {
    if (demoMode) return 'Demo';
    return environment;
  }
}
