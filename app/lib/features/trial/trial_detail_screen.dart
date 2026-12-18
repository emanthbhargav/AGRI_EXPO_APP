import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/domain/flow_estimates.dart';
import '../../core/models/trial.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-10 Trial detail: fixed-time vs sensor-based comparison, today's runtime,
/// delta, method note and limitations (doc 02 §10.9).
class TrialDetailScreen extends StatelessWidget {
  const TrialDetailScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final width = MediaQuery.sizeOf(context).width;
    final pad = AppSpacing.screenPadding(width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.trialDetailTitle)),
      body: Consumer(
        builder: (context, ref, _) {
          final summary = ref.watch(trialSummaryProvider);
          final site = ref.watch(siteProvider);
          if (summary == null) {
            return LayoutBuilder(
              builder: (context, constraints) {
                return SingleChildScrollView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  child: ConstrainedBox(
                    constraints: BoxConstraints(
                      minHeight: constraints.maxHeight,
                    ),
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 420),
                        child: EmptyState(
                          icon: Icons.science_outlined,
                          title: l10n.trialNoTrialTitle,
                          body: l10n.trialNoTrialBody,
                          action: SecondaryButton(
                            label: l10n.actionBack,
                            icon: Icons.arrow_back,
                            expand: false,
                            onPressed: () => Navigator.of(context).maybePop(),
                          ),
                        ),
                      ),
                    ),
                  ),
                );
              },
            );
          }
          return ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(
              pad,
              AppSpacing.s4,
              pad,
              AppSpacing.s8,
            ),
            children: [
              Align(
                alignment: Alignment.topCenter,
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 720),
                  child: _TrialDetailBody(
                    summary: summary,
                    siteName: site?.name,
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _TrialDetailBody extends StatelessWidget {
  const _TrialDetailBody({required this.summary, this.siteName});

  final TrialSummary summary;
  final String? siteName;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final trial = summary.trial;
    final fixed = summary.fixedArm;
    final sensor = summary.sensorArm;
    final seeded = summary.hasSeededHistory || trial.isDemo;
    final crop = trial.crop?.trim() ?? '';
    final site = siteName?.trim() ?? '';
    final screenWidth = MediaQuery.sizeOf(context).width;

    final armCards = <Widget>[
      if (fixed != null) _ArmComparisonCard(arm: fixed),
      if (sensor != null) _ArmComparisonCard(arm: sensor),
    ];

    final Widget comparison;
    if (armCards.length == 2 && screenWidth >= 400) {
      comparison = Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(child: armCards[0]),
          const SizedBox(width: AppSpacing.s3),
          Expanded(child: armCards[1]),
        ],
      );
    } else {
      comparison = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var i = 0; i < armCards.length; i++) ...[
            if (i > 0) const SizedBox(height: AppSpacing.s4),
            armCards[i],
          ],
        ],
      );
    }

    TrialDay? latestDay;
    for (final day in summary.days) {
      if (latestDay == null || day.day.compareTo(latestDay.day) >= 0) {
        latestDay = day;
      }
    }
    final todaySeededOrSimulated =
        latestDay != null &&
        (latestDay.isTodaySeeded ||
            latestDay.fixedSource == 'seed' ||
            latestDay.fixedSource == 'simulator' ||
            latestDay.sensorSource == 'seed' ||
            latestDay.sensorSource == 'simulator');

    final fixedToday = fixed?.liveTodayS ?? 0;
    final sensorToday = sensor?.liveTodayS ?? 0;
    final maxToday = math.max(fixedToday, sensorToday);

    final delta = summary.deltaLitres;
    final String deltaText;
    if (delta == null) {
      deltaText = l10n.trialDeltaUnavailable;
    } else if (isNegligibleDelta(delta)) {
      deltaText = l10n.trialDeltaSame;
    } else if (delta < 0) {
      deltaText = l10n.trialDeltaLess(litres: oneDecimal(delta.abs()));
    } else {
      deltaText = l10n.trialDeltaMore(litres: oneDecimal(delta.abs()));
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.cardPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(trial.name, style: context.text.titleLarge),
                const SizedBox(height: AppSpacing.s2),
                Wrap(
                  spacing: AppSpacing.s2,
                  runSpacing: AppSpacing.s2,
                  children: [
                    _TrialStatusChip(status: trial.status),
                    if (seeded)
                      StatusChip(
                        label: l10n.trialSeededChip,
                        variant: StatusChipVariant.demo,
                      ),
                  ],
                ),
                if (crop.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s3),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(top: 2),
                        child: Icon(
                          Icons.eco_outlined,
                          size: 18,
                          color: c.textSecondary,
                        ),
                      ),
                      const SizedBox(width: AppSpacing.s2),
                      Expanded(
                        child: Text(
                          crop,
                          style: AppType.bodyMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
                if (site.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s2),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(top: 2),
                        child: Icon(
                          Icons.place_outlined,
                          size: 18,
                          color: c.textSecondary,
                        ),
                      ),
                      const SizedBox(width: AppSpacing.s2),
                      Expanded(
                        child: Text(
                          site,
                          style: AppType.bodyMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
                const SizedBox(height: AppSpacing.s3),
                Wrap(
                  spacing: AppSpacing.s6,
                  runSpacing: AppSpacing.s3,
                  children: [
                    _DateBlock(
                      label: l10n.trialStartDateLabel,
                      value: formatShortDate(trial.startDate),
                    ),
                    _DateBlock(
                      label: l10n.trialEndDateLabel,
                      value: formatShortDate(trial.endDate),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        if (armCards.isNotEmpty) ...[
          const SizedBox(height: AppSpacing.s4),
          comparison,
        ],
        if (fixed != null || sensor != null) ...[
          const SizedBox(height: AppSpacing.s4),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.cardPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(l10n.trialTodayTitle, style: context.text.titleMedium),
                  const SizedBox(height: AppSpacing.s1),
                  Text(
                    l10n.trialTodayLive,
                    style: AppType.caption.toTextStyle(color: c.textSecondary),
                  ),
                  const SizedBox(height: AppSpacing.s3),
                  if (fixed != null)
                    _RuntimeBar(
                      label: l10n.trialArmFixed,
                      seconds: fixedToday,
                      maxSeconds: maxToday,
                      color: c.soil,
                    ),
                  if (fixed != null && sensor != null)
                    const SizedBox(height: AppSpacing.s3),
                  if (sensor != null)
                    _RuntimeBar(
                      label: l10n.trialArmSensor,
                      seconds: sensorToday,
                      maxSeconds: maxToday,
                      color: c.water,
                    ),
                  if (todaySeededOrSimulated) ...[
                    const SizedBox(height: AppSpacing.s3),
                    Container(
                      padding: const EdgeInsets.all(AppSpacing.s2),
                      decoration: BoxDecoration(
                        color: c.warningContainer,
                        borderRadius: AppRadius.smAll,
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Padding(
                            padding: const EdgeInsets.only(top: 1),
                            child: Icon(
                              Icons.science_outlined,
                              size: 16,
                              color: c.onWarningContainer,
                            ),
                          ),
                          const SizedBox(width: AppSpacing.s2),
                          Expanded(
                            child: Text(
                              l10n.trialTodaySeededNote,
                              style: AppType.caption.toTextStyle(
                                color: c.onWarningContainer,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.s4),
                  const Divider(),
                  const SizedBox(height: AppSpacing.s3),
                  Text(l10n.trialHistoryLabel, style: context.text.titleMedium),
                  const SizedBox(height: AppSpacing.s2),
                  if (fixed != null)
                    _HistoryRow(
                      label: l10n.trialArmFixed,
                      seconds: fixed.historySeedS,
                    ),
                  if (fixed != null && sensor != null)
                    const SizedBox(height: AppSpacing.s1),
                  if (sensor != null)
                    _HistoryRow(
                      label: l10n.trialArmSensor,
                      seconds: sensor.historySeedS,
                    ),
                ],
              ),
            ),
          ),
        ],
        const SizedBox(height: AppSpacing.s4),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.cardPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                StatusChip(
                  label: l10n.estimatedLabel,
                  variant: StatusChipVariant.estimated,
                ),
                const SizedBox(height: AppSpacing.s2),
                Text(
                  deltaText,
                  style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.s4),
        SafetyNoteCard(
          title: l10n.estimatedLabel,
          body: l10n.trialMethodNote,
          icon: Icons.calculate_outlined,
        ),
        const SizedBox(height: AppSpacing.s4),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.cardPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  l10n.trialLimitationsTitle,
                  style: context.text.titleMedium,
                ),
                const SizedBox(height: AppSpacing.s2),
                Text(
                  l10n.trialLimitationsBody,
                  style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _TrialStatusChip extends StatelessWidget {
  const _TrialStatusChip({required this.status});

  final String status;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    switch (status) {
      case 'completed':
        return StatusChip(
          label: l10n.trialStatusCompleted,
          variant: StatusChipVariant.ok,
        );
      case 'draft':
        return StatusChip(
          label: l10n.trialStatusDraft,
          variant: StatusChipVariant.neutral,
          icon: Icons.edit_outlined,
        );
      case 'running':
      default:
        return StatusChip(
          label: l10n.trialStatusRunning,
          variant: StatusChipVariant.info,
          icon: Icons.play_circle_outline,
        );
    }
  }
}

class _DateBlock extends StatelessWidget {
  const _DateBlock({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(label, style: AppType.caption.toTextStyle(color: c.textSecondary)),
        const SizedBox(height: AppSpacing.s1),
        Text(
          value,
          style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
        ),
      ],
    );
  }
}

class _ArmComparisonCard extends StatelessWidget {
  const _ArmComparisonCard({required this.arm});

  final TrialArm arm;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final isFixed = arm.isFixed;
    final title = isFixed ? l10n.trialArmFixed : l10n.trialArmSensor;
    final icon = isFixed ? Icons.schedule : Icons.sensors;
    final accentContainer = isFixed ? c.soilContainer : c.waterContainer;
    final accentForeground = isFixed ? c.onSoilContainer : c.onWaterContainer;

    String scheduleValue = '—';
    if (isFixed) {
      final slots = arm.scheduleSlots;
      final durationS = arm.scheduleDurationS;
      if (durationS != null && slots.isNotEmpty) {
        scheduleValue = l10n.trialScheduleValue(
          durationS: durationS,
          times: slots.join(', '),
        );
      }
    }

    String thresholdsValue = '—';
    if (!isFixed) {
      final onBelow = arm.onBelowPct;
      final offAbove = arm.offAbovePct;
      if (onBelow != null && offAbove != null) {
        thresholdsValue = l10n.trialThresholdsValue(
          onBelow: onBelow.round(),
          offAbove: offAbove.round(),
        );
      }
    }

    final flow = arm.flowLpm;
    final hasFlow = flow != null && flow > 0;
    final flowText = hasFlow
        ? l10n.trialFlowValue(lpm: flow.toStringAsFixed(1))
        : l10n.trialFlowNotCalibrated;
    final litres = arm.estimatedLitres;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.cardPadding),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                Container(
                  width: 36,
                  height: 36,
                  decoration: BoxDecoration(
                    color: accentContainer,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(icon, size: 20, color: accentForeground),
                ),
                const SizedBox(width: AppSpacing.s2),
                Expanded(
                  child: Text(
                    title,
                    style: AppType.titleMedium.toTextStyle(
                      color: c.textPrimary,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.s2),
            Text(
              l10n.zoneName(zone: arm.zone),
              style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
            ),
            const SizedBox(height: AppSpacing.s3),
            if (isFixed)
              _MetricBlock(label: l10n.trialScheduleTitle, value: scheduleValue)
            else
              _MetricBlock(
                label: l10n.trialThresholdsTitle,
                value: thresholdsValue,
              ),
            _MetricBlock(label: l10n.trialFlowLabel, value: flowText),
            _MetricBlock(
              label: l10n.trialRuntimeLabel,
              value: formatRuntime(l10n, arm.runtimeS),
            ),
            _MetricBlock(
              label: l10n.trialEstimatedLitres,
              value: litres != null
                  ? formatLitres(l10n, litres)
                  : l10n.homeWaterNotCalibrated,
              showEstimated: litres != null,
              isLast: true,
            ),
          ],
        ),
      ),
    );
  }
}

class _MetricBlock extends StatelessWidget {
  const _MetricBlock({
    required this.label,
    required this.value,
    this.showEstimated = false,
    this.isLast = false,
  });

  final String label;
  final String value;
  final bool showEstimated;
  final bool isLast;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    return Padding(
      padding: EdgeInsets.only(bottom: isLast ? 0 : AppSpacing.s3),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: AppType.caption.toTextStyle(color: c.textSecondary),
          ),
          const SizedBox(height: AppSpacing.s1),
          if (showEstimated)
            Wrap(
              spacing: AppSpacing.s2,
              runSpacing: AppSpacing.s2,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  value,
                  style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
                ),
                StatusChip(
                  label: l10n.estimatedLabel,
                  variant: StatusChipVariant.estimated,
                ),
              ],
            )
          else
            Text(
              value,
              style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
            ),
        ],
      ),
    );
  }
}

