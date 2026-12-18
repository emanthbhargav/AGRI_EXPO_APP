import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/trial.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import 'trial_detail_screen.dart';

/// S-09 Insights: the seeded water trial card (doc 02 §10.9).
class InsightsScreen extends ConsumerWidget {
  const InsightsScreen({super.key});

  void _openTrial(BuildContext context) {
    Navigator.of(context).push<void>(
      MaterialPageRoute<void>(builder: (_) => const TrialDetailScreen()),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);
    final summary = ref.watch(trialSummaryProvider);
    final offline = ref.watch(isOfflineProvider);
    final width = MediaQuery.sizeOf(context).width;
    final pad = AppSpacing.screenPadding(width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.insightsTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
        child: live.snapshot == null
            ? _buildNoSnapshot(context, ref, l10n, live, offline, pad)
            : _buildContent(context, l10n, summary, offline, pad),
      ),
    );
  }

  Widget _scrollFrame({required double pad, required Widget child}) {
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
      return _scrollFrame(
        pad: pad,
        child: const Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Skeleton(width: 160, height: 28),
            SizedBox(height: AppSpacing.s4),
            Skeleton(height: 220, borderRadius: AppRadius.lg),
          ],
        ),
      );
    }

    Future<void> retry() => ref.read(liveDataProvider.notifier).refresh();

    if (offline) {
      return _scrollFrame(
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
      return _scrollFrame(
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

    return _scrollFrame(
      pad: pad,
      child: EmptyState(
        icon: Icons.science_outlined,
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
    AppLocalizations l10n,
    TrialSummary? summary,
    bool offline,
    double pad,
  ) {
    return _scrollFrame(
      pad: pad,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (offline) ...[
            AlertBanner(
              tone: AlertBannerTone.warning,
              icon: Icons.cloud_off_outlined,
              title: l10n.offlineHelper,
            ),
            const SizedBox(height: AppSpacing.s4),
          ],
          SectionHeader(title: l10n.trialListTitle),
          const SizedBox(height: AppSpacing.s3),
          if (summary == null)
            EmptyState(
              icon: Icons.science_outlined,
              title: l10n.trialNoTrialTitle,
              body: l10n.trialNoTrialBody,
            )
          else
            _TrialCard(summary: summary, onTap: () => _openTrial(context)),
        ],
      ),
    );
  }
}

class _TrialCard extends StatelessWidget {
  const _TrialCard({required this.summary, required this.onTap});

  final TrialSummary summary;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final trial = summary.trial;
    final crop = trial.crop?.trim() ?? '';
    final seeded = summary.hasSeededHistory || trial.isDemo;
    // The RPC `days` list includes today (start..min(end, today)), so the
    // seeded history count is the number of days before today.
    final historyDays = summary.days.length > 1 ? summary.days.length - 1 : 0;
    final dates =
        '${formatShortDate(trial.startDate)} – ${formatShortDate(trial.endDate)}';

    return Card(
      child: Semantics(
        button: true,
        child: InkWell(
          onTap: onTap,
          borderRadius: AppRadius.lgAll,
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.cardPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(trial.name, style: context.text.titleLarge),
                if (crop.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s1),
                  Text(
                    crop,
                    style: AppType.bodyMedium.toTextStyle(
                      color: c.textSecondary,
                    ),
                  ),
                ],
                const SizedBox(height: AppSpacing.s1),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Padding(
                      padding: const EdgeInsets.only(top: 2),
                      child: Icon(
                        Icons.date_range_outlined,
                        size: 16,
                        color: c.textSecondary,
                      ),
                    ),
                    const SizedBox(width: AppSpacing.s1),
                    Expanded(
                      child: Text(
                        dates,
                        style: AppType.bodyMedium.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.s3),
                Wrap(
                  spacing: AppSpacing.s2,
                  runSpacing: AppSpacing.s2,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    _TrialStatusChip(status: trial.status),
                    _ArmTag(
                      label: l10n.trialArmFixed,
                      icon: Icons.schedule,
                      background: c.soilContainer,
                      foreground: c.onSoilContainer,
                    ),
                    _ArmTag(
                      label: l10n.trialArmSensor,
                      icon: Icons.sensors,
                      background: c.waterContainer,
                      foreground: c.onWaterContainer,
                    ),
                    if (seeded)
                      StatusChip(
                        label: l10n.trialSeededChip,
                        variant: StatusChipVariant.demo,
                      ),
                  ],
                ),
                const SizedBox(height: AppSpacing.s3),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Padding(
                      padding: const EdgeInsets.only(top: 2),
                      child: Icon(
                        Icons.timeline,
                        size: 16,
                        color: c.textSecondary,
                      ),
                    ),
                    const SizedBox(width: AppSpacing.s1),
                    Expanded(
                      child: Text(
                        l10n.trialContextDays(historyDays: historyDays),
                        style: AppType.bodyMedium.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.s3),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        l10n.trialCardOpen,
                        style: AppType.labelLarge.toTextStyle(color: c.primary),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.s2),
                    Icon(Icons.chevron_right, size: 22, color: c.primary),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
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

class _ArmTag extends StatelessWidget {
  const _ArmTag({
    required this.label,
    required this.icon,
    required this.background,
    required this.foreground,
  });

  final String label;
  final IconData icon;
  final Color background;
  final Color foreground;

  @override
  Widget build(BuildContext context) {
    return Container(
      constraints: const BoxConstraints(minHeight: 24),
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.s2,
        vertical: 2,
      ),
      decoration: BoxDecoration(
        color: background,
        borderRadius: AppRadius.pillAll,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: foreground),
          const SizedBox(width: 4),
          Flexible(
            child: Text(
              label,
              maxLines: 2,
              style: AppType.labelMedium.toTextStyle(color: foreground),
            ),
          ),
        ],
      ),
    );
  }
}
