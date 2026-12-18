# H0 Release Artifacts

`*.apk` files in this folder are gitignored (`.gitignore`: `qa/release/*.apk`)
and must not be committed.

## Debug APK (H0 artifact)

| Field | Value |
|---|---|
| File | `qa/release/farmloop-h0-debug.apk` |
| Built from | `app/` with `flutter build apk --debug` |
| Built | 2026-12-18 (Flutter 3.50.3 / JDK 17 / Android SDK 36 + Platform 35, NDK 28.2, CMake 3.22.1) |
| Size | 169,792,197 bytes (161.93 MiB) |
| SHA-256 | `e560a6606a9149f5bf484ff7ad372c816305a113ffbb130e9cffd6f28fbaf154` |
| Checksums | `qa/release/SHA256SUMS.txt` |
| Build log | `qa/apk_debug_build.log` |
| Signing | Android debug signing (local debug keystore); not a store/release key |
| Device verification | **Not installed/run on a device or emulator** — none attached |

Build environment workarounds (outside the repo, see `docs/handoffs/qa_report.md` §5):
Gradle 9.5.0 wrapper distribution pre-seeded into `~/.gradle/wrapper/dists`
via `curl.exe` (Java wrapper download timed out), and user-level
`~/.gradle/gradle.properties` set `kotlin.incremental=false` +
`kotlin.compiler.execution.strategy=in-process` to bypass a Windows Kotlin
incremental-cache close failure. No app source was changed for these.

Rebuild command (from `app/`):

```powershell
$env:PATH = 'C:\Program Files\Git\cmd;D:\tools\jdk17\bin;D:\tools\flutter\bin;D:\tools\android-sdk\platform-tools;' + $env:PATH
$env:JAVA_HOME='D:\tools\jdk17'; $env:ANDROID_HOME='D:\tools\android-sdk'; $env:ANDROID_SDK_ROOT='D:\tools\android-sdk'
flutter build apk --debug
Copy-Item build\app\outputs\flutter-apk\app-debug.apk ..\qa\release\farmloop-h0-debug.apk -Force
Get-FileHash -Algorithm SHA256 ..\qa\release\farmloop-h0-debug.apk
```

Note: the **debug and original release APKs above** are unconfigured builds
(empty `--dart-define` values), so on launch they show the configuration
error screen. Use `farmloop-h0-local-demo.apk` above for the working local
mobile demo, or rebuild with real `SUPABASE_URL`, `SUPABASE_ANON_KEY`,
`SITE_ID`, `DEVICE_ID`, `DEMO_MODE` defines (see
`docs/handoffs/demo_runbook.md` §B).

## Local full-stack demo APK (mobile demo — primary for local preview)

| Field | Value |
|---|---|
| File | `qa/release/farmloop-h0-local-demo.apk` |
| Built from | `app/` with `flutter build apk --release --dart-define=SUPABASE_URL=http://192.168.29.191:54321 --dart-define=SUPABASE_ANON_KEY=local-anon-key --dart-define=SITE_ID=07361862-2d36-505b-b596-282f17a24f27 --dart-define=DEVICE_ID=fl-esp32-001 --dart-define=DEMO_MODE=true --dart-define=DEMO_EMAIL=... --dart-define=DEMO_PASSWORD=...` (demo credentials from local `.env.local`, never committed) |
| Size | 60,146,756 bytes (57.36 MiB) |
| SHA-256 | `f3688094557f7603b86d16a654bc31d70d3cdab80bc9aeaa5c122e06de0791c8` |
| Signing | Debug signing config (template default; not store-signed) |
| Network security | HTTPS required by default; plain HTTP allowed only for local demo hosts (`192.168.29.191`, `192.168.1.9`, `192.168.1.19`, `127.0.0.1`, `localhost`, `10.0.2.2`) via `app/android/app/src/main/res/xml/network_security_config.xml` |
| Backend target | Local full stack running on this PC: `python scripts\\run_local_demo.py` (PC web preview at `http://127.0.0.1:54321/`, LAN API at `http://192.168.29.191:54321/`). Includes the small **Sign in as demo** button (credentials baked in via gitignored local `--dart-define` values; local demo artifact only). |
| Device verification | **Not installed/run on a physical phone** (no Android device attached in the build environment); install with `adb install -r qa\\release\\farmloop-h0-local-demo.apk` or copy to the phone |

Install on a phone on the same Wi-Fi as the PC running the local demo stack.
If the PC's LAN IP changes, update `app/android/app/src/main/res/xml/network_security_config.xml`,
rebuild the APK/web with the new IP, and restart the stack (for loopback-only
`adb reverse tcp:54321 tcp:54321` testing, build with `http://127.0.0.1:54321`).
Current PC Wi-Fi IP at build time: `192.168.29.191` (the launcher prints the current LAN URL; Wi-Fi DHCP IPs can change ? if so, update `network_security_config.xml` and rebuild with the new URL).
Windows Firewall must allow inbound TCP 54321 for the phone to reach the PC
(admin PowerShell: `New-NetFirewallRule -DisplayName "Farm Loop local backend" -Direction Inbound -LocalPort 54321 -Protocol TCP -Action Allow`).
For a cloud Supabase deployment, rebuild with your `https://…supabase.co`
URL and anon key; cleartext is not needed and stays off.

## Release APK (debug-signed, not store-signed)

| Field | Value |
|---|---|
| File | `qa/release/farmloop-h0-release.apk` |
| Built from | `app/` with `flutter build apk --release` (304.3 s) |
| Size | 60,146,068 bytes (57.36 MiB; Flutter reports `57.4MB`) |
| SHA-256 | `4d1b39efbc9d9a47e35800c2aeac490fc4959da1485ede7259b8ed3d4eb4d099` |
| Signing | **Debug signing config** (`android/app/build.gradle.kts`: `signingConfig = signingConfigs.getByName("debug")`); not store-signed |
| Build log | `qa/apk_release_build.log` |
| Device verification | **Not installed/run on a device or emulator** — none attached |

The release APK also uses empty `--dart-define` values (configuration error
screen on launch until rebuilt with the demo defines). Material Icons were
tree-shaken during the release build (1,645,184 → 13,124 bytes). No signing
keys are committed.
