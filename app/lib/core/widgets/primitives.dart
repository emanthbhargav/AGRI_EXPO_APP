import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';
import '../theme/tokens.dart';

/// Semantic variant of a [StatusChip]. Colour is never the only signal: every
/// chip pairs an icon + text label.
enum StatusChipVariant { ok, warning, critical, info, neutral, estimated, demo }

/// 24 dp pill: 14 dp icon + label (doc 02 §9).
class StatusChip extends StatelessWidget {
  const StatusChip({
    super.key,
    required this.label,
    required this.variant,
    this.icon,
  });

  final String label;
  final StatusChipVariant variant;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final Color background;
    final Color foreground;
    final Color border;
    final IconData resolvedIcon;

    switch (variant) {
      case StatusChipVariant.ok:
        background = c.successContainer;
        foreground = c.onSuccessContainer;
        border = Colors.transparent;
        resolvedIcon = Icons.check_circle_outline;
      case StatusChipVariant.warning:
        background = c.warningContainer;
        foreground = c.onWarningContainer;
        border = Colors.transparent;
        resolvedIcon = Icons.warning_amber_rounded;
      case StatusChipVariant.critical:
        background = c.dangerContainer;
        foreground = c.onDangerContainer;
        border = Colors.transparent;
        resolvedIcon = Icons.error_outline;
      case StatusChipVariant.info:
        background = c.waterContainer;
        foreground = c.onWaterContainer;
        border = Colors.transparent;
        resolvedIcon = Icons.water_drop_outlined;
      case StatusChipVariant.neutral:
        background = c.surfaceStrong;
        foreground = c.textSecondary;
        border = c.outline;
        resolvedIcon = Icons.circle_outlined;
      case StatusChipVariant.estimated:
        background = c.surface;
        foreground = c.soil;
        border = c.outline;
        resolvedIcon = Icons.calculate_outlined;
      case StatusChipVariant.demo:
        background = c.warningContainer;
        foreground = c.onWarningContainer;
        border = Colors.transparent;
        resolvedIcon = Icons.science_outlined;
    }

    return Container(
      constraints: const BoxConstraints(minHeight: 24),
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.s2,
        vertical: 2,
      ),
      decoration: BoxDecoration(
        color: background,
        borderRadius: AppRadius.pillAll,
        border: border == Colors.transparent ? null : Border.all(color: border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon ?? resolvedIcon, size: 14, color: foreground),
          const SizedBox(width: 4),
          Flexible(
            child: Text(
              label,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: AppType.labelMedium.toTextStyle(color: foreground),
            ),
          ),
        ],
      ),
    );
  }
}

/// Label, value (tabular), unit, optional badge/helper (doc 02 §9).
class MetricTile extends StatelessWidget {
  const MetricTile({
    super.key,
    required this.label,
    required this.value,
    this.unit,
    this.badge,
    this.helper,
    this.valueStyle,
  });

  final String label;
  final String value;
  final String? unit;
  final Widget? badge;
  final String? helper;
  final TextStyle? valueStyle;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Text(
                label,
                style: AppType.caption.toTextStyle(color: c.textSecondary),
              ),
            ),
            if (badge != null) ...[
              const SizedBox(width: AppSpacing.s2),
              badge!,
            ],
          ],
        ),
        const SizedBox(height: AppSpacing.s1),
        Row(
          crossAxisAlignment: CrossAxisAlignment.baseline,
          textBaseline: TextBaseline.alphabetic,
          children: [
            Flexible(
              child: Text(
                value,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style:
                    valueStyle ??
                    AppType.metricLarge.toTextStyle(color: c.textPrimary),
              ),
            ),
            if (unit != null) ...[
              const SizedBox(width: AppSpacing.s1),
              Flexible(
                child: Text(
                  unit!,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
                ),
              ),
            ],
          ],
        ),
        if (helper != null) ...[
          const SizedBox(height: AppSpacing.s1),
          Text(
            helper!,
            style: AppType.caption.toTextStyle(color: c.textSecondary),
          ),
        ],
      ],
    );
  }
}

