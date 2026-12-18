import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/config/env.dart';
import '../core/providers/providers.dart';
import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';
import '../features/auth/sign_in_screen.dart';
import '../l10n/generated/app_localizations.dart';
import 'app_shell.dart';
import 'loop_mark.dart';

/// Root widget: theme, locale (English / Hindi / Telugu), and auth gate.
class FarmLoopApp extends ConsumerWidget {
  const FarmLoopApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final locale = ref.watch(localeControllerProvider);
    final themeMode = ref.watch(themeModeControllerProvider);

    return MaterialApp(
      title: 'Farm Loop',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      themeMode: themeMode,
      locale: locale.locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      home: const _RootGate(),
    );
  }
}

class _RootGate extends ConsumerWidget {
  const _RootGate();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final config = ref.watch(appConfigProvider);
    if (!config.isConfigured) {
      return _ConfigErrorScreen(config: config);
    }
    return const _AuthGate();
  }
}

class _ConfigErrorScreen extends StatelessWidget {
  const _ConfigErrorScreen({required this.config});

  final AppConfig config;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    return Scaffold(
      backgroundColor: c.background,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(AppSpacing.s6),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  const LoopMark(size: 72),
                  const SizedBox(height: AppSpacing.s4),
                  Text(l10n.configErrorTitle, style: context.text.titleLarge),
                  const SizedBox(height: AppSpacing.s2),
                  Text(
                    l10n.configErrorBody(
                      missing: config.missingOrInvalidKeys.join(', '),
                    ),
                    textAlign: TextAlign.center,
                    style: AppType.bodyMedium.toTextStyle(
                      color: c.textSecondary,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s3),
                  Text(
                    l10n.configErrorHint,
                    textAlign: TextAlign.center,
                    style: AppType.caption.toTextStyle(color: c.textSecondary),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _AuthGate extends ConsumerStatefulWidget {
  const _AuthGate();

  @override
  ConsumerState<_AuthGate> createState() => _AuthGateState();
}

class _AuthGateState extends ConsumerState<_AuthGate> {
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;

    // Any pushed detail route is dismissed when the session ends so sign-out
    // always lands on the sign-in screen.
    ref.listen<AuthStatus>(authStatusProvider, (previous, next) {
      if (next == AuthStatus.signedOut &&
          previous != null &&
          previous != AuthStatus.signedOut) {
        Navigator.of(context).popUntil((route) => route.isFirst);
      }
    });

    final status = ref.watch(authStatusProvider);
    switch (status) {
      case AuthStatus.initializing:
        return Scaffold(
          backgroundColor: c.background,
          body: SafeArea(
            child: Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const LoopMark(size: 76),
                  const SizedBox(height: AppSpacing.s4),
                  Text(
                    l10n.appName,
                    style: const TextStyle(
                      fontFamily: AppFonts.display,
                      fontWeight: FontWeight.w700,
                      fontSize: 24,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.s4),
                  SizedBox(
                    width: 24,
                    height: 24,
                    child: CircularProgressIndicator(
                      strokeWidth: 2.5,
                      color: c.primary,
                      semanticsLabel: l10n.loadingLabel,
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      case AuthStatus.signedOut:
        return const SignInScreen();
      case AuthStatus.signedIn:
        return const AppShell();
    }
  }
}
