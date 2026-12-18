import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/l10n/alert_copy.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import 'alert_detail_screen.dart';

/// Persistent compact critical-alert banner (doc 02 §8.3). Shows the first
/// active critical alert with a View action, plus a "+N more" summary when
/// other critical alerts are active. Never dismissible.
class CriticalAlertBanner extends ConsumerWidget {
  const CriticalAlertBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final alerts = ref.watch(activeCriticalAlertsProvider);
    if (alerts.isEmpty) return const SizedBox.shrink();

    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final alert = alerts.first;
    final copy = alertCopyFor(l10n, alert);
    final extra = alerts.length - 1;

    void openDetail() {
      Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => AlertDetailScreen(alertId: alert.id),
        ),
      );
    }

    return Semantics(
      key: const Key('criticalAlertBanner'),
      liveRegion: true,
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          AlertBanner(
            tone: AlertBannerTone.critical,
            title: copy.title,
            message: copy.whatHappened,
            actionLabel: l10n.actionView,
            onAction: openDetail,
            onTap: openDetail,
          ),
          if (extra > 0) ...[
            const SizedBox(height: AppSpacing.s1),
            Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: AppSpacing.s2,
              ),
              child: Text(
                l10n.alertMoreAlerts(count: extra),
                style: AppType.caption.toTextStyle(color: c.textSecondary),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