/// Section title with optional trailing action ("See all").
class SectionHeader extends StatelessWidget {
  const SectionHeader({
    super.key,
    required this.title,
    this.trailing,
    this.semanticHeader = true,
  });

  final String title;
  final Widget? trailing;
  final bool semanticHeader;

  @override
  Widget build(BuildContext context) {
    final titleWidget = Semantics(
      header: semanticHeader,
      child: Text(title, style: context.text.titleLarge),
    );
    if (trailing == null) return titleWidget;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Expanded(child: titleWidget),
        const SizedBox(width: AppSpacing.s2),
        trailing!,
      ],
    );
  }
}

/// Label/value row for read-only detail lists (device info, about).
class InfoRow extends StatelessWidget {
  const InfoRow({
    super.key,
    required this.label,
    required this.value,
    this.trailing,
    this.monospaceValue = false,
  });

  final String label;
  final String value;
  final Widget? trailing;
  final bool monospaceValue;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final valueStyle = monospaceValue
        ? AppType.bodyMedium
              .toTextStyle(color: c.textPrimary)
              .copyWith(fontFamily: 'monospace', fontFamilyFallback: null)
        : AppType.bodyMedium.toTextStyle(color: c.textPrimary);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s2),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            flex: 4,
            child: Text(
              label,
              style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
            ),
          ),
          const SizedBox(width: AppSpacing.s3),
          Expanded(
            flex: 5,
            child: Text(value, textAlign: TextAlign.end, style: valueStyle),
          ),
          if (trailing != null) ...[
            const SizedBox(width: AppSpacing.s2),
            trailing!,
          ],
        ],
      ),
    );
  }
}

/// Rounded placeholder block shown only on the first ever load. Static (no
/// shimmer) so reduce-motion users are unaffected.
class Skeleton extends StatelessWidget {
  const Skeleton({
    super.key,
    this.width,
    this.height = 16,
    this.borderRadius = AppRadius.sm,
  });

  final double? width;
  final double height;
  final double borderRadius;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ExcludeSemantics(
      child: Container(
        width: width,
        height: height,
        decoration: BoxDecoration(
          color: c.surfaceVariant,
          borderRadius: BorderRadius.circular(borderRadius),
        ),
      ),
    );
  }
}

/// Friendly empty state (no dead ends): icon, title, one sentence, action.
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.title,
    required this.body,
    this.icon = Icons.eco_outlined,
    this.action,
  });

  final String title;
  final String body;
  final IconData icon;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.s6),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Container(
            width: 88,
            height: 88,
            decoration: BoxDecoration(
              color: c.surfaceVariant,
              shape: BoxShape.circle,
            ),
            child: Icon(icon, size: 40, color: c.primary),
          ),
          const SizedBox(height: AppSpacing.s4),
          Text(
            title,
            textAlign: TextAlign.center,
            style: context.text.titleLarge,
          ),
          const SizedBox(height: AppSpacing.s2),
          Text(
            body,
            textAlign: TextAlign.center,
            style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
          ),
          if (action != null) ...[
            const SizedBox(height: AppSpacing.s5),
            action!,
          ],
        ],
      ),
    );
  }
}

/// Error state with localized explanation, support code and optional retry.
/// Use `compact: true` for inline card errors; full-screen only when no
/// cached data exists.
class ErrorState extends StatelessWidget {
  const ErrorState({
    super.key,
    required this.title,
    required this.body,
    this.supportCode,
    this.onRetry,
    this.retryLabel,
    this.compact = false,
  });

