import 'dart:async';

import 'package:supabase_flutter/supabase_flutter.dart';

/// Tables the app listens to on the `site:{site_id}` Realtime channel.
abstract final class RealtimeTables {
  static const String deviceStateLatest = 'device_state_latest';
  static const String alerts = 'alerts';
  static const String commands = 'commands';
  static const String actuatorDaily = 'actuator_daily';

  static const List<String> all = [
    deviceStateLatest,
    alerts,
    commands,
    actuatorDaily,
  ];
}

/// Realtime boundary. The live-data controller debounces [onTableChange] and
/// falls back to 3 s polling while [onHealth] is false.
abstract class RealtimeService {
  /// Subscribes to postgres_changes on the four H0 tables for [siteId].
  ///
  /// [onTableChange] fires for every INSERT/UPDATE/DELETE; [onHealth] reports
  /// whether the channel is currently subscribed.
  void subscribeSite({
    required String siteId,
    required void Function(String table) onTableChange,
    required void Function(bool healthy) onHealth,
  });

  /// Removes the active channel (used on sign-out/dispose).
  Future<void> unsubscribe();
}

/// Supabase Realtime implementation using one channel `site:{site_id}`.
class SupabaseRealtimeService implements RealtimeService {
  SupabaseRealtimeService(this._client);

  final SupabaseClient _client;
  RealtimeChannel? _channel;
  int _generation = 0;

  @override
  void subscribeSite({
    required String siteId,
    required void Function(String table) onTableChange,
    required void Function(bool healthy) onHealth,
  }) {
    final generation = ++_generation;
    final previous = _channel;
    _channel = null;
    if (previous != null) {
      unawaited(_client.removeChannel(previous));
    }

    final filter = PostgresChangeFilter(
      type: PostgresChangeFilterType.eq,
      column: 'site_id',
      value: siteId,
    );

    var channel = _client.channel('site:$siteId');
    for (final table in RealtimeTables.all) {
      channel = channel.onPostgresChanges(
        event: PostgresChangeEvent.all,
        schema: 'public',
        table: table,
        filter: filter,
        callback: (_) {
          if (generation != _generation) return;
          onTableChange(table);
        },
      );
    }

    _channel = channel;
    channel.subscribe((status, error) {
      if (generation != _generation) return;
      onHealth(status == RealtimeSubscribeStatus.subscribed);
    });
  }

  @override
  Future<void> unsubscribe() async {
    _generation++;
    final channel = _channel;
    _channel = null;
    if (channel != null) {
      try {
        await _client.removeChannel(channel);
      } catch (_) {
        // Best effort: the channel is already dropped locally.
      }
    }
  }
}
