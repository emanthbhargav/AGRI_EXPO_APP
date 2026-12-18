import 'package:flutter/foundation.dart';

import '../../l10n/generated/app_localizations.dart';
import 'error_mapper.dart';

/// Localized error copy for [AppError] (doc 02 §14.3 copy map). The raw
/// transport text is never shown; only the optional support code.
@immutable
class LocalizedError {
  const LocalizedError({
    required this.title,
    required this.body,
    this.supportCode,
  });

  final String title;
  final String body;
  final String? supportCode;
}

/// Resolves localized title/body for any thrown object. Unknown errors map to
/// the generic internal error with a support code.
LocalizedError localizeError(AppLocalizations l10n, Object error) {
  final appError = error is AppError ? error : mapError(error);
  return localizeAppError(l10n, appError);
}

LocalizedError localizeAppError(AppLocalizations l10n, AppError error) {
  final code = error.code;
  final support = error.supportCode ?? error.code;
  switch (code) {
    case AppErrorCode.offline:
      return LocalizedError(
        title: l10n.errOfflineTitle,
        body: l10n.errOfflineBody,
        supportCode: error.supportCode,
      );
    case AppErrorCode.unauthenticated:
      return LocalizedError(
        title: l10n.errUnauthenticatedTitle,
        body: l10n.errUnauthenticatedBody,
        supportCode: error.supportCode,
      );
    case AppErrorCode.forbidden:
      return LocalizedError(
        title: l10n.errForbiddenTitle,
        body: l10n.errForbiddenBody,
        supportCode: support,
      );
    case AppErrorCode.notFound:
      return LocalizedError(
        title: l10n.errNotFoundTitle,
        body: l10n.errNotFoundBody,
        supportCode: support,
      );
    case AppErrorCode.conflict:
      return LocalizedError(
        title: l10n.errConflictTitle,
        body: l10n.errConflictBody,
        supportCode: support,
      );
    case AppErrorCode.validationError:
    case AppErrorCode.invalidParams:
    case AppErrorCode.invalidCommand:
    case AppErrorCode.invalidDuration:
      return LocalizedError(
        title: l10n.errValidationTitle,
        body: l10n.errValidationBody,
        supportCode: support,
      );
    case AppErrorCode.durationExceedsLimit:
      return LocalizedError(
        title: l10n.errValidationTitle,
        body: l10n.errDurationBody(max: 60),
        supportCode: support,
      );
    case AppErrorCode.waterTestRange:
      return LocalizedError(
        title: l10n.errWaterTestRangeTitle,
        body: l10n.errWaterTestRangeBody,
        supportCode: support,
      );
    case AppErrorCode.deviceOffline:
      return LocalizedError(
        title: l10n.errDeviceOfflineTitle,
        body: l10n.errDeviceOfflineBody,
        supportCode: support,
      );
    case AppErrorCode.livestockProtected:
      return LocalizedError(
        title: l10n.errLivestockProtectedTitle,
        body: l10n.errLivestockProtectedBody,
        supportCode: support,
      );
    case AppErrorCode.commandExpired:
      return LocalizedError(
        title: l10n.errCommandExpiredTitle,
        body: l10n.errCommandExpiredBody,
        supportCode: support,
      );
    case AppErrorCode.rateLimited:
      return LocalizedError(
        title: l10n.errRateLimitedTitle,
        body: l10n.errRateLimitedBody,
        supportCode: support,
      );
    case AppErrorCode.emailNotConfirmed:
      return LocalizedError(
        title: l10n.errEmailNotConfirmedTitle,
        body: l10n.errEmailNotConfirmedBody,
        supportCode: support,
      );
    case AppErrorCode.invalidCredentials:
      return LocalizedError(
        title: l10n.signInInvalidCredentialsTitle,
        body: l10n.signInInvalidCredentialsBody,
        supportCode: support,
      );
    case AppErrorCode.modeNotAllowed:
      return LocalizedError(
        title: l10n.errValidationTitle,
        body: l10n.errModeNotAllowedBody,
        supportCode: support,
      );
    case AppErrorCode.alreadyRunning:
      return LocalizedError(
        title: l10n.errConflictTitle,
        body: l10n.errAlreadyRunningBody,
        supportCode: support,
      );
    case AppErrorCode.clockUnsynced:
      return LocalizedError(
        title: l10n.errConflictTitle,
        body: l10n.errClockBody,
        supportCode: support,
      );
    case AppErrorCode.lowRainWater:
      return LocalizedError(
        title: l10n.commandRejectedTitle,
        body: l10n.commandPumpNotStartedRainLow,
        supportCode: support,
      );
    case AppErrorCode.estopEngaged:
    case AppErrorCode.sumpLow:
    case AppErrorCode.ioExpanderFault:
    case AppErrorCode.dhtInvalid:
    case AppErrorCode.sensorInvalid:
    case AppErrorCode.dailyLimit:
    case AppErrorCode.cooldown:
    case AppErrorCode.staleCommand:
    case AppErrorCode.unknownTarget:
    case AppErrorCode.unknownCommand:
    case AppErrorCode.maintenanceRequired:
    case AppErrorCode.notPaused:
    case AppErrorCode.completionTimeout:
      return LocalizedError(
        title: l10n.commandRejectedTitle,
        body: l10n.commandRejectedReason(reason: localizeReason(l10n, code)),
        supportCode: support,
      );
    case AppErrorCode.internal:
      return LocalizedError(
        title: l10n.errInternalTitle,
        body: l10n.errInternalBody(code: support),
        supportCode: support,
      );
    default:
      return LocalizedError(
        title: l10n.errUnknownTitle,
        body: l10n.errUnknownBody,
        supportCode: support,
      );
  }
}

