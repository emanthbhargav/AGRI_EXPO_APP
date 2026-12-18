import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/alert_copy.dart';
import '../../core/models/alert.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import '../water/water_test_detail_screen.dart';

/// S-12 Alert detail: explanation, context, code-specific actions and
/// acknowledgement (never resolves locally).
class AlertDetailScreen extends ConsumerStatefulWidget {
  const AlertDetailScreen({super.key, required this.alertId});

  final String alertId;

  @override
  ConsumerState<AlertDetailScreen> createState() => _AlertDetailScreenState();
}

class _AlertDetailScreenState extends ConsumerState<AlertDetailScreen> {
  bool _acking = false;

  Future<void> _acknowledge(Alert alert) async {
    if (_acking) return;
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _acking = true);
    try {
      await ref.read(liveDataProvider.notifier).ackAlert(alert.id);
      if (!mounted) return;
      messenger.showSnackBar(
        SnackBar(content: Text(l10n.alertAcknowledgedToast)),
      );
    } catch (error) {
      if (!mounted) return;
      messenger.showSnackBar(
        SnackBar(content: Text(localizeError(l10n, error).body)),
      );
    } finally {
      if (mounted) {
        setState(() => _acking = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);
    final alerts = ref.watch(alertsProvider);
    ref.watch(tickProvider);
    final now = ref.watch(nowProvider)();
    final canOperate = ref.watch(canOperateProvider);

    Alert? found;
    for (final alert in alerts) {
      if (alert.id == widget.alertId) {
        found = alert;
        break;
      }
    }
    final current = found;

    final appBar = AppBar(
      toolbarHeight: _appBarHeight(context),
      title: Text(
        l10n.alertDetailTitle,
        softWrap: true,
        overflow: TextOverflow.visible,
      ),
    );

    if (current == null) {
      if (live.snapshot == null && live.loading) {
        return Scaffold(
          backgroundColor: c.background,
          appBar: appBar,
          body: const _AlertDetailSkeleton(),
        );
      }
      return Scaffold(
        backgroundColor: c.background,
        appBar: appBar,
        body: ErrorState(
          key: const Key('alertDetailNotFound'),
          title: l10n.errNotFoundTitle,
          body: l10n.errNotFoundBody,
          onRetry: () => ref.read(liveDataProvider.notifier).refresh(),
        ),
      );
    }

    final copy = alertCopyFor(l10n, current);
    final contextLines = _contextLines(l10n, current);
    final testId = current.testId;
    final waterTestId =
        testId != null && testId.isNotEmpty ? testId : null;
    final showWaterTest =
        current.isWaterQualityAlert && waterTestId != null;
    final showDeviceGuidance = current.code == 'DEVICE_OFFLINE';
    final showAcknowledge =
        current.status == AlertStatus.open && canOperate;

    final actions = <Widget>[
      if (showWaterTest)
        SecondaryButton(
          key: const Key('alertViewWaterTestButton'),
          label: l10n.alertViewWaterTest,
          icon: Icons.science_outlined,
          onPressed: () {
            Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => WaterTestDetailScreen(testId: waterTestId),
              ),
            );
          },
        ),
      if (showDeviceGuidance)
        Container(
          key: const Key('alertDeviceGuidance'),
          width: double.infinity,
          padding: const EdgeInsets.all(AppSpacing.s3),
          decoration: BoxDecoration(
            color: c.waterContainer,
            borderRadius: AppRadius.mdAll,
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(
                Icons.power_settings_new,
                size: AppIconSizes.inline,
                color: c.onWaterContainer,
              ),
              const SizedBox(width: AppSpacing.s2),
              Expanded(
                child: Text(
                  l10n.alertCheckPowerWifi,
                  style: AppType.bodyMedium.toTextStyle(
                    color: c.onWaterContainer,
                  ),
                ),
              ),
            ],
          ),
        ),
      if (showAcknowledge)
        PrimaryButton(
          key: const Key('alertAcknowledgeButton'),
          label: l10n.alertAcknowledgeButton,
          icon: Icons.check,
          loading: _acking,
          onPressed: _acking ? null : () => _acknowledge(current),
        ),
    ];

    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: appBar,
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s8),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(
              maxWidth: AppLayout.maxContentWidthMedium,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Header: severity icon, title, status, times, ack state.
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            AlertSeverityBadge(
                              severity: current.severity,
                              large: true,
                            ),
                            const SizedBox(width: AppSpacing.s4),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    copy.title,
                                    style: context.text.headlineSmall,
                                  ),
                                  const SizedBox(height: AppSpacing.s2),
                                  Wrap(
                                    spacing: AppSpacing.s2,
                                    runSpacing: AppSpacing.s2,
                                    crossAxisAlignment:
                                        WrapCrossAlignment.center,
                                    children: [
                                      AlertStatusChip(status: current.status),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: AppSpacing.s3),
                        Text(
                          l10n.alertOpenedAt(
                            time: formatRelativeTime(l10n, current.openedAt, now),
                          ),
                          style: AppType.bodyMedium.toTextStyle(
                            color: c.textSecondary,
                          ),
                        ),
                        if (current.status == AlertStatus.resolved) ...[
                          const SizedBox(height: AppSpacing.s1),
                          Text(
                            l10n.alertResolvedAt(
                              time: formatRelativeTime(
                                l10n,
                                current.resolvedAt,
                                now,
                              ),
                            ),
                            style: AppType.bodyMedium.toTextStyle(
                              color: c.textSecondary,
                            ),
                          ),
                        ],
                        if (current.status == AlertStatus.acknowledged) ...[
                          const SizedBox(height: AppSpacing.s3),
                          Container(
                            key: const Key('alertAcknowledgedBanner'),
                            width: double.infinity,
                            padding: const EdgeInsets.all(AppSpacing.s3),
                            decoration: BoxDecoration(
                              color: c.waterContainer,
                              borderRadius: AppRadius.mdAll,
                            ),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Icon(
                                  Icons.check_circle_outline,
                                  size: AppIconSizes.inline,
                                  color: c.onWaterContainer,
                                ),
                                const SizedBox(width: AppSpacing.s2),
                                Expanded(
                                  child: Text(
                                    l10n.alertAcknowledgedByYou,
                                    style: AppType.bodyMedium.toTextStyle(
                                      color: c.onWaterContainer,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.s4),

                // What happened / what the system did / what to do.
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.cardPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _AlertTextSection(
                          icon: Icons.info_outline,
                          title: l10n.alertWhatHappened,
                          body: copy.whatHappened,
                        ),
                        const SizedBox(height: AppSpacing.s4),
                        _AlertTextSection(
                          icon: Icons.settings_outlined,
                          title: l10n.alertWhatSystemDid,
                          body: copy.whatSystemDid,
                        ),
                        const SizedBox(height: AppSpacing.s4),
                        _AlertTextSection(
                          icon: Icons.checklist,
                          title: l10n.alertWhatToDo,
                          body: copy.whatToDo,
                        ),
                      ],
                    ),
                  ),
                ),
                if (copy.isGuidanceOnly) ...[
                  const SizedBox(height: AppSpacing.s3),
                  AlertBanner(
                    key: const Key('alertGuidanceOnlyNote'),
                    tone: AlertBannerTone.info,
                    icon: Icons.info_outline,
                    title: l10n.alertGuidanceOnly,
                  ),
                ],
                if (contextLines.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s4),
                  Card(
                    key: const Key('alertContextCard'),
                    child: Padding(
                      padding: const EdgeInsets.all(AppSpacing.cardPadding),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            l10n.alertContextTitle,
                            style: AppType.titleMedium.toTextStyle(
                              color: c.textPrimary,
                            ),
                          ),
                          const SizedBox(height: AppSpacing.s2),
                          ...contextLines,
                        ],
                      ),
                    ),
                  ),
                ],
                if (actions.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s6),
                  for (var i = 0; i < actions.length; i++) ...[
                    if (i > 0) const SizedBox(height: AppSpacing.s3),
                    actions[i],
                  ],
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Circular severity icon badge (icon + semantic label; colour never alone).
class AlertSeverityBadge extends StatelessWidget {
  const AlertSeverityBadge({
    super.key,
    required this.severity,
    this.large = false,
  });

