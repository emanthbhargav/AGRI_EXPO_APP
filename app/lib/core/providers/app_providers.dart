import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart'
    show Supabase, SupabaseClient;

import '../auth/auth_repository.dart';
import '../cache/site_cache.dart';
import '../config/env.dart';
import '../data/data_repository.dart';
import '../data/supabase_data_repository.dart';
import '../realtime/realtime_service.dart';

/// Access to the lazily initialized Supabase client. Only touched when a
/// production provider implementation is actually built (tests override the
/// repository providers with fakes and never hit this).
abstract final class SupabaseConfig {
  static SupabaseClient get client => Supabase.instance.client;
}

/// Runtime configuration. Overridden in `main.dart` with the resolved
/// `AppConfig` (and in tests with a fake config).
final appConfigProvider = Provider<AppConfig>((ref) {
  throw UnimplementedError(
    'appConfigProvider must be overridden with AppConfig.fromEnvironment()',
  );
});

/// SharedPreferences instance, resolved before `runApp` and injected here.
final sharedPreferencesProvider = Provider<SharedPreferences>((ref) {
  throw UnimplementedError(
    'sharedPreferencesProvider must be overridden with SharedPreferences',
  );
});

/// Offline snapshot cache (SharedPreferences JSON keyed by site id).
final cacheProvider = Provider<SiteCache>((ref) {
  return SiteCache(ref.watch(sharedPreferencesProvider));
});

/// Auth boundary; overridden with a fake in tests.
final authRepositoryProvider = Provider<AuthRepository>((ref) {
  return SupabaseAuthRepository(SupabaseConfig.client);
});

/// Data boundary (PostgREST + RPC); overridden with a fake in tests.
final dataRepositoryProvider = Provider<DataRepository>((ref) {
  return SupabaseDataRepository(SupabaseConfig.client);
});

/// Realtime boundary; overridden with a fake in tests.
final realtimeServiceProvider = Provider<RealtimeService>((ref) {
  return SupabaseRealtimeService(SupabaseConfig.client);
});

/// Wall clock. Overridden with a fixed clock in tests.
final nowProvider = Provider<DateTime Function()>((ref) => DateTime.now);

/// Foreground polling cadence while Realtime is unhealthy. 3 s per doc 05 §9.
/// Override with `null` to disable polling (tests).
final pollingIntervalProvider = Provider<Duration?>(
  (ref) => const Duration(seconds: 3),
);

/// UI clock cadence for relative times/stale checks. Override with `null` to
/// disable ticking (tests).
final tickIntervalProvider = Provider<Duration?>(
  (ref) => const Duration(seconds: 1),
);

/// Emits an incrementing tick so widgets that display relative time rebuild.
final tickProvider = StreamProvider<int>((ref) {
  final interval = ref.watch(tickIntervalProvider);
  if (interval == null) return const Stream<int>.empty();
  return Stream<int>.periodic(interval, (count) => count + 1);
});
