import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';
import '../domain/zone_status.dart';
import '../theme/tokens.dart';
import '../utils/formatters.dart';
import 'primitives.dart';

/// Horizontal 0–100% track with a shaded band between the start/stop
/// thresholds and a marker for the current moisture (doc 02 §9).
class ThresholdBar extends StatelessWidget {
  const ThresholdBar({
    super.key,
    required this.moisturePct,
    required this.onBelowPct,
    required this.offAbovePct,
    this.semanticsLabel,
  });

  final double? moisturePct;
  final double onBelowPct;
  final double offAbovePct;
  final String? semanticsLabel;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final bar = SizedBox(
      height: 20,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final width = constraints.maxWidth;
          double x(double pct) => width * (pct.clamp(0, 100) / 100);
          final bandStart = x(onBelowPct);
          final bandEnd = x(offAbovePct);
          final markerLeft = moisturePct == null
              ? null
              : (x(moisturePct!) - 2).clamp(0.0, width - 4);
          return Stack(
            clipBehavior: Clip.none,
            children: [
              Positioned(
                left: 0,
                right: 0,
                top: 4,
                height: 12,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: c.surfaceStrong,
                    borderRadius: AppRadius.pillAll,
                  ),
                ),
              ),
              if (bandEnd > bandStart)
                Positioned(
                  left: bandStart,
                  width: bandEnd - bandStart,
                  top: 4,
                  height: 12,
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: c.soilContainer,
                      borderRadius: AppRadius.pillAll,
                    ),
                  ),
                ),
              if (markerLeft != null)
                Positioned(
                  left: markerLeft,
                  top: 0,
                  width: 4,
                  height: 20,
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: c.primary,
                      borderRadius: AppRadius.pillAll,
                    ),
                  ),
                ),
            ],
          );
        },
      ),
    );
    if (semanticsLabel == null) return bar;
    return Semantics(
      label: semanticsLabel,
      child: ExcludeSemantics(child: bar),
    );
  }
}

/// Zone tile used on Home (preview) and the Zones list.
class ZoneCard extends StatelessWidget {
  const ZoneCard({
    super.key,
    required this.view,
    this.onTap,
    this.showChevron = true,
  });

  final ZoneView view;
  final VoidCallback? onTap;
  final bool showChevron;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final name = l10n.zoneName(zone: view.zone);

    final StatusChip chip;
    switch (view.status) {
      case ZoneStatus.watering:
        chip = StatusChip(
          label: l10n.zoneStatusWatering,
          variant: StatusChipVariant.info,
          icon: Icons.water_drop,
        );
      case ZoneStatus.blocked:
        final code = view.blockedBy;
        final label = switch (code) {
          'LOW_RAIN_WATER' => l10n.zoneBlockedRainLow,
          'E_STOP_ENGAGED' => l10n.zoneBlockedEstop,
          'IO_EXPANDER_FAULT' => l10n.zoneBlockedExpander,
          'DAILY_LIMIT' => l10n.zoneBlockedDailyLimit,
          _ => l10n.zoneBlockedGeneric,
        };
        chip = StatusChip(
          label: label,
          variant: StatusChipVariant.critical,
          icon: Icons.block,
        );
      case ZoneStatus.sensorFault:
        chip = StatusChip(
          label: l10n.zoneStatusSensorUnavailable,
          variant: StatusChipVariant.warning,
          icon: Icons.sensors_off,
        );
      case ZoneStatus.dry:
        chip = StatusChip(
          label: l10n.zoneStatusDry,
          variant: StatusChipVariant.warning,
          icon: Icons.water_drop_outlined,
        );
      case ZoneStatus.ok:
        chip = StatusChip(
          label: l10n.zoneStatusOk,
          variant: StatusChipVariant.ok,
        );
    }

    final moistureText = view.moistureRounded == null
        ? '—'
        : '${view.moistureRounded}%';

    final bottomText = view.isRunning
        ? l10n.zonePumpRunning(remaining: view.actuator.remainingS)
        : '${l10n.zoneRunTodayLabel}: '
              '${formatRuntime(l10n, view.actuator.todayRuntimeS)}';

    final content = Padding(
      padding: const EdgeInsets.all(AppSpacing.cardPadding),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: Text(name, style: context.text.titleMedium)),
              const SizedBox(width: AppSpacing.s2),
              Flexible(child: chip),
            ],
          ),
          const SizedBox(height: AppSpacing.s3),
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Semantics(
                label: l10n.zoneMoistureLabel,
                child: Text(
                  moistureText,
                  style: AppType.metricMedium.toTextStyle(
                    color: view.sensorValid ? c.textPrimary : c.textSecondary,
                  ),
                ),
              ),
              const SizedBox(width: AppSpacing.s3),
              Expanded(
                child: ThresholdBar(
                  moisturePct: view.moisturePct,
                  onBelowPct: view.onBelowPct,
                  offAbovePct: view.offAbovePct,
                  semanticsLabel: view.moistureRounded == null
                      ? l10n.zoneStatusSensorUnavailable
                      : l10n.zoneThresholdSemantics(
                          zone: view.zone,
                          pct: view.moistureRounded!,
                          onBelow: view.onBelowPct.round(),
                          offAbove: view.offAbovePct.round(),
                        ),
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.s3),
          Row(
            children: [
              Icon(
                view.isRunning ? Icons.water_drop : Icons.power_settings_new,
                size: 16,
                color: view.isRunning ? c.water : c.textSecondary,
              ),
              const SizedBox(width: AppSpacing.s1),
              Expanded(
                child: Text(
                  bottomText,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: AppType.caption.toTextStyle(color: c.textSecondary),
                ),
              ),
              if (showChevron)
                Icon(Icons.chevron_right, size: 20, color: c.textSecondary),
            ],
          ),
        ],
      ),
    );

    final card = Card(child: content);
    if (onTap == null) return card;
    return Semantics(
      button: true,
      child: InkWell(onTap: onTap, borderRadius: AppRadius.lgAll, child: card),
    );
  }
}

/// Helper so callers can show "3 warnings" style labels consistently.
String alertCountLabel(AppLocalizations l10n, int count) {
  if (count == 1) return l10n.homeWarningsOne;
  if (count > 1) return l10n.homeWarningsCount(count: count);
  return l10n.homeAlertsAllClear;
}
