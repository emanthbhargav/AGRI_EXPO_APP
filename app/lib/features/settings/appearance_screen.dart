import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../l10n/generated/app_localizations.dart';

/// Appearance: system / light / dark theme selection, applied immediately.
class AppearanceScreen extends ConsumerWidget {
  const AppearanceScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final current = ref.watch(themeModeControllerProvider);
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.appearanceTitle)),
      body: ListView(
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
                  for (final mode in const [
                    ThemeMode.system,
                    ThemeMode.light,
                    ThemeMode.dark,
                  ])
                    Padding(
                      padding: const EdgeInsets.only(bottom: AppSpacing.s2),
                      child: _ThemeModeTile(
                        label: _label(l10n, mode),
                        selected: mode == current,
                        onTap: () => _setMode(ref, mode),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  String _label(AppLocalizations l10n, ThemeMode mode) {
    switch (mode) {
      case ThemeMode.system:
        return l10n.appearanceSystem;
      case ThemeMode.light:
        return l10n.appearanceLight;
      case ThemeMode.dark:
        return l10n.appearanceDark;
    }
  }

  Future<void> _setMode(WidgetRef ref, ThemeMode mode) {
    return ref.read(themeModeControllerProvider.notifier).setMode(mode);
  }
}

class _ThemeModeTile extends StatelessWidget {
  const _ThemeModeTile({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      selected: selected,
      inMutuallyExclusiveGroup: true,
      button: true,
      label: label,
      child: InkWell(
        onTap: onTap,
        borderRadius: AppRadius.mdAll,
        child: Container(
          constraints: const BoxConstraints(minHeight: 56),
          padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.s3,
            vertical: AppSpacing.s3,
          ),
          decoration: BoxDecoration(
            color: selected ? c.primaryContainer : c.surface,
            borderRadius: AppRadius.mdAll,
            border: Border.all(
              color: selected ? c.primary : c.outline,
              width: selected ? 1.5 : 1,
            ),
          ),
          child: Row(
            children: [
              Icon(
                selected
                    ? Icons.radio_button_checked
                    : Icons.radio_button_unchecked,
                color: selected ? c.onPrimaryContainer : c.textSecondary,
                size: 22,
              ),
              const SizedBox(width: AppSpacing.s3),
              Expanded(
                child: Text(
                  label,
                  style: AppType.titleMedium.toTextStyle(
                    color: selected ? c.onPrimaryContainer : c.textPrimary,
                  ),
                ),
              ),
              if (selected)
                Icon(Icons.check, color: c.onPrimaryContainer, size: 22),
            ],
          ),
        ),
      ),
    );
  }
}
