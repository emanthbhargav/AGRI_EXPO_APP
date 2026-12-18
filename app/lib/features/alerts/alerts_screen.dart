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
import 'alert_detail_screen.dart';

/// S-11 Alerts list: local severity/status filters, newest first, cached data
/// still visible offline.
class AlertsScreen extends ConsumerWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(
        toolbarHeight: _appBarHeight(context),
        title: Text(
          l10n.alertsTitle,
          softWrap: true,
          overflow: TextOverflow.visible,
        ),
      ),
      body: const _AlertsBody(),
    );
  }
}

enum _AlertFilter { all, open, critical, warning, resolved }

class _AlertsBody extends ConsumerStatefulWidget {
  const _AlertsBody();

  @override
  ConsumerState<_AlertsBody> createState() => _AlertsBodyState();
}

class _AlertsBodyState extends ConsumerState<_AlertsBody> {
  _AlertFilter _filter = _AlertFilter.all;

  List<Alert> _filtered(List<Alert> alerts) {
    final result = alerts.where((alert) {
      return switch (_filter) {
        _AlertFilter.all => true,
        _AlertFilter.open => alert.status.isActive,
        _AlertFilter.critical => alert.severity == AlertSeverity.critical,
        _AlertFilter.warning => alert.severity == AlertSeverity.warning,
        _AlertFilter.resolved => alert.status == AlertStatus.resolved,
      };
    }).toList();
    result.sort((a, b) {
      final at = a.openedAt;
      final bt = b.openedAt;
      if (at == null && bt == null) return 0;
      if (at == null) return 1;
      if (bt == null) return -1;
      return bt.compareTo(at);
    });
    return result;
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final live = ref.watch(liveDataProvider);
    final alerts = ref.watch(alertsProvider);
    ref.watch(tickProvider);
    final now = ref.watch(nowProvider)();
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    final loadingFirst = live.snapshot == null && live.loading;
    final noData = live.snapshot == null && !live.loading;
    final filtered = _filtered(alerts);

    final filters = <(_AlertFilter, String)>[
      (_AlertFilter.all, l10n.alertsFilterAll),
      (_AlertFilter.open, l10n.alertsFilterOpen),
      (_AlertFilter.critical, l10n.alertsFilterCritical),
      (_AlertFilter.warning, l10n.alertsFilterWarning),
      (_AlertFilter.resolved, l10n.alertsFilterResolved),
    ];

    final Widget content;
    if (loadingFirst) {
      content = _AlertsSkeleton(padding: pad);
    } else if (noData) {
      content = _AlertsError(padding: pad);
    } else if (filtered.isEmpty) {
      content = const _AlertsEmpty();
    } else {
      content = ListView.separated(
        key: const Key('alertsList'),
        physics: const AlwaysScrollableScrollPhysics(),
        padding: EdgeInsets.fromLTRB(pad, AppSpacing.s2, pad, AppSpacing.s8),
        itemCount: filtered.length,
        separatorBuilder: (_, _) => const SizedBox(height: AppSpacing.s3),
        itemBuilder: (context, index) {
          final alert = filtered[index];
          return _AlertRow(
            key: ValueKey('alertRow-${alert.id}'),
            alert: alert,
            now: now,
            onTap: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => AlertDetailScreen(alertId: alert.id),
                ),
              );
            },
          );
        },
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s2),
          child: Wrap(
            spacing: AppSpacing.s2,
            runSpacing: AppSpacing.s2,
            children: [
              for (final entry in filters)
                ChoiceChip(
                  key: Key('alertsFilter-${entry.$1.name}'),
                  label: Text(entry.$2),
                  selected: _filter == entry.$1,
                  onSelected: (_) => setState(() => _filter = entry.$1),
                  materialTapTargetSize: MaterialTapTargetSize.padded,
                ),
            ],
          ),
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
            child: content,
          ),
        ),
      ],
    );
  }
}

class _AlertRow extends StatelessWidget {
  const _AlertRow({
    super.key,
    required this.alert,
    required this.now,
    required this.onTap,
  });

  final Alert alert;
  final DateTime now;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final copy = alertCopyFor(l10n, alert);
    final resolved = alert.status == AlertStatus.resolved;
    final zones = alert.contextZones;
    final zoneText = zones.isEmpty
        ? null
        : zones.map((zone) => l10n.alertContextZone(zone: zone)).join(' · ');

    final card = Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: AppRadius.lgAll,
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.cardPadding),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              AlertSeverityBadge(severity: alert.severity),
              const SizedBox(width: AppSpacing.s3),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      copy.title,
                      style: AppType.titleMedium.toTextStyle(
                        color: resolved ? c.textSecondary : c.textPrimary,
                      ),
                    ),
                    if (zoneText != null) ...[
                      const SizedBox(height: AppSpacing.s1),
                      Text(
                        zoneText,
                        style: AppType.bodyMedium.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                    ],
                    const SizedBox(height: AppSpacing.s2),
                    Wrap(
                      spacing: AppSpacing.s2,
                      runSpacing: AppSpacing.s1,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(
                          formatRelativeTime(l10n, alert.openedAt, now),
                          style: AppType.caption.toTextStyle(
                            color: c.textSecondary,
                          ),
                        ),
                        AlertStatusChip(status: alert.status),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(width: AppSpacing.s1),
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Icon(
                  Icons.chevron_right,
                  size: AppSpacing.s5,
                  color: c.textSecondary,
                ),
              ),
            ],
          ),
        ),
      ),
    );

    final button = Semantics(button: true, child: card);
    if (!resolved) return button;
    return Opacity(opacity: 0.78, child: button);
  }
}

class _AlertsEmpty extends StatelessWidget {
  const _AlertsEmpty();

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return CustomScrollView(
      key: const Key('alertsEmpty'),
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        SliverFillRemaining(
          hasScrollBody: false,
          child: Center(
            child: EmptyState(
              icon: Icons.verified_outlined,
              title: l10n.alertsEmptyTitle,
              body: l10n.alertsEmptyBody,
            ),
          ),
        ),
      ],
    );
  }
}

class _AlertsError extends ConsumerWidget {
  const _AlertsError({required this.padding});

  final double padding;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final live = ref.watch(liveDataProvider);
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
      title = l10n.homeErrorTitle;
      body = l10n.homeEmptyBody;
    }

    return CustomScrollView(
      key: const Key('alertsError'),
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        SliverFillRemaining(
          hasScrollBody: false,
          child: ErrorState(
            title: title,
            body: body,
            supportCode: supportCode,
            onRetry: () => ref.read(liveDataProvider.notifier).refresh(),
          ),
        ),
      ],
    );
  }
}

class _AlertsSkeleton extends StatelessWidget {
  const _AlertsSkeleton({required this.padding});

  final double padding;

  @override
  Widget build(BuildContext context) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: EdgeInsets.fromLTRB(padding, AppSpacing.s2, padding, AppSpacing.s8),
      children: [
        for (var i = 0; i < 4; i++) ...[
          if (i > 0) const SizedBox(height: AppSpacing.s3),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.cardPadding),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: const [
                  Skeleton(width: 40, height: 40, borderRadius: 20),
                  SizedBox(width: AppSpacing.s3),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Skeleton(width: double.infinity, height: 18),
                        SizedBox(height: AppSpacing.s2),
                        Skeleton(width: double.infinity, height: 12),
                        SizedBox(height: AppSpacing.s2),
                        Skeleton(width: 120, height: 24),
                      ],
                    ),
                  ),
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