  final AlertSeverity severity;
  final bool large;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final IconData icon;
    final Color foreground;
    final Color background;
    final String label;
    switch (severity) {
      case AlertSeverity.critical:
        icon = Icons.error_outline;
        foreground = c.onDangerContainer;
        background = c.dangerContainer;
        label = l10n.alertSeverityCritical;
      case AlertSeverity.warning:
        icon = Icons.warning_amber_rounded;
        foreground = c.onWarningContainer;
        background = c.warningContainer;
        label = l10n.alertSeverityWarning;
      case AlertSeverity.info:
        icon = Icons.info_outline;
        foreground = c.onWaterContainer;
        background = c.waterContainer;
        label = l10n.alertSeverityInfo;
      case AlertSeverity.unknown:
        icon = Icons.notifications_none;
        foreground = c.textSecondary;
        background = c.surfaceStrong;
        label = l10n.alertUnknownTitle;
    }
    final size = large ? 72.0 : 40.0;
    final iconSize = large ? 40.0 : 22.0;
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: background, shape: BoxShape.circle),
      child: Icon(icon, size: iconSize, color: foreground, semanticLabel: label),
    );
  }
}

/// Status pill for Open / Acknowledged / Resolved alerts.
class AlertStatusChip extends StatelessWidget {
  const AlertStatusChip({super.key, required this.status});