/// Localized text for a device/worker reason code (doc 05 §7.3).
String localizeReason(AppLocalizations l10n, String? reasonCode) {
  switch (reasonCode) {
    case AppErrorCode.lowRainWater:
      return l10n.reasonLowRainWater;
    case AppErrorCode.sumpLow:
      return l10n.reasonSumpLow;
    case AppErrorCode.estopEngaged:
      return l10n.reasonEstop;
    case AppErrorCode.ioExpanderFault:
      return l10n.reasonExpanderFault;
    case AppErrorCode.dhtInvalid:
      return l10n.reasonDhtInvalid;
    case AppErrorCode.sensorInvalid:
      return l10n.reasonSensorInvalid;
    case AppErrorCode.deviceOffline:
      return l10n.reasonDeviceOffline;
    case AppErrorCode.commandExpired:
      return l10n.reasonCommandExpired;
    case AppErrorCode.clockUnsynced:
      return l10n.reasonClockUnsynced;
    case AppErrorCode.alreadyRunning:
      return l10n.reasonAlreadyRunning;
    case AppErrorCode.modeNotAllowed:
    case AppErrorCode.maintenanceRequired:
      return l10n.reasonModeNotAllowed;
    case AppErrorCode.durationExceedsLimit:
      return l10n.reasonDurationExceedsLimit;
    case AppErrorCode.invalidParams:
    case AppErrorCode.invalidCommand:
    case AppErrorCode.invalidDuration:
    case AppErrorCode.unknownTarget:
    case AppErrorCode.unknownCommand:
    case AppErrorCode.staleCommand:
      return l10n.reasonInvalidParams;
    case AppErrorCode.completionTimeout:
      return l10n.reasonCompletionTimeout;
    case AppErrorCode.livestockProtected:
      return l10n.reasonLivestockProtected;
    case AppErrorCode.dailyLimit:
      return l10n.reasonDailyLimit;
    case AppErrorCode.cooldown:
      return l10n.reasonCooldown;
    default:
      return l10n.reasonGeneric;
  }
}
