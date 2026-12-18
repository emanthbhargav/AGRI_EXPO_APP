import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/config/env.dart';
import '../../core/models/site.dart';
import '../../core/models/user_profile.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import 'about_screen.dart';
import 'appearance_screen.dart';
import 'automations_screen.dart';
import 'device_info_screen.dart';
import 'help_screen.dart';
import 'language_screen.dart';

/// S-13 More: profile, read-only settings screens and sign out (doc 02 §10.11).
class MoreScreen extends ConsumerWidget {
  const MoreScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final profile = ref.watch(currentProfileProvider);
    final role = ref.watch(siteRoleProvider);
    final site = ref.watch(siteProvider);
    final language = ref.watch(localeControllerProvider);
    final config = ref.watch(appConfigProvider);
    final submitting = ref.watch(
      authControllerProvider.select((state) => state.submitting),
    );
    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.moreTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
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
                    _ProfileCard(
                      profile: profile,
                      role: role,
                      siteName: site?.name,
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    Card(
                      child: Column(
                        children: [
                          _SettingsRow(
                            icon: Icons.sensors_outlined,
                            title: l10n.moreDeviceInfo,
                            subtitle: l10n.moreDeviceInfoSubtitle,
                            onTap: () =>
                                _push(context, const DeviceInfoScreen()),
                          ),
                          const Divider(),
                          _SettingsRow(
                            icon: Icons.tune,
                            title: l10n.moreAutomations,
                            subtitle: l10n.moreAutomationsSubtitle,
                            onTap: () =>
                                _push(context, const AutomationsScreen()),
                          ),
                          const Divider(),
                          _SettingsRow(
                            icon: Icons.translate,
                            title: l10n.moreLanguage,
                            subtitle: l10n.moreLanguageSubtitle,
                            trailing: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(
                                  language.nativeName,
                                  style: AppType.labelLarge.toTextStyle(
                                    color: c.textSecondary,
                                  ),
                                ),
                                const SizedBox(width: AppSpacing.s1),
                                Icon(
                                  Icons.chevron_right,
                                  size: 20,
                                  color: c.textSecondary,
                                ),
                              ],
                            ),
                            onTap: () => _push(context, const LanguageScreen()),
                          ),
                          const Divider(),
                          _SettingsRow(
                            icon: Icons.brightness_6_outlined,
                            title: l10n.moreAppearance,
                            subtitle: l10n.moreAppearanceSubtitle,
                            onTap: () =>
                                _push(context, const AppearanceScreen()),
                          ),
                          const Divider(),
                          _SettingsRow(
                            icon: Icons.health_and_safety_outlined,
                            title: l10n.moreHelpSafety,
                            subtitle: l10n.moreHelpSafetySubtitle,
                            onTap: () => _push(context, const HelpScreen()),
                          ),
                          const Divider(),
                          _SettingsRow(
                            icon: Icons.info_outline,
                            title: l10n.moreAbout,
                            subtitle: l10n.moreAboutSubtitle,
                            onTap: () => _push(context, const AboutScreen()),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s5),
                    OutlinedButton.icon(
                      onPressed: submitting
                          ? null
                          : () => _confirmSignOut(context, ref),
                      icon: submitting
                          ? SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: c.primary,
                              ),
                            )
                          : const Icon(Icons.logout),
                      label: Text(l10n.moreSignOut),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: c.danger,
                        side: BorderSide(
                          color: c.danger.withValues(alpha: 0.65),
                        ),
                        minimumSize: const Size(
                          64,
                          AppLayout.primaryButtonHeight,
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s6),
                    _MoreFooter(config: config),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _push(BuildContext context, Widget screen) {
    Navigator.of(context)
        .push<void>(MaterialPageRoute<void>(builder: (_) => screen));
  }

  Future<void> _confirmSignOut(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final auth = ref.read(authControllerProvider.notifier);
    final confirmed = await showConfirmSheet(
      context,
      title: l10n.signOutConfirmTitle,
      body: l10n.signOutConfirmBody,
      confirmLabel: l10n.signOutConfirmButton,
      cancelLabel: l10n.signOutStayButton,
      destructive: true,
      icon: Icons.logout,
    );
    if (!confirmed) return;
    await auth.signOut();
  }
}

class _ProfileCard extends StatelessWidget {
  const _ProfileCard({
    required this.profile,
    required this.role,
    required this.siteName,
  });

  final UserProfile? profile;
  final SiteRole role;
  final String? siteName;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final name =
        profile?.displayName ??
        ((siteName != null && siteName!.isNotEmpty) ? siteName! : l10n.appName);
    final email = profile?.email.trim() ?? '';
    final roleLabel = switch (role) {
      SiteRole.owner => l10n.roleOwner,
      SiteRole.operator => l10n.roleOperator,
      SiteRole.viewer => l10n.roleViewer,
      SiteRole.unknown => null,
    };
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.cardPadding),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                color: c.primaryContainer,
                shape: BoxShape.circle,
              ),
              child: Icon(
                Icons.person_outline,
                size: 26,
                color: c.onPrimaryContainer,
              ),
            ),
            const SizedBox(width: AppSpacing.s3),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(name, style: context.text.titleMedium),
                  if (email.isNotEmpty) ...[
                    const SizedBox(height: AppSpacing.s1),
                    Text(
                      email,
                      style: AppType.bodyMedium.toTextStyle(
                        color: c.textSecondary,
                      ),
                    ),
                  ],
                  if (roleLabel != null) ...[
                    const SizedBox(height: AppSpacing.s2),
                    StatusChip(
                      label: roleLabel,
                      variant: role == SiteRole.viewer
                          ? StatusChipVariant.neutral
                          : StatusChipVariant.info,
                      icon: Icons.badge_outlined,
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SettingsRow extends StatelessWidget {
  const _SettingsRow({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.trailing,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ListTile(
      onTap: onTap,
      leading: Icon(icon, color: c.textSecondary),
      title: Text(title),
      subtitle: Text(subtitle),
      trailing:
          trailing ??
          Icon(Icons.chevron_right, size: 20, color: c.textSecondary),
    );
  }
}

class _MoreFooter extends StatelessWidget {
  const _MoreFooter({required this.config});

  final AppConfig config;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final hash = config.buildHash.trim();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Text(
          l10n.moreDemoFooter(
            version: config.appVersion,
            environment: config.environmentLabel,
          ),
          textAlign: TextAlign.center,
          style: AppType.caption.toTextStyle(color: c.textSecondary),
        ),
        if (hash.isNotEmpty) ...[
          const SizedBox(height: AppSpacing.s1),
          Text(
            hash,
            textAlign: TextAlign.center,
            style: AppType.caption
                .toTextStyle(color: c.textSecondary)
                .copyWith(fontFamily: 'monospace', fontFamilyFallback: null),
          ),
        ],
        if (config.demoMode) ...[
          const SizedBox(height: AppSpacing.s2),
          StatusChip(
            label: l10n.moreEnvironmentDemo,
            variant: StatusChipVariant.demo,
          ),
        ],
      ],
    );
  }
}
