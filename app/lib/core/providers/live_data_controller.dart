import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/alert.dart';
import '../models/command.dart';
import '../models/device.dart';
import '../models/device_state.dart';
import '../models/site.dart';
import '../models/site_snapshot.dart';
import '../models/trial.dart';
import '../models/water_test.dart';
import '../network/error_mapper.dart';
import 'app_providers.dart';
import 'auth_controller.dart';

/// Live + cached farm state for the active site.
@immutable
class LiveDataState {
  const LiveDataState({
    this.snapshot,
    this.loading = false,
    this.refreshing = false,
    this.isOffline = false,
    this.realtimeHealthy = false,
    this.lastError,
    this.loadedFromCache = false,
    this.lastSyncedAt,
    this.hasLoadedFromServer = false,
  });

  /// Latest known snapshot (from cache first, then from the server).
  final SiteSnapshot? snapshot;

  /// First load with no cached data -> show skeletons.
  final bool loading;

  /// A refresh is in flight while content is already on screen.
  final bool refreshing;

  /// Last refresh failed because the device/app is offline.
  final bool isOffline;

  /// Realtime channel subscription is currently healthy.
  final bool realtimeHealthy;

  /// Last refresh error, if the latest refresh failed.
  final AppError? lastError;

  /// True while displaying cached data that has not been refreshed yet.
  final bool loadedFromCache;

  /// When the snapshot was last fetched from the server.
  final DateTime? lastSyncedAt;

  /// True once at least one full fetch from the server succeeded this session.
  final bool hasLoadedFromServer;

  bool get hasData => snapshot != null;

  LiveDataState copyWith({
    SiteSnapshot? snapshot,
    bool? loading,
    bool? refreshing,
    bool? isOffline,
    bool? realtimeHealthy,
    AppError? lastError,
    bool clearError = false,
    bool? loadedFromCache,
    bool? hasLoadedFromServer,
  }) {
    return LiveDataState(
      snapshot: snapshot ?? this.snapshot,
      loading: loading ?? this.loading,
      refreshing: refreshing ?? this.refreshing,
      isOffline: isOffline ?? this.isOffline,
      realtimeHealthy: realtimeHealthy ?? this.realtimeHealthy,
      lastError: clearError ? null : (lastError ?? this.lastError),
      loadedFromCache: loadedFromCache ?? this.loadedFromCache,
      lastSyncedAt: lastSyncedAt,
      hasLoadedFromServer: hasLoadedFromServer ?? this.hasLoadedFromServer,
    );
  }
}

/// Loads cached data first, then fetches from Supabase, subscribes to
/// Realtime on `site:{site_id}` with a debounced refresh, and falls back to
/// 3 s foreground polling while the Realtime channel is unhealthy.
///
/// Writes back to the offline cache on every successful refresh/mutation.
/// Never queues commands while offline (commands go straight to the RPC).
class LiveDataController extends Notifier<LiveDataState> {
  static const Duration realtimeDebounce = Duration(milliseconds: 400);

  int _generation = 0;
  Timer? _pollTimer;
  Timer? _debounceTimer;
  bool _inFlight = false;
  bool _pendingRefresh = false;

  @override
  LiveDataState build() {
    final generation = ++_generation;
    _cancelResources();
    final auth = ref.watch(authControllerProvider.select((s) => s.status));
    final realtime = ref.read(realtimeServiceProvider);

    ref.onDispose(() {
      if (generation == _generation) {
        _cancelResources();
        unawaited(realtime.unsubscribe());
      }
    });

    if (auth != AuthStatus.signedIn) {
      return const LiveDataState();
    }

    final config = ref.read(appConfigProvider);
    final cached = ref.read(cacheProvider).read(config.siteId);
    final initial = LiveDataState(
      snapshot: cached,
      loading: cached == null,
      loadedFromCache: cached != null,
    );
    Future.microtask(() => _begin(generation));
    return initial;
  }

