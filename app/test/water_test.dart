import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

Future<void> enterField(WidgetTester tester, Key key, String text) async {
  final finder = find.byKey(key);
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.enterText(finder, text);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'Log water test validates, previews out-of-range, saves and raises alert',
    (tester) async {
      final data = FakeDataRepository();
      final h = await TestHarness.create(data: data);
      await h.pumpApp(tester);
      final l10n = enL10n;

      await tapNav(tester, l10n.navWater);
      await scrollTo(tester, find.byKey(const Key('waterLogTestButton')));
      await tester.tap(find.byKey(const Key('waterLogTestButton')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('logTestDateTime')), findsOneWidget);

      // Empty form -> required errors on pH, ammonia and nitrite.
      final save = find.byKey(const Key('logTestSaveButton'));
      await tester.ensureVisible(save);
      await tester.pumpAndSettle();
      await tester.tap(save);
      await tester.pumpAndSettle();
      expect(find.text(l10n.logTestRequired), findsNWidgets(3));
      expect(h.data.logWaterTestCalls, isEmpty);

      // Hard range + non-number validation errors.
      await enterField(tester, const Key('logTestPh'), '15');
      expect(
        find.text(l10n.logTestRangeError(min: '0', max: '14')),
        findsOneWidget,
      );
      await enterField(tester, const Key('logTestAmmonia'), 'abc');
      expect(find.text(l10n.logTestInvalidNumber), findsOneWidget);

      // Out-of-range but valid values show the non-blocking preview.
      await enterField(tester, const Key('logTestPh'), '8.9');
      await enterField(tester, const Key('logTestAmmonia'), '0.1');
      await enterField(tester, const Key('logTestNitrite'), '0.05');
      expect(find.text(l10n.logTestOutOfRangeAbove), findsOneWidget);
      expect(
        find.text(l10n.logTestRangeError(min: '0', max: '14')),
        findsNothing,
      );
      expect(find.text(l10n.logTestInvalidNumber), findsNothing);

      // Save calls log_water_test once and pops true back to Water.
      await tester.ensureVisible(save);
      await tester.pumpAndSettle();
      await tester.tap(save);
      await tester.pumpAndSettle();

      expect(h.data.logWaterTestCalls, hasLength(1));
      final call = h.data.logWaterTestCalls.single;
      expect(call.siteId, kTestSiteId);
      expect(call.input.ph, 8.9);
      expect(call.input.ammoniaPpm, 0.1);
      expect(call.input.nitritePpm, 0.05);
      expect(call.input.tempC, isNull);
      expect(call.input.notes, isNull);
      expect(call.input.testedAt, kTestNow);

      expect(find.byKey(const Key('logTestDateTime')), findsNothing);
      expect(find.text(l10n.waterTestSaved), findsOneWidget);

      // Water screen shows the new test and its out-of-range assessment.
      expect(find.text(l10n.waterTestAboveRange), findsOneWidget);
      expect(find.text(l10n.waterGuidancePh), findsOneWidget);

      // The out-of-range test raised a warning alert visible on Alerts.
      expect(data.alerts, hasLength(1));
      final raised = data.alerts.single;
      expect(raised.code, 'WATER_PH_OUT_OF_RANGE');
      expect(raised.severity.name, 'warning');
      expect(raised.testId, 'wt-new-1');

      await dismissSnackBars(tester);
      await tapNav(tester, l10n.navHome);
      expect(find.text(l10n.homeWarningsOne), findsOneWidget);
      await tester.tap(find.byTooltip(l10n.alertsBellTooltip));
      await tester.pumpAndSettle();
      expect(find.text(l10n.alertsTitle), findsOneWidget);
      expect(find.byKey(ValueKey('alertRow-${raised.id}')), findsOneWidget);
      expect(find.text(l10n.alertWaterPhTitle), findsOneWidget);
    },
  );

  testWidgets('Water screen shows seeded demo latest test and detail', (
    tester,
  ) async {
    final seeded = makeWaterTest(
      id: 'wt-seeded',
      testedAt: minusNow(const Duration(hours: 2)),
      ph: 8.9,
      notes: 'Seeded demo test',
      isDemo: true,
    );
    final data = FakeDataRepository(
      waterTests: [seeded],
      alerts: [makeWaterPhAlert(testId: 'wt-seeded')],
    );
    final h = await TestHarness.create(data: data);
    await h.pumpApp(tester);
    final l10n = enL10n;

    await tapNav(tester, l10n.navWater);
    expect(find.text(l10n.waterLatestTestTitle), findsOneWidget);
    expect(find.text(l10n.waterTestDemoSeeded), findsOneWidget);
    await tester.ensureVisible(find.text(l10n.waterLatestTestTitle));
    await tester.pumpAndSettle();
    await tester.tap(find.text(l10n.waterLatestTestTitle));
    await tester.pumpAndSettle();
    expect(find.text(l10n.waterTestDetailTitle), findsOneWidget);
    expect(find.text(l10n.waterTestOutOfRange), findsOneWidget);
    expect(find.text('Seeded demo test'), findsOneWidget);
  });
}
