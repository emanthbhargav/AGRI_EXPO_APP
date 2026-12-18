# Screenshots (widget-test golden renders)

These images were captured **honestly from the Flutter app itself**, but via
widget-test golden rendering — **not from an Android emulator or physical
device** (no Android device/emulator was connected in this environment).

- Capture command (from `app/`):
  ```powershell
  flutter test --no-pub --update-goldens test/golden_capture.dart
  ```
- Source: `app/test/golden_capture.dart` (intentionally not named
  `*_test.dart` so the normal `flutter test` gate does not depend on the PNGs).
- Size: 360x800 logical pixels (1.0 device pixel ratio), the H0 reference
  phone width.
- Rendering: real bundled fonts (`Manrope`, `Inter`, `Noto Sans Devanagari`,
  `Noto Sans Telugu`) loaded with `FontLoader`, plus Material Icons from the
  Flutter SDK cache. Data comes from deterministic fakes/fixtures
  (`app/test/helpers/`), never from a cloud backend.
- Output PNGs are gitignored (`.gitignore`: `qa/screenshots/*.png`). Only this
  README is tracked; re-run the command to regenerate the images.

| File | Screen / state | Locale |
|---|---|---|
| `home_en.png` | Home dashboard, simulator-demo ribbon, normal state | English |
| `home_hi.png` | Home dashboard, normal state | Hindi |
| `home_te.png` | Home dashboard, normal state | Telugu |
| `home_low_water_en.png` | Home dashboard with active critical `LOW_RAIN_WATER` alert and warning summary | English |

Not captured: Android emulator/device screenshots of the 8-step live journey,
offline mode, alerts list/detail, trial detail, or the remaining tabs. The
i18n/layout checks are additionally covered by
`app/test/i18n_layout_test.dart` (360 dp, Hindi and Telugu, core screens,
no overflow exceptions).
