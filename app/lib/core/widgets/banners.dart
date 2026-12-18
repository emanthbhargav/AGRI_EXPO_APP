import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../l10n/generated/app_localizations.dart';
import '../domain/freshness.dart';
import '../providers/providers.dart';
import '../theme/tokens.dart';
import '../utils/formatters.dart';

/// Tone of an [AlertBanner].
enum AlertBannerTone { critical, warning, info }

/// Leading icon, title, short guidance, optional action (doc 02 §9).
/// Not dismissible.
class AlertBanner extends StatelessWidget {
  const AlertBanner({
    super.key,
    required this.tone,
    required this.title,
    this.message,
    this.icon,
    this.actionLabel,
    this.onAction,
    this.onTap,
  });

  final AlertBannerTone tone;
  final String title;
  final String? message;
  final IconData? icon;
  final String? actionLabel;
  final VoidCallback? onAction;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final Color background;
    final Color foreground;
    final IconData defaultIcon;
    switch (tone) {
      case AlertBannerTone.critical:
        background = c.dangerContainer;
        foreground = c.onDangerContainer;
        defaultIcon = Icons.error_outline;
      case AlertBannerTone.warning:
        background = c.warningContainer;
        foreground = c.onWarningContainer;
        defaultIcon = Icons.warning_amber_rounded;
      case AlertBannerTone.info:
        background = c.waterContainer;
        foreground = c.onWaterContainer;
        defaultIcon = Icons.info_outline;
    }

    final content = Container(
      width: double.infinity,
      padding: const EdgeInsets.all(AppSpacing.s3),
      decoration: BoxDecoration(
        color: background,
        borderRadius: AppRadius.mdAll,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 1),
            child: Icon(icon ?? defaultIcon, color: foreground, size: 22),
          ),
          const SizedBox(width: AppSpacing.s3),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: AppType.titleMedium.toTextStyle(color: foreground),
                ),
                if (message != null && message!.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.s1),
                  Text(
                    message!,
                    style: AppType.bodyMedium.toTextStyle(color: foreground),
                  ),
                ],
                if (actionLabel != null && onAction != null) ...[
                  const SizedBox(height: AppSpacing.s2),
                  Semantics(
                    button: true,
                    child: InkWell(
                      onTap: onAction,
                      borderRadius: AppRadius.smAll,
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: AppSpacing.s2,
                          vertical: AppSpacing.s1,
                        ),
                        child: Text(
                          actionLabel!,
                          style: AppType.labelLarge
                              .toTextStyle(color: foreground)
                              .copyWith(
                                decoration: TextDecoration.underline,
                                decorationColor: foreground,
                              ),
                        ),
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );

    if (onTap == null) return content;
    return Semantics(
      button: actionLabel == null,
      child: InkWell(
        onTap: onTap,
        borderRadius: AppRadius.mdAll,
        child: content,
      ),
    );
  }
}

/// Full-width amber demo ribbon. Never dismissible while demo source is
/// active; never mixes demo and live labels.
class DemoRibbon extends ConsumerWidget {
  const DemoRibbon({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final kind = ref.watch(demoKindProvider);
    return DemoRibbonView(kind: kind);
  }
}

/// Stateless variant so placeholders/other shells can reuse the styling.
class DemoRibbonView extends StatelessWidget {
  const DemoRibbonView({super.key, required this.kind});

  final DemoKind kind;

  @override
  Widget build(BuildContext context) {
    if (!kind.isDemo) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final text = kind == DemoKind.simulated
        ? l10n.demoRibbonSimulated
        : l10n.demoRibbonSeeded;
    return Container(
      width: double.infinity,
      color: c.warningContainer,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.s4,
        vertical: AppSpacing.s2,
      ),
      child: Row(
        children: [
          Icon(Icons.science_outlined, size: 18, color: c.onWarningContainer),
          const SizedBox(width: AppSpacing.s2),
          Expanded(
            child: Text(
              text,
              style: AppType.labelMedium.toTextStyle(
                color: c.onWarningContainer,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Offline banner: "Offline — last updated 4 min ago" (or no cached data).
/// Shows only while the last refresh failed due to connectivity.
class OfflineBanner extends ConsumerWidget {
  const OfflineBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.watch(tickProvider);
    final offline = ref.watch(isOfflineProvider);
    if (!offline) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final live = ref.watch(liveDataProvider);
    final snapshot = live.snapshot;
    final now = ref.watch(nowProvider)();
    final text = snapshot == null
        ? l10n.offlineBannerNoData
        : l10n.offlineBanner(
            age: formatRelativeTime(l10n, snapshot.savedAt, now),
          );
    return Semantics(
      liveRegion: true,
      child: Container(
        width: double.infinity,
        decoration: BoxDecoration(
          color: c.surfaceStrong,
          border: Border(bottom: BorderSide(color: c.outline)),
        ),
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.s4,
          vertical: AppSpacing.s2,
        ),
        child: Row(
          children: [
            Icon(Icons.cloud_off_outlined, size: 18, color: c.textPrimary),
            const SizedBox(width: AppSpacing.s2),
            Expanded(
              child: Text(
                text,
                style: AppType.labelMedium.toTextStyle(color: c.textPrimary),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Warning banner when the device is expected online but readings are stale.
class StaleBanner extends ConsumerWidget {
  const StaleBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.watch(tickProvider);
    final stale = ref.watch(isStaleProvider);
    final offline = ref.watch(isOfflineProvider);
    if (!stale || offline) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final now = ref.watch(nowProvider)();
    final age = ref.watch(deviceDataAgeProvider) ?? Duration.zero;
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.s3),
      child: AlertBanner(
        tone: AlertBannerTone.warning,
        icon: Icons.schedule,
        title: l10n.staleBanner(
          age: formatRelativeTime(l10n, now.subtract(age), now),
        ),
      ),
    );
  }
}
