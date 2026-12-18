import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/device.dart';
import '../../core/models/device_state.dart';
import '../../core/models/water_test.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import 'log_water_test_screen.dart';
import 'water_test_detail_screen.dart';

/// S-06 Water: rain tank, fish tank temperature, sump, E-stop, return pump,
/// aerator and water-test log (doc 02 §10.7).
class WaterScreen extends ConsumerWidget {
  const WaterScreen({super.key});

  Future<void> _openLogTest(BuildContext context) async {
    final saved = await Navigator.of(context).push<bool>(
      MaterialPageRoute<bool>(builder: (_) => const LogWaterTestScreen()),
    );
    if (saved == true && context.mounted) {
      final l10n = AppLocalizations.of(context);
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(l10n.waterTestSaved)));
    }
  }

  void _openTestDetail(BuildContext context, String testId) {
    Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (_) => WaterTestDetailScreen(testId: testId),
      ),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);
    final offline = ref.watch(isOfflineProvider);
    final width = MediaQuery.sizeOf(context).width;
    final pad = AppSpacing.screenPadding(width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.waterTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
        child: live.snapshot == null
            ? _buildNoSnapshot(context, ref, l10n, live, offline, pad)
            : _buildContent(context, ref, l10n, offline, pad),
      ),
    );
  }

  Widget _buildScrollFrame({required double pad, required Widget child}) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s8),
      children: [
        Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: child,
          ),
        ),
      ],
    );
  }

  Widget _buildNoSnapshot(
    BuildContext context,
    WidgetRef ref,
    AppLocalizations l10n,
    LiveDataState live,
    bool offline,
    double pad,
  ) {
    if (live.loading) {
      return _buildScrollFrame(
        pad: pad,
        child: const Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Skeleton(width: 140, height: 28),
            SizedBox(height: AppSpacing.s4),
            Skeleton(height: 92, borderRadius: AppRadius.md),
            SizedBox(height: AppSpacing.s4),
            Skeleton(height: 240, borderRadius: AppRadius.lg),
            SizedBox(height: AppSpacing.s4),
            Skeleton(height: 180, borderRadius: AppRadius.lg),
          ],
        ),
      );
    }

    Future<void> retry() => ref.read(liveDataProvider.notifier).refresh();

    if (offline) {
      return _buildScrollFrame(
        pad: pad,
        child: EmptyState(
          icon: Icons.cloud_off_outlined,
          title: l10n.offlineNoCacheTitle,
          body: l10n.offlineNoCacheBody,
          action: SecondaryButton(
            label: l10n.actionRetry,
            icon: Icons.refresh,
            expand: false,
            onPressed: retry,
          ),
        ),
      );
    }

    final lastError = live.lastError;
    if (lastError != null) {
      final localized = localizeAppError(l10n, lastError);
      return _buildScrollFrame(
        pad: pad,
        child: ErrorState(
          title: l10n.homeErrorTitle,
          body: localized.body,
          supportCode: localized.supportCode,
          onRetry: retry,
          retryLabel: l10n.actionRetry,
        ),
      );
    }

    return _buildScrollFrame(
      pad: pad,
      child: EmptyState(
        icon: Icons.water_drop_outlined,
        title: l10n.homeEmptyTitle,
        body: l10n.homeEmptyBody,
        action: SecondaryButton(
          label: l10n.actionRetry,
          icon: Icons.refresh,
          expand: false,
          onPressed: retry,
        ),
      ),
    );
  }

  Widget _buildContent(
    BuildContext context,
    WidgetRef ref,
    AppLocalizations l10n,
    bool offline,
    double pad,
  ) {
    final state = ref.watch(deviceStateProvider);
    final config = ref.watch(deviceConfigProvider);
    final tests = [...ref.watch(waterTestsProvider)]
      ..sort((a, b) => b.testedAt.compareTo(a.testedAt));

    return _buildScrollFrame(
      pad: pad,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: StatusChip(
              label: l10n.waterModelFishBadge,
              variant: StatusChipVariant.info,
            ),
          ),
          const SizedBox(height: AppSpacing.s4),
          if (offline) ...[
            AlertBanner(
              tone: AlertBannerTone.warning,
              icon: Icons.cloud_off_outlined,
              title: l10n.offlineHelper,
            ),
            const SizedBox(height: AppSpacing.s4),
          ],
          SafetyNoteCard(
            title: l10n.waterTitle,
            body: l10n.waterSafetyRainNotFishReady,
            icon: Icons.water_drop_outlined,
          ),
          const SizedBox(height: AppSpacing.s4),
          _SourcesCard(state: state, config: config),
          const SizedBox(height: AppSpacing.s6),
          SectionHeader(title: l10n.waterQualityTitle),
          const SizedBox(height: AppSpacing.s3),
          PrimaryButton(
            key: const Key('waterLogTestButton'),
            label: l10n.waterLogTestAction,
            icon: Icons.add,
            onPressed: offline ? null : () => _openLogTest(context),
          ),
          if (offline) ...[
            const SizedBox(height: AppSpacing.s2),
            Text(
              l10n.waterSaveOffline,
              style: AppType.caption.toTextStyle(
                color: context.colors.textSecondary,
              ),
            ),
          ],
          const SizedBox(height: AppSpacing.s4),
          if (tests.isEmpty)
            Card(
              child: EmptyState(
                icon: Icons.water_drop_outlined,
                title: l10n.waterNoTestsTitle,
                body: l10n.waterNoTestsBody,
              ),
            )
          else ...[
            _LatestTestCard(
              test: tests.first,
              onTap: () => _openTestDetail(context, tests.first.id),
            ),
            if (tests.first.assessment.anyOutOfRange) ...[
              const SizedBox(height: AppSpacing.s3),
              _GuidanceCard(assessment: tests.first.assessment),
            ],
            if (tests.length > 1) ...[
              const SizedBox(height: AppSpacing.s5),
              SectionHeader(title: l10n.waterRecentTestsTitle),
              const SizedBox(height: AppSpacing.s3),
              _RecentTestsCard(
                tests: tests.skip(1).take(5).toList(growable: false),
                onTap: (id) => _openTestDetail(context, id),
              ),
            ],
          ],
        ],
      ),
    );
  }
}

