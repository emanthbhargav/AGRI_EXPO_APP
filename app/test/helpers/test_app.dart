import 'package:farm_loop/app/app.dart';
import 'package:farm_loop/core/cache/site_cache.dart';
import 'package:farm_loop/core/config/env.dart';
import 'package:farm_loop/core/models/site_snapshot.dart';
import 'package:farm_loop/core/models/user_profile.dart';
import 'package:farm_loop/core/providers/app_providers.dart';
import 'package:farm_loop/l10n/generated/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';
import 'fixtures.dart';

AppLocalizations l10nFor(String languageCode) =>
    lookupAppLocalizations(Locale(languageCode));

AppLocalizations get enL10n => l10nFor('en');

AppConfig testConfig() => const AppConfig(
  supabaseUrl: 'https://test.supabase.co',
  supabaseAnonKey: 'test-anon-key',
  siteId: kTestSiteId,
  deviceId: kTestDeviceId,
  demoMode: true,
  appVersion: '0.1.0',
  environment: 'H0',
);

/// Wires fakes + mock SharedPreferences around the real [FarmLoopApp].
class TestHarness {
  TestHarness({
    required this.config,
    required this.auth,
    required this.data,
    required this.realtime,
    required this.prefs,
    required this.now,
  });

  final AppConfig config;
  final FakeAuthRepository auth;
  final FakeDataRepository data;
  final FakeRealtimeService realtime;
  final SharedPreferences prefs;
  final DateTime now;

  /// Creates a fresh harness. [signedIn] controls the initial session when
  /// [auth] is not supplied. [cachedSnapshot] is written to the offline cache
  /// before the app starts.
  static Future<TestHarness> create({
    bool signedIn = true,
    FakeAuthRepository? auth,
    FakeDataRepository? data,
    FakeRealtimeService? realtime,
    AppConfig? config,
    DateTime? now,
    Map<String, Object> initialPrefs = const {},
    SiteSnapshot? cachedSnapshot,
  }) async {
    SharedPreferences.setMockInitialValues(initialPrefs);
    final prefs = await SharedPreferences.getInstance();
    final resolvedNow = now ?? kTestNow;
    final resolvedAuth =
        auth ??
        FakeAuthRepository(
          sessionProfile: signedIn ? const UserProfileFixture().profile : null,
        );
    if (cachedSnapshot != null) {
      await SiteCache(prefs).write(cachedSnapshot);
    }
    return TestHarness(
      config: config ?? testConfig(),
      auth: resolvedAuth,
      data: data ?? FakeDataRepository(now: () => resolvedNow),
      realtime: realtime ?? FakeRealtimeService(),
      prefs: prefs,
      now: resolvedNow,
    );
  }

  List<Override> get overrides => [
    appConfigProvider.overrideWithValue(config),
    sharedPreferencesProvider.overrideWithValue(prefs),
    authRepositoryProvider.overrideWithValue(auth),
    dataRepositoryProvider.overrideWithValue(data),
    realtimeServiceProvider.overrideWithValue(realtime),
    nowProvider.overrideWithValue(() => now),
    pollingIntervalProvider.overrideWithValue(null),
    tickIntervalProvider.overrideWithValue(null),
  ];

  /// Pumps [FarmLoopApp] at 360x800 logical pixels and settles the initial
  /// restore + data fetch. Does not wait for poll/tick timers (disabled).
  Future<void> pumpApp(
    WidgetTester tester, {
    bool repaintBoundary = false,
  }) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final app = ProviderScope(overrides: overrides, child: const FarmLoopApp());
    await tester.pumpWidget(
      repaintBoundary
          ? RepaintBoundary(key: const ValueKey('goldenRoot'), child: app)
          : app,
    );
    for (var i = 0; i < 5; i++) {
      await tester.pump();
    }
    await tester.pump(const Duration(milliseconds: 50));
    await tester.pumpAndSettle();
    // Let the LiveDataController debounced refresh timer fire and settle.
    await tester.pump(const Duration(milliseconds: 450));
    await tester.pump();
    await tester.pumpAndSettle();
  }

  /// Advances time past the 400 ms realtime debounce and settles.
  Future<void> settleLive(
    WidgetTester tester, {
    Duration advance = const Duration(milliseconds: 450),
  }) async {
    await tester.pump();
    await tester.pump(advance);
    await tester.pump();
    await tester.pumpAndSettle();
  }

  /// Mutates the fake state then notifies Realtime and waits for the refresh.
  Future<void> emitAndSettle(WidgetTester tester, String table) async {
    realtime.emitTableChange(table);
    await settleLive(tester);
  }
}

/// Small helper to avoid a second fixture import just for a profile.
class UserProfileFixture {
  const UserProfileFixture();

  UserProfile get profile => const UserProfile(
    id: 'user-test-1',
    email: 'demo@farmloop.local',
    fullName: 'Demo Farmer',
    locale: 'en',
  );
}

Future<void> tapNav(WidgetTester tester, String label) async {
  final nav = find.byType(NavigationBar);
  final destination = find.descendant(of: nav, matching: find.text(label));
  await tester.tap(destination);
  await tester.pumpAndSettle();
}

/// Scrolls a lazily-built [ListView] until [finder] is visible.
Future<void> scrollTo(WidgetTester tester, Finder finder) async {
  await tester.scrollUntilVisible(
    finder,
    200,
    scrollable: find.byType(Scrollable).first,
  );
  await tester.pumpAndSettle();
}

bool isButtonDisabled(WidgetTester tester, Key key) {
  final button = find.descendant(
    of: find.byKey(key),
    matching: find.byWidgetPredicate((w) => w is ButtonStyleButton),
  );
  expect(button, findsOneWidget);
  return tester.widget<ButtonStyleButton>(button).onPressed == null;
}

/// Waits out a SnackBar so its auto-dismiss timer does not linger.
Future<void> dismissSnackBars(WidgetTester tester) async {
  await tester.pump(const Duration(seconds: 5));
  await tester.pumpAndSettle();
}
