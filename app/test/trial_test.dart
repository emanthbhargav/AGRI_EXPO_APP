import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

String _visibleText(WidgetTester tester) {
  return tester
      .widgetList<Text>(find.byType(Text))
      .map((t) => t.data ?? t.textSpan?.toPlainText() ?? '')
      .join('\n');
}

void _expectNoWinnerLanguage(WidgetTester tester) {
  final text = _visibleText(tester);
  final match = RegExp(
    r'\b(winner|winning|wins|won|proven|outperform|best arm)\b',
    caseSensitive: false,
  ).firstMatch(text);
  expect(
    match,
    isNull,
    reason: 'unexpected winner language: ${match?.group(0)}',
  );
}

void main() {
  testWidgets(
    'Insights trial list and detail render seeded estimates honestly',
    (tester) async {
      final data = FakeDataRepository(
        trialSummary: makeTrialSummary(),
        waterTests: [makeWaterTest(id: 'wt-seeded', isDemo: true)],
      );
      final h = await TestHarness.create(data: data);
      await h.pumpApp(tester);
      final l10n = enL10n;

      await tapNav(tester, l10n.navInsights);
      expect(find.text(l10n.trialListTitle), findsOneWidget);
      expect(find.text('Water trial - fixed vs sensor'), findsOneWidget);
      expect(find.text('Spinach (model bed)'), findsOneWidget);
      expect(find.text(l10n.trialStatusRunning), findsOneWidget);
      expect(find.text(l10n.trialArmFixed), findsOneWidget);
      expect(find.text(l10n.trialArmSensor), findsOneWidget);
      expect(find.text(l10n.trialSeededChip), findsOneWidget);
      expect(find.text(l10n.trialContextDays(historyDays: 7)), findsOneWidget);
      _expectNoWinnerLanguage(tester);

      await tester.tap(find.text('Water trial - fixed vs sensor'));
      await tester.pumpAndSettle();

      expect(find.text(l10n.trialDetailTitle), findsOneWidget);
      expect(find.text(l10n.estimatedLabel), findsAtLeastNWidgets(3));
      expect(find.text(l10n.trialMethodNote), findsOneWidget);
      expect(find.text(l10n.trialLimitationsTitle), findsOneWidget);
      expect(find.text(l10n.trialLimitationsBody), findsOneWidget);
      expect(find.text(l10n.trialDeltaLess(litres: '2.3')), findsOneWidget);
      expect(find.text(l10n.trialSeededChip), findsOneWidget);
      expect(find.text(l10n.trialHistoryLabel), findsOneWidget);
      expect(find.text(l10n.trialTodayTitle), findsOneWidget);
      expect(find.text(l10n.trialTodaySeededNote), findsOneWidget);
      expect(find.text(l10n.trialFlowValue(lpm: '0.8')), findsNWidgets(2));
      expect(find.text(l10n.zoneName(zone: 1)), findsOneWidget);
      expect(find.text(l10n.zoneName(zone: 2)), findsOneWidget);
      _expectNoWinnerLanguage(tester);
    },
  );
}