class _SourcesCard extends StatelessWidget {
  const _SourcesCard({required this.state, required this.config});

  final DeviceState? state;
  final DeviceConfig? config;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);

    final rain = state?.sensors.rainTank;
    final StatusChip rainChip;
    if (rain == null || !rain.valid) {
      rainChip = StatusChip(
        label: l10n.waterStatusUnavailable,
        variant: StatusChipVariant.neutral,
      );
    } else if (rain.low) {
      rainChip = StatusChip(
        label: l10n.waterStatusLow,
        variant: StatusChipVariant.critical,
      );
    } else {
      rainChip = StatusChip(
        label: l10n.waterStatusOk,
        variant: StatusChipVariant.ok,
      );
    }

    final tank = state?.sensors.tankWater;
    final tankConfig = config?.tankTemp;
    final minC = tankConfig?.minC ?? 22.0;
    final maxC = tankConfig?.maxC ?? 30.0;
    String fishTempText;
    StatusChip fishChip;
    if (state == null || tank == null || !tank.valid || tank.tempC == null) {
      fishTempText = l10n.waterFishTempUnavailable;
      fishChip = StatusChip(
        label: l10n.waterStatusUnavailable,
        variant: StatusChipVariant.neutral,
      );
    } else {
      final tempC = tank.tempC!;
      final tempText = formatNumber(tempC, maxDecimals: 1);
      final minText = formatNumber(minC, maxDecimals: 1);
      final maxText = formatNumber(maxC, maxDecimals: 1);
      if (tempC > maxC) {
        fishTempText = l10n.waterFishTempAbove(
          tempC: tempText,
          min: minText,
          max: maxText,
        );
        fishChip = StatusChip(
          label: l10n.waterTestOutOfRange,
          variant: StatusChipVariant.warning,
        );
      } else if (tempC < minC) {
        fishTempText = l10n.waterFishTempBelow(
          tempC: tempText,
          min: minText,
          max: maxText,
        );
        fishChip = StatusChip(
          label: l10n.waterTestOutOfRange,
          variant: StatusChipVariant.warning,
        );
      } else {
        fishTempText = l10n.waterFishTempWithin(
          tempC: tempText,
          min: minText,
          max: maxText,
        );
        fishChip = StatusChip(
          label: l10n.waterStatusOk,
          variant: StatusChipVariant.ok,
        );
      }
    }

    final sump = state?.sensors.sump;
    final StatusChip sumpChip;
    if (sump == null || !sump.valid) {
      sumpChip = StatusChip(
        label: l10n.waterStatusUnavailable,
        variant: StatusChipVariant.neutral,
      );
    } else if (sump.low) {
      sumpChip = StatusChip(
        label: l10n.waterStatusLow,
        variant: StatusChipVariant.critical,
      );
    } else {
      sumpChip = StatusChip(
        label: l10n.waterStatusOk,
        variant: StatusChipVariant.ok,
      );
    }

    final estop = state?.sensors.estop;
    final StatusChip estopChip;
    if (estop == null || !estop.valid) {
      estopChip = StatusChip(
        label: l10n.waterStatusUnavailable,
        variant: StatusChipVariant.neutral,
      );
    } else if (estop.engaged) {
      estopChip = StatusChip(
        label: l10n.waterStatusEngaged,
        variant: StatusChipVariant.critical,
      );
    } else {
      estopChip = StatusChip(
        label: l10n.waterStatusOk,
        variant: StatusChipVariant.ok,
      );
    }

    final returnPump = state?.actuators.returnPump;
    final StatusChip returnPumpChip;
    if (state == null || returnPump == null) {
      returnPumpChip = StatusChip(
        label: l10n.waterStatusUnavailable,
        variant: StatusChipVariant.neutral,
      );
    } else if (returnPump.blockedBy != null) {
      final reason = returnPump.blockedBy!;
      returnPumpChip = StatusChip(
        label: localizeReason(l10n, reason),
        variant: reason == 'SUMP_LOW'
            ? StatusChipVariant.warning
            : StatusChipVariant.critical,
      );
    } else if (returnPump.on) {
      returnPumpChip = StatusChip(
        label: l10n.waterStatusOn,
        variant: StatusChipVariant.ok,
      );
    } else {
      returnPumpChip = StatusChip(
        label: l10n.waterStatusOff,
        variant: StatusChipVariant.neutral,
      );
    }

    final aerator = state?.actuators.aerator;
    final StatusChip aeratorChip;
    if (state == null || aerator == null) {
      aeratorChip = StatusChip(
        label: l10n.waterStatusUnavailable,
        variant: StatusChipVariant.neutral,
      );
    } else if (aerator.paused) {
      aeratorChip = StatusChip(
        label: l10n.waterStatusPaused,
        variant: StatusChipVariant.warning,
      );
    } else if (aerator.on) {
      aeratorChip = StatusChip(
        label: l10n.waterStatusOn,
        variant: StatusChipVariant.ok,
      );
    } else {
      aeratorChip = StatusChip(
        label: l10n.waterStatusOff,
        variant: StatusChipVariant.neutral,
      );
    }

    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          AppSpacing.s4,
          AppSpacing.s4,
          AppSpacing.s4,
          AppSpacing.s1,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SectionHeader(title: l10n.waterSourcesTitle),
            const SizedBox(height: AppSpacing.s2),
            _SourceRow(
              icon: Icons.water_drop_outlined,
              label: l10n.waterRainTank,
              chip: rainChip,
            ),
            const Divider(),
            _SourceRow(
              icon: Icons.thermostat_outlined,
              label: l10n.waterFishTankTemp,
              detail: fishTempText,
              helper: l10n.waterFishBandHelper,
              chip: fishChip,
            ),
            const Divider(),
            _SourceRow(
              icon: Icons.waves_outlined,
              label: l10n.waterSump,
              chip: sumpChip,
            ),
            const Divider(),
            _SourceRow(
              icon: Icons.power_settings_new,
              label: l10n.waterEstop,
              chip: estopChip,
            ),
            const Divider(),
            _SourceRow(
              icon: Icons.loop_outlined,
              label: l10n.waterReturnPump,
              chip: returnPumpChip,
            ),
            const Divider(),
            _SourceRow(
              icon: Icons.air,
              label: l10n.waterAerator,
              chip: aeratorChip,
            ),
          ],
        ),
      ),
    );
  }
}

