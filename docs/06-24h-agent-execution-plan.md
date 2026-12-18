# 06 — 24-Hour Agent Execution Plan (H0)

**Purpose:** turn the H0 vertical slice into an executable plan for multiple coding agents within one day, while keeping the contracts, safety model, and tenancy aligned with the commercial target.
**Clock convention:** `H0` = kickoff; `H24` = deadline. `H0–H1` means the first hour. Times are elapsed hours, not clock times.
**Companions:** doc 01 for product scope, doc 02 for UI, doc 03/04 for firmware/hardware, doc 05 for frozen contracts.

---

## 1. What H0 is and is not

### 1.1 H0 is

A running vertical slice on an Android emulator/device using a simulator-first data path:

- Flutter app (debug APK) signing in with a seeded account.
- Supabase Postgres/Auth/Realtime/RPC + managed MQTT broker + Python bridge worker, all on free tiers.
- Reference simulator implementing the real MQTT contract, with toggleable low-water, sump-low, E-stop, DHT-fault, and offline scenarios.
- Rev B firmware source (MicroPython) with unit-tested logic modules and CPython tests; physical HITL is a separate human gate.
- Home dashboard, Zones, safe manual run/stop, critical low-water alert/block, Water tests, seeded A/B trial summary, Alerts, read-only More/Automations/Device info/Language/Help, English/Hindi/Telugu, Demo ribbon, offline read cache.

### 1.2 H0 is not

BLE provisioning; push notifications (FCM); app-store release; iOS; OTA; config editor; maintenance mode UI; trial creation wizard/observations; photos; CSV/PDF export; billing/fleet; live fish; physical-rig sign-off by agents; full commercial multi-tenancy UI. If time remains, do **not** start these; improve tests, demo reliability, or accessibility instead.

### 1.3 Hard acceptance gates

| Gate | Time | What must be true | If failed |
|---|---|---|---|
| **G0** | H1 | Repo skeleton exists; credentials/env vars available; every agent has acknowledged frozen contracts and file ownership | Do not pretend; human fixes credentials or approves fallback; note in deviations |
| **G1** | H6 | Database migrated + seeded; RLS tests pass; simulator publishes state through broker → worker → DB; a CLI-issued command reaches simulator and ack updates DB | Hold app integration; fix data plane first |
| **G2** | H11 | App (emulator) signs in, shows live state + Demo ribbon; Zones list + Zone detail + 30 s run works with countdown; low-water simulator event yields banner + block | Reduce non-critical UI polish; core flow must pass |
| **G3** | H16 | All eight H0 journey steps pass manually on emulator against simulator; water test + trial + three languages + alerts list render | Freeze new work; fix only blocking bugs |
| **G4** | H20 | Release-candidate APK built; automated tests green; RLS/ACL negative tests green; screenshots captured; worker running on free host or documented laptop fallback | Ship debug APK + runbook; list failures honestly |
| **G5** | H22 | Demo rehearsal passed; code frozen; handoff notes complete; HITL checklist either completed or explicitly marked pending | Use final 2 hours only for P0 fixes and handoff |
| **G6** | H24 | Everyone stopped; APK + runbook + handoffs + known deviations delivered | — |

**Stop-the-line rule:** any safety-contract violation, cross-tenant leak, or demo-journey failure is P0. P0 bugs pre-empt all polish. No agent silently changes a frozen contract.

---

## 2. Human-owned inputs at H0

The human integrator must provide or confirm within the first hour:

| Item | Env / handoff | Minimum for H0 |
|---|---|---|
| Supabase project | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL` | Free-tier project; access to SQL editor/migrations |
| MQTT broker | `MQTT_HOST`, `MQTT_PORT=8883`, bridge + device credentials, CA cert path, `SITE_ID` optional | Free-tier managed broker with TLS and ACLs |
| Demo account | `DEMO_EMAIL`, `DEMO_PASSWORD` | Used by `scripts/seed_h0.py` |
| Worker host | `WORKER_DEPLOY_MODE=host|laptop`, credentials | Free-tier background worker or awake laptop with outbound access |
| Flutter/Android | Flutter SDK, Android SDK, emulator or device | Debug build runnable |
| Physical rig (optional) | Wired Rev B, ESP32, USB, safe water test area | For HITL only; not required for software gates |
| Demo operator | Human available at H20–H22 | Runs rehearsal and confirms |

**Security:** secrets go in a local `.env`/secret store, never in commits, docs, handoff files, screenshots, or app bundle. The anon key is the only key allowed in the Flutter app; service-role keys stay in worker/seed tooling only.

If credentials are missing at H1, G0 fails. The fallback is not a fake pass: agents continue with simulator-only and unit tests, and the human decides whether to run the demo in visible **Demo/seed mode** with the live-control steps disabled. That is a product demo, not a completed H0 gate.

---

## 3. Agent roster and file ownership

### 3.1 Agents

| Agent | Role | Primary ownership | Hours |
|---|---|---|---|
| **A1** | Platform & database | `supabase/**`, `scripts/seed_h0.py`, repo skeleton (`README` index links, `.gitignore`, `.env.example`) | H0–H8, on-call to H12 |
| **A2** | Bridge worker | `services/worker/**` | H1–H16, on-call to H20 |
| **A3** | Simulator | `tools/simulator/**` | H1–H10, on-call to H18 |
| **A4** | Firmware Rev B | `firmware/**` | H1–H18, on-call to H20 |
| **A5** | Flutter foundation + Home + More/device/settings | `app/**` except the feature dirs owned by A6/A7; especially `app/lib/core/**`, `app/lib/app/**`, `app/lib/features/auth/**`, `dashboard/**`, `site/**`, `settings/**`, `device/**`, `app/lib/l10n/**`, `app/pubspec.yaml`, `app/assets/**` | H2–H14, on-call for core fixes to H18 |
| **A6** | Zones, manual run sheet, alerts | `app/lib/features/zones/**`, `app/lib/features/alerts/**` | H8–H16, on-call bug fixes to H20 |
| **A7** | Water tests, trial | `app/lib/features/water/**`, `app/lib/features/trial/**` | H8–H16, on-call bug fixes to H20 |
| **A8** | QA, integration, release | `qa/**`, `app/integration_test/**`, `docs/handoffs/**`, release build artifacts, demo runbook | H5–H24 |
| **H** | Human integrator | Credentials, accounts, physical rig, final acceptance, demo narration | H0–H1, H18–H22 |

### 3.2 File ownership rules

1. Agents write only in their owned paths. **Never edit another agent's files.** Cross-cutting fixes go through a request file (`docs/handoffs/requests_Ax.md`) or a direct message; the owner makes the change.
2. `docs/00`–`docs/07`, `design/tokens.json`, and `blueprints/**` are frozen planning artifacts. If implementation reality requires a deviation, add `docs/handoffs/deviations.md` with ID, what changed, why, impact, and approver (A8 + human); do not silently edit this pack during H0.
3. A5 owns all ARB files. A6/A7 must use keys already created by H5; any missing string is requested in `docs/handoffs/strings_A6.md` or `strings_A7.md`; A5 merges by H16 (or A8 applies at H18 under A5's instruction).
4. A8 writes tests, scripts, generated docs, and screenshots; A8 does not patch feature code. A8 files bug reports in `docs/handoffs/bugs.md` with severity, steps, expected/actual, evidence; owners fix and mark.
5. Shared widget exports in `app/lib/core/widgets/widgets.dart`: A5 owns the barrel file; A6/A7 import from `package:farm_loop/core/widgets/widgets.dart`.

### 3.3 Repo map (to be created by implementation agents)

```text
/
  README.md                         # planning pack index (exists)
  docs/                             # planning pack (exists; frozen) + handoffs/
  design/tokens.json                # exists
  blueprints/*.svg                  # exists
  .env.example                      # A1
  .gitignore                        # A1
  supabase/
    migrations/                     # A1 numbered SQL migrations
    tests/                          # A1 RLS/RPC tests
  scripts/
    seed_h0.py                      # A1
  services/worker/
    pyproject.toml                  # A2
    farmloop_worker/                # A2
    tests/                          # A2
    Dockerfile                      # A2 (optional for deploy)
  tools/simulator/
    farmloop_sim.py                 # A3
    tests/                          # A3
  firmware/
    boot.py, main.py                # A4
    farmloop/                       # A4
    tests/                          # A4 (CPython)
    README.md                       # A4
  app/                              # A5-owned except feature dirs A6/A7
    pubspec.yaml
    assets/fonts/, assets/icons/
    lib/
      main.dart
      app/                          # A5
      core/                         # A5
      features/auth/                # A5
      features/dashboard/           # A5
      features/site/                # A5
      features/settings/            # A5
      features/device/              # A5
      features/zones/               # A6
      features/alerts/              # A6
      features/water/               # A7
      features/trial/               # A7
      l10n/                         # A5
    test/                           # each owner writes tests for own feature; A5 owns test/helpers
    integration_test/               # A8
  qa/                               # A8 scripts/reports
  docs/handoffs/                    # A8 + all agents (own notes only)
```

### 3.4 Git and handoff rules

- Use feature branches or worktrees if the harness supports them; merge through the human/A8 integration owner. Never force-push shared branches. Commit small, with messages `WP-<id>: <summary>`.
- Every agent finishes with `docs/handoffs/AGENT-<id>.md` containing: status (`done/partial/blocked`), delivered paths, exact commands run + results, known gaps, open requests, and anything not verified (e.g., physical hardware).
- On-call agents respond to P0/P1 bug reports within 15 minutes during their on-call window; after H20 only P0 fixes allowed by A8.
- No secrets in handoffs. Redact tokens/passwords.

---

## 4. Hour-by-hour schedule

```mermaid
gantt
    title H0 24-hour agent schedule
    dateFormat HH
    axisFormat H%H
    section Platform
    Repo skeleton + env           :a1, 00, 1h
    Schema/RLS/RPC/seed           :a1b, after a1, 7h
    section Worker/Sim
    Worker MQTT/ingest/commands   :a2, 01, 9h
    Worker hardening + deploy     :a2b, after a2, 8h
    Simulator + scenarios         :a3, 01, 7h
    section Firmware
    Rev B logic + tests           :a4, 01, 9h
    HAL/MQTT + handoff            :a4b, after a4, 8h
    section Flutter
    Foundation/theme/auth/core    :a5, 02, 6h
    Home dashboard + More         :a5b, after a5, 5h
    Zones + run sheet             :a6, 08, 6h
    Alerts                        :a6b, after a6, 4h
    Water tests                   :a7, 08, 6h
    Trial + More polish           :a7b, after a7, 4h
    section QA
    Harness + e2e + RC            :a8, 05, 17h
```

| Hours | Primary work | Gate / integration check |
|---|---|---|
| **H0–H1** | Agents read README + 06 + role docs; A1 creates repo skeleton/.env.example/.gitignore; H provides credentials; contract acknowledgment | **G0 at H1:** credentials present or fallback declared; all agents acknowledged ownership/contracts |
| **H1–H3** | A1 migrations 001–003 (schema, RLS, RPC) + seed script; A2 worker MQTT connection + state ingest skeleton; A3 simulator state/status publishing + hotkeys; A4 firmware domain models + safety/rules tests with fake HAL; A5 Flutter project, fonts, tokens/theme, router, auth screen, localization files; A8 test harness plan | **Check at H3:** simulator publishes; worker receives/logs; Flutter app builds and shows Sign in (no backend needed) |
| **H3–H6** | A1 RPCs + RLS tests + seed execution; A2 state upsert, command dispatcher, ack handling, alerts reconciliation; A3 command ack + scenarios (`low-water`, `sump-low`, `estop`, `dht-fault`, `offline`); A5 core models, Supabase client, Drift cache, realtime, Home skeleton; A4 irrigation/mist/aquaponics rules + command validation tests; A8 writes E2E harness | **G1 at H6:** simulator ↔ broker ↔ worker ↔ DB works; CLI/SQL-created command reaches simulator and completes; seed trial/RPC returns correct math; RLS two-tenant negative tests pass |
| **H6–H8** | A5 live Home dashboard, source/demo/offline states, quick actions, core widgets ready for A6/A7; A2 alerts/config/sweeper; A3 simulator interactive demo + stability; A4 MQTT/HAL modules; A8 contract tests CT-01..CT-07 | **Core freeze at H8:** `core/` models, providers, widgets, l10n keys stable; A6/A7 start |
| **H8–H11** | A6 Zones list/detail + RunSheet + command lifecycle + stop; A7 Water screen + Log test form/RPC + water test detail; A5 More/device/automations/language/help + ARB merge support; A8 tests; A2 low-water/alert flows; A4 firmware HAL/tests | **G2 at H11:** emulator shows live state + Demo ribbon; 30 s Zone 1 run → countdown → completed; simulator low-water → banner + disabled irrigation + rejected forced command |
| **H11–H16** | A6 Alerts list/detail/ack + banners + stop-all; A7 Trial screen + realtime runtime refresh + More string polish if needed; A5 dark-mode/offline/i18n fixes + on-call; A2 sweeper/config sync hardening; A3 final scenarios; A4 firmware tests/handoff; A8 full E2E, screenshots, accessibility, RLS/ACL tests | **G3 at H16:** all eight H0 journey steps pass manually; screenshots en/hi/te captured; bug list triaged |
| **H16–H20** | Bug fixes only (A5/A6/A7/A2 on-call); A8 runs full gate suite, builds release APK, writes handoffs, sets up deployed worker (or laptop fallback); H + A8 attempt HITL checklist if rig ready | **G4 at H20:** RC APK built; automated/RLS/ACL tests green; worker live; screenshots; HITL status recorded |
| **H20–H22** | Demo rehearsal with H; fix P0/P1 only; code freeze at H21; finalize runbook and handoff index; A8 collects known limitations | **G5 at H22:** rehearsal passed; freeze; handoffs complete |
| **H22–H24** | Buffer for P0 fixes, final APK regeneration if needed, final docs; optional low-risk polish only by A8 approval | **G6 at H24:** delivered; no open P0; deviations/handoffs complete |

**Critical path:** credentials → A1 schema/RPC/seed → A2 worker + A3 simulator (G1) → A5 core/dashboard → A6 zones/run → G2 → A6/A7 alerts/water/trial → G3 → G4. Firmware is parallel and **not** on the H0 app critical path; it must still deliver tested logic and handoff by H16.

---

## 5. Work packages

Each WP has an owner, inputs, outputs, and acceptance. "Commands" are expected tooling; agents may adapt path names but must record actual commands in their handoff.

### WP-01 — Repo skeleton, env, and contract acknowledgment (A1, H0–H1)

- **Outputs:** directories in §3.3; `.gitignore` (env, build, secrets); `.env.example` listing variables for Supabase, MQTT, worker, simulator, demo email/password (placeholders only); `docs/handoffs/AGENT-A1.md` started; contract freeze note.
- **Acceptance:** no secrets committed; another agent can create `.env` from example; all agents confirm read.

### WP-02 — Database schema, RLS, RPCs, seed (A1, H1–H8)

- **Inputs:** doc 05 §6, §8, §9; design demo data.
- **Outputs:** `supabase/migrations/0001_schema.sql`, `0002_rls_helpers_policies.sql`, `0003_rpcs.sql`, `0004_realtime_publication.sql` (or combined but ordered); `supabase/tests/` SQL/pytest; `scripts/seed_h0.py` using Supabase Admin API + service role for org/site/member/device/config/seed/flow calibrations/trial/trial_arms/actuator_daily/water tests; `docs/handoffs/AGENT-A1.md`.
- **Acceptance:**
  - Migrations apply cleanly to fresh project; seed is idempotent (re-run does not duplicate open alerts/trial rows; upsert or truncate-and-reseed strategy documented).
  - `get_trial_summary` matches formula and labels seed vs live; seed totals deterministic.
  - RLS two-org tests pass: outsider sees 0 rows on all tables; direct inserts/updates/deletes denied; RPCs deny outsider; viewer denied writes.
  - `request_command` enforces role/online/type/params/TTL; `ack_alert` idempotent; `log_water_test` validates and creates/resolves water alerts correctly.
  - Realtime enabled for `device_state_latest`, `alerts`, `commands`, `actuator_daily`.
- **Commands (reference):** `supabase db push` or `psql "$DATABASE_URL" -f supabase/migrations/*.sql`; `python scripts/seed_h0.py`; `pytest supabase/tests`.

### WP-03 — Bridge worker (A2, H1–H16)

- **Inputs:** doc 05 §3–§7, §10, §11, §14; golden fixtures from A3/A8.
- **Outputs:** Python package in `services/worker/farmloop_worker/` (config, models, mqtt client, ingest, commands, alerts, config sync, sweeper, db, logging), tests, `Dockerfile`/start command, README for deploy, handoff.
- **Acceptance:**
  - Connects to broker over TLS, subscribes wildcard, reconnects/resubscribes with backoff.
  - Golden state ingest upserts `device_state_latest`/`devices`/`actuator_daily`, dedupes boot_id+seq, rejects invalid payloads.
  - Command dispatch every ≤1 s; expiry and completion-timeout sweepers; idempotent acks.
  - Alert open/resolve from events and state reconciliation; DEVICE_OFFLINE from LWT + 90 s sweeper; no duplicate open alerts.
  - Config publish retained/on online/idempotent; config_ack updates applied fields.
  - `pytest services/worker/tests` passes; tests use fakes for DB/MQTT or an integration test against the real free-tier broker.
  - Worker runs with outbound connections only; no inbound port required.
- **On-call:** H16–H20 for P0/P1 integration bugs.

### WP-04 — Device simulator (A3, H1–H10)

- **Inputs:** doc 05 §3–§7, §11, §14; H0 config/seed.
- **Outputs:** `tools/simulator/farmloop_sim.py`; tests; usage README section; handoff.
- **Behaviour:**
  - Connects with device credentials; publishes retained online `status`, subscribes `cmd`/`config`, handles LWT (or clean offline on quit).
  - Emits full state snapshot every 5 s (and retained every 30 s / on important change); state invariants from doc 05 §4.2 hold.
  - Implements commands: `set_mode`, `run_actuator`, `stop_actuator`, `stop_irrigation`, `enter_maintenance`, `exit_maintenance`, `pause_aerator`, `pause_return_pump`; sends `ack accepted` then `completed`/`failed`; respects TTL, mode, blocks; stops run at duration.
  - Interactive hotkeys/CLI in terminal: `w` toggle rain low water, `s` toggle sump low, `e` toggle E-stop, `f` toggle DHT fault, `p` toggle soil sensor fault zone 3, `t`/`T` adjust tank temperature? (optional), `q` quit cleanly. Each toggle emits `alarm.raised/cleared` + retained state immediately.
  - Applies config messages (validates basic version/hash; updates zone thresholds so runtime behaviour reflects config).
  - Today runtime counters increment while pump/mist on and are included in state. 
  - Does **not** touch physical hardware; source field `simulator`; site is demo.
- **Acceptance:** script runs from clean env; commands round-trip via worker; low-water scenario passes CT-07; simulator stays stable for 2 h; unit tests for command/state logic.
- **Note:** A3 and A2 must agree on contract only, not share code. A3 may provide golden fixture JSON files to A2/A8 (`tools/simulator/fixtures/`).

### WP-05 — Firmware Rev B source (A4, H1–H18)

- **Inputs:** doc 03, doc 04, doc 05 §4–§9, legacy `MAIN_CONTROL_UNIT.py`.
- **Outputs:** `firmware/` with `farmloop/domain/*` pure logic, `farmloop/hal/*` (ESP32/MicroPython-specific), `farmloop/services/*` (MQTT, telemetry, commands, config, clock), `main.py`, `boot.py`, `config/defaults.json`, `secrets.example.py`, `README.md` (flash/provision/service commands, known gaps), CPython tests, handoff.
- **Acceptance:**
  - `pytest firmware/tests` passes for UT-01..UT-08 in doc 03 §12.3 and covers all SAFE rules in §3.2 (each rule has a named test).
  - `python -m py_compile` clean for CPython-compatible modules; MicroPython modules reviewed for API use (document any not executed on hardware).
  - Command validation, dedupe, TTL, config apply/reject, counter rollover, aerator pause boundaries, expander fault, low-water/sump/E-stop blocks, MQTT payload builders match doc 05 golden fixtures.
  - `docs/handoffs/firmware_hitl.md` maps every HITL item from BP-09 to code/config and clearly marks “not physically verified” unless human signs.
  - No secrets; no use of GPIO 14, 6–11, 12, 15, 0, 2 for new functions.
- **H0 scope boundary:** MQTT/TLS implementation may be reviewed/unit-tested but is not physically verified in H0; BLE/OTA stubs only; no live fish features.

### WP-06 — Flutter foundation, design system, auth, cache, realtime, i18n base (A5, H1–H8)

- **Outputs:** Flutter project (`app/`) with package id `com.farmloop.app`, min SDK 26; bundled fonts (Manrope, Inter, Noto Sans Devanagari, Noto Sans Telugu incl. licences); `tokens.dart` matching `design/tokens.json`; light/dark `ThemeData`; router; Supabase init; auth repository + sign-in screen; Drift cache tables; realtime service + polling fallback; error mapper for `FL:` codes; core widgets (`StatusChip`, `AlertBanner`, `DemoRibbon`, `OfflineBanner`, `MetricTile`, `SafetyNoteCard`, `EmptyState`, `ErrorState`, `Skeleton`, `LanguageTile`, `ConfirmSheet`, `RunSheet`? RunSheet belongs A6 but base sheet scaffold in core); `app/lib/l10n/app_en.arb`, `app_hi.arb`, `app_te.arb` with all H0 keys from design doc; `core/widgets/widgets.dart` barrel; strings freeze document `docs/handoffs/h0_l10n_keys.md`.
- **Acceptance:**
  - `flutter analyze` zero errors; `flutter test` passes core tests (token/theme, error mapper, cache, auth).
  - Clean install shows Sign in; seeded credentials sign in and land on Home shell with demo ribbon; sign-out clears cache.
  - Realtime/polling fallback updates cached state; offline detection works.
  - Fonts render Hindi/Telugu in a smoke widget test/golden.
  - Core is frozen by H8; changes afterwards only via bug fix/API request.

### WP-07 — Home dashboard and More/device/settings (A5, H6–H14)

- **Outputs:** Home screen per doc 02 S-02 (header, banners, LoopStrip, water today, zone preview, quick actions, last updated); More list, Device info, Automations read-only, Language, Help & safety, Sign out confirmation; dark mode; integrates alerts/zone/water/trial summaries from providers.
- **Acceptance:**
  - Live state appears within 3 s of simulator publish (with Demo ribbon); cached Home renders first; offline/stale states distinct.
  - Critical alert banner deep-links; quick actions navigate.
  - Language switch changes all H0 core strings immediately; persists across restart.
  - Home actions navigate to Zones/Water/Trial; no dead buttons in H0.
  - Screenshots in en/hi/te at 360 dp (with A8).

### WP-08 — Zones list, Zone detail, Run sheet, manual command lifecycle (A6, H8–H13)

- **Outputs:** `features/zones/**`; ZoneCard, ThresholdBar, Zone detail, RunSheet, command state provider/listener, stop controls, blocked reasons, runtime/estimated litres display; command idempotency via client UUID; in-flight guards; alerts banner hookup in Zone/Home maybe via shared provider.
- **Acceptance:**
  - Zones list matches state; invalid sensor shows “Sensor unavailable”; blocked shows reason.
  - Run 30 s: one RPC, UI Sending → Running with authoritative countdown → Completed; runtime/litres update; duplicate tap blocked; stop works; timer expiry stops UI via state.
  - Offline: run buttons disabled with helper; no command row created.
  - Low water: buttons disabled, reason shown, any running pump state shows stopped; forced command rejection handled.
  - Widget/unit tests for state transitions and blocked states; golden screenshots en/hi/te.

### WP-09 — Alerts list, detail, acknowledge, banners (A6, H11–H16)

- **Outputs:** `features/alerts/**`; alerts providers (realtime + cache); list/filter; detail; acknowledge via RPC; banner on Home/other tabs; badge counts.
- **Acceptance:**
  - Low-water alert appears within 3 s; ack changes status to acknowledged without hiding open banner; resolve on simulator clear removes banner; resolved alerts remain in list.
  - Works for water test warnings and device offline.
  - No duplicate rows; realtime reconnect refresh.
  - Acknowledge denied for viewer (not H0 UI; server test).

### WP-10 — Water screen, Log water test, water test detail (A7, H8–H14)

- **Outputs:** `features/water/**`; Water screen per doc 02 S-06; Log test form + validation + RPC; water test detail; safety notes (rainwater/fish, model fish, guidance only); status rows; out-of-range alerts appear via A6 alerts.
- **Acceptance:**
  - Save online → RPC returns test; snackbar; list updates; out-of-range values create warning alerts visible; pH 8.9 and NH3 0.6 test cases.
  - Offline: save disabled with helper.
  - No water test field allows invalid ranges; duplicate submit blocked.
  - Works with water tests `is_demo` label and no-tests empty state.

### WP-11 — Trial screen (A7, H10–H16)

- **Outputs:** `features/trial/**`; Insights tab/trial summary per doc 02 S-09/S-10; comparison cards; today live runtime; method note; limitations; Estimated chips; realtime refresh on `actuator_daily`.
- **Acceptance:**
  - Summary matches RPC; after 30 s Zone 1 run, today fixed arm runtime increases within 10 s and estimated litres recalc.
  - Always shows Estimated label, method formula, and limitations; no “winner” claim.
  - Handles loading/error/empty state; demo/seed labels.
  - Works in en/hi/te at 360 dp.

### WP-12 — Localization and accessibility pass (A5 + A8, H12–H18)

- **Outputs:** merged ARB keys, native script rendering fixes, text scale 200% fixes, semantics labels, contrast pass, screenshots.
- **Acceptance:** all H0 screens have zero hard-coded user-facing strings; no overflow at 360 dp or 200% text scale on core screens; en/hi/te screenshots captured; `docs/handoffs/i18n-review-needed.md` lists agent-drafted translations for native review.

### WP-13 — QA, contract, security, and release (A8, H5–H24)

- **Outputs:** `qa/` test scripts (contract CT-01..CT-16, RLS, ACL, demo journey), `app/integration_test/` E2E, `docs/handoffs/bugs.md`, `docs/handoffs/screenshots/`, `docs/handoffs/qa_report.md`, `docs/handoffs/demo_runbook.md`, `qa/release/` build / checksums, final `docs/handoffs/README.md` handoff index.
- **Acceptance:**
  - Runs all automated checks; regressions after fixes; verifies H0 eight steps independently (not just owners saying done).
  - Builds release-candidate APK from clean checkout with documented command; records SHA-256.
  - No P0 bugs open; P1 bugs listed with workaround.
  - Confirms no secrets in repo/app; broker ACL negative tests; RLS two-tenant tests.
  - Demo runbook has exact simulator hotkeys, seeded trial ID retrieval, reset/reseed steps, fallback steps for no internet.

### WP-14 — Human HITL and final acceptance (H, supported by A4/A8, H18–H22)

- Follow BP-09 test points if hardware is ready; otherwise sign `HITL: pending` with reason. Never claim physical verification without the signed checklist. Accept or reject G4/G5.

---

## 6. Contract and change control

- **Frozen at G0:** MQTT topic/channel names; JSON field names/enums/schema version; command types/targets/reason codes; config field names/bounds; table/column/RPC names; alert codes and dedupe key patterns; H0 role matrix; `com.farmloop.app`.
- **One change process:** any required change is written to `docs/handoffs/deviations.md` with ID, requester, proposed change, affected agents/docs, why it cannot be avoided, and rollout/compat impact. A8 + human approve; the approving agent notifies every affected owner before code merges. No agent edits doc 05 silently.
- **Forbidden H0 shortcuts:** adding a new MQTT topic to make a feature work; having the app call MQTT directly; letting the worker bypass RLS by exposing service keys; writing device-originated rows from Flutter; changing `livestock_mode` to `live`; removing a safety block to make a demo pass; hard-coding simulator data in Flutter (seed data must come from DB with demo labels); showing “Running” before ack/state; localizing by sending server prose from alerts.
- **Additive changes** (optional JSON field, extra table column with default, extra widget) still require notification to consumers and a contract test update; never remove/rename a field in schema 1.

---

## 7. Test gates and commands

Agents should run these (adapt exact paths, report actual output):

| Check | Command (reference) | Gate |
|---|---|---|
| DB migrations/seed | `python scripts/seed_h0.py` (after migrations applied) | G1 |
| DB/RLS/RPC tests | `pytest supabase/tests -q` | G1 |
| Worker tests | `pytest services/worker/tests -q` | G1/G4 |
| Simulator tests | `pytest tools/simulator/tests -q` | G1/G4 |
| Firmware logic tests | `pytest firmware/tests -q` | G4 |
| Contract tests | `python qa/run_contract_tests.py` (or pytest equivalent) | G1/G4 |
| Broker ACL negative tests | `python qa/test_mqtt_acl.py` | G4 |
| Flutter analyze/tests | `cd app && flutter analyze && flutter test` | G2/G4 |
| Flutter E2E | `cd app && flutter test integration_test/h0_journey_test.dart -d emulator-5554` | G3/G4 |
| APK build | `cd app && flutter build apk --debug` (H0 artifact; release build optional) | G4 |
| Screenshots | `python qa/capture_screenshots.py` or manual script with docs | G4 |
| Secrets scan | `python qa/check_no_secrets.py` | G4 |

**Minimum evidence in handoffs:** command, exit code, summary counts, path to full log/report. “Works on my machine” is not acceptance.

---

## 8. Fallback playbook

| Failure | Detection | Fallback | Impact on H0 gate |
|---|---|---|---|
| No Supabase/MQTT credentials by H1 | G0 | Continue unit tests; visible demo/seed-only app cannot meet live steps | G0 not met; H must fix or accept partial demo |
| Supabase Realtime lag/limit | Live update >3 s | Enable foreground 3 s polling fallback; keep realtime when healthy | Pass if ≤3 s; note fallback |
| Worker free host cold start/sleeps | First command delayed >5 s | Run worker on demo laptop (outbound only) or keep-alive; document | Pass if command round trip ≤2 s; no inbound ports needed |
| Broker free tier connection/ACL limits | Auth/ACL errors | Switch to alternate free broker; verify ACLs again | Pass after ACL negative tests |
| App can't sign in (seed failure) | Auth error | Re-run idempotent seed; verify email confirmation disabled for demo user; manual admin API reset | Blocked until fixed |
| Fonts missing/Tofu | Screenshot | Bundle correct Noto fonts, rebuild; do not fall back to English-only silently | Blocked for H0 |
| No physical rig | HITL | Use simulator; Demo ribbon always on; firmware handoff marks HITL pending | Software gates pass; physical sign-off pending |
| No Android device | Build/run | Use emulator; capture screenshots; APK still built | Pass |
| Flutter codegen slows build | `build_runner` failures | Hand-write immutable models/JSON parsing; no codegen dependency | Pass |
| Worker/MQTT TLS issues on host | Connection logs | Verify CA bundle/hostname; use provider CA; do not disable TLS | Blocked until TLS works |
| Time runs out | H20 | Cut polish/More extras, not core 8 steps; freeze; list gaps | Partial; be honest |

**Never** fall back by: displaying simulated data without the Demo ribbon; making irrigation buttons appear to work when offline; bypassing RLS; sending commands directly from app to MQTT; disabling safety blocks.

---

## 9. Human-in-the-loop physical checklist (summary; full list BP-09)

Only a human can sign these:

- [ ] No shorts; fuse values correct; E-stop NC1 in pump/mist/return bus; NC2 to GPB1; K7 NC wiring verified.
- [ ] TP-01/02/03: 12 V, 5 V, 3.3 V rails measured within tolerance.
- [ ] TP-04: with ESP32 held in reset, IN1–IN8 LOW; K1–K6, K8 open; K7 NC closed → aerator terminals continuous.
- [ ] TP-05: active-high polarity verified channel by channel with indicators before pumps are connected.
- [ ] TP-06: lift and open-wire rain float and sump float → correct blocks and alerts; recovery debounce.
- [ ] TP-07: E-stop stops pump/return/mist; aerator keeps running; device reports E-stop; release clears.
- [ ] TP-08: aerator pause only in maintenance/model/60–600 s; auto-resume on expiry, mode exit, reboot.
- [ ] TP-09: expander fault → actuation blocked, aerator ON.
- [ ] TP-10: DS18B20 within 0.5 °C of reference after offset; disconnect flags invalid.
- [ ] TP-11/12: MQTT/TLS, LWT, low-water command reject, expiry, duplicate safety.
- [ ] Physical rig only: no leaks, pumps primed, mist cup has water, electronics box dry, model fish only.

If not completed: firmware status in handoff = “software-tested, physical HITL pending”.

---

## 10. H0 demo runbook (5 minutes)

**Setup:** simulator running on demo laptop with broker credentials; worker running (host or laptop); app installed on demo phone/emulator signed in; seeded site/trial; phone and laptop on power; backup phone/emulator with cached state; screenshots available offline in case Wi-Fi/4G fails.

| Step | Action | Expected on screen | Narrator line (short) |
|---|---|---|---|
| 1 | Open app | `Farm Loop Model Farm`, **Demo — simulated device** ribbon, live state updated seconds ago, loop card | “This is the 24-hour slice: the app talks to a simulated controller using the exact protocol the ESP32 uses.” |
| 2 | Zones → Zone 1 → Water now → 30 s → Start | Sending → Running countdown → Completed; runtime/litres update | “Safety lives on the controller. The app requests a bounded run; it never latches a pump.” |
| 3 | In simulator terminal press `w` (rain tank low) | Critical banner within 3 s: “Rain tank is low. Irrigation is paused…”; irrigation disabled; forced command rejected | “The float opens on low water. The device stops irrigation before the cloud even knows.” |
| 4 | Press `w` again to refill | After ~5 s stable, alert resolves; irrigation enabled | “It only clears after the condition is stable for five seconds.” |
| 5 | Water → Log water test; pH 8.9, ammonia 0.10, nitrite 0.05; save | Test saved; out-of-range warning appears; guidance | “Water tests are manual and recorded; rainwater is never auto-fed to fish.” |
| 6 | Insights → trial | Fixed vs sensor arm: 7-day seeded history, today live runtime, estimated litres, method note, limitations | “Water saved is runtime times calibrated flow, labelled estimated. No yield claims from a toy trial.” |
| 7 | More → Language → हिन्दी, then తెలుగు | Core screens translate; tabs/alert/buttons intact | “Three languages from day one, because the farmer should not have to translate the app.” |
| 8 | Turn off Wi-Fi on phone | Cached dashboard with offline banner; controls disabled; stale time visible | “If the phone goes offline, it tells the truth and stops pretending it can control. The controller keeps its own safety rules.” |

**If a live step fails:** stay calm, state the fallback honestly (“The simulator/worker isn’t responding; here are the captured test results and the cached state”), show screenshots/automated report, and do not fake a live action. If the fail is a P0 safety-contract bug, stop the demo rather than work around it.

**Questions to expect:**

- *Is this really a commercial multi-farm platform?* “This is the 24-hour vertical slice built on the commercial contracts. The roadmap covers multi-org tenancy, fleet, billing, BLE provisioning, OTA, and compliance; it is not done today.”
- *What if the internet fails?* “The ESP32 runs safety and automation locally. The phone becomes a read-only cache. Remote commands are online-only by design; we don’t queue stale commands.”
- *How do you know the pump ran?* “Authoritative state, command acks, and daily runtime counters that persist on the device and sync when it reconnects.”
- *Can rain water go to the fish?* “No automatic path, ever. Rainwater is tested manually before any fish use.”
- *Can it run with live fish?* “Not yet. Model fish only; live requires airflow feedback, backup power, and a redesigned E-stop strategy.”
- *Is the water saving measured?* “It is estimated from runtime × calibrated flow. A flow sensor is future work.”
- *What about Hindi/Telugu quality?* “H0 strings are agent-drafted and flagged for native review before any pilot or store release.”

---

## 11. Final handoff index (A8 owns)

At H24, `docs/handoffs/README.md` must link:

1. `AGENT-A1.md` … `AGENT-A8.md` with status and evidence.
2. `qa_report.md` — tests run, pass/fail, logs, RLS/ACL results, bug list (P0/P1/P2).
3. `demo_runbook.md` — setup, hotkeys, reset/reseed, fallback, credentials reference (not secrets).
4. `screenshots/` — en/hi/te core screens, low-water, offline, trial, alerts.
5. `firmware_hitl.md` — verified vs pending physical checks.
6. `deviations.md` — approved contract/plan deviations.
7. `i18n-review-needed.md` — translations needing native review.
8. `release/` — APK path + SHA-256 + build command + worker deploy notes.
9. `next_steps.md` — top items for H1, known limitations, risks.

**H0 is not “done” until A8's report is honest about what did not pass.** A clean partial result with explicit gaps is acceptable; a fake green result is not.
