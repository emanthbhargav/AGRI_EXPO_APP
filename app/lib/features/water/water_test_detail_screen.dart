import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/water_test.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-08 Water test detail: recorded time, values vs ranges, notes and
/// out-of-range guidance (doc 02 §10.7 / §10.8).
class WaterTestDetailScreen extends StatelessWidget {
  const WaterTestDetailScreen({super.key, required this.testId});

  final String testId;

  WaterTest? _findTest(List<WaterTest> tests) {
    for (final test in tests) {
      if (test.id == testId) return test;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final width = MediaQuery.sizeOf(context).width;
    final pad = AppSpacing.screenPadding(width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.waterTestDetailTitle)),
      body: Consumer(
        builder: (context, ref, _) {
          final tests = ref.watch(waterTestsProvider);
          final test = _findTest(tests);
          if (test == null) {
            return ErrorState(
              title: l10n.waterTestNotFound,
              body: l10n.errNotFoundBody,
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
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _RecordedCard(test: test),
                      const SizedBox(height: AppSpacing.s4),
                      _DetailsCard(test: test),
                      if (test.assessment.anyOutOfRange) ...[
                        const SizedBox(height: AppSpacing.s4),
                        _GuidanceCard(assessment: test.assessment),
                      ],
                    ],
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

class _RecordedCard extends StatelessWidget {
  const _RecordedCard({required this.test});

  final WaterTest test;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final outOfRange = test.assessment.anyOutOfRange;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.cardPadding),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: AppSpacing.s2,
              runSpacing: AppSpacing.s2,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  l10n.waterTestRecordedAt,
                  style: AppType.caption.toTextStyle(color: c.textSecondary),
                ),
                if (test.isDemo)
                  StatusChip(
                    label: l10n.waterTestDemoSeeded,
                    variant: StatusChipVariant.demo,
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.s1),
            Text(
              formatAbsoluteDateTime(test.testedAt),
              style: context.text.titleLarge,
            ),
            if (outOfRange) ...[
              const SizedBox(height: AppSpacing.s2),
              StatusChip(
                label: l10n.waterTestOutOfRange,
                variant: StatusChipVariant.warning,
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _DetailsCard extends StatelessWidget {
  const _DetailsCard({required this.test});

  final WaterTest test;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final assessment = test.assessment;
    final phMin = formatNumber(WaterQualityDefaults.phMin, maxDecimals: 1);
    final phMax = formatNumber(WaterQualityDefaults.phMax, maxDecimals: 1);
    final ammoniaMax = formatNumber(WaterQualityDefaults.ammoniaMaxPpm);
    final nitriteMax = formatNumber(WaterQualityDefaults.nitriteMaxPpm);
    final notes = test.notes?.trim() ?? '';
    final hasNotes = notes.isNotEmpty;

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
            Text(l10n.waterTestDetailsTitle, style: context.text.titleMedium),
            const SizedBox(height: AppSpacing.s1),
            _TestResultRow(
              name: l10n.waterTestPh,
              valueText: formatNumber(test.ph),
              rangeText: l10n.waterRangePh(min: phMin, max: phMax),
              status: assessment.ph,
            ),
            const Divider(),
            _TestResultRow(
              name: l10n.logTestAmmoniaLabel,
              valueText: formatNumber(test.ammoniaPpm, maxDecimals: 3),
              rangeText: l10n.waterRangeMax(max: ammoniaMax),
              status: assessment.ammonia,
            ),
            const Divider(),
            _TestResultRow(
              name: l10n.logTestNitriteLabel,
              valueText: formatNumber(test.nitritePpm, maxDecimals: 3),
              rangeText: l10n.waterRangeMax(max: nitriteMax),
              status: assessment.nitrite,
            ),
            if (test.tempC != null) ...[
              const Divider(),
              _TestResultRow(
                name: l10n.waterTestTemp,
                valueText: formatNumber(test.tempC, maxDecimals: 1),
                unit: '°C',
              ),
            ],
            if (hasNotes) ...[
              const Divider(),
              Padding(
                padding: const EdgeInsets.only(top: AppSpacing.s3),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.logTestNotesLabel,
                      style: AppType.titleMedium.toTextStyle(
                        color: context.colors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s2),
                    Text(
                      notes,
                      style: AppType.bodyMedium.toTextStyle(
                        color: context.colors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _TestResultRow extends StatelessWidget {
  const _TestResultRow({
    required this.name,
    required this.valueText,
    this.unit,
    this.rangeText,
    this.status,
  });

  final String name;
  final String valueText;
  final String? unit;
  final String? rangeText;
  final ParameterStatus? status;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final currentStatus = status;

    final String? statusLabel;
    if (currentStatus != null) {
      switch (currentStatus) {
        case ParameterStatus.inRange:
          statusLabel = l10n.waterTestWithinRange;
        case ParameterStatus.above:
          statusLabel = l10n.waterTestAboveRange;
        case ParameterStatus.below:
          statusLabel = l10n.waterTestBelowRange;
      }
    } else {
      statusLabel = null;
    }

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s3),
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
                name,
                style: AppType.titleMedium.toTextStyle(color: c.textPrimary),
              ),
              Text.rich(
                TextSpan(
                  children: [
                    TextSpan(
                      text: valueText,
                      style: AppType.metricSmall.toTextStyle(
                        color: c.textPrimary,
                      ),
                    ),
                    if (unit != null)
                      TextSpan(
                        text: ' $unit',
                        style: AppType.bodyMedium.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
          if (rangeText != null) ...[
            const SizedBox(height: AppSpacing.s1),
            Text(
              rangeText!,
              style: AppType.caption.toTextStyle(color: c.textSecondary),
            ),
          ],
          if (currentStatus != null && statusLabel != null) ...[
            const SizedBox(height: AppSpacing.s2),
            StatusChip(
              label: statusLabel,
              variant: currentStatus == ParameterStatus.inRange
                  ? StatusChipVariant.ok
                  : StatusChipVariant.warning,
            ),
          ],
        ],
      ),
    );
  }
}

class _GuidanceCard extends StatelessWidget {
  const _GuidanceCard({required this.assessment});

  final WaterTestAssessment assessment;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final lines = <String>[
      if (assessment.ph.isOutOfRange) l10n.waterGuidancePh,
      if (assessment.ammonia.isOutOfRange) l10n.waterGuidanceAmmonia,
      if (assessment.nitrite.isOutOfRange) l10n.waterGuidanceNitrite,
    ];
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
