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

Note: the APK is built with default/empty `--dart-define` values, so on launch
it shows the configuration error screen (`App isn't configured`) until rebuilt
with real `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SITE_ID`, `DEVICE_ID`,
`DEMO_MODE` defines (see `docs/handoffs/demo_runbook.md` §B).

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
