import 'package:farm_loop/core/models/alert.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

FakeDataRepository _alertsData() {
  final alerts = [
    makeLowRainAlert(id: 'a1'),
    makeWaterPhAlert(id: 'a2', testId: 'wt-water-1'),
    makeAlert(
      id: 'a3',
      code: 'WATER_AMMONIA_OUT_OF_RANGE',
      severity: AlertSeverity.warning,
      status: AlertStatus.acknowledged,
      source: 'rpc',
      deviceId: null,
      openedAt: minusNow(const Duration(days: 1)),
      acknowledgedAt: minusNow(const Duration(hours: 12)),
      context: const {'test_id': 'wt-amm', 'value': 0.5, 'max': 0.25},
      dedupeKey: 'water:wt-amm:WATER_AMMONIA_OUT_OF_RANGE',
    ),
    makeAlert(
      id: 'a4',
      code: 'SUMP_LOW',
      severity: AlertSeverity.warning,
      status: AlertStatus.resolved,
      openedAt: minusNow(const Duration(days: 2)),
      resolvedAt: minusNow(const Duration(days: 1)),
      resolutionNote: 'float_ok',
      dedupeKey: 'device:$kTestDeviceId:SUMP_LOW',
    ),
  ];
  return FakeDataRepository(
    alerts: alerts,
    waterTests: [
      makeWaterTest(
        id: 'wt-water-1',
        testedAt: minusNow(const Duration(hours: 2)),
        ph: 8.9,
        notes: 'High pH reading',
        isDemo: true,
      ),
    ],
  );
}

Future<void> _openAlerts(WidgetTester tester) async {
  final l10n = enL10n;
  await tester.tap(find.byTooltip(l10n.alertsBellTooltip));
  await tester.pumpAndSettle();
}

void _expectRows(List<String> present, List<String> absent) {
  for (final id in present) {
    expect(find.byKey(ValueKey('alertRow-$id')), findsOneWidget);
  }
  for (final id in absent) {
    expect(find.byKey(ValueKey('alertRow-$id')), findsNothing);
  }
}

void main() {
  testWidgets('Alerts list filters All/Open/Critical/Warning/Resolved', (
    tester,
  ) async {
    final h = await TestHarness.create(data: _alertsData());
    await h.pumpApp(tester);
    final l10n = enL10n;

    await _openAlerts(tester);
    expect(find.text(l10n.alertsTitle), findsOneWidget);

    _expectRows(['a1', 'a2', 'a3', 'a4'], const []);

    await tester.tap(find.byKey(const Key('alertsFilter-open')));
    await tester.pumpAndSettle();
    _expectRows(['a1', 'a2', 'a3'], ['a4']);

    await tester.tap(find.byKey(const Key('alertsFilter-critical')));
    await tester.pumpAndSettle();
    _expectRows(['a1'], ['a2', 'a3', 'a4']);

    await tester.tap(find.byKey(const Key('alertsFilter-warning')));
    await tester.pumpAndSettle();
    _expectRows(['a2', 'a3', 'a4'], ['a1']);

    await tester.tap(find.byKey(const Key('alertsFilter-resolved')));
    await tester.pumpAndSettle();
    _expectRows(['a4'], ['a1', 'a2', 'a3']);

    await tester.tap(find.byKey(const Key('alertsFilter-all')));
    await tester.pumpAndSettle();
    _expectRows(['a1', 'a2', 'a3', 'a4'], const []);
  });

  testWidgets(
    'Alert detail acknowledges once without resolving and deep-links water test',
    (tester) async {
      final data = _alertsData();
      final h = await TestHarness.create(data: data);
      await h.pumpApp(tester);
      final l10n = enL10n;

      await _openAlerts(tester);
      await tester.tap(find.byKey(const ValueKey('alertRow-a2')));
      await tester.pumpAndSettle();

      expect(find.text(l10n.alertDetailTitle), findsOneWidget);
      expect(find.text(l10n.alertWaterPhTitle), findsOneWidget);
      expect(find.text(l10n.alertContextValue(value: '8.9')), findsOneWidget);
      expect(
        find.text(l10n.alertContextRange(min: '6.5', max: '8.5')),
        findsOneWidget,
      );
      expect(find.text(l10n.alertStatusOpen), findsWidgets);
      expect(find.byKey(const Key('alertAcknowledgeButton')), findsOneWidget);

      // Acknowledge -> ack_alert called once, status Acknowledged, not resolved.
      final ackButton = find.byKey(const Key('alertAcknowledgeButton'));
      await tester.ensureVisible(ackButton);
      await tester.pumpAndSettle();
      await tester.tap(ackButton);
      await tester.pumpAndSettle();
      expect(data.ackAlertCalls, ['a2']);
      expect(find.text(l10n.alertStatusAcknowledged), findsOneWidget);
      expect(find.byKey(const Key('alertAcknowledgedBanner')), findsOneWidget);
      expect(find.byKey(const Key('alertAcknowledgeButton')), findsNothing);
      expect(find.text(l10n.alertAcknowledgedToast), findsOneWidget);
      final stored = data.alerts.firstWhere((a) => a.id == 'a2');
      expect(stored.status, AlertStatus.acknowledged);
      expect(stored.resolvedAt, isNull);
      expect(stored.isResolved, isFalse);

      // Water-quality alert deep-links to the water test detail.
      await dismissSnackBars(tester);
      final viewButton = find.byKey(const Key('alertViewWaterTestButton'));
      await tester.ensureVisible(viewButton);
      await tester.pumpAndSettle();
      await tester.tap(viewButton);
      await tester.pumpAndSettle();
      expect(find.text(l10n.waterTestDetailTitle), findsOneWidget);
      expect(find.text(l10n.waterTestRecordedAt), findsOneWidget);
      expect(find.text(l10n.waterTestOutOfRange), findsOneWidget);
      expect(find.text('8.9'), findsOneWidget);
      expect(find.text('High pH reading'), findsOneWidget);

      await dismissSnackBars(tester);
    },
  );
}
