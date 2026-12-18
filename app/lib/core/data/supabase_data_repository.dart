import 'dart:convert';

import 'package:supabase_flutter/supabase_flutter.dart';

import '../models/alert.dart';
import '../models/command.dart';
import '../models/device.dart';
import '../models/device_state.dart';
import '../models/json_utils.dart';
import '../models/site.dart';
import '../models/trial.dart';
import '../models/water_test.dart';
import '../network/error_mapper.dart';
import 'data_repository.dart';

/// Supabase implementation of [DataRepository] (PostgREST selects + RPCs).
class SupabaseDataRepository implements DataRepository {
  SupabaseDataRepository(this._client);

  final SupabaseClient _client;

  static const _siteColumns =
      'id, org_id, name, timezone, locale_default, livestock_mode, is_demo';
  static const _deviceColumns =
      'id, site_id, name, hardware_rev, source, online, last_seen_at, '
      'firmware_version, config_applied_version, config_applied_hash';
  static const _deviceConfigColumns =
      'device_id, site_id, config_version, config_hash, config';
  static const _stateColumns =
      'device_id, site_id, boot_id, seq, device_ts, received_at, source, state';
  static const _alertColumns =
      'id, site_id, device_id, code, severity, status, source, dedupe_key, '
      'opened_at, last_seen_at, acknowledged_at, acknowledged_by, '
      'resolved_at, resolution_note, context';
  static const _commandColumns =
      'id, site_id, device_id, type, target, params, status, reason_code, '
      'issued_by, issued_at, expires_at, sent_at, acked_at, completed_at';
  static const _waterTestColumns =
      'id, site_id, tested_at, ph, ammonia_ppm, nitrite_ppm, temp_c, notes, '
      'is_demo, created_by, created_at';

