// Best-effort widget-test golden screenshots at 360x800 logical pixels.
// This file is intentionally NOT named *_test.dart so the normal `flutter
// test` gate does not depend on generated PNGs (they are gitignored).
//
// Capture with:
//   flutter test --update-goldens test/golden_capture.dart
// from app/. Output goes to qa/screenshots/.
import 'dart:io';

import 'package:farm_loop/core/providers/locale_controller.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fakes.dart';
import 'helpers/fixtures.dart';
import 'helpers/test_app.dart';

Future<void> _loadBundledFonts() async {
  const fonts = <String, String>{
    'Manrope': 'assets/fonts/Manrope-Variable.ttf',
    'Inter': 'assets/fonts/Inter-Variable.ttf',
    'Noto Sans Devanagari': 'assets/fonts/NotoSansDevanagari-Variable.ttf',
    'Noto Sans Telugu': 'assets/fonts/NotoSansTelugu-Variable.ttf',
  };
  for (final entry in fonts.entries) {
    final loader = FontLoader(entry.key)..addFont(rootBundle.load(entry.value));
    await loader.load();
  }
  // Material icons live in the Flutter SDK cache, not in the app bundle.
  final candidates = <String>[
    if (Platform.environment['FLUTTER_ROOT'] != null)
      '${Platform.environment['FLUTTER_ROOT']}/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf',
    for (final base in _ancestorCacheDirs(Platform.resolvedExecutable))
      '$base/artifacts/material_fonts/MaterialIcons-Regular.otf',
  ];
  for (final path in candidates) {
    final file = File(path);
    if (await file.exists()) {
      final bytes = await file.readAsBytes();
      final data = ByteData.sublistView(Uint8List.fromList(bytes));
      final loader = FontLoader('MaterialIcons')..addFont(Future.value(data));
      await loader.load();
      return;
    }
  }
}

Iterable<String> _ancestorCacheDirs(String executable) sync* {
  var dir = File(executable).parent;
  for (var i = 0; i < 8; i++) {
    if (dir.path.replaceAll('\\', '/').endsWith('/cache')) {
      yield dir.path.replaceAll('\\', '/');
      return;
    }
    final parent = dir.parent;
    if (parent.path == dir.path) return;
    dir = parent;
  }
}

Future<void> _captureHome(
  WidgetTester tester, {
  required String fileName,
  String locale = 'en',
  FakeDataRepository? data,
}) async {
  tester.view.physicalSize = const Size(360, 800);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  final h = await TestHarness.create(
    data: data,
    initialPrefs: {localePrefsKey: locale},
  );
  await h.pumpApp(tester, repaintBoundary: true);
  await expectLater(
    find.byKey(const ValueKey('goldenRoot')),
    matchesGoldenFile('../../qa/screenshots/$fileName'),
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUpAll(_loadBundledFonts);

  testWidgets('capture Home (en)', (tester) async {
    await _captureHome(tester, fileName: 'home_en.png');
  });

  testWidgets('capture Home (hi)', (tester) async {
    await _captureHome(tester, fileName: 'home_hi.png', locale: 'hi');
  });

  testWidgets('capture Home (te)', (tester) async {
    await _captureHome(tester, fileName: 'home_te.png', locale: 'te');
  });

  testWidgets('capture Home low-water (en)', (tester) async {
    final data = FakeDataRepository(
      stateSnapshot: makeStateSnapshot(
        rainLow: true,
        blockedBy: 'LOW_RAIN_WATER',
        alarms: const ['LOW_RAIN_WATER'],
      ),
      alerts: [
        makeLowRainAlert(),
        makeWaterPhAlert(testId: 'wt-water-1'),
      ],
    );
    await _captureHome(tester, fileName: 'home_low_water_en.png', data: data);
  });
}
