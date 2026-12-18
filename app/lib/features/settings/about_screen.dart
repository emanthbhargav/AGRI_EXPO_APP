import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/loop_mark.dart';
import '../../core/providers/app_providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// About: app identity, version/environment and H0 scope notes.
class AboutScreen extends ConsumerWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final config = ref.watch(appConfigProvider);
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.aboutTitle)),
      body: ListView(
        padding: EdgeInsets.fromLTRB(pad, AppSpacing.s6, pad, AppSpacing.s8),
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(child: LoopMark(size: 72)),
                  const SizedBox(height: AppSpacing.s4),
                  Text(
                    l10n.appName,
                    textAlign: TextAlign.center,
                    style: context.text.headlineSmall,
                  ),
                  const SizedBox(height: AppSpacing.s2),
                  Text(
                    l10n.aboutDescription,
                    textAlign: TextAlign.center,
                    style: AppType.bodyMedium.toTextStyle(
                      color: c.textSecondary,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s6),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(AppSpacing.cardPadding),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          InfoRow(
                            label: l10n.aboutVersionLabel,
                            value: config.versionLabel,
                          ),
                          InfoRow(
                            label: l10n.aboutEnvironmentLabel,
                            value: config.environmentLabel,
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s4),
                  Text(
                    l10n.aboutH0Note,
                    style: AppType.bodyMedium.toTextStyle(
                      color: c.textSecondary,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s3),
                  Text(
                    l10n.aboutFontsNote,
                    style: AppType.caption.toTextStyle(color: c.textSecondary),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
