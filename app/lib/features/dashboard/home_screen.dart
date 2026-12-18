import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/domain/zone_status.dart';
import '../../core/models/device_state.dart';
import '../../core/models/site_snapshot.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import '../alerts/alerts_screen.dart';
import '../alerts/critical_alert_banner.dart';
import '../settings/help_screen.dart';
import '../water/log_water_test_screen.dart';
import '../zones/zone_detail_screen.dart';

/// S-02 Home / Dashboard: source + alerts header, farm loop, water today,
/// zones preview and quick actions (doc 02 §10.3).
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key, required this.onOpenTab});

  /// Switches the shell tab: 0 Home, 1 Zones, 2 Water, 3 Insights, 4 More.
  final ValueChanged<int> onOpenTab;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);
    ref.watch(tickProvider);
    final now = ref.watch(nowProvider)();
    final snapshot = live.snapshot;
    final site = ref.watch(siteProvider);
    final isOffline = ref.watch(isOfflineProvider);
    final isDemo = ref.watch(isDemoProvider);
    final activeAlertCount = ref.watch(activeAlertCountProvider);
    final activeAlerts = ref.watch(activeAlertsProvider);
    final warningCount = activeAlerts
        .where((alert) => !alert.isCritical)
        .length;
    final waterToday = ref.watch(waterTodayProvider);
    final zones = ref.watch(zoneViewsProvider);
    final mode = snapshot?.deviceState?.mode;
    final title = site?.name ?? l10n.appName;

    final appBar = AppBar(
      title: Text(title, maxLines: 1, overflow: TextOverflow.ellipsis),
      actions: [
        Padding(
          padding: const EdgeInsets.only(right: AppSpacing.s1),
          child: Semantics(
            label: activeAlertCount > 0
                ? l10n.alertsBellSemantics(count: activeAlertCount)
                : l10n.alertsBellSemanticsNone,
            button: true,
            child: IconButton(
              tooltip: l10n.alertsBellTooltip,
              onPressed: () => _openAlerts(context),
              icon: Badge(
                isLabelVisible: activeAlertCount > 0,
                smallSize: 8,
                backgroundColor: c.danger,
                child: const Icon(Icons.notifications_outlined),
              ),
            ),
          ),
        ),
      ],
    );

    if (live.loading && snapshot == null) {
      return Scaffold(
        backgroundColor: c.background,
        appBar: appBar,
        body: _HomeSkeleton(),
      );
    }

    if (snapshot == null) {
      final error = live.lastError;
      if (error != null && !error.isOffline) {
        final localized = localizeAppError(l10n, error);
        return Scaffold(
          backgroundColor: c.background,
          appBar: appBar,
          body: ErrorState(
            title: l10n.homeErrorTitle,
            body: localized.body,
            supportCode: localized.supportCode,
            onRetry: () {
              ref.read(liveDataProvider.notifier).refresh();
            },
          ),
        );
      }
      final offline = isOffline || (error?.isOffline ?? false);
      final empty = EmptyState(
        title: offline ? l10n.offlineNoCacheTitle : l10n.homeEmptyTitle,
        body: offline ? l10n.offlineNoCacheBody : l10n.homeEmptyBody,
        icon: offline ? Icons.cloud_off_outlined : Icons.eco_outlined,
        action: SecondaryButton(
          label: l10n.actionRetry,
          icon: Icons.refresh,
          expand: false,
          onPressed: () {
            ref.read(liveDataProvider.notifier).refresh();
          },
        ),
      );
      return Scaffold(
        backgroundColor: c.background,
        appBar: appBar,
        body: RefreshIndicator(
          onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
          child: LayoutBuilder(
            builder: (context, constraints) => SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: constraints.maxHeight),
                child: Center(child: empty),
              ),
            ),
          ),
        ),
      );
    }

    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);
    final lastUpdated = formatLastUpdated(l10n, snapshot.savedAt, now);
    final sourceLine = l10n.sourceLabel(
      source: _sourceText(l10n, snapshot, isOffline),
    );
    final connectionChip = _connectionChip(
      l10n,
      isOffline: isOffline,
      isDemo: isDemo,
    );
    final modeChip = mode == null ? null : _modeChip(l10n, mode);
    final litres = waterToday.estimatedLitres;

    return Scaffold(
      backgroundColor: c.background,
      appBar: appBar,
      body: RefreshIndicator(
        onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(pad, AppSpacing.s2, pad, AppSpacing.s8),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(
                  maxWidth: AppLayout.maxContentWidthMedium,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Wrap(
                      spacing: AppSpacing.s2,
                      runSpacing: AppSpacing.s2,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        connectionChip,
                        ?modeChip,
                        Text(
                          lastUpdated,
                          style: AppType.caption.toTextStyle(
                            color: c.textSecondary,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.s3),
                    const StaleBanner(),
                    const CriticalAlertBanner(),
                    const SizedBox(height: AppSpacing.s3),
                    Card(
                      shape: RoundedRectangleBorder(
                        borderRadius: AppRadius.xlAll,
                        side: BorderSide(
                          color: c.outline.withValues(alpha: 0.7),
                        ),
                      ),
                      clipBehavior: Clip.antiAlias,
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.cardPadding),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            SectionHeader(title: l10n.homeLoopTitle),
                            const SizedBox(height: AppSpacing.s4),
                            LoopStrip(
                              onWaterTap: () => onOpenTab(2),
                              onFishTap: () => onOpenTab(2),
                              onWasteTap: () => _openHelp(context),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s5),
                    Semantics(
                      button: true,
                      child: Card(
                        child: InkWell(
                          borderRadius: AppRadius.lgAll,
                          onTap: () => _openAlerts(context),
                          child: ConstrainedBox(
                            constraints: const BoxConstraints(
                              minHeight: AppLayout.minTouchTarget,
                            ),
                            child: Padding(
                              padding: const EdgeInsets.all(
                                AppSpacing.cardPadding,
                              ),
                              child: Row(
                                children: [
                                  Icon(
                                    warningCount > 0
                                        ? Icons.warning_amber_rounded
                                        : Icons.verified_user_outlined,
                                    size: 22,
                                    color: warningCount > 0
                                        ? c.warning
                                        : c.success,
                                  ),
                                  const SizedBox(width: AppSpacing.s3),
                                  Expanded(
                                    child: Text(
                                      alertCountLabel(l10n, warningCount),
                                      style: context.text.titleMedium,
                                    ),
                                  ),
                                  const SizedBox(width: AppSpacing.s2),
                                  Icon(
                                    Icons.chevron_right,
                                    size: 20,
                                    color: c.textSecondary,
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s5),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.cardPadding),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            MetricTile(
                              label: l10n.homeWaterTodayTitle,
                              value: litres != null
                                  ? formatLitres(l10n, litres)
                                  : l10n.homeWaterNotCalibrated,
                              badge: litres != null
                                  ? StatusChip(
                                      label: l10n.estimatedLabel,
                                      variant: StatusChipVariant.estimated,
                                    )
                                  : null,
                              valueStyle: context.metricMediumStyle.copyWith(
                                color: litres != null
                                    ? c.textPrimary
                                    : c.textSecondary,
                              ),
                            ),
                            const SizedBox(height: AppSpacing.s3),
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Expanded(
                                  child: Text(
                                    l10n.homePumpTime,
                                    style: AppType.caption.toTextStyle(
                                      color: c.textSecondary,
                                    ),
                                  ),
                                ),
                                const SizedBox(width: AppSpacing.s2),
                                Flexible(
                                  child: Text(
                                    formatRuntime(
                                      l10n,
                                      waterToday.totalRuntimeS,
                                    ),
                                    textAlign: TextAlign.end,
                                    style: context.metricSmallStyle,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: AppSpacing.s2),
                            Text(
                              l10n.homeWaterMethodNote,
                              style: AppType.caption.toTextStyle(
                                color: c.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s5),
                    SectionHeader(
                      title: l10n.homeZonesTitle,
                      trailing: TextButton(
                        onPressed: () => onOpenTab(1),
                        child: Text(l10n.actionSeeAll),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s3),
                    ..._zoneRows(context, zones),
                    const SizedBox(height: AppSpacing.s5),
                    SectionHeader(title: l10n.homeQuickActionsTitle),
                    const SizedBox(height: AppSpacing.s3),
                    SecondaryButton(
                      icon: Icons.water_drop_outlined,
                      label: l10n.quickActionWaterZone,
                      onPressed: () => onOpenTab(1),
                    ),
                    const SizedBox(height: AppSpacing.s2),
                    SecondaryButton(
                      icon: Icons.science_outlined,
                      label: l10n.quickActionLogWaterTest,
                      onPressed: () => _logWaterTest(context),
                    ),
                    const SizedBox(height: AppSpacing.s2),
                    SecondaryButton(
                      icon: Icons.bar_chart_outlined,
                      label: l10n.quickActionViewTrial,
                      onPressed: () => onOpenTab(3),
                    ),
                    const SizedBox(height: AppSpacing.s6),
                    Text(
                      lastUpdated,
                      style: AppType.caption.toTextStyle(
                        color: c.textSecondary,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s1),
                    Text(
                      sourceLine,
                      style: AppType.caption.toTextStyle(
                        color: c.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  StatusChip _connectionChip(
    AppLocalizations l10n, {
    required bool isOffline,
    required bool isDemo,
  }) {
    if (isOffline) {
      return StatusChip(
        label: l10n.chipOffline,
        variant: StatusChipVariant.neutral,
        icon: Icons.cloud_off_outlined,
      );
    }
    if (isDemo) {
      return StatusChip(label: l10n.chipDemo, variant: StatusChipVariant.demo);
    }
    return StatusChip(
      label: l10n.chipLive,
      variant: StatusChipVariant.ok,
      icon: Icons.sensors,
    );
  }

  StatusChip? _modeChip(AppLocalizations l10n, DeviceMode mode) {
    switch (mode) {
      case DeviceMode.auto:
        return StatusChip(
          label: l10n.modeAuto,
          variant: StatusChipVariant.ok,
          icon: Icons.autorenew,
        );
      case DeviceMode.manual:
        return StatusChip(
          label: l10n.modeManual,
          variant: StatusChipVariant.info,
          icon: Icons.pan_tool_outlined,
        );
      case DeviceMode.maintenance:
        return StatusChip(
          label: l10n.modeMaintenance,
          variant: StatusChipVariant.warning,
          icon: Icons.build_outlined,
        );
      case DeviceMode.unknown:
        return null;
    }
  }

  String _sourceText(
    AppLocalizations l10n,
    SiteSnapshot snapshot,
    bool isOffline,
  ) {
    if (isOffline) return l10n.chipOffline;
    if (snapshot.device?.isSimulator == true ||
        snapshot.deviceState?.isSimulator == true) {
      return l10n.sourceSimulator;
    }
    if (snapshot.device != null) return l10n.sourceDevice;
    return l10n.sourceSeed;
  }

  List<Widget> _zoneRows(BuildContext context, List<ZoneView> zones) {
    final rows = <Widget>[];
    for (var i = 0; i < zones.length; i += 2) {
      final left = zones[i];
      final right = i + 1 < zones.length ? zones[i + 1] : null;
      final hasMore = i + 2 < zones.length;
      rows.add(
        Padding(
          padding: EdgeInsets.only(
            bottom: hasMore ? AppSpacing.s3 : AppSpacing.s0,
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: ZoneCard(
                  view: left,
                  showChevron: false,
                  onTap: () => _openZone(context, left.zone),
                ),
              ),
              const SizedBox(width: AppSpacing.s3),
              Expanded(
                child: right == null
                    ? const SizedBox.shrink()
                    : ZoneCard(
                        view: right,
                        showChevron: false,
                        onTap: () => _openZone(context, right.zone),
                      ),
              ),
            ],
          ),
        ),
      );
    }
    return rows;
  }

  void _openAlerts(BuildContext context) {
    Navigator.of(
      context,
    ).push<void>(MaterialPageRoute<void>(builder: (_) => const AlertsScreen()));
  }

  void _openZone(BuildContext context, int zone) {
    Navigator.of(context).push<void>(
      MaterialPageRoute<void>(builder: (_) => ZoneDetailScreen(zone: zone)),
    );
  }

  void _openHelp(BuildContext context) {
    Navigator.of(
      context,
    ).push<void>(MaterialPageRoute<void>(builder: (_) => const HelpScreen()));
  }

  Future<void> _logWaterTest(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    final savedText = AppLocalizations.of(context).waterTestSaved;
    final saved = await Navigator.of(context).push<bool>(
      MaterialPageRoute<bool>(builder: (_) => const LogWaterTestScreen()),
    );
    if (saved == true) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(savedText)));
    }
  }
}

class _HomeSkeleton extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);
    return Semantics(
      label: l10n.loadingLabel,
      container: true,
      child: ExcludeSemantics(
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s8),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(
                  maxWidth: AppLayout.maxContentWidthMedium,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Wrap(
                      spacing: AppSpacing.s2,
                      runSpacing: AppSpacing.s2,
                      children: [
                        Skeleton(width: 76, height: 28),
                        Skeleton(width: 120, height: 16),
                        Skeleton(width: 140, height: 16),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.cardPadding),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Skeleton(width: 140, height: 20),
                            const SizedBox(height: AppSpacing.s4),
                            Row(
                              children: [
                                const Expanded(child: Skeleton(height: 88)),
                                const SizedBox(width: AppSpacing.s3),
                                const Expanded(child: Skeleton(height: 88)),
                                const SizedBox(width: AppSpacing.s3),
                                const Expanded(child: Skeleton(height: 88)),
                              ],
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.cardPadding),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Skeleton(width: 150, height: 16),
                            const SizedBox(height: AppSpacing.s3),
                            const Skeleton(width: 110, height: 32),
                            const SizedBox(height: AppSpacing.s3),
                            const Skeleton(height: 14),
                            const SizedBox(height: AppSpacing.s2),
                            const Skeleton(width: 220, height: 14),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    Row(
                      children: [
                        const Expanded(child: Skeleton(height: 136)),
                        const SizedBox(width: AppSpacing.s3),
                        const Expanded(child: Skeleton(height: 136)),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.s3),
                    Row(
                      children: [
                        const Expanded(child: Skeleton(height: 136)),
                        const SizedBox(width: AppSpacing.s3),
                        const Expanded(child: Skeleton(height: 136)),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