  final String title;
  final String body;
  final String? supportCode;
  final VoidCallback? onRetry;
  final String? retryLabel;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final content = Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: compact
          ? CrossAxisAlignment.start
          : CrossAxisAlignment.center,
      children: [
        if (!compact)
          Container(
            width: 72,
            height: 72,
            decoration: BoxDecoration(
              color: c.dangerContainer,
              shape: BoxShape.circle,
            ),
            child: Icon(Icons.error_outline, size: 36, color: c.danger),
          ),
        if (!compact) const SizedBox(height: AppSpacing.s4),
        Text(
          title,
          textAlign: compact ? TextAlign.start : TextAlign.center,
          style: compact ? context.text.titleMedium : context.text.titleLarge,
        ),
        const SizedBox(height: AppSpacing.s2),
        Text(
          body,
          textAlign: compact ? TextAlign.start : TextAlign.center,
          style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
        ),
        if (supportCode != null && supportCode!.isNotEmpty) ...[
          const SizedBox(height: AppSpacing.s2),
          Text(
            l10n.supportCodeLabel(code: supportCode!),
            style: AppType.caption.toTextStyle(color: c.textSecondary),
          ),
        ],
        if (onRetry != null) ...[
          const SizedBox(height: AppSpacing.s4),
          SecondaryButton(
            label: retryLabel ?? l10n.actionRetry,
            icon: Icons.refresh,
            onPressed: onRetry,
            expand: false,
          ),
        ],
      ],
    );
    if (compact) {
      return Padding(
        padding: const EdgeInsets.all(AppSpacing.s4),
        child: content,
      );
    }
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(AppSpacing.s6),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: content,
        ),
      ),
    );
  }
}

/// Water-container safety note (rainwater/fish, estimated water, etc.).
/// Not dismissible.
class SafetyNoteCard extends StatelessWidget {
  const SafetyNoteCard({
    super.key,
    required this.title,
    required this.body,
    this.icon = Icons.water_drop_outlined,
  });

  final String title;
  final String body;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(AppSpacing.s4),
      decoration: BoxDecoration(
        color: c.waterContainer,
        borderRadius: AppRadius.mdAll,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: AppIconSizes.inline, color: c.onWaterContainer),
          const SizedBox(width: AppSpacing.s3),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: AppType.titleMedium.toTextStyle(
                    color: c.onWaterContainer,
                  ),
                ),
                const SizedBox(height: AppSpacing.s1),
                Text(
                  body,
                  style: AppType.bodyMedium.toTextStyle(
                    color: c.onWaterContainer,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Primary (filled) action button with inline loading state.
class PrimaryButton extends StatelessWidget {
  const PrimaryButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.loading = false,
    this.destructive = false,
    this.expand = true,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final bool destructive;
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final enabled = onPressed != null && !loading;
    final style = destructive
        ? FilledButton.styleFrom(
            backgroundColor: c.danger,
            foregroundColor: c.onDanger,
            disabledBackgroundColor: c.surfaceStrong,
            disabledForegroundColor: c.textSecondary,
            minimumSize: const Size(64, AppLayout.primaryButtonHeight),
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
            shape: RoundedRectangleBorder(borderRadius: AppRadius.mdAll),
            textStyle: AppType.labelLarge.toTextStyle(),
            elevation: 0,
            tapTargetSize: MaterialTapTargetSize.padded,
          )
        : null;
    final button = FilledButton(
      style: style,
      onPressed: enabled ? onPressed : null,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          if (loading)
            SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                color: destructive ? c.onDanger : c.onPrimary,
              ),
            )
          else if (icon != null)
            Icon(icon, size: 20),
          if (loading || icon != null) const SizedBox(width: AppSpacing.s2),
          Flexible(
            child: Text(
              label,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
            ),
          ),
        ],
      ),
    );
    return expand ? SizedBox(width: double.infinity, child: button) : button;
  }
}

/// Secondary (outlined) action button with inline loading state.
class SecondaryButton extends StatelessWidget {
  const SecondaryButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.loading = false,
    this.expand = true,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final enabled = onPressed != null && !loading;
    final button = OutlinedButton(
      onPressed: enabled ? onPressed : null,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          if (loading)
            SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                color: c.primary,
              ),
            )
          else if (icon != null)
            Icon(icon, size: 20),
          if (loading || icon != null) const SizedBox(width: AppSpacing.s2),
          Flexible(
            child: Text(
              label,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
            ),
          ),
        ],
      ),
    );
    return expand ? SizedBox(width: double.infinity, child: button) : button;
  }
}