  final AlertStatus status;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return switch (status) {
      AlertStatus.open => StatusChip(
          label: l10n.alertStatusOpen,
          variant: StatusChipVariant.warning,
          icon: Icons.radio_button_unchecked,
        ),
      AlertStatus.acknowledged => StatusChip(
          label: l10n.alertStatusAcknowledged,
          variant: StatusChipVariant.info,
          icon: Icons.check_circle_outline,
        ),
      AlertStatus.resolved => StatusChip(
          label: l10n.alertStatusResolved,
          variant: StatusChipVariant.ok,
          icon: Icons.task_alt,
        ),
      AlertStatus.unknown => StatusChip(
          label: l10n.loopUnavailable,
          variant: StatusChipVariant.neutral,
          icon: Icons.help_outline,
        ),
    };
  }
}

class _AlertTextSection extends StatelessWidget {
  const _AlertTextSection({
    required this.icon,
    required this.title,
    required this.body,
  });

  final IconData icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 2),
          child: Icon(icon, size: AppIconSizes.inline, color: c.textSecondary),
        ),
        const SizedBox(width: AppSpacing.s3),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
              ),
              const SizedBox(height: AppSpacing.s1),
              Text(
                body,
                style: AppType.bodyMedium.toTextStyle(color: c.textPrimary),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ContextLine extends StatelessWidget {
  const _ContextLine({required this.icon, required this.text});

  final IconData icon;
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
            padding: const EdgeInsets.only(top: 1),
            child: Icon(icon, size: 18, color: c.textSecondary),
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

List<Widget> _contextLines(AppLocalizations l10n, Alert alert) {
  final lines = <Widget>[];
  for (final zone in alert.contextZones) {
    lines.add(
      _ContextLine(
        icon: Icons.eco_outlined,
        text: l10n.alertContextZone(zone: zone),
      ),
    );
  }
  final measured = _contextNumber(alert, const ['value', 'temp_c']);
  if (measured != null) {
    lines.add(
      _ContextLine(
        icon: Icons.speed,
        text: l10n.alertContextValue(value: formatNumber(measured)),
      ),
    );
  }
  final min = _contextNumber(alert, const ['min', 'min_c']);
  final max = _contextNumber(alert, const ['max', 'max_c']);
  if (min != null && max != null) {
    lines.add(
      _ContextLine(
        icon: Icons.linear_scale,
        text: l10n.alertContextRange(
          min: formatNumber(min),
          max: formatNumber(max),
        ),
      ),
    );
  } else if (max != null) {
    lines.add(
      _ContextLine(
        icon: Icons.linear_scale,
        text: l10n.alertContextLimit(max: formatNumber(max)),
      ),
    );
  }
  return lines;
}

num? _contextNumber(Alert alert, List<String> keys) {
  for (final key in keys) {
    final value = alert.contextDouble(key);
    if (value != null) return value;
  }
  return null;
}

class _AlertDetailSkeleton extends StatelessWidget {
  const _AlertDetailSkeleton();

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(AppSpacing.s4),
      children: [
        const Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Skeleton(width: 72, height: 72, borderRadius: 36),
            SizedBox(width: AppSpacing.s4),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Skeleton(width: double.infinity, height: 24),
                  SizedBox(height: AppSpacing.s2),
                  Skeleton(width: 160, height: 24),
                ],
              ),
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.s5),
        for (var i = 0; i < 3; i++) ...[
          if (i > 0) const SizedBox(height: AppSpacing.s4),
          const Skeleton(width: double.infinity, height: 14),
          const SizedBox(height: AppSpacing.s2),
          const Skeleton(width: double.infinity, height: 14),
          const SizedBox(height: AppSpacing.s2),
          const Skeleton(width: 220, height: 14),
        ],
      ],
    );
  }
}

double _appBarHeight(BuildContext context) {
  final scaled = MediaQuery.textScalerOf(context).scale(AppLayout.appBarHeight);
  return scaled.clamp(AppLayout.appBarHeight, AppLayout.appBarHeight * 2).toDouble();
}
