import 'package:farm_loop/core/cache/site_cache.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

void main() {
  testWidgets(
    'More -> sign out confirmation clears cache and returns to sign in',
    (tester) async {
      final h = await TestHarness.create();
      await h.pumpApp(tester);
      final l10n = enL10n;

      expect(h.prefs.getString(SiteCache.keyFor(kTestSiteId)), isNotNull);

      await tapNav(tester, l10n.navMore);
      await scrollTo(tester, find.text(l10n.moreSignOut));
      await tester.tap(find.text(l10n.moreSignOut));
      await tester.pumpAndSettle();

      expect(find.text(l10n.signOutConfirmTitle), findsOneWidget);
      expect(find.text(l10n.signOutConfirmBody), findsOneWidget);
      expect(find.text(l10n.signOutStayButton), findsOneWidget);

      // Cancel keeps the session and cache.
      await tester.tap(find.text(l10n.signOutStayButton));
      await tester.pumpAndSettle();
      expect(find.byType(NavigationBar), findsOneWidget);
      expect(h.auth.signOutCalls, 0);
      expect(h.prefs.getString(SiteCache.keyFor(kTestSiteId)), isNotNull);

      // Confirm signs out, clears cached farm data and shows Sign in.
      await tester.tap(find.text(l10n.moreSignOut));
      await tester.pumpAndSettle();
      await tester.tap(
        find.widgetWithText(FilledButton, l10n.signOutConfirmButton),
      );
      await tester.pumpAndSettle();

      expect(h.auth.signOutCalls, 1);
      expect(find.byKey(const Key('signInEmailField')), findsOneWidget);
      expect(find.byType(NavigationBar), findsNothing);
      expect(find.text(l10n.demoRibbonSimulated), findsNothing);
      final cacheKeys = h.prefs
          .getKeys()
          .where((k) => k.startsWith(SiteCache.keyPrefix))
          .toList();
      expect(cacheKeys, isEmpty);
      expect(h.realtime.unsubscribeCalls, greaterThanOrEqualTo(1));
    },
  );
}
