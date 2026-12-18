import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

/// Error codes surfaced by the app. Never show raw DB/HTTP text to users.
///
/// RPC errors use `FL:<CODE>` (doc 05 §12.1); direct PostgREST/HTTP errors are
/// mapped by status/SQLSTATE. Reason codes from doc 05 §7.3 keep their wire
/// names so the same localization table serves alerts and command failures.
abstract final class AppErrorCode {
  // Generic / transport
  static const String offline = 'OFFLINE';
  static const String internal = 'INTERNAL';
  static const String unknown = 'UNKNOWN';

  // Auth
  static const String invalidCredentials = 'INVALID_CREDENTIALS';
  static const String unauthenticated = 'UNAUTHENTICATED';
  static const String emailNotConfirmed = 'EMAIL_NOT_CONFIRMED';

  // RPC / data
  static const String forbidden = 'FORBIDDEN';
  static const String notFound = 'NOT_FOUND';
  static const String conflict = 'CONFLICT';
  static const String validationError = 'VALIDATION_ERROR';
  static const String waterTestRange = 'WATER_TEST_RANGE';
  static const String deviceOffline = 'DEVICE_OFFLINE';
  static const String livestockProtected = 'LIVESTOCK_PROTECTED';
  static const String commandExpired = 'COMMAND_EXPIRED';
  static const String rateLimited = 'RATE_LIMITED';

  // Device / edge reason codes (doc 05 §7.3) that may surface via RPC or acks
  static const String lowRainWater = 'LOW_RAIN_WATER';
  static const String sumpLow = 'SUMP_LOW';
  static const String estopEngaged = 'E_STOP_ENGAGED';
  static const String ioExpanderFault = 'IO_EXPANDER_FAULT';
  static const String dhtInvalid = 'DHT_INVALID';
  static const String sensorInvalid = 'SENSOR_INVALID';
  static const String clockUnsynced = 'CLOCK_UNSYNCED';
  static const String staleCommand = 'STALE_COMMAND';
  static const String invalidCommand = 'INVALID_COMMAND';
  static const String invalidParams = 'INVALID_PARAMS';
  static const String unknownCommand = 'UNKNOWN_COMMAND';
  static const String unknownTarget = 'UNKNOWN_TARGET';
  static const String durationExceedsLimit = 'DURATION_EXCEEDS_LIMIT';
  static const String invalidDuration = 'INVALID_DURATION';
  static const String alreadyRunning = 'ALREADY_RUNNING';
  static const String modeNotAllowed = 'MODE_NOT_ALLOWED';
  static const String maintenanceRequired = 'MAINTENANCE_REQUIRED';
  static const String notPaused = 'NOT_PAUSED';
  static const String completionTimeout = 'COMPLETION_TIMEOUT';
  static const String dailyLimit = 'DAILY_LIMIT';
  static const String cooldown = 'COOLDOWN';

  /// All `FL:` codes defined by the contract (doc 05 §7.3 + §12.1).
  static const Set<String> knownCodes = {
    offline,
    internal,
    invalidCredentials,
    unauthenticated,
    emailNotConfirmed,
    forbidden,
    notFound,
    conflict,
    validationError,
    waterTestRange,
    deviceOffline,
    livestockProtected,
    commandExpired,
    rateLimited,
    lowRainWater,
    sumpLow,
    estopEngaged,
    ioExpanderFault,
    dhtInvalid,
    sensorInvalid,
    clockUnsynced,
    staleCommand,
    invalidCommand,
    invalidParams,
    unknownCommand,
    unknownTarget,
    durationExceedsLimit,
    invalidDuration,
    alreadyRunning,
    modeNotAllowed,
    maintenanceRequired,
    notPaused,
    completionTimeout,
    dailyLimit,
    cooldown,
  };
}

/// Typed, localized-ready error. [detail] is machine-safe debug detail and is
/// never rendered raw in the UI.
@immutable
class AppError implements Exception {
  const AppError({
    required this.code,
    this.supportCode,
    this.detail,
    this.httpStatus,
  });

  final String code;
  final String? supportCode;
  final String? detail;
  final int? httpStatus;

  bool get isOffline => code == AppErrorCode.offline;
  bool get isUnauthenticated => code == AppErrorCode.unauthenticated;

  AppError withSupportCode(String? value) => AppError(
    code: code,
    supportCode: supportCode ?? value,
    detail: detail,
    httpStatus: httpStatus,
  );

  @override
  String toString() =>
      'AppError(code: $code, supportCode: $supportCode, httpStatus: $httpStatus)';
}

/// Internal exception used by repositories/services to carry an already-mapped
/// code (or a local validation failure such as `LOCAL_VALIDATION`).
class AppException implements Exception {
  const AppException(this.code, {this.supportCode, this.detail});

  final String code;
  final String? supportCode;
  final String? detail;

  @override
  String toString() => 'AppException($code)';
}

final RegExp _flPattern = RegExp(r'FL:([A-Z][A-Z0-9_]*)');

const Set<String> _networkHints = {
  'socketexception',
  'failed host lookup',
  'clientexception',
  'connection refused',
  'connection reset',
  'connection closed',
  'network is unreachable',
  'no address associated',
  'handshakeexception',
  'failed to fetch',
  'xmlhttprequest error',
  'timed out',
  'timeout',
  'offline',
  'networkerror',
  'err_internet_disconnected',
};

