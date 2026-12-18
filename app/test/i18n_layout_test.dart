import 'package:farm_loop/core/providers/locale_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

void main() {
  Future<void> goBack(WidgetTester tester) async {
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
  }

  for (final locale in ['hi', 'te']) {
    testWidgets(
      'core H0 screens render in $locale at 360 dp without overflow',
      (tester) async {
        final data = FakeDataRepository(
          alerts: [makeWaterPhAlert(testId: 'wt-water-1')],
          waterTests: [
            makeWaterTest(
              id: 'wt-water-1',
              ph: 8.9,
              testedAt: minusNow(const Duration(hours: 2)),
              isDemo: true,
            ),
          ],
          trialSummary: makeTrialSummary(),
        );
        final h = await TestHarness.create(
          data: data,
          initialPrefs: {localePrefsKey: locale},
        );
        await h.pumpApp(tester);
        final l = l10nFor(locale);

        // Home
        expect(find.text(l.homeLoopTitle), findsOneWidget);
        await scrollTo(tester, find.text(l.quickActionViewTrial));

        // Zones list + Zone detail
        await tapNav(tester, l.navZones);
        expect(find.byKey(const ValueKey('zoneCard-1')), findsOneWidget);
        await scrollTo(tester, find.byKey(const ValueKey('zoneCard-4')));
        await tester.scrollUntilVisible(
          find.byKey(const ValueKey('zoneCard-1')),
          -250,
          scrollable: find.byType(Scrollable).first,
        );
        await tester.pumpAndSettle();
        await tester.tap(find.byKey(const ValueKey('zoneCard-1')));
        await tester.pumpAndSettle();
        expect(find.text(l.zoneName(zone: 1)), findsOneWidget);
        await scrollTo(tester, find.byKey(const Key('zoneDetailRulesCard')));
        await goBack(tester);

        // Water + Log water test form
        await tapNav(tester, l.navWater);
        await scrollTo(tester, find.byKey(const Key('waterLogTestButton')));
        await tester.tap(find.byKey(const Key('waterLogTestButton')));
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('logTestDateTime')), findsOneWidget);
        await scrollTo(tester, find.byKey(const Key('logTestSaveButton')));
        await goBack(tester);

        // Insights + Trial detail
        await tapNav(tester, l.navInsights);
        await tester.tap(find.text('Water trial - fixed vs sensor'));
        await tester.pumpAndSettle();
        expect(find.text(l.trialDetailTitle), findsOneWidget);
        await scrollTo(tester, find.text(l.trialLimitationsBody));
        await goBack(tester);

        // Home alerts -> Alerts list -> Alert detail
        await tapNav(tester, l.navHome);
        await tester.tap(find.byTooltip(l.alertsBellTooltip));
        await tester.pumpAndSettle();
        expect(find.text(l.alertsTitle), findsOneWidget);
        await tester.tap(find.byKey(const ValueKey('alertRow-alert-water-ph')));
        await tester.pumpAndSettle();
        expect(find.text(l.alertDetailTitle), findsOneWidget);
        await scrollTo(tester, find.byKey(const Key('alertAcknowledgeButton')));
        await goBack(tester);
        await goBack(tester);

        // More list (scroll to bottom to lay out every row).
        await tapNav(tester, l.navMore);
        await scrollTo(tester, find.text(l.moreSignOut));
      },
    );
  }
}
