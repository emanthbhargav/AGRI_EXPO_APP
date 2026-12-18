# Farm Loop — Flutter app (H0)

Calm agri-tech farm monitoring app for the H0 vertical slice. See the repo
root `README.md`, `docs/05-api-data-and-firmware-contract.md`, and
`docs/handoffs/demo_runbook.md`.

## Run / build

The app talks only to Supabase (Auth, PostgREST, RPC, Realtime) — never to
MQTT directly. Configure the public build values with `--dart-define`
(the service-role key must never be used here):

```powershell
flutter run `
  --dart-define=SUPABASE_URL=https://<project>.supabase.co `
  --dart-define=SUPABASE_ANON_KEY=<anon/publishable key> `
  --dart-define=SITE_ID=<seeded site uuid> `
  --dart-define=DEVICE_ID=fl-esp32-001 `
  --dart-define=DEMO_MODE=true
```

Without those defines the app shows a configuration error screen. Android
package id is `com.farmloop.app`, min SDK 26. Flutter 3.50 uses the
`material_ui` package for Material widgets (`package:material_ui/material_ui.dart`).

## Local preview (no cloud account)

The repo root has a one-command local full stack (local Supabase-compatible
backend + Postgres + MQTT broker + worker + simulator) that serves this app's
web build at `http://127.0.0.1:54321/`:

```powershell
python scripts/run_local_demo.py --reset
```

The PC preview is a Flutter web build (`flutter build web --release` served by
the local backend; Realtime websocket is absent so the app's 3-second polling
fallback is used). The local-demo Android APK is
`qa/release/farmloop-h0-local-demo.apk` (targets `http://192.168.29.191:54321`
on the same Wi-Fi; cleartext allowed only for local demo hosts via
`android/app/src/main/res/xml/network_security_config.xml`).

Local demo builds may also pass `--dart-define=DEMO_EMAIL=...
--dart-define=DEMO_PASSWORD=...` (from the gitignored `.env.local`) to show a
small **Sign in as demo** button on the sign-in screen. Both defines are
required and the flag must be set; the button is hidden otherwise and no
credentials are compiled into normal/cloud builds. See
`docs/handoffs/demo_runbook.md` ?0. Cloud Supabase remains the production
path; rebuild with your `https://?supabase.co` defines for cloud use.

## Test

```powershell
flutter analyze --no-pub   # No issues found
flutter test --no-pub      # 31 deterministic widget/unit tests (fakes, no network)
```

Localization: `l10n.yaml` uses `use-named-parameters: true`; after editing
`lib/l10n/app_en.arb` / `app_hi.arb` / `app_te.arb`, run `flutter gen-l10n`.
Hindi/Telugu copy still needs native review (`docs/handoffs/i18n-review-needed.md`).

Offline cache: whole-site JSON snapshot in SharedPreferences (`SiteCache`),
cleared on sign-out; controls are disabled offline and commands are never
queued. See `docs/handoffs/deviations.md`.
