import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/domain/zone_status.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import '../alerts/critical_alert_banner.dart';
import 'zone_detail_screen.dart';

/// S-03 Zones list: four zone cards, rain-low callout and critical alerts.
class ZonesScreen extends ConsumerWidget {
  const ZonesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);
    final views = ref.watch(zoneViewsProvider);
    final activeAlerts = ref.watch(activeAlertsProvider);
    final activeCritical = ref.watch(activeCriticalAlertsProvider);
    final deviceState = ref.watch(deviceStateProvider);

    final rainTank = deviceState?.sensors.rainTank;
    final rainLow = activeAlerts.any((a) => a.code == 'LOW_RAIN_WATER') ||
        (rainTank != null && (rainTank.low || !rainTank.valid));

    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);
    final loadingFirst = live.snapshot == null && live.loading;
    final noData = live.snapshot == null && !live.loading;

    final Widget body;
    if (loadingFirst) {
      body = _ZonesSkeleton(padding: pad);
    } else if (noData) {
      body = _ZonesError(padding: pad);
    } else {
      body = _ZonesList(
        views: views,
        padding: pad,
        rainLow: rainLow,
        hasCriticalAlert: activeCritical.isNotEmpty,
      );
    }

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(
        toolbarHeight: _appBarHeight(context),
        title: Text(
          l10n.zonesTitle,
          softWrap: true,
          overflow: TextOverflow.visible,
        ),
      ),
      body: RefreshIndicator(
        onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
        child: body,
      ),
    );
  }
}

class _ZonesList extends StatelessWidget {
  const _ZonesList({
    required this.views,
    required this.padding,
    required this.rainLow,
    required this.hasCriticalAlert,
  });

  final List<ZoneView> views;
  final double padding;
  final bool rainLow;
  final bool hasCriticalAlert;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    return ListView(
      key: const Key('zonesList'),
      physics: const AlwaysScrollableScrollPhysics(),
      padding: EdgeInsets.fromLTRB(padding, AppSpacing.s4, padding, AppSpacing.s8),
      children: [
        if (hasCriticalAlert) ...[
          const CriticalAlertBanner(),
          const SizedBox(height: AppSpacing.s3),
        ],
        if (rainLow) ...[
          AlertBanner(
            key: const Key('zonesPausedCallout'),
            tone: AlertBannerTone.critical,
            icon: Icons.water_drop_outlined,
            title: l10n.zonesPausedBanner,
          ),
          const SizedBox(height: AppSpacing.s3),
        ],
        Text(
          l10n.zonesHelper,
          style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
        ),
        const SizedBox(height: AppSpacing.s4),
        for (var i = 0; i < views.length; i++) ...[
          if (i > 0) const SizedBox(height: AppSpacing.s3),
          ZoneCard(
            key: ValueKey('zoneCard-${views[i].zone}'),
            view: views[i],
            onTap: () {
              final zone = views[i].zone;
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => ZoneDetailScreen(zone: zone),
                ),
              );
            },
          ),
        ],
      ],
    );
  }
}

class _ZonesSkeleton extends StatelessWidget {
  const _ZonesSkeleton({required this.padding});

  final double padding;

  @override
  Widget build(BuildContext context) {
    return ListView(
      key: const Key('zonesSkeleton'),
      physics: const AlwaysScrollableScrollPhysics(),
      padding: EdgeInsets.fromLTRB(padding, AppSpacing.s4, padding, AppSpacing.s8),
      children: [
        const Skeleton(width: double.infinity, height: 14),
        const SizedBox(height: AppSpacing.s4),
        for (var i = 0; i < 4; i++) ...[
          if (i > 0) const SizedBox(height: AppSpacing.s3),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.cardPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: const [
                  Row(
                    children: [
                      Skeleton(width: 96, height: 20),
                      Spacer(),
                      Skeleton(width: 84, height: 24),
                    ],
                  ),
                  SizedBox(height: AppSpacing.s4),
                  Skeleton(width: double.infinity, height: 18),
                  SizedBox(height: AppSpacing.s3),
                  Skeleton(width: double.infinity, height: 12),
                ],
              ),
            ),
          ),
        ],
      ],
    );
  }
}

class _ZonesError extends ConsumerWidget {
  const _ZonesError({required this.padding});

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
      key: const Key('zonesError'),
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

double _appBarHeight(BuildContext context) {
  final scaled = MediaQuery.textScalerOf(context).scale(AppLayout.appBarHeight);
  return scaled.clamp(AppLayout.appBarHeight, AppLayout.appBarHeight * 2).toDouble();
}
