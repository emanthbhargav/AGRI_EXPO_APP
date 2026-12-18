import 'package:farm_loop/core/models/alert.dart';
import 'package:farm_loop/core/models/command.dart';
import 'package:farm_loop/core/providers/locale_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';

import '../test/helpers/fakes.dart';
import '../test/helpers/fixtures.dart';
import '../test/helpers/test_app.dart';

/// H0 eight-step journey entrypoint wired to deterministic in-memory fakes.
///
/// IMPORTANT: this is NOT the live cloud/device journey. The real 8-step
/// journey against Supabase + managed MQTT + simulator + Android emulator
/// requires credentials/a device and remains unverified locally. This test
/// exists as an executable UI-flow regression harness and compiles for
/// `integration_test`; see docs/handoffs/qa_report.md.
Future<void> _enter(WidgetTester tester, Key key, String text) async {
  final finder = find.byKey(key);
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.enterText(finder, text);
  await tester.pumpAndSettle();
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('H0 journey (local fakes, no network/cloud)', (tester) async {
    final data = FakeDataRepository(
      trialSummary: makeTrialSummary(),
      waterTests: [],
    );
    final h = await TestHarness.create(signedIn: false, data: data);
    await h.pumpApp(tester);
    final en = enL10n;

    // Step 1: sign in and see Home + Demo ribbon.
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
    expect(find.text('Farm Loop Model Farm'), findsOneWidget);
    expect(find.text(en.demoRibbonSimulated), findsOneWidget);

    // Step 2: Zones -> Zone 1 -> 30 s run -> authoritative countdown.
    await tapNav(tester, en.navZones);
    await tester.tap(find.byKey(const ValueKey('zoneCard-1')));
    await tester.pumpAndSettle();
    final waterNow = find.byKey(const Key('zoneDetailWaterNowButton'));
    await tester.ensureVisible(waterNow);
    await tester.pumpAndSettle();
    await tester.tap(waterNow);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('runSheetDuration-30')));
    await tester.pumpAndSettle();
    final start = find.byKey(const Key('runSheetStartButton'));
    await tester.ensureVisible(start);
    await tester.pumpAndSettle();
    await tester.tap(start);
    await tester.pumpAndSettle();
    expect(h.data.requestCommandCalls, hasLength(1));
    expect(h.data.requestCommandCalls.single.params, {'duration_s': 30});
    expect(find.textContaining('Running -'), findsNothing);

    final issued = data.commands.first;
    data.commands = [
      makeCommand(
        id: issued.id,
        status: CommandStatus.accepted,
        issuedAt: issued.issuedAt,
        expiresAt: issued.expiresAt,
        ackedAt: h.now,
      ),
    ];
    await h.emitAndSettle(tester, 'commands');
    expect(find.text(en.zoneWaitingForDevice), findsOneWidget);
    data.stateSnapshot = makeStateSnapshot(
      zone1On: true,
      zone1RemainingS: 30,
      zone1TodayRuntimeS: 120,
    );
    await h.emitAndSettle(tester, 'device_state_latest');
    expect(find.text(en.zonePumpRunning(remaining: 30)), findsOneWidget);
    data.commands = [
      makeCommand(
        id: issued.id,
        status: CommandStatus.completed,
        issuedAt: issued.issuedAt,
        expiresAt: issued.expiresAt,
        ackedAt: h.now,
        completedAt: h.now,
      ),
    ];
    data.stateSnapshot = makeStateSnapshot(
      zone1On: false,
      zone1TodayRuntimeS: 120,
    );
    await h.emitAndSettle(tester, 'commands');
    expect(find.text(en.commandCompleted), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

    // Step 3: low rain water -> critical banner + blocked zones; clear.
    data.stateSnapshot = makeStateSnapshot(
      rainLow: true,
      blockedBy: 'LOW_RAIN_WATER',
      alarms: const ['LOW_RAIN_WATER'],
    );
    data.alerts = [makeLowRainAlert()];
    await h.emitAndSettle(tester, 'alerts');
    await tapNav(tester, en.navHome);
    expect(find.byKey(const Key('criticalAlertBanner')), findsOneWidget);
    await tapNav(tester, en.navZones);
    expect(find.byKey(const Key('zonesPausedCallout')), findsOneWidget);
    data.stateSnapshot = makeStateSnapshot();
    data.alerts = [makeLowRainAlert(status: AlertStatus.resolved)];
    await h.emitAndSettle(tester, 'alerts');

    // Step 4: log an out-of-range water test; warning alert raised.
    await tapNav(tester, en.navWater);
    await scrollTo(tester, find.byKey(const Key('waterLogTestButton')));
    await tester.tap(find.byKey(const Key('waterLogTestButton')));
    await tester.pumpAndSettle();
    await _enter(tester, const Key('logTestPh'), '8.9');
    await _enter(tester, const Key('logTestAmmonia'), '0.1');
    await _enter(tester, const Key('logTestNitrite'), '0.05');
    final save = find.byKey(const Key('logTestSaveButton'));
    await tester.ensureVisible(save);
    await tester.pumpAndSettle();
    await tester.tap(save);
    await tester.pumpAndSettle();
    expect(h.data.logWaterTestCalls, hasLength(1));
    expect(find.text(en.waterTestSaved), findsOneWidget);
    await dismissSnackBars(tester);

    // Step 5: Alerts -> acknowledge water alert (stays Acknowledged).
    await tapNav(tester, en.navHome);
    await tester.tap(find.byTooltip(en.alertsBellTooltip));
    await tester.pumpAndSettle();
    final raised = data.alerts.firstWhere(
      (a) => a.code == 'WATER_PH_OUT_OF_RANGE',
    );
    await tester.tap(find.byKey(ValueKey('alertRow-${raised.id}')));
    await tester.pumpAndSettle();
    final ack = find.byKey(const Key('alertAcknowledgeButton'));
    await tester.ensureVisible(ack);
    await tester.pumpAndSettle();
    await tester.tap(ack);
    await tester.pumpAndSettle();
    expect(find.text(en.alertStatusAcknowledged), findsOneWidget);
    await dismissSnackBars(tester);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();

    // Step 6: seeded A/B trial shows Estimated labels and method note.
    await tapNav(tester, en.navInsights);
    await tester.tap(find.text('Water trial - fixed vs sensor'));
    await tester.pumpAndSettle();
    expect(find.text(en.estimatedLabel), findsAtLeastNWidgets(3));
    expect(find.text(en.trialMethodNote), findsOneWidget);
    expect(find.text(en.trialLimitationsBody), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

    // Step 7: language switch applies immediately and persists.
    await tapNav(tester, en.navMore);
    await scrollTo(tester, find.text(en.moreLanguage));
    await tester.tap(find.text(en.moreLanguage));
    await tester.pumpAndSettle();
    await tester.tap(find.text(AppLanguage.hi.nativeName));
    await tester.pumpAndSettle();
    final hi = l10nFor('hi');
    expect(find.text(hi.languageTitle), findsOneWidget);
    await tester.tap(find.text(AppLanguage.te.nativeName));
    await tester.pumpAndSettle();
    final te = l10nFor('te');
    expect(find.text(te.languageTitle), findsOneWidget);
    expect(h.prefs.getString(localePrefsKey), 'te');
    await dismissSnackBars(tester);

    // Step 8: no command was queued beyond the single 30 s run.
    expect(h.data.requestCommandCalls, hasLength(1));
  });
}