  @override
  Future<SiteContext> fetchSiteContext(String siteId) async {
    try {
      final row = await _client
          .from('sites')
          .select(_siteColumns)
          .eq('id', siteId)
          .maybeSingle();
      if (row == null) {
        throw const AppException(AppErrorCode.notFound);
      }
      final userId = _client.auth.currentUser?.id;
      SiteRole role = SiteRole.unknown;
      if (userId != null) {
        final member = await _client
            .from('site_members')
            .select('role')
            .eq('site_id', siteId)
            .eq('user_id', userId)
            .maybeSingle();
        role = SiteRole.fromWire(asStringOrNull(member?['role']));
      }
      return SiteContext(site: Site.fromJson(row), role: role);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<Device?> fetchDevice(String siteId, String deviceId) async {
    try {
      final row = await _client
          .from('devices')
          .select(_deviceColumns)
          .eq('site_id', siteId)
          .eq('id', deviceId)
          .maybeSingle();
      return row == null ? null : Device.fromJson(row);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<DeviceConfig?> fetchDeviceConfig(String deviceId) async {
    try {
      final row = await _client
          .from('device_configs')
          .select(_deviceConfigColumns)
          .eq('device_id', deviceId)
          .maybeSingle();
      if (row == null) return null;
      return DeviceConfig.fromJson(row);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<DeviceStateSnapshot?> fetchLatestState(
    String siteId,
    String deviceId,
  ) async {
    try {
      final row = await _client
          .from('device_state_latest')
          .select(_stateColumns)
          .eq('site_id', siteId)
          .eq('device_id', deviceId)
          .maybeSingle();
      return row == null ? null : DeviceStateSnapshot.fromRow(row);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<List<Alert>> fetchAlerts(String siteId) async {
    try {
      final resolvedSince = DateTime.now()
          .toUtc()
          .subtract(const Duration(days: 30))
          .toIso8601String();
      final rows = await _client
          .from('alerts')
          .select(_alertColumns)
          .eq('site_id', siteId)
          .or(
            'status.in.(open,acknowledged),'
            'and(status.eq.resolved,resolved_at.gte.$resolvedSince)',
          )
          .order('opened_at', ascending: false)
          .limit(50);
      return asList(rows)
          .map((e) => Alert.fromJson(asMap(e)))
          .toList(growable: false);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<List<Command>> fetchCommands(String siteId, String deviceId) async {
    try {
      final rows = await _client
          .from('commands')
          .select(_commandColumns)
          .eq('site_id', siteId)
          .eq('device_id', deviceId)
          .order('issued_at', ascending: false)
          .limit(50);
      return asList(rows)
          .map((e) => Command.fromJson(asMap(e)))
          .toList(growable: false);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<List<WaterTest>> fetchWaterTests(String siteId) async {
    try {
      final rows = await _client
          .from('water_tests')
          .select(_waterTestColumns)
          .eq('site_id', siteId)
          .order('tested_at', ascending: false)
          .limit(50);
      return asList(rows)
          .map((e) => WaterTest.fromJson(asMap(e)))
          .toList(growable: false);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<Map<int, double>> fetchFlowCalibrations(String siteId) async {
    try {
      final rows = await _client
          .from('flow_calibrations')
          .select('zone, l_per_min, measured_at, is_demo')
          .eq('site_id', siteId)
          .order('measured_at', ascending: false);
      final latest = <int, double>{};
      for (final row in asList(rows)) {
        final map = asMap(row);
        final zone = asIntOrNull(map['zone']);
        final lpm = asDoubleOrNull(map['l_per_min']);
        if (zone == null || lpm == null || lpm <= 0) continue;
        latest.putIfAbsent(zone, () => lpm);
      }
      return latest;
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<TrialSummary?> fetchTrialSummary(
    String siteId,
    String deviceId,
  ) async {
    try {
      final trial = await _client
          .from('trials')
          .select('id')
          .eq('site_id', siteId)
          .order('created_at', ascending: false)
          .limit(1)
          .maybeSingle();
      final trialId = trial == null ? null : asStringOrNull(trial['id']);
      if (trialId == null || trialId.isEmpty) return null;
      final dynamic data = await _client.rpc(
        'get_trial_summary',
        params: {'p_trial_id': trialId},
      );
      final map = _decodeMap(data);
      if (map.isEmpty) return null;
      return TrialSummary.fromJson(map);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<Command> requestCommand({
    required String cmdId,
    required String deviceId,
    required String type,
    String? target,
    required Map<String, dynamic> params,
  }) async {
    try {
      final dynamic row = await _client.rpc(
        'request_command',
        params: {
          'p_cmd_id': cmdId,
          'p_device_id': deviceId,
          'p_type': type,
          'p_target': target,
          'p_params': params,
        },
      );
      final map = _decodeMap(row);
      if (map.isEmpty) {
        throw const AppException(AppErrorCode.internal);
      }
      return Command.fromJson(map);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<Alert> ackAlert(String alertId) async {
    try {
      final dynamic row = await _client.rpc(
        'ack_alert',
        params: {'p_alert_id': alertId},
      );
      final map = _decodeMap(row);
      if (map.isEmpty) {
        throw const AppException(AppErrorCode.internal);
      }
      return Alert.fromJson(map);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<WaterTestResult> logWaterTest({
    required String siteId,
    required WaterTestInput input,
  }) async {
    try {
      final dynamic data = await _client.rpc(
        'log_water_test',
        params: {
          'p_site_id': siteId,
          'p_tested_at': input.testedAt.toUtc().toIso8601String(),
          'p_ph': input.ph,
          'p_ammonia_ppm': input.ammoniaPpm,
          'p_nitrite_ppm': input.nitritePpm,
          'p_temp_c': input.tempC,
          'p_notes': input.notes,
        },
      );
      final map = _decodeMap(data);
      final test = WaterTest.fromJson(asMap(map['test']));
      final alerts = asList(map['alerts'])
          .map((e) => Alert.fromJson(asMap(e)))
          .toList(growable: false);
      return WaterTestResult(test: test, alerts: alerts);
    } catch (error) {
      throw mapError(error);
    }
  }

  Map<String, dynamic> _decodeMap(dynamic data) {
    if (data is Map) {
      return data.map((key, value) => MapEntry(key.toString(), value));
    }
    if (data is String && data.trim().isNotEmpty) {
      try {
        final decoded = jsonDecode(data);
        if (decoded is Map) {
          return decoded.map((key, value) => MapEntry(key.toString(), value));
        }
      } catch (_) {
        // fall through to empty
      }
    }
    if (data is List && data.isNotEmpty && data.first is Map) {
      return asMap(data.first);
    }
    return const <String, dynamic>{};
  }
}
