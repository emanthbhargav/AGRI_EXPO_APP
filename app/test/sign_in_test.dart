import 'package:farm_loop/core/config/env.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

void main() {
  testWidgets('sign-in validates required fields and email format', (
    tester,
  ) async {
    final h = await TestHarness.create(signedIn: false);
    await h.pumpApp(tester);
    final l10n = enL10n;

    expect(find.byKey(const Key('signInEmailField')), findsOneWidget);
    expect(find.byKey(const Key('signInPasswordField')), findsOneWidget);

    await tester.tap(find.byKey(const Key('signInSubmitButton')));
    await tester.pumpAndSettle();
    expect(find.text(l10n.signInEmailRequired), findsOneWidget);
    expect(find.text(l10n.signInPasswordRequired), findsOneWidget);
    expect(h.auth.signInCalls, 0);

    await tester.enterText(
      find.byKey(const Key('signInEmailField')),
      'not-an-email',
    );
    await tester.tap(find.byKey(const Key('signInSubmitButton')));
    await tester.pumpAndSettle();
    expect(find.text(l10n.signInEmailInvalid), findsOneWidget);
    expect(find.text(l10n.signInPasswordRequired), findsOneWidget);
    expect(h.auth.signInCalls, 0);
  });

  testWidgets('invalid credentials show localized error and stay signed out', (
    tester,
  ) async {
    final h = await TestHarness.create(signedIn: false);
    await h.pumpApp(tester);
    final l10n = enL10n;

    await tester.enterText(
      find.byKey(const Key('signInEmailField')),
      'demo@farmloop.local',
    );
    await tester.enterText(
      find.byKey(const Key('signInPasswordField')),
      'wrong-password',
    );
    await tester.tap(find.byKey(const Key('signInSubmitButton')));
    await tester.pumpAndSettle();

    expect(h.auth.signInCalls, 1);
    expect(h.auth.signOutCalls, 0);
    expect(find.text(l10n.signInInvalidCredentialsBody), findsOneWidget);
    expect(find.text('Farm Loop Model Farm'), findsNothing);
    expect(find.byKey(const Key('signInEmailField')), findsOneWidget);
  });

  testWidgets('successful sign-in lands on Home with Demo ribbon and site', (
    tester,
  ) async {
    final h = await TestHarness.create(signedIn: false);
    await h.pumpApp(tester);
    final l10n = enL10n;

    await tester.enterText(
      find.byKey(const Key('signInEmailField')),
      'demo@farmloop.local',
    );
    await tester.enterText(
      find.byKey(const Key('signInPasswordField')),
      'test-only-password',
    );
    await tester.tap(find.byKey(const Key('signInSubmitButton')));
    await tester.pumpAndSettle();
    await h.settleLive(tester);

    expect(h.auth.signInCalls, 1);
    expect(h.data.fetchSiteContextCalls, greaterThan(0));
    expect(find.byKey(const Key('signInEmailField')), findsNothing);
    expect(find.text('Farm Loop Model Farm'), findsOneWidget);
    expect(find.text(l10n.demoRibbonSimulated), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.text(l10n.homeLoopTitle), findsOneWidget);
  });

  testWidgets('seeded site without simulator shows seeded Demo ribbon', (
    tester,
  ) async {
    final data = FakeDataRepository(
      device: makeDevice(source: 'device'),
      stateSnapshot: makeStateSnapshot(source: 'device'),
    );
    final h = await TestHarness.create(data: data);
    await h.pumpApp(tester);
    final l10n = enL10n;

    expect(find.text(l10n.demoRibbonSeeded), findsOneWidget);
    expect(find.text(l10n.demoRibbonSimulated), findsNothing);
  });

  testWidgets(
    'configuration error is shown when required defines are missing',
    (tester) async {
      final h = await TestHarness.create(
        signedIn: false,
        config: const AppConfig(
          supabaseUrl: '',
          supabaseAnonKey: '',
          siteId: '',
        ),
      );
      await h.pumpApp(tester);
      final l10n = enL10n;
      expect(find.text(l10n.configErrorTitle), findsOneWidget);
      expect(find.byKey(const Key('signInEmailField')), findsNothing);
    },
  );
}
