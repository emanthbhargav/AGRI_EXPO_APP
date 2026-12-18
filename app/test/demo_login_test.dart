import 'package:farm_loop/core/config/env.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

AppConfig _configWithDemo({bool demoMode = true, String email = '', String password = ''}) {
  return AppConfig(
    supabaseUrl: 'https://test.supabase.co',
    supabaseAnonKey: 'test-anon-key',
    siteId: kTestSiteId,
    deviceId: kTestDeviceId,
    demoMode: demoMode,
    demoEmail: email,
    demoPassword: password,
  );
}

void main() {
  testWidgets('small demo button signs in without typing when demo defines set', (
    tester,
  ) async {
    final h = await TestHarness.create(
      signedIn: false,
      config: _configWithDemo(
        email: 'demo@farmloop.local',
        password: 'test-only-password',
      ),
    );
    await h.pumpApp(tester);
    final l10n = enL10n;

    expect(find.byKey(const Key('signInDemoButton')), findsOneWidget);
    expect(find.text(l10n.signInDemoButton), findsOneWidget);

    await tester.tap(find.byKey(const Key('signInDemoButton')));
    await tester.pumpAndSettle();
    await h.settleLive(tester);

    expect(h.auth.signInCalls, 1);
    expect(h.auth.lastEmail, 'demo@farmloop.local');
    expect(find.byKey(const Key('signInEmailField')), findsNothing);
    expect(find.text('Farm Loop Model Farm'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);
  });

  testWidgets('demo button is hidden without demo credentials or demo mode', (
    tester,
  ) async {
    final h = await TestHarness.create(
      signedIn: false,
      config: _configWithDemo(),
    );
    await h.pumpApp(tester);
    expect(find.byKey(const Key('signInDemoButton')), findsNothing);
    expect(find.byKey(const Key('signInSubmitButton')), findsOneWidget);
  });
}
