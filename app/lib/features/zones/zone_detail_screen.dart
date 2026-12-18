import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/domain/command_lifecycle.dart';
import '../../core/domain/flow_estimates.dart';
import '../../core/domain/zone_status.dart';
import '../../core/models/command.dart';
import '../../core/models/device.dart';
import '../../core/models/device_state.dart';
import '../../core/network/error_mapper.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import 'run_sheet.dart';

/// S-04 Zone detail: moisture + threshold, pump control, modes, calibration
/// and rule summary.
class ZoneDetailScreen extends ConsumerStatefulWidget {
  const ZoneDetailScreen({super.key, required this.zone});

  final int zone;

  @override
  ConsumerState<ZoneDetailScreen> createState() => _ZoneDetailScreenState();
}

class _ZoneDetailScreenState extends ConsumerState<ZoneDetailScreen> {
  /// Target mode while a set_mode RPC is in flight, for the pending message.
  DeviceMode? _pendingMode;

  Future<void> _stopZone() async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref
          .read(commandControllerProvider.notifier)
          .stopZone(widget.zone);
    } catch (error) {
      if (!mounted) return;
      messenger.showSnackBar(
        SnackBar(content: Text(localizeError(l10n, error).body)),
      );
    }
  }

  Future<void> _changeMode(DeviceMode target) async {
    final l10n = AppLocalizations.of(context);
    final targetLabel = _modeLabel(l10n, target);
    // Note: the frozen ARB has no dedicated mode-confirmation copy; use the
    // existing localized pending title and automation explanation (see handoff).
    final confirmed = await showConfirmSheet(
      context,
      title: l10n.commandModePending(mode: targetLabel),
      body: l10n.automationsIrrigationExplain,
      confirmLabel: targetLabel,
      cancelLabel: l10n.actionCancel,
      destructive: false,
      icon: _modeIcon(target),
    );
    if (!confirmed || !mounted) return;

    final messenger = ScaffoldMessenger.of(context);
    setState(() => _pendingMode = target);
    try {
      final result =
          await ref.read(commandControllerProvider.notifier).setMode(target);
      if (!mounted) return;
      if (result != null) {
        messenger.showSnackBar(
          SnackBar(
            content: Text(l10n.commandModeChanged(mode: targetLabel)),
          ),
        );
      }
    } catch (error) {
      if (!mounted) return;
      messenger.showSnackBar(
        SnackBar(content: Text(localizeError(l10n, error).body)),
      );
    } finally {
      if (mounted) {
        setState(() => _pendingMode = null);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);

    final appBar = AppBar(
      toolbarHeight: _appBarHeight(context),
      title: Text(
        l10n.zoneName(zone: widget.zone),
        softWrap: true,
        overflow: TextOverflow.visible,
      ),
    );

    final Widget body;
    if (live.snapshot == null && live.loading) {
      body = const _ZoneDetailSkeleton();
    } else if (live.snapshot == null) {
      body = _buildNoData(l10n, live);
    } else {
      body = _buildContent(context, l10n);
    }

    return Scaffold(
      backgroundColor: c.background,
      appBar: appBar,
      body: body,
    );
  }

  Widget _buildNoData(AppLocalizations l10n, LiveDataState live) {
    final error = live.lastError;
    final String title;
    final String body;
    String? supportCode;
    if (live.isOffline) {
      title = l10n.offlineNoCacheTitle;
      body = l10n.offlineNoCacheBody;
    } else if (error != null) {
      final localized = localizeAppError(l10n, error);
      title = localized.title;
      body = localized.body;
      supportCode = localized.supportCode;
    } else {
      title = l10n.homeEmptyTitle;
      body = l10n.homeEmptyBody;
    }
    return ErrorState(
      title: title,
      body: body,
      supportCode: supportCode,
      onRetry: () => ref.read(liveDataProvider.notifier).refresh(),
    );
  }

  Widget _buildContent(BuildContext context, AppLocalizations l10n) {
    final c = context.colors;
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    ref.watch(tickProvider);
    final now = ref.watch(nowProvider)();
    final views = ref.watch(zoneViewsProvider);
    final state = ref.watch(deviceStateProvider);
    final config = ref.watch(deviceConfigProvider);
    final flowLpm = ref.watch(flowLpmByZoneProvider)[widget.zone];
    final canOperate = ref.watch(canOperateProvider);
    final deviceOnline = ref.watch(deviceOnlineProvider);
    final stale = ref.watch(isStaleProvider);
    final commands = ref.watch(commandsProvider);
    final cmdState = ref.watch(commandControllerProvider);
    final live = ref.watch(liveDataProvider);

    final view = views.firstWhere(
      (v) => v.zone == widget.zone,
      orElse: () => buildZoneView(
        zone: widget.zone,
        state: state,
        config: config?.zone(widget.zone),
      ),
    );
    final zoneConfig = config?.zone(widget.zone) ?? ZoneConfig.defaults(widget.zone);

    final target = 'irrigation.zone.${widget.zone}';
    final zoneCommands = commands.where(
      (cmd) => cmd.type == 'run_actuator' || cmd.type == 'stop_actuator',
    );
    final latestZoneCommand = latestCommandFor(zoneCommands, target: target);
    final latestRunCommand =
        latestCommandFor(commands, type: 'run_actuator', target: target);
    final uiStatus = commandUiStatus(
      latestZoneCommand,
      actuatorOn: view.isRunning,
      now: now,
    );
    final submittingZone = cmdState.isSubmitting(target);
    final awaitingStop = latestZoneCommand != null &&
        latestZoneCommand.type == 'stop_actuator' &&
        uiStatus == CommandUiStatus.sending;
    final stopRequested =
        awaitingStop || (submittingZone && view.isRunning);
    final awaitingRun = !view.isRunning &&
        (submittingZone ||
            (latestZoneCommand != null &&
                latestZoneCommand.type == 'run_actuator' &&
                uiStatus == CommandUiStatus.sending));
    final showStop =
        view.isRunning || awaitingRun || awaitingStop || submittingZone;
    final canStop = !submittingZone && !awaitingStop;

    final block = manualRunBlockReasonFor(
      zone: widget.zone,
      state: state,
      appOnline: !live.isOffline,
      deviceOnline: deviceOnline,
      canOperate: canOperate,
      zoneConfig: config?.zone(widget.zone),
    );
    final blockMessage = runBlockMessage(l10n, block);

    final mode = state?.mode;
    final modeSubmitting = cmdState.isSubmitting('mode');
    String? modeDisabledReason;
    if (live.isOffline) {
      modeDisabledReason = l10n.runSheetBlockedOffline;
    } else if (!canOperate) {
      modeDisabledReason = l10n.runSheetBlockedNotPermitted;
    } else if (!deviceOnline) {
      modeDisabledReason = l10n.runSheetBlockedDeviceOffline;
    }
    final activeModeCommand = latestCommandFor(
      commands.where(
        (cmd) => cmd.type == 'set_mode' && cmd.status.isInFlight,
      ),
    );
    DeviceMode? pendingMode = _pendingMode;
    final pendingWire = activeModeCommand?.modeParam;
    if (pendingMode == null && pendingWire != null) {
      pendingMode = DeviceMode.fromWire(pendingWire);
    }

    // --- Moisture card values -------------------------------------------------
    final moistureText = view.moistureRounded == null
        ? '—'
        : '${view.moistureRounded}%';
    final thresholdSemantics = view.moistureRounded == null
        ? l10n.zoneStatusSensorUnavailable
        : l10n.zoneThresholdSemantics(
            zone: widget.zone,
            pct: view.moistureRounded!,
            onBelow: view.onBelowPct.round(),
            offAbove: view.offAbovePct.round(),
          );

    // --- Pump state -----------------------------------------------------------
    final IconData pumpStateIcon;
    final Color pumpStateColor;
    final String pumpStateText;
    if (view.isRunning) {
      if (stale) {
        pumpStateIcon = Icons.hourglass_empty;
        pumpStateColor = c.warning;
        pumpStateText = l10n.zoneWaitingForDevice;
      } else {
        pumpStateIcon = Icons.water_drop;
        pumpStateColor = c.water;
        pumpStateText = l10n.zonePumpRunning(
          remaining: view.actuator.remainingS,
        );
      }
    } else if (submittingZone || uiStatus == CommandUiStatus.sending) {
      if (latestZoneCommand != null &&
          latestZoneCommand.type == 'stop_actuator' &&
          uiStatus == CommandUiStatus.sending) {
        pumpStateIcon = Icons.hourglass_empty;
        pumpStateColor = c.warning;
        pumpStateText = l10n.zoneStopRequested;
      } else if (!submittingZone &&
          latestZoneCommand?.status == CommandStatus.accepted) {
        pumpStateIcon = Icons.hourglass_empty;
        pumpStateColor = c.warning;
        pumpStateText = l10n.zoneWaitingForDevice;
      } else {
        pumpStateIcon = Icons.schedule;
        pumpStateColor = c.textSecondary;
        pumpStateText = l10n.commandSending;
      }
    } else if (uiStatus == CommandUiStatus.completed &&
        latestZoneCommand != null) {
      pumpStateIcon = Icons.check_circle_outline;
      pumpStateColor = c.success;
      pumpStateText = latestZoneCommand.type == 'stop_actuator'
          ? l10n.commandStopped
          : l10n.commandCompleted;
    } else if (uiStatus != null &&
        uiStatus.isError &&
        latestZoneCommand != null) {
      pumpStateIcon = Icons.error_outline;
      pumpStateColor = c.danger;
      pumpStateText = _commandErrorBody(l10n, latestZoneCommand, uiStatus);
    } else {
      pumpStateIcon = Icons.power_settings_new;
      pumpStateColor = c.textSecondary;
      pumpStateText = l10n.waterStatusOff;
    }

    final showProgress = view.isRunning && !stale;
    final runDuration = latestRunCommand?.durationS;
    final progressValue = (runDuration != null && runDuration > 0)
        ? (view.actuator.remainingS / runDuration).clamp(0.0, 1.0).toDouble()
        : null;
    final litres = zoneLitresToday(view.actuator, flowLpm);

    // --- IR state -------------------------------------------------------------
    final IconData irIcon;
    final String irText;
    final Color irIconColor;
    if (!view.ir.valid) {
      irIcon = Icons.sensors_off;
      irText = l10n.zoneIrInvalid;
      irIconColor = c.warning;
    } else if (view.ir.detected) {
      irIcon = Icons.directions_walk;
      irText = l10n.zoneIrMotion;
      irIconColor = c.water;
    } else {
      irIcon = Icons.do_not_disturb_alt;
      irText = l10n.zoneIrNoMotion;
      irIconColor = c.textSecondary;
    }

    return RefreshIndicator(
      onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
      child: SingleChildScrollView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s8),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(
              maxWidth: AppLayout.maxContentWidthMedium,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Moisture + threshold.
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              child: Text(
                                l10n.zoneMoistureLabel,
                                style: AppType.titleMedium.toTextStyle(
                                  color: c.textPrimary,
                                ),
                              ),
                            ),
                            const SizedBox(width: AppSpacing.s2),
                            Flexible(child: _zoneStatusChip(l10n, view)),
                          ],
                        ),
                        const SizedBox(height: AppSpacing.s3),
                        Semantics(
                          label: view.moistureRounded == null
                              ? l10n.zoneStatusSensorUnavailable
                              : '${l10n.zoneMoistureLabel} ${view.moistureRounded}%',
                          child: ExcludeSemantics(
                            child: Text(
                              moistureText,
                              key: const Key('zoneDetailMoisture'),
                              style: AppType.metricLarge.toTextStyle(
                                color: view.sensorValid
                                    ? c.textPrimary
                                    : c.textSecondary,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(height: AppSpacing.s3),
                        ThresholdBar(
                          moisturePct: view.moisturePct,
                          onBelowPct: view.onBelowPct,
                          offAbovePct: view.offAbovePct,
                          semanticsLabel: thresholdSemantics,
                        ),
                        const SizedBox(height: AppSpacing.s2),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              child: Text(
                                l10n.zoneThresholdWaterBelow(
                                  onBelow: view.onBelowPct.round(),
                                ),
                                style: AppType.caption.toTextStyle(
                                  color: c.textSecondary,
                                ),
                              ),
                            ),
                            const SizedBox(width: AppSpacing.s2),
                            Expanded(
                              child: Text(
                                l10n.zoneThresholdStopAt(
                                  offAbove: view.offAbovePct.round(),
                                ),
                                textAlign: TextAlign.end,
                                style: AppType.caption.toTextStyle(
                                  color: c.textSecondary,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: AppSpacing.s3),
                        Text(
                          l10n.zoneSensorRaw(raw: view.soilRaw),
                          style: AppType.caption.toTextStyle(
                            color: c.textSecondary,
                          ),
                        ),
                        if (!view.sensorValid) ...[
                          const SizedBox(height: AppSpacing.s2),
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Icon(
                                Icons.sensors_off,
                                size: AppIconSizes.inline,
                                color: c.warning,
                              ),
                              const SizedBox(width: AppSpacing.s2),
                              Expanded(
                                child: Text(
                                  l10n.zoneSensorInvalidHelper,
                                  style: AppType.bodyMedium.toTextStyle(
                                    color: c.warning,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),

                // Pump card.
                Card(
                  key: const Key('zoneDetailPumpCard'),
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          l10n.zonePumpCardTitle,
                          style: AppType.titleMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.s3),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Padding(
                              padding: const EdgeInsets.only(top: 2),
                              child: Icon(
                                pumpStateIcon,
                                size: AppIconSizes.inline,
                                color: pumpStateColor,
                              ),
                            ),
                            const SizedBox(width: AppSpacing.s2),
                            Expanded(
                              child: Text(
                                pumpStateText,
                                style: AppType.bodyLarge.toTextStyle(
                                  color: view.isRunning && !stale
                                      ? c.textPrimary
                                      : pumpStateColor,
                                ),
                              ),
                            ),
                          ],
                        ),
                        if (showProgress) ...[
                          const SizedBox(height: AppSpacing.s3),
                          Semantics(
                            label: pumpStateText,
                            child: ExcludeSemantics(
                              child: ClipRRect(
                                borderRadius: AppRadius.pillAll,
                                child: LinearProgressIndicator(
                                  value: progressValue,
                                  minHeight: 8,
                                  backgroundColor: c.surfaceStrong,
                                  color: c.water,
                                ),
                              ),
                            ),
                          ),
                        ],
                        if (stopRequested) ...[
                          const SizedBox(height: AppSpacing.s2),
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Icon(
                                Icons.hourglass_empty,
                                size: 16,
                                color: c.warning,
                              ),
                              const SizedBox(width: AppSpacing.s1),
                              Expanded(
                                child: Text(
                                  l10n.zoneStopRequested,
                                  style: AppType.caption.toTextStyle(
                                    color: c.warning,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                        const SizedBox(height: AppSpacing.s4),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    l10n.zoneRunTodayLabel,
                                    style: AppType.caption.toTextStyle(
                                      color: c.textSecondary,
                                    ),
                                  ),
                                  const SizedBox(height: AppSpacing.s1),
                                  Text(
                                    formatRuntime(
                                      l10n,
                                      view.actuator.todayRuntimeS,
                                    ),
                                    style: AppType.titleMedium.toTextStyle(
                                      color: c.textPrimary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(width: AppSpacing.s3),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Wrap(
                                    crossAxisAlignment:
                                        WrapCrossAlignment.center,
                                    spacing: AppSpacing.s2,
                                    runSpacing: AppSpacing.s1,
                                    children: [
                                      Text(
                                        l10n.zoneEstLitresLabel,
                                        style: AppType.caption.toTextStyle(
                                          color: c.textSecondary,
                                        ),
                                      ),
                                      if (litres != null)
                                        StatusChip(
                                          label: l10n.estimatedLabel,
                                          variant: StatusChipVariant.estimated,
                                        ),
                                    ],
                                  ),
                                  const SizedBox(height: AppSpacing.s1),
                                  Text(
                                    litres == null
                                        ? l10n.homeWaterNotCalibrated
                                        : formatLitres(l10n, litres),
                                    style: AppType.titleMedium.toTextStyle(
                                      color: c.textPrimary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: AppSpacing.s4),
                        if (showStop)
                          PrimaryButton(
                            key: const Key('zoneDetailStopButton'),
                            label: l10n.zoneStop,
                            icon: Icons.stop_circle_outlined,
                            loading: stopRequested,
                            onPressed: canStop ? _stopZone : null,
                          )
                        else ...[
                          PrimaryButton(
                            key: const Key('zoneDetailWaterNowButton'),
                            label: l10n.zoneWaterNow,
                            icon: Icons.water_drop_outlined,
                            onPressed: block.isBlocked || submittingZone
                                ? null
                                : () => showRunSheet(
                                      context,
                                      zone: widget.zone,
                                    ),
                          ),
                          if (blockMessage != null) ...[
                            const SizedBox(height: AppSpacing.s2),
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Icon(
                                  Icons.block,
                                  size: 16,
                                  color: c.danger,
                                ),
                                const SizedBox(width: AppSpacing.s1),
                                Expanded(
                                  child: Text(
                                    blockMessage,
                                    key: const Key('zoneDetailBlockedReason'),
                                    style: AppType.bodyMedium.toTextStyle(
                                      color: c.danger,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),

                // Mode selector.
                Card(
                  key: const Key('zoneDetailModeCard'),
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          l10n.zoneStateLabel,
                          style: AppType.titleMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.s3),
                        if (mode == DeviceMode.auto ||
                            mode == DeviceMode.manual) ...[
                          Wrap(
                            spacing: AppSpacing.s2,
                            runSpacing: AppSpacing.s2,
                            children: [
                              _ModeOption(
                                key: const Key('zoneDetailModeAuto'),
                                label: l10n.modeAuto,
                                icon: _modeIcon(DeviceMode.auto),
                                selected: mode == DeviceMode.auto,
                                onTap: mode == DeviceMode.auto ||
                                        modeDisabledReason != null ||
                                        modeSubmitting
                                    ? null
                                    : () => _changeMode(DeviceMode.auto),
                              ),
                              _ModeOption(
                                key: const Key('zoneDetailModeManual'),
                                label: l10n.modeManual,
                                icon: _modeIcon(DeviceMode.manual),
                                selected: mode == DeviceMode.manual,
                                onTap: mode == DeviceMode.manual ||
                                        modeDisabledReason != null ||
                                        modeSubmitting
                                    ? null
                                    : () => _changeMode(DeviceMode.manual),
                              ),
                            ],
                          ),
                          if (modeSubmitting) ...[
                            const SizedBox(height: AppSpacing.s2),
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.center,
                              children: [
                                SizedBox(
                                  width: 14,
                                  height: 14,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: c.primary,
                                  ),
                                ),
                                const SizedBox(width: AppSpacing.s2),
                                Expanded(
                                  child: Text(
                                    pendingMode == null
                                        ? l10n.commandSending
                                        : l10n.commandModePending(
                                            mode: _modeLabel(l10n, pendingMode),
                                          ),
                                    style: AppType.caption.toTextStyle(
                                      color: c.textSecondary,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ],
                          if (modeDisabledReason != null) ...[
                            const SizedBox(height: AppSpacing.s2),
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Icon(
                                  Icons.info_outline,
                                  size: 16,
                                  color: c.warning,
                                ),
                                const SizedBox(width: AppSpacing.s1),
                                Expanded(
                                  child: Text(
                                    modeDisabledReason,
                                    style: AppType.caption.toTextStyle(
                                      color: c.warning,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ] else ...[
                          StatusChip(
                            label: _modeLabel(
                              l10n,
                              mode ?? DeviceMode.unknown,
                            ),
                            variant: mode == DeviceMode.maintenance
                                ? StatusChipVariant.warning
                                : StatusChipVariant.neutral,
                            icon: mode == DeviceMode.maintenance
                                ? Icons.build
                                : Icons.help_outline,
                          ),
                          const SizedBox(height: AppSpacing.s2),
                          Text(
                            mode == DeviceMode.maintenance
                                ? l10n.runSheetBlockedMaintenance
                                : l10n.runSheetBlockedModeUnknown,
                            style: AppType.bodyMedium.toTextStyle(
                              color: c.textSecondary,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),

                // Calibration summary (read-only).
                Card(
                  key: const Key('zoneDetailCalibrationCard'),
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          l10n.zoneCalibrationTitle,
                          style: AppType.titleMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.s1),
                        InfoRow(
                          label: l10n.zoneCalibrationDry,
                          value: '${zoneConfig.dryRaw}',
                        ),
                        InfoRow(
                          label: l10n.zoneCalibrationWet,
                          value: '${zoneConfig.wetRaw}',
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),

                // IR row.
                Card(
                  key: const Key('zoneDetailIrCard'),
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          l10n.zoneIrTitle,
                          style: AppType.titleMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.s2),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Padding(
                              padding: const EdgeInsets.only(top: 1),
                              child: Icon(
                                irIcon,
                                size: AppIconSizes.inline,
                                color: irIconColor,
                              ),
                            ),
                            const SizedBox(width: AppSpacing.s2),
                            Expanded(
                              child: Text(
                                irText,
                                style: AppType.bodyMedium.toTextStyle(
                                  color: c.textPrimary,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),

                // Rule summary.
                Card(
                  key: const Key('zoneDetailRulesCard'),
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          l10n.zoneRulesTitle,
                          style: AppType.titleMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.s2),
                        _RuleLine(
                          text: l10n.zoneRuleOnBelow(
                            onBelow: zoneConfig.onBelowPct.round(),
                          ),
                        ),
                        _RuleLine(
                          text: l10n.zoneRuleOffAbove(
                            offAbove: zoneConfig.offAbovePct.round(),
                          ),
                        ),
                        _RuleLine(
                          text: l10n.zoneRuleMaxRun(
                            maxRunS: zoneConfig.maxRunS,
                          ),
                        ),
                        _RuleLine(
                          text: l10n.zoneRuleCooldown(
                            cooldownS: zoneConfig.cooldownS,
                          ),
                        ),
                        _RuleLine(
                          text: l10n.zoneRuleDaily(
                            dailyS: zoneConfig.maxRuntimePerDayS,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

StatusChip _zoneStatusChip(AppLocalizations l10n, ZoneView view) {
  switch (view.status) {
    case ZoneStatus.watering:
      return StatusChip(
        label: l10n.zoneStatusWatering,
        variant: StatusChipVariant.info,
        icon: Icons.water_drop,
      );
    case ZoneStatus.blocked:
      final label = switch (view.blockedBy) {
        'LOW_RAIN_WATER' => l10n.zoneBlockedRainLow,
        'E_STOP_ENGAGED' => l10n.zoneBlockedEstop,
        'IO_EXPANDER_FAULT' => l10n.zoneBlockedExpander,
        'DAILY_LIMIT' => l10n.zoneBlockedDailyLimit,
        _ => l10n.zoneBlockedGeneric,
      };
      return StatusChip(
        label: label,
        variant: StatusChipVariant.critical,
        icon: Icons.block,
      );
    case ZoneStatus.sensorFault:
      return StatusChip(
        label: l10n.zoneStatusSensorUnavailable,
        variant: StatusChipVariant.warning,
        icon: Icons.sensors_off,
      );
    case ZoneStatus.dry:
      return StatusChip(
        label: l10n.zoneStatusDry,
        variant: StatusChipVariant.warning,
        icon: Icons.water_drop_outlined,
      );
    case ZoneStatus.ok:
      return StatusChip(
        label: l10n.zoneStatusOk,
        variant: StatusChipVariant.ok,
      );
  }
}

String _modeLabel(AppLocalizations l10n, DeviceMode mode) => switch (mode) {
      DeviceMode.auto => l10n.modeAuto,
      DeviceMode.manual => l10n.modeManual,
      DeviceMode.maintenance => l10n.modeMaintenance,
      DeviceMode.unknown => l10n.loopUnavailable,
    };

IconData _modeIcon(DeviceMode mode) => switch (mode) {
      DeviceMode.auto => Icons.autorenew,
      DeviceMode.manual => Icons.touch_app,
      DeviceMode.maintenance => Icons.build,
      DeviceMode.unknown => Icons.help_outline,
    };

/// Localized failure copy for a rejected/failed/expired command row.
String _commandErrorBody(
  AppLocalizations l10n,
  Command command,
  CommandUiStatus status,
) {
  if (status == CommandUiStatus.expired) {
    return localizeAppError(
      l10n,
      const AppError(code: AppErrorCode.commandExpired),
    ).body;
  }
  final reason = command.reasonCode;
  if (reason == null || reason.isEmpty) {
    return status == CommandUiStatus.rejected
        ? l10n.commandRejectedReason(reason: l10n.reasonGeneric)
        : l10n.commandGenericFailure;
  }
  if (AppErrorCode.knownCodes.contains(reason)) {
    return localizeAppError(l10n, AppError(code: reason)).body;
  }
  return status == CommandUiStatus.rejected
      ? l10n.commandRejectedReason(reason: localizeReason(l10n, reason))
      : l10n.commandGenericFailure;
}

class _ModeOption extends StatelessWidget {
  const _ModeOption({
    super.key,
    required this.label,
    required this.icon,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final IconData icon;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final enabled = onTap != null;
    final background = selected ? c.primaryContainer : c.surface;
    final foreground = selected
        ? c.onPrimaryContainer
        : (enabled ? c.textPrimary : c.textSecondary);
    final side = selected
        ? BorderSide(color: c.primary, width: 1.5)
        : BorderSide(color: c.outline);

    return Semantics(
      button: onTap != null,
      selected: selected,
      enabled: enabled,
      child: Material(
        color: background,
        shape: RoundedRectangleBorder(borderRadius: AppRadius.pillAll, side: side),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(
              minHeight: AppLayout.minTouchTarget,
              minWidth: AppLayout.minTouchTarget,
            ),
            child: Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: AppSpacing.s4,
                vertical: AppSpacing.s2,
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    selected ? Icons.check_circle : icon,
                    size: AppIconSizes.inline,
                    color: foreground,
                  ),
                  const SizedBox(width: AppSpacing.s2),
                  Flexible(
                    child: Text(
                      label,
                      style: AppType.labelLarge.toTextStyle(color: foreground),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _RuleLine extends StatelessWidget {
  const _RuleLine({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s1),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 7),
            child: Icon(Icons.circle, size: 6, color: c.textSecondary),
          ),
          const SizedBox(width: AppSpacing.s2),
          Expanded(
            child: Text(
              text,
              style: AppType.bodyMedium.toTextStyle(color: c.textPrimary),
            ),
          ),
        ],
      ),
    );
  }
}

class _ZoneDetailSkeleton extends StatelessWidget {
  const _ZoneDetailSkeleton();

  @override
  Widget build(BuildContext context) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(AppSpacing.s4),
      children: [
        for (var i = 0; i < 4; i++) ...[
          if (i > 0) const SizedBox(height: AppSpacing.s4),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.cardPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: const [
                  Skeleton(width: 120, height: 20),
                  SizedBox(height: AppSpacing.s3),
                  Skeleton(width: double.infinity, height: 32),
                  SizedBox(height: AppSpacing.s3),
                  Skeleton(width: double.infinity, height: 16),
                  SizedBox(height: AppSpacing.s2),
                  Skeleton(width: double.infinity, height: 16),
                ],
              ),
            ),
          ),
        ],
      ],
    );
  }
}

double _appBarHeight(BuildContext context) {
  final scaled = MediaQuery.textScalerOf(context).scale(AppLayout.appBarHeight);
  return scaled.clamp(AppLayout.appBarHeight, AppLayout.appBarHeight * 2).toDouble();
}
