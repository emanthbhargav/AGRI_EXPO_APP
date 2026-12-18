import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-16 Language: English / हिन्दी / తెలుగు, applies immediately and works
/// offline (doc 02 §10.11).
class LanguageScreen extends ConsumerWidget {
  const LanguageScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final current = ref.watch(localeControllerProvider);
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.languageTitle)),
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
                  Text(
                    l10n.languageHelper,
                    style: AppType.bodyMedium.toTextStyle(
                      color: c.textSecondary,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s4),
                  for (final language in AppLanguage.values)
                    Padding(
                      padding: const EdgeInsets.only(bottom: AppSpacing.s2),
                      child: LanguageTile(
                        language: language,
                        selected: language == current,
                        onTap: () => _select(context, ref, language),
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

  Future<void> _select(
    BuildContext context,
    WidgetRef ref,
    AppLanguage language,
  ) async {
    if (ref.read(localeControllerProvider) == language) return;
    final messenger = ScaffoldMessenger.of(context);
    await ref.read(localeControllerProvider.notifier).setLanguage(language);
    if (!context.mounted) return;
    // The widget tree has not rebuilt with the new locale yet at this point,
    // so resolve the confirmation copy for the selected language explicitly.
    final l10n = lookupAppLocalizations(language.locale);
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Text(l10n.languageChanged(language: language.nativeName)),
        ),
      );
  }
}