  void _cancelResources() {
    _pollTimer?.cancel();
    _pollTimer = null;
    _debounceTimer?.cancel();
    _debounceTimer = null;
    _inFlight = false;
    _pendingRefresh = false;
  }

  Future<void> _begin(int generation) async {
    if (generation != _generation) return;
    await refresh();
    if (generation != _generation) return;
    _subscribeRealtime(generation);
    _startPolling(generation);
    _scheduleDebouncedRefresh();
  }

  void _subscribeRealtime(int generation) {
    final config = ref.read(appConfigProvider);
    final realtime = ref.read(realtimeServiceProvider);
    realtime.subscribeSite(
      siteId: config.siteId,
      onTableChange: (table) {
        if (generation != _generation) return;
        _scheduleDebouncedRefresh();
      },
      onHealth: (healthy) {
        if (generation != _generation) return;
        final wasHealthy = state.realtimeHealthy;
        if (wasHealthy != healthy) {
          state = state.copyWith(realtimeHealthy: healthy);
        }
        if (healthy && !wasHealthy) {
          _scheduleDebouncedRefresh();
        }
      },
    );
  }

  void _startPolling(int generation) {
    final interval = ref.read(pollingIntervalProvider);
    if (interval == null) return;
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(interval, (_) {
      if (generation != _generation) return;
      if (!state.realtimeHealthy || state.isOffline) {
        unawaited(refresh());
      }
    });
  }

  void _scheduleDebouncedRefresh() {
    _debounceTimer?.cancel();
    _debounceTimer = Timer(realtimeDebounce, () {
      _debounceTimer = null;
      unawaited(refresh());
    });
  }

  /// Refetches everything for the active site. Safe to call repeatedly;
  /// overlapping requests collapse into one follow-up refresh.
  Future<void> refresh() async {
    final generation = _generation;
    if (ref.read(authControllerProvider).status != AuthStatus.signedIn) return;
    if (_inFlight) {
      _pendingRefresh = true;
      return;
    }
    _inFlight = true;
    if (state.snapshot == null) {
      state = state.copyWith(loading: true, refreshing: true);
    } else {
      state = state.copyWith(refreshing: true);
    }

    final config = ref.read(appConfigProvider);
    final siteId = config.siteId;
    final deviceId = config.effectiveDeviceId;
    try {
      final repo = ref.read(dataRepositoryProvider);
      final results = await Future.wait<Object?>([
        repo.fetchSiteContext(siteId),
        repo.fetchDevice(siteId, deviceId),
        repo.fetchDeviceConfig(deviceId),
        repo.fetchLatestState(siteId, deviceId),
        repo.fetchAlerts(siteId),
        repo.fetchCommands(siteId, deviceId),
        repo.fetchWaterTests(siteId),
        repo.fetchFlowCalibrations(siteId),
        repo.fetchTrialSummary(siteId, deviceId),
      ]);
      if (generation != _generation) return;
      final now = ref.read(nowProvider)();
      final snapshot = SiteSnapshot(
        context: results[0]! as SiteContext,
        device: results[1] as Device?,
        config: results[2] as DeviceConfig?,
        stateSnapshot: results[3] as DeviceStateSnapshot?,
        alerts: (results[4] as List).cast<Alert>(),
        commands: (results[5] as List).cast<Command>(),
        waterTests: (results[6] as List).cast<WaterTest>(),
        trialSummary: results[8] as TrialSummary?,
        flowLpmByZone: (results[7] as Map).cast<int, double>(),
        savedAt: now,
      );
      state = LiveDataState(
        snapshot: snapshot,
        loading: false,
        refreshing: false,
        isOffline: false,
        realtimeHealthy: state.realtimeHealthy,
        loadedFromCache: false,
        lastSyncedAt: now,
        hasLoadedFromServer: true,
      );
      unawaited(ref.read(cacheProvider).write(snapshot));
    } catch (error) {
      if (generation != _generation) return;
      final appError = mapError(error);
      state = LiveDataState(
        snapshot: state.snapshot,
        loading: false,
        refreshing: false,
        isOffline: appError.isOffline || state.isOffline,
        realtimeHealthy: state.realtimeHealthy,
        lastError: appError,
        loadedFromCache: state.loadedFromCache,
        lastSyncedAt: state.lastSyncedAt,
        hasLoadedFromServer: state.hasLoadedFromServer,
      );
    } finally {
      _inFlight = false;
      if (_pendingRefresh && generation == _generation) {
        _pendingRefresh = false;
        // Defer to avoid re-entrancy from the same async stack.
        Future.microtask(() {
          if (generation == _generation) unawaited(refresh());
        });
      }
    }
  }