class _RuntimeBar extends StatelessWidget {
  const _RuntimeBar({
    required this.label,
    required this.seconds,
    required this.maxSeconds,
    required this.color,
  });

  final String label;
  final int seconds;
  final int maxSeconds;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final runtimeText = formatRuntime(l10n, seconds);
    final fraction = maxSeconds <= 0
        ? 0.0
        : (seconds / maxSeconds).clamp(0.0, 1.0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: AppSpacing.s2,
          runSpacing: AppSpacing.s1,
          children: [
            Text(
              label,
              style: AppType.labelLarge.toTextStyle(color: c.textPrimary),
            ),
            Text(
              runtimeText,
              style: AppType.metricSmall.toTextStyle(color: c.textPrimary),
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.s2),
        ExcludeSemantics(
          child: LayoutBuilder(
            builder: (context, constraints) {
              final barWidth = constraints.maxWidth * fraction;
              return SizedBox(
                height: 12,
                child: Stack(
                  children: [
                    Container(
                      decoration: BoxDecoration(
                        color: c.surfaceStrong,
                        borderRadius: AppRadius.pillAll,
                      ),
                    ),
                    if (barWidth > 0)
                      Positioned(
                        left: 0,
                        top: 0,
                        bottom: 0,
                        width: barWidth,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            color: color,
                            borderRadius: AppRadius.pillAll,
                          ),
                        ),
                      ),
                  ],
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}

class _HistoryRow extends StatelessWidget {
  const _HistoryRow({required this.label, required this.seconds});

  final String label;
  final int seconds;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    return Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: AppSpacing.s2,
      runSpacing: AppSpacing.s1,
      children: [
        Text(
          label,
          style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
        ),
        Text(
          formatRuntime(l10n, seconds),
          style: AppType.labelLarge.toTextStyle(color: c.textPrimary),
        ),
      ],
    );
  }
}
