import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/domain/zone_status.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// Localized copy for a manual-run block reason (doc 02 §10.5/§10.6).
///
/// Returns `null` for [RunBlockReason.none]. Shared by the zone detail button
/// and the run sheet so both always explain a blocked action with the same
/// wording.
String? runBlockMessage(AppLocalizations l10n, RunBlockReason reason) =>
    switch (reason) {
      RunBlockReason.none => null,
      RunBlockReason.offline => l10n.runSheetBlockedOffline,
      RunBlockReason.deviceOffline => l10n.runSheetBlockedDeviceOffline,
      RunBlockReason.notPermitted => l10n.runSheetBlockedNotPermitted,
      RunBlockReason.expanderFault => l10n.runSheetBlockedExpander,
      RunBlockReason.estop => l10n.runSheetBlockedEstop,
      RunBlockReason.rainTankLow => l10n.runSheetBlockedRainLow,
      RunBlockReason.dailyLimit => l10n.runSheetBlockedDailyLimit,
      RunBlockReason.maintenance => l10n.runSheetBlockedMaintenance,
      RunBlockReason.modeUnknown => l10n.runSheetBlockedModeUnknown,
      RunBlockReason.alreadyRunning => l10n.runSheetBlockedAlreadyRunning,
      RunBlockReason.clockUnsynced => l10n.runSheetBlockedClock,
    };

/// Opens the manual watering confirmation sheet for [zone].
Future<void> showRunSheet(BuildContext context, {required int zone}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (_) => _RunSheet(zone: zone),
  );
}

class _RunSheet extends ConsumerStatefulWidget {
  const _RunSheet({required this.zone});

  final int zone;

  @override
  ConsumerState<_RunSheet> createState() => _RunSheetState();
}

class _RunSheetState extends ConsumerState<_RunSheet> {
  static const List<int> _durationOptions = [10, 30, 60];

  int _selectedSeconds = 30;
  bool _submitting = false;

  Future<void> _start() async {
    if (_submitting) return;
    final target = 'irrigation.zone.${widget.zone}';
    if (ref.read(commandControllerProvider).isSubmitting(target)) return;

    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final navigator = Navigator.of(context);

    // Local guard flips synchronously so a second tap cannot issue a second
    // command while the RPC is in flight; the controller keeps a second guard.
    setState(() => _submitting = true);
    try {
      await ref
          .read(commandControllerProvider.notifier)
          .runZone(widget.zone, durationS: _selectedSeconds);
      if (!mounted) return;
      navigator.pop();
    } catch (error) {
      if (!mounted) return;
      // The zone screen reflects the failed lifecycle; the sheet closes and
      // announces the localized reason.
      navigator.pop();
      messenger.showSnackBar(
        SnackBar(content: Text(localizeError(l10n, error).body)),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final state = ref.watch(deviceStateProvider);
    final config = ref.watch(deviceConfigProvider);
    final live = ref.watch(liveDataProvider);
    final deviceOnline = ref.watch(deviceOnlineProvider);
    final canOperate = ref.watch(canOperateProvider);
    final controllerBusy = ref.watch(
      commandControllerProvider.select(
        (s) => s.isSubmitting('irrigation.zone.${widget.zone}'),
      ),
    );
    final views = ref.watch(zoneViewsProvider);
    final view = views.firstWhere(
      (v) => v.zone == widget.zone,
      orElse: () => buildZoneView(
        zone: widget.zone,
        state: state,
        config: config?.zone(widget.zone),
      ),
    );

    final block = manualRunBlockReasonFor(
      zone: widget.zone,
      state: state,
      appOnline: !live.isOffline,
      deviceOnline: deviceOnline,
      canOperate: canOperate,
      zoneConfig: config?.zone(widget.zone),
    );
    final blockMessage = runBlockMessage(l10n, block);
    final onBelow = view.onBelowPct.round();
    final contextLine = view.moistureRounded == null
        ? l10n.zoneRunSheetContextNoSensor(onBelow: onBelow)
        : l10n.zoneRunSheetContext(
            pct: view.moistureRounded!,
            onBelow: onBelow,
          );
    final canStart = !block.isBlocked && !_submitting && !controllerBusy;

    return BaseSheet(
      key: const Key('runSheet'),
      title: l10n.zoneRunSheetTitle(zone: widget.zone),
      actions: [
        PrimaryButton(
          key: const Key('runSheetStartButton'),
          label: l10n.runSheetStart(seconds: _selectedSeconds),
          icon: Icons.water_drop_outlined,
          loading: _submitting,
          onPressed: canStart ? _start : null,
        ),
        const SizedBox(height: AppSpacing.s2),
        SecondaryButton(
          key: const Key('runSheetCancelButton'),
          label: l10n.actionCancel,
          onPressed: _submitting ? null : () => Navigator.of(context).pop(),
        ),
      ],
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            contextLine,
            style: AppType.bodyLarge.toTextStyle(color: c.textPrimary),
          ),
          if (blockMessage != null) ...[
            const SizedBox(height: AppSpacing.s4),
            AlertBanner(
              key: const Key('runSheetBlockedCallout'),
              tone: _blockTone(block),
              icon: Icons.block,
              title: blockMessage,
            ),
          ],
          if (view.status == ZoneStatus.sensorFault) ...[
            const SizedBox(height: AppSpacing.s4),
            SafetyNoteCard(
              key: const Key('runSheetSensorInvalidNote'),
              title: l10n.zoneStatusSensorUnavailable,
              body: l10n.runSheetSensorInvalidNote,
              icon: Icons.sensors_off,
            ),
          ],
          const SizedBox(height: AppSpacing.s5),
          Text(
            l10n.runDurationLabel,
            style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
          ),
          const SizedBox(height: AppSpacing.s2),
          Wrap(
            spacing: AppSpacing.s2,
            runSpacing: AppSpacing.s2,
            children: [
              for (final seconds in _durationOptions)
                ChoiceChip(
                  key: Key('runSheetDuration-$seconds'),
                  label: Text(l10n.runDurationSeconds(seconds: seconds)),
                  selected: _selectedSeconds == seconds,
                  onSelected: _submitting
                      ? null
                      : (_) => setState(() => _selectedSeconds = seconds),
                  materialTapTargetSize: MaterialTapTargetSize.padded,
                ),
            ],
          ),
          const SizedBox(height: AppSpacing.s2),
          Text(
            l10n.runSheetHelper(max: config?.manualMaxS ?? 60),
            style: AppType.caption.toTextStyle(color: c.textSecondary),
          ),
        ],
      ),
    );
  }
}

AlertBannerTone _blockTone(RunBlockReason reason) => switch (reason) {
      RunBlockReason.rainTankLow ||
      RunBlockReason.estop ||
      RunBlockReason.expanderFault ||
      RunBlockReason.dailyLimit =>
        AlertBannerTone.critical,
      _ => AlertBannerTone.warning,
    };