  void _applySnapshot(SiteSnapshot next) {
    final current = state;
    state = LiveDataState(
      snapshot: next,
      loading: false,
      refreshing: current.refreshing,
      isOffline: current.isOffline,
      realtimeHealthy: current.realtimeHealthy,
      lastError: current.lastError,
      loadedFromCache: current.loadedFromCache,
      lastSyncedAt: current.lastSyncedAt,
      hasLoadedFromServer: current.hasLoadedFromServer,
    );
    unawaited(ref.read(cacheProvider).write(next));
  }

  /// Acknowledges an alert via RPC and merges the returned row.
  Future<Alert> ackAlert(String alertId) async {
    final updated = await ref.read(dataRepositoryProvider).ackAlert(alertId);
    final snap = state.snapshot;
    if (snap != null) {
      final alerts = [
        for (final a in snap.alerts) a.id == updated.id ? updated : a,
      ];
      if (!alerts.any((a) => a.id == updated.id)) alerts.add(updated);
      _sortAlerts(alerts);
      _applySnapshot(
        snap.copyWith(alerts: alerts, savedAt: ref.read(nowProvider)()),
      );
    }
    return updated;
  }

  /// Logs a water test via RPC, merges the new test + any raised alerts, and
  /// updates the cache. Never queues while offline: the RPC fails offline.
  Future<WaterTestResult> logWaterTest(WaterTestInput input) async {
    final config = ref.read(appConfigProvider);
    if (state.isOffline) {
      throw const AppError(code: AppErrorCode.offline);
    }
    final result = await ref
        .read(dataRepositoryProvider)
        .logWaterTest(siteId: config.siteId, input: input);
    final snap = state.snapshot;
    if (snap != null) {
      final tests = [
        result.test,
        ...snap.waterTests.where((t) => t.id != result.test.id),
      ]..sort((a, b) => b.testedAt.compareTo(a.testedAt));
      final alertsById = <String, Alert>{
        for (final a in snap.alerts) a.id: a,
        for (final a in result.alerts) a.id: a,
      };
      final alerts = alertsById.values.toList();
      _sortAlerts(alerts);
      _applySnapshot(
        snap.copyWith(
          waterTests: tests,
          alerts: alerts,
          savedAt: ref.read(nowProvider)(),
        ),
      );
    }
    return result;
  }

  void _sortAlerts(List<Alert> alerts) {
    alerts.sort((a, b) {
      final at = a.openedAt ?? DateTime.fromMillisecondsSinceEpoch(0);
      final bt = b.openedAt ?? DateTime.fromMillisecondsSinceEpoch(0);
      return bt.compareTo(at);
    });
  }

  /// Merges a newly issued or updated command row into the snapshot + cache.
  void upsertCommand(Command command) {
    final snap = state.snapshot;
    if (snap == null) return;
    final commands =
        [command, ...snap.commands.where((c) => c.id != command.id)]
          ..sort((a, b) {
            final at = a.issuedAt ?? DateTime.fromMillisecondsSinceEpoch(0);
            final bt = b.issuedAt ?? DateTime.fromMillisecondsSinceEpoch(0);
            return bt.compareTo(at);
          });
    _applySnapshot(
      snap.copyWith(commands: commands, savedAt: ref.read(nowProvider)()),
    );
  }
}

final liveDataProvider = NotifierProvider<LiveDataController, LiveDataState>(
  LiveDataController.new,
);
