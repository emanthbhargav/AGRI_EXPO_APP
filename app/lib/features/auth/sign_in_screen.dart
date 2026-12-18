import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/error_mapper.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';
import '../../app/loop_mark.dart';

/// S-01 Sign in: email/password (seeded account), language switcher, version.
class SignInScreen extends ConsumerStatefulWidget {
  const SignInScreen({super.key});

  @override
  ConsumerState<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends ConsumerState<SignInScreen> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _passwordFocus = FocusNode();
  bool _obscure = true;

  @override
  void dispose() {
    _emailController.dispose();
    _passwordController.dispose();
    _passwordFocus.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    FocusScope.of(context).unfocus();
    ref.read(authControllerProvider.notifier).clearError();
    await ref
        .read(authControllerProvider.notifier)
        .signIn(
          email: _emailController.text,
          password: _passwordController.text,
        );
  }

  Future<void> _demoSignIn() async {
    final config = ref.read(appConfigProvider);
    if (!config.demoAutoLoginAvailable) return;
    FocusScope.of(context).unfocus();
    ref.read(authControllerProvider.notifier).clearError();
    await ref.read(authControllerProvider.notifier).signIn(
          email: config.demoEmail,
          password: config.demoPassword,
        );
  }

  Future<void> _openLanguageSheet() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (sheetContext) {
        final sheetL10n = AppLocalizations.of(sheetContext);
        return Consumer(
          builder: (context, ref, _) {
            final current = ref.watch(localeControllerProvider);
            return BaseSheet(
              title: sheetL10n.signInLanguageSheetTitle,
              child: Column(
                children: [
                  for (final language in AppLanguage.values)
                    Padding(
                      padding: const EdgeInsets.only(bottom: AppSpacing.s2),
                      child: LanguageTile(
                        language: language,
                        selected: language == current,
                        onTap: () async {
                          await ref
                              .read(localeControllerProvider.notifier)
                              .setLanguage(language);
                          if (sheetContext.mounted) {
                            Navigator.of(sheetContext).pop();
                          }
                        },
                      ),
                    ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final auth = ref.watch(authControllerProvider);
    final config = ref.watch(appConfigProvider);
    final offline = ref.watch(isOfflineProvider);
    final submitting = auth.submitting;

    return Scaffold(
      backgroundColor: c.background,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(AppSpacing.s6),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _formKey,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Center(child: LoopMark(size: 72)),
                      const SizedBox(height: AppSpacing.s4),
                      Text(
                        l10n.appName,
                        textAlign: TextAlign.center,
                        style: AppType.headlineMedium.toTextStyle(
                          color: c.textPrimary,
                        ),
                      ),
                      const SizedBox(height: AppSpacing.s1),
                      Text(
                        l10n.tagline,
                        textAlign: TextAlign.center,
                        style: AppType.bodyLarge.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                      const SizedBox(height: AppSpacing.s8),
                      TextFormField(
                        key: const Key('signInEmailField'),
                        controller: _emailController,
                        enabled: !submitting,
                        keyboardType: TextInputType.emailAddress,
                        textInputAction: TextInputAction.next,
                        autofillHints: const [AutofillHints.email],
                        autocorrect: false,
                        decoration: InputDecoration(
                          labelText: l10n.signInEmailLabel,
                          hintText: l10n.signInEmailHint,
                          prefixIcon: const Icon(Icons.mail_outline, size: 20),
                        ),
                        onChanged: (_) {
                          if (ref.read(authControllerProvider).error != null) {
                            ref
                                .read(authControllerProvider.notifier)
                                .clearError();
                          }
                        },
                        validator: (value) {
                          final text = value?.trim() ?? '';
                          if (text.isEmpty) {
                            return l10n.signInEmailRequired;
                          }
                          final at = text.indexOf('@');
                          final dot = text.lastIndexOf('.');
                          if (at <= 0 ||
                              dot <= at + 1 ||
                              dot == text.length - 1) {
                            return l10n.signInEmailInvalid;
                          }
                          return null;
                        },
                      ),
                      const SizedBox(height: AppSpacing.s3),
                      TextFormField(
                        key: const Key('signInPasswordField'),
                        controller: _passwordController,
                        focusNode: _passwordFocus,
                        enabled: !submitting,
                        obscureText: _obscure,
                        textInputAction: TextInputAction.done,
                        autofillHints: const [AutofillHints.password],
                        onFieldSubmitted: (_) => _submit(),
                        decoration: InputDecoration(
                          labelText: l10n.signInPasswordLabel,
                          prefixIcon: const Icon(Icons.lock_outline, size: 20),
                          suffixIcon: IconButton(
                            tooltip: _obscure
                                ? l10n.signInShowPassword
                                : l10n.signInHidePassword,
                            onPressed: () =>
                                setState(() => _obscure = !_obscure),
                            icon: Icon(
                              _obscure
                                  ? Icons.visibility_outlined
                                  : Icons.visibility_off_outlined,
                              size: 20,
                            ),
                          ),
                        ),
                        validator: (value) {
                          if (value == null || value.isEmpty) {
                            return l10n.signInPasswordRequired;
                          }
                          return null;
                        },
                      ),
                      if (auth.error != null) ...[
                        const SizedBox(height: AppSpacing.s3),
                        _SignInErrorBox(
                          message: _signInErrorMessage(l10n, auth.error!),
                        ),
                      ],
                      const SizedBox(height: AppSpacing.s5),
                      PrimaryButton(
                        key: const Key('signInSubmitButton'),
                        label: submitting
                            ? l10n.signInSigningIn
                            : l10n.signInButton,
                        loading: submitting,
                        onPressed: submitting ? null : _submit,
                      ),
                      if (config.demoAutoLoginAvailable) ...[
                        const SizedBox(height: AppSpacing.s2),
                        Center(
                          child: TextButton.icon(
                            key: const Key('signInDemoButton'),
                            onPressed: submitting ? null : _demoSignIn,
                            icon: const Icon(Icons.science_outlined, size: 18),
                            label: Text(l10n.signInDemoButton),
                          ),
                        ),
                      ],
                      const SizedBox(height: AppSpacing.s5),
                      Center(
                        child: TextButton.icon(
                          onPressed: submitting ? null : _openLanguageSheet,
                          icon: const Icon(Icons.translate, size: 18),
                          label: Text(
                            l10n.languageButton,
                            textAlign: TextAlign.center,
                          ),
                        ),
                      ),
                      if (offline) ...[
                        const SizedBox(height: AppSpacing.s2),
                        Text(
                          l10n.signInNetworkBody,
                          textAlign: TextAlign.center,
                          style: AppType.caption.toTextStyle(
                            color: c.textSecondary,
                          ),
                        ),
                      ],
                      const SizedBox(height: AppSpacing.s6),
                      Text(
                        l10n.versionFooter(
                          version: config.appVersion,
                          build: config.environmentLabel,
                        ),
                        textAlign: TextAlign.center,
                        style: AppType.caption.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                      if (config.demoMode) ...[
                        const SizedBox(height: AppSpacing.s1),
                        Text(
                          l10n.demoBuildFooter,
                          textAlign: TextAlign.center,
                          style: AppType.caption.toTextStyle(
                            color: c.textSecondary,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  String _signInErrorMessage(AppLocalizations l10n, Object error) {
    final code = error is AppError ? error.code : mapError(error).code;
    switch (code) {
      case AppErrorCode.invalidCredentials:
        return l10n.signInInvalidCredentialsBody;
      case AppErrorCode.offline:
        return l10n.signInNetworkBody;
      case AppErrorCode.emailNotConfirmed:
        return l10n.errEmailNotConfirmedBody;
      case AppErrorCode.rateLimited:
        return l10n.errRateLimitedBody;
      case AppErrorCode.unauthenticated:
      case AppErrorCode.forbidden:
      case AppErrorCode.validationError:
      case AppErrorCode.invalidParams:
        return l10n.signInInvalidCredentialsBody;
      default:
        return l10n.errUnknownBody;
    }
  }
}

class _SignInErrorBox extends StatelessWidget {
  const _SignInErrorBox({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.all(AppSpacing.s3),
        decoration: BoxDecoration(
          color: c.dangerContainer,
          borderRadius: AppRadius.mdAll,
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(Icons.error_outline, size: 20, color: c.onDangerContainer),
            const SizedBox(width: AppSpacing.s2),
            Expanded(
              child: Text(
                message,
                style: AppType.bodyMedium.toTextStyle(
                  color: c.onDangerContainer,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
