import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/test_app.dart';

void main() {
  testWidgets('FarmLoopApp boots to the sign-in screen when signed out', (
    tester,
  ) async {
    final h = await TestHarness.create(signedIn: false);
    await h.pumpApp(tester);

    expect(find.text('Farm Loop'), findsOneWidget);
    expect(find.byKey(const Key('signInEmailField')), findsOneWidget);
    expect(find.byKey(const Key('signInPasswordField')), findsOneWidget);
    expect(find.byKey(const Key('signInSubmitButton')), findsOneWidget);
    expect(h.auth.restoreCalls, 1);
  });
}
