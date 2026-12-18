import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

void main() {
  testWidgets(
    'Offline start shows cached content, banner and disables controls',
    (tester) async {
      final cached = makeSnapshot(
        savedAt: minusNow(const Duration(minutes: 4)),
        waterTests: [makeWaterTest(id: 'wt-cached', isDemo: true)],
        trialSummary: makeTrialSummary(),
      );
      final data = FakeDataRepository(now: () => kTestNow)..offline = true;
      final h = await TestHarness.create(data: data, cachedSnapshot: cached);
      await h.pumpApp(tester);
      final l10n = enL10n;

      // Cached Home renders with OfflineBanner and Offline chip.
      expect(data.fetchAllCalls, 0);
      expect(find.text('Farm Loop Model Farm'), findsOneWidget);
      expect(find.text(l10n.homeLoopTitle), findsOneWidget);
      expect(
        find.text(l10n.offlineBanner(age: l10n.timeMinutesAgo(count: 4))),
        findsOneWidget,
      );
      expect(find.text(l10n.chipOffline), findsOneWidget);
      expect(find.text(l10n.demoRibbonSimulated), findsOneWidget);

      // Zones / zone detail are shown from cache but run is disabled.
      await tapNav(tester, l10n.navZones);
      expect(find.byKey(const ValueKey('zoneCard-1')), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('zoneCard-1')));
      await tester.pumpAndSettle();
      expect(
        isButtonDisabled(tester, const Key('zoneDetailWaterNowButton')),
        isTrue,
      );
      expect(find.byKey(const Key('zoneDetailBlockedReason')), findsOneWidget);
      expect(
        tester
            .widget<Text>(find.byKey(const Key('zoneDetailBlockedReason')))
            .data,
        l10n.runSheetBlockedOffline,
      );
      expect(data.requestCommandCalls, isEmpty);

      // Water screen: Log water test disabled with helper text.
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tapNav(tester, l10n.navWater);
      await scrollTo(tester, find.byKey(const Key('waterLogTestButton')));
      expect(isButtonDisabled(tester, const Key('waterLogTestButton')), isTrue);
      expect(find.text(l10n.waterSaveOffline), findsOneWidget);
      expect(find.text(l10n.waterLatestTestTitle), findsOneWidget);

      // Log water test screen opened from Home quick action: save disabled.
      await tapNav(tester, l10n.navHome);
      await scrollTo(tester, find.text(l10n.quickActionLogWaterTest));
      await tester.tap(find.text(l10n.quickActionLogWaterTest));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('logTestDateTime')), findsOneWidget);
      expect(isButtonDisabled(tester, const Key('logTestSaveButton')), isTrue);
      expect(find.text(l10n.waterSaveOffline), findsOneWidget);

      await tester.enterText(find.byKey(const Key('logTestPh')), '7.2');
      await tester.pump();
      await tester.tap(
        find.byKey(const Key('logTestSaveButton')),
        warnIfMissed: false,
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('logTestDateTime')), findsOneWidget);
      expect(data.logWaterTestCalls, isEmpty);
      expect(data.requestCommandCalls, isEmpty);

      // No command was queued while offline.
      final cachedAgain = h.prefs.getString('farmloop.cache.v1.$kTestSiteId');
      expect(cachedAgain, isNotNull);
      expect(cachedAgain, isNot(contains('run_actuator')));
    },
  );

  testWidgets('Offline with no cache shows offline empty state and retry', (
    tester,
  ) async {
    final data = FakeDataRepository(now: () => kTestNow)..offline = true;
    final h = await TestHarness.create(data: data);
    await h.pumpApp(tester);
    final l10n = enL10n;

    expect(find.text(l10n.offlineNoCacheTitle), findsOneWidget);
    expect(find.text(l10n.offlineNoCacheBody), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(data.requestCommandCalls, isEmpty);
  });
}
