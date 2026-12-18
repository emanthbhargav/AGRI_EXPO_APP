import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import '../domain/command_lifecycle.dart';
import '../domain/freshness.dart';
import '../domain/zone_status.dart';
import '../models/command.dart';
import '../models/device_state.dart';
import '../network/error_mapper.dart';
import 'app_providers.dart';
import 'live_data_controller.dart';

@immutable
class CommandControllerState {
  const CommandControllerState({
    this.submittingKeys = const <String>{},
    this.lastIssued,
    this.lastError,
    this.lastActionAt,
  });

  /// Busy keys (`irrigation.zone.1`, `irrigation.all`, `mode`) whose RPC is
  /// currently in flight. UI disables simultaneous duplicate submits.
  final Set<String> submittingKeys;

  /// Most recently issued command (optimistic row from `request_command`).
  final Command? lastIssued;

  /// Error from the most recent attempt, if it failed (localized by the UI).
  final AppError? lastError;

  /// Timestamp of the most recent completed attempt (success or failure).
  /// UI can `ref.listen` on this to show a one-shot snackbar.
  final DateTime? lastActionAt;

  bool isSubmitting(String key) => submittingKeys.contains(key);
  bool get isBusy => submittingKeys.isNotEmpty;

  CommandControllerState copyWith({
    Set<String>? submittingKeys,
    Command? lastIssued,
    AppError? lastError,
    bool clearError = false,
    DateTime? lastActionAt,
  }) {
    return CommandControllerState(
      submittingKeys: submittingKeys ?? this.submittingKeys,
      lastIssued: lastIssued ?? this.lastIssued,
      lastError: clearError ? null : (lastError ?? this.lastError),
      lastActionAt: lastActionAt ?? this.lastActionAt,
    );
  }
}

/// Issues H0 commands through `request_command` with in-flight guards.
///
/// H0 UI exposes only `set_mode` (AUTO/MANUAL), `run_actuator` (irrigation
/// zones, 10/30/60 s), `stop_actuator` (irrigation) and `stop_irrigation`
/// (doc 05 §7.2). Commands are never queued offline: the RPC is the only path
/// and fails with `OFFLINE` / `DEVICE_OFFLINE`.
class CommandController extends Notifier<CommandControllerState> {
  static const Uuid _uuid = Uuid();

  @override
  CommandControllerState build() => const CommandControllerState();

  void clearFeedback() {
    if (state.lastError == null && state.lastIssued == null) return;
    state = CommandControllerState(
      submittingKeys: state.submittingKeys,
      lastActionAt: state.lastActionAt,
    );
  }

  /// Starts watering [zone] for [durationS] seconds (5–60 per contract; UI
  /// offers 10/30/60).
  Future<Command?> runZone(int zone, {required int durationS}) async {
    final target = 'irrigation.zone.$zone';
    if (state.submittingKeys.contains(target)) return null;
    final block = _runBlockReason(zone);
    if (block.isBlocked) {
      throw AppError(code: _codeForBlockReason(block));
    }
    if (_busyKeys().contains(target)) {
      throw const AppError(code: AppErrorCode.alreadyRunning);
    }
    return _issue(
      type: 'run_actuator',
      target: target,
      params: {'duration_s': durationS},
      busyKey: target,
    );
  }

  /// Stops one irrigation zone (idempotent at the edge).
  Future<Command?> stopZone(int zone) async {
    final target = 'irrigation.zone.$zone';
    if (state.submittingKeys.contains(target)) return null;
    return _issue(
      type: 'stop_actuator',
      target: target,
      params: const {},
      busyKey: target,
    );
  }

  /// Stops all irrigation pumps and mist. Never changes return pump/aerator.
  Future<Command?> stopAllIrrigation() async {
    const busyKey = 'irrigation.all';
    if (state.submittingKeys.contains(busyKey)) return null;
    return _issue(
      type: 'stop_irrigation',
      target: null,
      params: const {},
      busyKey: busyKey,
    );
  }