class _SourceRow extends StatelessWidget {
  const _SourceRow({
    required this.icon,
    required this.label,
    required this.chip,
    this.detail,
    this.helper,
  });

  final IconData icon;
  final String label;
  final StatusChip chip;
  final String? detail;
  final String? helper;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s3),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 2),
            child: Icon(icon, size: 22, color: c.textSecondary),
          ),
          const SizedBox(width: AppSpacing.s3),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
                ),
                if (detail != null) ...[
                  const SizedBox(height: AppSpacing.s1),
                  Text(
                    detail!,
                    style: AppType.bodyMedium.toTextStyle(
                      color: c.textSecondary,
                    ),
                  ),
                ],
                if (helper != null) ...[
                  const SizedBox(height: AppSpacing.s1),
                  Text(
                    helper!,
                    style: AppType.caption.toTextStyle(color: c.textSecondary),
                  ),
                ],
                const SizedBox(height: AppSpacing.s2),
                chip,
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _LatestTestCard extends StatelessWidget {
  const _LatestTestCard({required this.test, required this.onTap});

  final WaterTest test;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final assessment = test.assessment;

    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: AppRadius.lgAll,
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.cardPadding),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Text(
                      l10n.waterLatestTestTitle,
                      style: context.text.titleMedium,
                    ),
                  ),
                  const SizedBox(width: AppSpacing.s2),
                  Icon(Icons.chevron_right, size: 22, color: c.textSecondary),
                ],
              ),
              const SizedBox(height: AppSpacing.s1),
              Text(
                formatAbsoluteDateTime(test.testedAt),
                style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
              ),
              if (test.isDemo) ...[
                const SizedBox(height: AppSpacing.s2),
                Align(
                  alignment: Alignment.centerLeft,
                  child: StatusChip(
                    label: l10n.waterTestDemoSeeded,
                    variant: StatusChipVariant.demo,
                  ),
                ),
              ],
              const SizedBox(height: AppSpacing.s2),
              _SummaryParameterRow(
                label: l10n.waterTestPh,
                value: formatNumber(test.ph),
                status: assessment.ph,
              ),
              const Divider(),
              _SummaryParameterRow(
                label: l10n.logTestAmmoniaLabel,
                value: formatNumber(test.ammoniaPpm, maxDecimals: 3),
                status: assessment.ammonia,
              ),
              const Divider(),
              _SummaryParameterRow(
                label: l10n.logTestNitriteLabel,
                value: formatNumber(test.nitritePpm, maxDecimals: 3),
                status: assessment.nitrite,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SummaryParameterRow extends StatelessWidget {
  const _SummaryParameterRow({
    required this.label,
    required this.value,
    required this.status,
  });

  final String label;
  final String value;
  final ParameterStatus status;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final String statusLabel;
    switch (status) {
      case ParameterStatus.inRange:
        statusLabel = l10n.waterTestWithinRange;
      case ParameterStatus.above:
        statusLabel = l10n.waterTestAboveRange;
      case ParameterStatus.below:
        statusLabel = l10n.waterTestBelowRange;
    }
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s2),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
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
                value,
                style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.s2),
          StatusChip(
            label: statusLabel,
            variant: status == ParameterStatus.inRange
                ? StatusChipVariant.ok
                : StatusChipVariant.warning,
          ),
        ],
      ),
    );
  }
}

