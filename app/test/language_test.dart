import 'package:farm_loop/core/providers/locale_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/test_app.dart';

void main() {
  testWidgets(
    'Language screen switches English -> Hindi -> Telugu immediately and persists',
    (tester) async {
      final h = await TestHarness.create();
      await h.pumpApp(tester);
      final en = enL10n;

      await tapNav(tester, en.navMore);
      await scrollTo(tester, find.text(en.moreLanguage));
      await tester.tap(find.text(en.moreLanguage));
      await tester.pumpAndSettle();

      expect(find.text(en.languageTitle), findsOneWidget);
      expect(find.text(AppLanguage.en.nativeName), findsOneWidget);
      expect(find.text(AppLanguage.hi.nativeName), findsOneWidget);
      expect(find.text(AppLanguage.te.nativeName), findsOneWidget);

      // English -> Hindi.
      await tester.tap(find.text(AppLanguage.hi.nativeName));
      await tester.pumpAndSettle();
      final hi = l10nFor('hi');
      expect(find.text(hi.languageTitle), findsOneWidget);
      expect(find.text(en.languageTitle), findsNothing);
      expect(
        find.text(hi.languageChanged(language: AppLanguage.hi.nativeName)),
        findsOneWidget,
      );
      expect(h.prefs.getString(localePrefsKey), 'hi');

      // Hindi -> Telugu (no restart; same widget tree).
      await tester.tap(find.text(AppLanguage.te.nativeName));
      await tester.pumpAndSettle();
      final te = l10nFor('te');
      expect(find.text(te.languageTitle), findsOneWidget);
      expect(find.text(hi.languageTitle), findsNothing);
      expect(h.prefs.getString(localePrefsKey), 'te');

      // Fresh app scope restores the persisted Telugu locale from prefs.
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
      await h.pumpApp(tester);
      expect(find.text(te.homeLoopTitle), findsOneWidget);
      expect(find.text(en.homeLoopTitle), findsNothing);

      await dismissSnackBars(tester);
    },
  );
}
