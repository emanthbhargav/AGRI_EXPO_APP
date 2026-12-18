import 'package:farm_loop/core/models/command.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('Zones list shows four zones with their states', (tester) async {
    final h = await TestHarness.create();
    await h.pumpApp(tester);
    final l10n = enL10n;

    await tapNav(tester, l10n.navZones);

    for (var zone = 1; zone <= 4; zone++) {
      expect(find.byKey(ValueKey('zoneCard-$zone')), findsOneWidget);
      expect(
        find.descendant(
          of: find.byKey(ValueKey('zoneCard-$zone')),
          matching: find.text(l10n.zoneName(zone: zone)),
        ),
        findsOneWidget,
      );
    }
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('zoneCard-1')),
        matching: find.text(l10n.zoneStatusDry),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('zoneCard-2')),
        matching: find.text(l10n.zoneStatusOk),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('zoneCard-4')),
        matching: find.text(l10n.zoneStatusSensorUnavailable),
      ),
      findsOneWidget,
    );
  });

  testWidgets(
    'Zones list shows blocked state when LOW_RAIN_WATER and disables run',
    (tester) async {
      final data = FakeDataRepository(
        stateSnapshot: makeStateSnapshot(
          rainLow: true,
          blockedBy: 'LOW_RAIN_WATER',
          alarms: const ['LOW_RAIN_WATER'],
        ),
        alerts: [makeLowRainAlert()],
      );
      final h = await TestHarness.create(data: data);
      await h.pumpApp(tester);
      final l10n = enL10n;

      await tapNav(tester, l10n.navZones);

      expect(find.byKey(const Key('criticalAlertBanner')), findsOneWidget);
      expect(find.byKey(const Key('zonesPausedCallout')), findsOneWidget);
      expect(find.text(l10n.zonesPausedBanner), findsOneWidget);
      for (var zone = 1; zone <= 4; zone++) {
        await scrollTo(tester, find.byKey(ValueKey('zoneCard-$zone')));
        expect(
          find.descendant(
            of: find.byKey(ValueKey('zoneCard-$zone')),
            matching: find.text(l10n.zoneBlockedRainLow),
          ),
          findsOneWidget,
        );
      }

      // Opening Zone 1 shows the blocked reason and disables Water now.
      await tester.scrollUntilVisible(
        find.byKey(const ValueKey('zoneCard-1')),
        -250,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('zoneCard-1')));
      await tester.pumpAndSettle();
      expect(find.text(l10n.zoneName(zone: 1)), findsOneWidget);
      expect(
        isButtonDisabled(tester, const Key('zoneDetailWaterNowButton')),
        isTrue,
      );
      expect(find.byKey(const Key('zoneDetailBlockedReason')), findsOneWidget);
      expect(find.text(l10n.runSheetBlockedRainLow), findsOneWidget);
      expect(h.data.requestCommandCalls, isEmpty);
    },
  );

  testWidgets(
    'Zone detail run sheet: 30 s run follows authoritative command lifecycle',
    (tester) async {
      final h = await TestHarness.create();
      await h.pumpApp(tester);
      final l10n = enL10n;

      await tapNav(tester, l10n.navZones);
      await tester.tap(find.byKey(const ValueKey('zoneCard-1')));
      await tester.pumpAndSettle();
      expect(find.text(l10n.zoneName(zone: 1)), findsOneWidget);

      // Open run sheet and explicitly select 30 s (via 10 s then 30 s).
      await tapVisible(
        tester,
        find.byKey(const Key('zoneDetailWaterNowButton')),
      );
      expect(find.byKey(const Key('runSheet')), findsOneWidget);
      await tapVisible(tester, find.byKey(const Key('runSheetDuration-10')));
      expect(find.text(l10n.runSheetStart(seconds: 10)), findsOneWidget);
      await tapVisible(tester, find.byKey(const Key('runSheetDuration-30')));
      expect(find.text(l10n.runSheetStart(seconds: 30)), findsOneWidget);

      // Start -> exactly one request_command RPC with the contract args.
      await tapVisible(tester, find.byKey(const Key('runSheetStartButton')));
      expect(find.byKey(const Key('runSheet')), findsNothing);
      expect(h.data.requestCommandCalls, hasLength(1));
      final call = h.data.requestCommandCalls.single;
      expect(call.type, 'run_actuator');
      expect(call.target, 'irrigation.zone.1');
      expect(call.params, {'duration_s': 30});
      expect(call.deviceId, kTestDeviceId);
      expect(
        RegExp(
          r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
        ).hasMatch(call.cmdId),
        isTrue,
        reason: 'cmd_id must be a UUID v4: ${call.cmdId}',
      );

      // Pending row: UI shows Sending, never Running before authoritative on.
      expect(find.text(l10n.commandSending), findsOneWidget);
      expect(find.textContaining('Running -'), findsNothing);
      expect(find.byKey(const Key('zoneDetailStopButton')), findsOneWidget);

      // Server accepted, but device state is still off -> Waiting for device.
      final pending = h.data.commands.first;
      h.data.commands = [
        makeCommand(
          id: pending.id,
          status: CommandStatus.accepted,
          issuedAt: pending.issuedAt,
          expiresAt: pending.expiresAt,
          ackedAt: h.now,
        ),
      ];
      await h.emitAndSettle(tester, 'commands');
      expect(find.text(l10n.zoneWaitingForDevice), findsOneWidget);
      expect(find.textContaining('Running -'), findsNothing);
      expect(find.text(l10n.commandSending), findsNothing);

      // Authoritative device state on=true with remaining_s=30 -> Running.
      h.data.stateSnapshot = makeStateSnapshot(
        zone1On: true,
        zone1RemainingS: 30,
        zone1TodayRuntimeS: 120,
      );
      await h.emitAndSettle(tester, 'device_state_latest');
      expect(find.text(l10n.zonePumpRunning(remaining: 30)), findsOneWidget);
      expect(find.byKey(const Key('zoneDetailStopButton')), findsOneWidget);
      expect(find.byType(LinearProgressIndicator), findsOneWidget);

      // Countdown follows authoritative remaining_s.
      h.data.stateSnapshot = makeStateSnapshot(
        zone1On: true,
        zone1RemainingS: 25,
        zone1TodayRuntimeS: 120,
      );
      await h.emitAndSettle(tester, 'device_state_latest');
      expect(find.text(l10n.zonePumpRunning(remaining: 25)), findsOneWidget);

      // Completed + state off -> Completed, Water now returns.
      h.data.commands = [
        makeCommand(
          id: pending.id,
          status: CommandStatus.completed,
          issuedAt: pending.issuedAt,
          expiresAt: pending.expiresAt,
          ackedAt: h.now,
          completedAt: h.now,
        ),
      ];
      h.data.stateSnapshot = makeStateSnapshot(
        zone1On: false,
        zone1TodayRuntimeS: 120,
      );
      await h.emitAndSettle(tester, 'commands');
      expect(find.text(l10n.commandCompleted), findsOneWidget);
      expect(find.textContaining('Running -'), findsNothing);
      expect(find.byKey(const Key('zoneDetailStopButton')), findsNothing);
      expect(find.byKey(const Key('zoneDetailWaterNowButton')), findsOneWidget);
      expect(h.data.requestCommandCalls, hasLength(1));
    },
  );

  testWidgets('run sheet blocked offline shows reason and cannot start', (
    tester,
  ) async {
    final cached = makeSnapshot(savedAt: minusNow(const Duration(minutes: 4)));
    final data = FakeDataRepository(now: () => kTestNow)..offline = true;
    final h = await TestHarness.create(data: data, cachedSnapshot: cached);
    await h.pumpApp(tester);
    final l10n = enL10n;

    await tapNav(tester, l10n.navZones);
    await tester.tap(find.byKey(const ValueKey('zoneCard-1')));
    await tester.pumpAndSettle();
    expect(
      isButtonDisabled(tester, const Key('zoneDetailWaterNowButton')),
      isTrue,
    );
    expect(
      tester
          .widget<Text>(find.byKey(const Key('zoneDetailBlockedReason')))
          .data,
      l10n.runSheetBlockedOffline,
    );
    expect(h.data.requestCommandCalls, isEmpty);
  });
}
