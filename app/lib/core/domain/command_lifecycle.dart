import '../models/command.dart';
import '../models/device_state.dart';

/// UI lifecycle phase of a command, derived from the server row plus
/// authoritative device state.
///
/// Mapping (doc 05 §7.4):
///  * `pending` / `sent`                     -> Sending
///  * `accepted` + device state on == true   -> Running
///  * `accepted` + device state on != true   -> Sending (waiting for device)
///  * `completed`                            -> Completed
///  * `rejected` / `failed` / `expired`      -> error phase
///
/// "Running" is never returned before the authoritative device state says the
/// actuator is on (doc 06 §6 forbidden shortcuts).
enum CommandUiStatus {
  sending,
  running,
  completed,
  rejected,
  failed,
  expired;

  bool get isPendingOrRunning =>
      this == CommandUiStatus.sending || this == CommandUiStatus.running;

  bool get isError =>
      this == CommandUiStatus.rejected ||
      this == CommandUiStatus.failed ||
      this == CommandUiStatus.expired;

  bool get isTerminal => !isPendingOrRunning;
}

/// Maps a command row + authoritative actuator state to the UI phase.
CommandUiStatus? commandUiStatus(
  Command? command, {
  required bool actuatorOn,
  DateTime? now,
}) {
  if (command == null) return null;
  switch (command.status) {
    case CommandStatus.pending:
    case CommandStatus.sent:
      final expiresAt = command.expiresAt;
      if (now != null && expiresAt != null && !now.isBefore(expiresAt)) {
        return CommandUiStatus.expired;
      }
      return CommandUiStatus.sending;
    case CommandStatus.accepted:
      // Authoritative state only: never Running before on == true.
      return actuatorOn ? CommandUiStatus.running : CommandUiStatus.sending;
    case CommandStatus.completed:
      return CommandUiStatus.completed;
    case CommandStatus.rejected:
      return CommandUiStatus.rejected;
    case CommandStatus.failed:
      return CommandUiStatus.failed;
    case CommandStatus.expired:
      return CommandUiStatus.expired;
    case CommandStatus.unknown:
      return CommandUiStatus.failed;
  }
}

/// Most recent command matching [type] and/or [target] in [commands].
///
/// [commands] may be in any order; ordering uses issuedAt (newest first), with
/// the input order as a tie-breaker (the repository returns newest first).
Command? latestCommandFor(
  Iterable<Command> commands, {
  String? type,
  String? target,
  String? id,
}) {
  Command? best;
  for (final c in commands) {
    if (id != null && c.id != id) continue;
    if (type != null && c.type != type) continue;
    if (target != null && (c.target ?? '') != target) continue;
    if (best == null) {
      best = c;
      continue;
    }
    final a = c.issuedAt;
    final b = best.issuedAt;
    if (a != null && b != null && a.isAfter(b)) best = c;
  }
  return best;
}

/// Busy keys for in-flight guards: targets that have a non-terminal command.
///
/// `pending`/`sent` rows past their expiry are ignored (the sweeper will mark
/// them expired). `accepted` rows stay busy until completed/rejected/failed.
/// Keys match [Command.busyKey] (`irrigation.zone.1`, `mode`, `irrigation.all`).
Set<String> busyCommandKeys(Iterable<Command> commands, {DateTime? now}) {
  final keys = <String>{};
  for (final c in commands) {
    switch (c.status) {
      case CommandStatus.pending:
      case CommandStatus.sent:
        final expiresAt = c.expiresAt;
        if (now != null && expiresAt != null && !now.isBefore(expiresAt)) {
          continue;
        }
        keys.add(c.busyKey);
      case CommandStatus.accepted:
        keys.add(c.busyKey);
      case CommandStatus.completed:
      case CommandStatus.rejected:
      case CommandStatus.failed:
      case CommandStatus.expired:
      case CommandStatus.unknown:
        break;
    }
  }
  return keys;
}

/// True when the authoritative state says [target] is on.
bool isTargetRunning(DeviceState? state, String? target) {
  if (state == null || target == null) return false;
  return state.isTargetOn(target);
}
