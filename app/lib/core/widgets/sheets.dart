import 'package:material_ui/material_ui.dart';

import '../../l10n/generated/app_localizations.dart';
import '../theme/tokens.dart';
import 'primitives.dart';

/// App-wide scaffold wrapper applying token background and insets.
class AppScaffold extends StatelessWidget {
  const AppScaffold({
    super.key,
    required this.body,
    this.appBar,
    this.bottomNavigationBar,
    this.floatingActionButton,
    this.resizeToAvoidBottomInset = true,
    this.safeAreaTop = false,
    this.backgroundColor,
  });

  final Widget body;
  final PreferredSizeWidget? appBar;
  final Widget? bottomNavigationBar;
  final Widget? floatingActionButton;
  final bool resizeToAvoidBottomInset;
  final bool safeAreaTop;
  final Color? backgroundColor;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    Widget content = body;
    if (safeAreaTop && appBar == null) {
      content = SafeArea(bottom: false, child: content);
    }
    return Scaffold(
      backgroundColor: backgroundColor ?? c.background,
      appBar: appBar,
      body: content,
      bottomNavigationBar: bottomNavigationBar,
      floatingActionButton: floatingActionButton,
      resizeToAvoidBottomInset: resizeToAvoidBottomInset,
    );
  }
}

/// Standard bottom-sheet container with drag handle spacing, title slot and
/// safe-area bottom padding.
class BaseSheet extends StatelessWidget {
  const BaseSheet({
    super.key,
    this.title,
    required this.child,
    this.actions,
    this.scrollControlled = true,
  });

  final String? title;
  final Widget child;
  final List<Widget>? actions;
  final bool scrollControlled;

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final padding = AppSpacing.screenPadding(MediaQuery.of(context).size.width);
    return Padding(
      padding: EdgeInsets.only(bottom: bottomInset),
      child: SafeArea(
        top: false,
        child: SingleChildScrollView(
          padding: EdgeInsets.fromLTRB(
            padding,
            AppSpacing.s2,
            padding,
            AppSpacing.s4,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (title != null) ...[
                Semantics(
                  header: true,
                  child: Text(title!, style: context.text.titleLarge),
                ),
                const SizedBox(height: AppSpacing.s3),
              ],
              child,
              if (actions != null) ...[
                const SizedBox(height: AppSpacing.s4),
                ...actions!,
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Confirmation sheet: title, consequence text, confirm (danger by default),
/// cancel. Returns true only when confirmed.
class ConfirmSheet extends StatelessWidget {
  const ConfirmSheet({
    super.key,
    required this.title,
    required this.body,
    required this.confirmLabel,
    required this.cancelLabel,
    this.destructive = true,
    this.icon,
  });

  final String title;
  final String body;
  final String confirmLabel;
  final String cancelLabel;
  final bool destructive;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final l10n = AppLocalizations.of(context);
    return BaseSheet(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 32, color: destructive ? c.danger : c.primary),
            const SizedBox(height: AppSpacing.s3),
          ],
          Semantics(
            header: true,
            child: Text(
              title,
              textAlign: TextAlign.center,
              style: context.text.titleLarge,
            ),
          ),
          const SizedBox(height: AppSpacing.s2),
          Text(
            body,
            textAlign: TextAlign.center,
            style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
          ),
          const SizedBox(height: AppSpacing.s5),
          PrimaryButton(
            label: confirmLabel,
            onPressed: () => Navigator.of(context).pop(true),
            destructive: destructive,
          ),
          const SizedBox(height: AppSpacing.s2),
          SecondaryButton(
            label: cancelLabel.isEmpty ? l10n.actionCancel : cancelLabel,
            onPressed: () => Navigator.of(context).pop(false),
          ),
        ],
      ),
    );
  }
}

/// Shows a modal [ConfirmSheet] and resolves to true when confirmed.
Future<bool> showConfirmSheet(
  BuildContext context, {
  required String title,
  required String body,
  required String confirmLabel,
  required String cancelLabel,
  bool destructive = true,
  IconData? icon,
}) async {
  final result = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (_) => ConfirmSheet(
      title: title,
      body: body,
      confirmLabel: confirmLabel,
      cancelLabel: cancelLabel,
      destructive: destructive,
      icon: icon,
    ),
  );
  return result ?? false;
}