/// Maps any thrown object (RPC, PostgREST, Auth, network) to an [AppError].
///
/// Rules (doc 05 §12.1):
///  * `FL:<CODE>` in message/details/code wins.
///  * SQLSTATE `42501` -> FORBIDDEN; `PGRST116` -> NOT_FOUND.
///  * Network failures -> OFFLINE.
///  * Auth `Invalid login credentials` -> INVALID_CREDENTIALS.
///  * HTTP 401/403/404/409/410/422/429/5xx mapped accordingly.
///  * Everything else -> INTERNAL (never the raw text).
AppError mapError(Object error, {String? supportCode}) {
  if (error is AppError) return error.withSupportCode(supportCode);

  String? message;
  String? pgCode;
  String? details;
  int? httpStatus;
  final allText = StringBuffer();

  if (error is AuthException) {
    message = error.message;
    pgCode = error.code;
    httpStatus = int.tryParse(error.statusCode ?? '');
    allText.write('${error.message} ${error.code ?? ''}');
  } else if (error is PostgrestException) {
    message = error.message;
    pgCode = error.code;
    details = error.details?.toString();
    allText.write(
      '${error.message} ${error.code ?? ''} ${error.details ?? ''}',
    );
  } else if (error is AppException) {
    // Local auth wrapper (see auth_repository.dart).
    return AppError(
      code: error.code,
      supportCode: supportCode ?? error.supportCode,
      detail: error.detail,
    );
  } else if (error is TimeoutException) {
    return AppError(
      code: AppErrorCode.offline,
      supportCode: supportCode,
      detail: 'timeout',
    );
  } else {
    // SocketException / HttpException (IO) and browser fetch failures (web)
    // are recognised by the transport hint strings below, so no dart:io import
    // is needed (keeps the app web-compatible for the PC preview build).
    allText.write(error.toString());
  }

  final raw = allText.toString();
  final lower = raw.toLowerCase();

  // 1. Explicit FL:<CODE> marker (Postgres RAISE EXCEPTION 'FL:<CODE>').
  final flMatch = _flPattern.firstMatch(raw);
  if (flMatch != null) {
    return _fromFlCode(
      flMatch.group(1)!,
      supportCode: supportCode,
      detail: details,
    );
  }

  // 2. Network / offline hints.
  for (final hint in _networkHints) {
    if (lower.contains(hint)) {
      return AppError(
        code: AppErrorCode.offline,
        supportCode: supportCode,
        detail: message ?? error.runtimeType.toString(),
      );
    }
  }

  // 3. Auth-specific messages from Supabase GoTrue.
  if (lower.contains('invalid login credentials') ||
      lower.contains('invalid_credentials') ||
      lower.contains('invalid email or password')) {
    return AppError(
      code: AppErrorCode.invalidCredentials,
      supportCode: supportCode,
    );
  }
  if (lower.contains('email not confirmed') ||
      lower.contains('email_not_confirmed')) {
    return AppError(
      code: AppErrorCode.emailNotConfirmed,
      supportCode: supportCode,
    );
  }
  if (lower.contains('user not found') || lower.contains('user_not_found')) {
    return AppError(
      code: AppErrorCode.invalidCredentials,
      supportCode: supportCode,
    );
  }

  // 4. SQLSTATE / PostgREST codes.
  final code = pgCode ?? '';
  switch (code) {
    case '42501':
      return AppError(code: AppErrorCode.forbidden, supportCode: supportCode);
    case 'PGRST116':
      return AppError(code: AppErrorCode.notFound, supportCode: supportCode);
    case 'PGRST301':
    case 'PGRST302':
    case 'PGRST303':
      return AppError(
        code: AppErrorCode.unauthenticated,
        supportCode: supportCode,
        httpStatus: 401,
      );
    case '23505':
      return AppError(code: AppErrorCode.conflict, supportCode: supportCode);
    case '23514':
    case '22P02':
    case '23502':
      return AppError(
        code: AppErrorCode.validationError,
        supportCode: supportCode,
      );
  }
  if (AppErrorCode.knownCodes.contains(code)) {
    return _fromFlCode(code, supportCode: supportCode, detail: details);
  }

  // 5. HTTP status mapping.
  if (httpStatus != null) {
    if (httpStatus == 401) {
      return AppError(
        code: AppErrorCode.unauthenticated,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus == 403) {
      return AppError(
        code: AppErrorCode.forbidden,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus == 404) {
      return AppError(
        code: AppErrorCode.notFound,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus == 409) {
      return AppError(
        code: AppErrorCode.conflict,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus == 410) {
      return AppError(
        code: AppErrorCode.commandExpired,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus == 422) {
      return AppError(
        code: AppErrorCode.validationError,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus == 429) {
      return AppError(
        code: AppErrorCode.rateLimited,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
    if (httpStatus >= 500) {
      return AppError(
        code: AppErrorCode.internal,
        supportCode: supportCode,
        httpStatus: httpStatus,
      );
    }
  }

  // 6. Fallback: generic error; raw text is kept only as safe debug detail.
  return AppError(
    code: AppErrorCode.internal,
    supportCode: supportCode,
    detail: message ?? error.runtimeType.toString(),
    httpStatus: httpStatus,
  );
}

AppError _fromFlCode(String flCode, {String? supportCode, String? detail}) {
  if (AppErrorCode.knownCodes.contains(flCode)) {
    return AppError(code: flCode, supportCode: supportCode, detail: detail);
  }
  return AppError(
    code: AppErrorCode.internal,
    supportCode: supportCode,
    detail: 'FL:$flCode${detail == null ? '' : ' $detail'}',
  );
}