List<String> _guidanceLines(
  AppLocalizations l10n,
  WaterTestAssessment assessment,
) {
  return [
    if (assessment.ph.isOutOfRange) l10n.waterGuidancePh,
    if (assessment.ammonia.isOutOfRange) l10n.waterGuidanceAmmonia,
    if (assessment.nitrite.isOutOfRange) l10n.waterGuidanceNitrite,
  ];
}

class _GuidanceCard extends StatelessWidget {
  const _GuidanceCard({required this.assessment});

  final WaterTestAssessment assessment;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final lines = _guidanceLines(l10n, assessment);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.cardPadding),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  Icons.info_outline,
                  size: AppIconSizes.inline,
                  color: c.warning,
                ),
                const SizedBox(width: AppSpacing.s2),
                Expanded(
                  child: Text(
                    l10n.waterGuidanceTitle,
                    style: AppType.titleMedium.toTextStyle(
                      color: c.textPrimary,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.s2),
            for (final line in lines)
              Padding(
                padding: const EdgeInsets.only(bottom: AppSpacing.s2),
                child: Text(
                  line,
                  style: AppType.bodyMedium.toTextStyle(color: c.textPrimary),
                ),
              ),
            Text(
              l10n.waterGuidanceOnly,
              style: AppType.caption.toTextStyle(color: c.textSecondary),
            ),
          ],
        ),
      ),
    );
  }
}