  /// Switches the controller between AUTO and MANUAL.
  Future<Command?> setMode(DeviceMode mode) async {
    if (mode != DeviceMode.auto && mode != DeviceMode.manual) {
      throw const AppError(code: AppErrorCode.modeNotAllowed);
    }
    const busyKey = 'mode';
    if (state.submittingKeys.contains(busyKey)) return null;
    final live = ref.read(liveDataProvider);
    if (live.isOffline) {
      throw const AppError(code: AppErrorCode.offline);
    }
    if (!(live.snapshot?.role.canOperate ?? false)) {
      throw const AppError(code: AppErrorCode.forbidden);
    }
    if (_busyKeys().contains(busyKey)) {
      throw const AppError(code: AppErrorCode.alreadyRunning);
    }
    return _issue(
      type: 'set_mode',
      target: null,
      params: {'mode': mode.wire},
      busyKey: busyKey,
    );
  }

  Set<String> _busyKeys() {
    final live = ref.read(liveDataProvider);
    final now = ref.read(nowProvider)();
    return busyCommandKeys(live.snapshot?.commands ?? const [], now: now);
  }

  RunBlockReason _runBlockReason(int zone) {
    final live = ref.read(liveDataProvider);
    final snapshot = live.snapshot;
    final now = ref.read(nowProvider)();
    return manualRunBlockReasonFor(
      zone: zone,
      state: snapshot?.deviceState,
      appOnline: !live.isOffline,
      deviceOnline: isDeviceOnline(snapshot?.device, now),
      canOperate: snapshot?.role.canOperate ?? false,
      zoneConfig: snapshot?.config?.zone(zone),
    );
  }

  String _codeForBlockReason(RunBlockReason reason) {
    switch (reason) {
      case RunBlockReason.offline:
        return AppErrorCode.offline;
      case RunBlockReason.deviceOffline:
        return AppErrorCode.deviceOffline;
      case RunBlockReason.notPermitted:
        return AppErrorCode.forbidden;
      case RunBlockReason.expanderFault:
        return AppErrorCode.ioExpanderFault;
      case RunBlockReason.estop:
        return AppErrorCode.estopEngaged;
      case RunBlockReason.rainTankLow:
        return AppErrorCode.lowRainWater;
      case RunBlockReason.dailyLimit:
        return AppErrorCode.dailyLimit;
      case RunBlockReason.maintenance:
      case RunBlockReason.modeUnknown:
        return AppErrorCode.modeNotAllowed;
      case RunBlockReason.alreadyRunning:
        return AppErrorCode.alreadyRunning;
      case RunBlockReason.clockUnsynced:
        return AppErrorCode.clockUnsynced;
      case RunBlockReason.none:
        return AppErrorCode.internal;
    }
  }

  Future<Command?> _issue({
    required String type,
    required String? target,
    required Map<String, dynamic> params,
    required String busyKey,
  }) async {
    if (state.submittingKeys.contains(busyKey)) return null;
    _setSubmitting(busyKey, true);
    final config = ref.read(appConfigProvider);
    final cmdId = _uuid.v4();
    try {
      final command = await ref
          .read(dataRepositoryProvider)
          .requestCommand(
            cmdId: cmdId,
            deviceId: config.effectiveDeviceId,
            type: type,
            target: target,
            params: params,
          );
      ref.read(liveDataProvider.notifier).upsertCommand(command);
      state = state.copyWith(
        lastIssued: command,
        clearError: true,
        lastActionAt: ref.read(nowProvider)(),
      );
      return command;
    } catch (error) {
      final appError = mapError(error);
      state = state.copyWith(
        lastError: appError,
        lastActionAt: ref.read(nowProvider)(),
      );
      throw appError;
    } finally {
      _setSubmitting(busyKey, false);
    }
  }

  void _setSubmitting(String key, bool submitting) {
    final keys = {...state.submittingKeys};
    if (submitting) {
      keys.add(key);
    } else {
      keys.remove(key);
    }
    state = state.copyWith(submittingKeys: keys);
  }
}

final commandControllerProvider =
    NotifierProvider<CommandController, CommandControllerState>(
      CommandController.new,
    );
