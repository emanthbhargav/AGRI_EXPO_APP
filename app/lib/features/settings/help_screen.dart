import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/tokens.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-17 Help & safety: rainwater, model fish, estimated water, emergency
/// stop, offline behaviour and automatic watering (doc 02 §10.11).
class HelpScreen extends ConsumerWidget {
  const HelpScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);
    final sections = <({IconData icon, String title, String body})>[
      (
        icon: Icons.water_drop_outlined,
        title: l10n.helpRainTitle,
        body: l10n.helpRainBody,
      ),
      (
        icon: Icons.set_meal_outlined,
        title: l10n.helpModelFishTitle,
        body: l10n.helpModelFishBody,
      ),
      (
        icon: Icons.calculate_outlined,
        title: l10n.helpEstimatedTitle,
        body: l10n.helpEstimatedBody,
      ),
      (
        icon: Icons.power_settings_new,
        title: l10n.helpEstopTitle,
        body: l10n.helpEstopBody,
      ),
      (
        icon: Icons.cloud_off_outlined,
        title: l10n.helpOfflineTitle,
        body: l10n.helpOfflineBody,
      ),
      (
        icon: Icons.grass_outlined,
        title: l10n.helpIrrigationTitle,
        body: l10n.helpIrrigationBody,
      ),
    ];

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.helpTitle)),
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
                  for (var i = 0; i < sections.length; i++)
                    Padding(
                      padding: EdgeInsets.only(
                        bottom: i == sections.length - 1
                            ? AppSpacing.s0
                            : AppSpacing.s3,
                      ),
                      child: Card(
                        child: Padding(
                          padding: const EdgeInsets.all(AppSpacing.cardPadding),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Padding(
                                padding: const EdgeInsets.only(top: 1),
                                child: Icon(
                                  sections[i].icon,
                                  size: 22,
                                  color: c.primary,
                                ),
                              ),
                              const SizedBox(width: AppSpacing.s3),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      sections[i].title,
                                      style: context.text.titleMedium,
                                    ),
                                    const SizedBox(height: AppSpacing.s1),
                                    Text(
                                      sections[i].body,
                                      style: AppType.bodyMedium.toTextStyle(
                                        color: c.textSecondary,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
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
}
