import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

void main() {
  testWidgets(
    'Home shows low-water critical banner, alerts summary and navigates',
    (tester) async {
      final state = makeStateSnapshot(
        rainLow: true,
        blockedBy: 'LOW_RAIN_WATER',
        zone1TodayRuntimeS: 140,
        zone2TodayRuntimeS: 165,
        alarms: const ['LOW_RAIN_WATER'],
      );
      final alerts = [
        makeLowRainAlert(),
        makeWaterPhAlert(testId: 'wt-water-1'),
      ];
      final data = FakeDataRepository(
        stateSnapshot: state,
        alerts: alerts,
        waterTests: [
          makeWaterTest(id: 'wt-water-1', ph: 8.9),
          makeWaterTest(
            id: 'wt-ok',
            testedAt: minusNow(const Duration(days: 1)),
            isDemo: true,
          ),
        ],
      );
      final h = await TestHarness.create(data: data);
      await h.pumpApp(tester);
      final l10n = enL10n;

      // Critical banner + alerts summary + site title + demo ribbon.
      expect(find.text('Farm Loop Model Farm'), findsOneWidget);
      expect(find.byKey(const Key('criticalAlertBanner')), findsOneWidget);
      expect(find.text(l10n.alertLowRainWaterTitle), findsOneWidget);
      expect(find.text(l10n.demoRibbonSimulated), findsOneWidget);
      expect(find.text(l10n.chipDemo), findsOneWidget);
      expect(find.text(l10n.homeWarningsOne), findsOneWidget);

      // Banner action deep-links into alert detail.
      await tester.tap(find.text(l10n.actionView));
      await tester.pumpAndSettle();
      expect(find.text(l10n.alertDetailTitle), findsOneWidget);
      expect(find.text(l10n.alertLowRainWaterTitle), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();

      // Alerts summary card opens the alerts list.
      await tester.tap(find.text(l10n.homeWarningsOne));
      await tester.pumpAndSettle();
      expect(find.text(l10n.alertsTitle), findsOneWidget);
      expect(find.text(l10n.alertLowRainWaterTitle), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();

      // Quick actions navigate.
      await scrollTo(tester, find.text(l10n.quickActionWaterZone));
      await tester.tap(find.text(l10n.quickActionWaterZone));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('zoneCard-1')), findsOneWidget);
      await scrollTo(tester, find.byKey(const ValueKey('zoneCard-4')));
      expect(find.byKey(const ValueKey('zoneCard-4')), findsOneWidget);

      await tapNav(tester, l10n.navHome);
      await scrollTo(tester, find.text(l10n.quickActionViewTrial));
      await tester.tap(find.text(l10n.quickActionViewTrial));
      await tester.pumpAndSettle();
      expect(find.text(l10n.trialListTitle), findsOneWidget);

      await tapNav(tester, l10n.navHome);
      await scrollTo(tester, find.text(l10n.quickActionLogWaterTest));
      await tester.tap(find.text(l10n.quickActionLogWaterTest));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('logTestDateTime')), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();

      // Bottom navigation tabs all render their destination screens.
      await tapNav(tester, l10n.navZones);
      expect(find.byKey(const ValueKey('zoneCard-1')), findsOneWidget);
      expect(find.byKey(const ValueKey('zoneCard-2')), findsOneWidget);
      expect(find.byKey(const ValueKey('zoneCard-3')), findsOneWidget);
      expect(find.byKey(const ValueKey('zoneCard-4')), findsOneWidget);

      await tapNav(tester, l10n.navWater);
      expect(find.text(l10n.waterSourcesTitle), findsOneWidget);

      await tapNav(tester, l10n.navInsights);
      expect(find.text(l10n.trialListTitle), findsOneWidget);

      await tapNav(tester, l10n.navMore);
      expect(find.text(l10n.moreDeviceInfo), findsOneWidget);

      await tapNav(tester, l10n.navHome);
      expect(find.text(l10n.homeLoopTitle), findsOneWidget);
    },
  );

  testWidgets('Home water-today shows estimated litres when calibrated', (
    tester,
  ) async {
    final h = await TestHarness.create();
    await h.pumpApp(tester);
    final l10n = enL10n;
    // 90 s + 60 s at 0.8 L/min = 2.0 L.
    expect(find.text(l10n.homeWaterTodayTitle), findsOneWidget);
    expect(find.text(l10n.estimatedLabel), findsOneWidget);
    expect(find.text(formatLitresForTest('2.0')), findsOneWidget);
  });
}

String formatLitresForTest(String litres) => '$litres L';