class _RecentTestsCard extends StatelessWidget {
  const _RecentTestsCard({required this.tests, required this.onTap});

  final List<WaterTest> tests;
  final ValueChanged<String> onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var i = 0; i < tests.length; i++) ...[
            if (i > 0) const Divider(),
            _RecentTestRow(test: tests[i], onTap: () => onTap(tests[i].id)),
          ],
        ],
      ),
    );
  }
}

class _RecentTestRow extends StatelessWidget {
  const _RecentTestRow({required this.test, required this.onTap});

  final WaterTest test;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final outOfRange = test.assessment.anyOutOfRange;
    return Semantics(
      button: true,
      child: InkWell(
        onTap: onTap,
        borderRadius: AppRadius.lgAll,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            minHeight: AppLayout.minTouchTarget,
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.s4,
              vertical: AppSpacing.s3,
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        formatAbsoluteDateTime(test.testedAt),
                        style: AppType.labelLarge.toTextStyle(
                          color: c.textPrimary,
                        ),
                      ),
                      const SizedBox(height: AppSpacing.s1),
                      Wrap(
                        spacing: AppSpacing.s3,
                        runSpacing: AppSpacing.s1,
                        children: [
                          Text(
                            '${l10n.waterTestPh} ${formatNumber(test.ph)}',
                            style: AppType.bodyMedium.toTextStyle(
                              color: c.textSecondary,
                            ),
                          ),
                          Text(
                            '${l10n.logTestAmmoniaLabel} '
                            '${formatNumber(test.ammoniaPpm, maxDecimals: 3)}',
                            style: AppType.bodyMedium.toTextStyle(
                              color: c.textSecondary,
                            ),
                          ),
                          Text(
                            '${l10n.logTestNitriteLabel} '
                            '${formatNumber(test.nitritePpm, maxDecimals: 3)}',
                            style: AppType.bodyMedium.toTextStyle(
                              color: c.textSecondary,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                if (outOfRange) ...[
                  const SizedBox(width: AppSpacing.s2),
                  Semantics(
                    label: l10n.waterTestOutOfRange,
                    child: Icon(
                      Icons.warning_amber_rounded,
                      size: AppIconSizes.inline,
                      color: c.warning,
                    ),
                  ),
                ],
                const SizedBox(width: AppSpacing.s2),
                Icon(
                  Icons.chevron_right,
                  size: AppIconSizes.inline,
                  color: c.textSecondary,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
