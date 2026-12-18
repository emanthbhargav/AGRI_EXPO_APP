# 01 — Mobile App Master Plan

**Product:** Farm Loop
**Platform:** Flutter, Android 8+ first, iOS 16+ before public launch
**Primary users:** Indian small and marginal farmers, farm operators, FPO field staff, and (later) agri-extension partners
**Languages:** English, Hindi, Telugu from the first app shell
**Document status:** Planning specification for coding agents. H0 = 24-hour vertical slice; H1 = pilot-ready; H2 = commercial multi-farm.

---

## 1. Executive summary

Farm Loop is a mobile operations companion for a sensor-driven, water-reusing farm. It turns soil moisture, air conditions, tank levels, water temperature, pump state, and manual water tests into a small number of trustworthy actions: **see what is happening, water safely, catch a problem early, prove water savings, and keep a record.**

The mobile app is not the controller. The ESP32 at the edge is the controller and owns every safety interlock. The app is the window, the notebook, the configuration surface, and the remote-control panel. If the internet drops, the edge keeps working and the app becomes an honest read-only cache until connectivity returns. If the app closes, nothing on the farm depends on it.

The commercial target is a multi-tenant, multi-farm platform with organisations, sites, roles, fleet management, over-the-air firmware updates, billing, localized onboarding, and auditable operations. The 24-hour deliverable is a narrow but complete vertical slice: one site, one device (or protocol-compatible simulator), dashboard, safe manual watering, critical low-water alert and block, water-test logging, a seeded A/B watering trial, three languages, and visible demo mode. H0 uses the same tenancy, contract, alert, and safety models as the commercial target so the demo is not a throwaway prototype.

**North-star metric:** litres of water saved per successful harvest decision, with zero unsafe pump runs and zero untrusted stale commands.

---

## 2. Context and problem

### 2.1 The real problem

Small farms rarely lack sensing hardware alone; they lack a trustworthy loop from reading to action to proof:

- Sensors print numbers on a serial monitor, but farmers cannot see them in the field or in their own language.
- Irrigation runs on fixed timers or habit, wasting water and electricity, or under-watering because nobody was watching.
- Aquaponics and rainwater systems have coupled failure modes: a dry rain tank can burn a pump; a dry sump can burn a return pump; an unplugged aerator can kill fish.
- Water quality is invisible unless someone remembers to test pH, ammonia, and nitrite and writes it down somewhere.
- Claims of “smart farming” are hard to prove without measured pump runtime, estimated water use, and a fair comparison.
- Rural connectivity is intermittent, phones are shared, screens are used in sunlight, and many users read Telugu or Hindi more comfortably than English.

### 2.2 Why the Farm Loop model is the right anchor

The exhibit model demonstrates three loops working together:

1. **Water loop:** rain collection → screened/first-flush storage → tested irrigation; suitable water may top up the fish system only after testing.
2. **Fish-to-crop loop:** fish tank → solids filter → biofilter → aquaponic grow bed → sump → return pump → fish tank.
3. **Waste-to-soil loop:** plant trimmings and settled filter solids → compost/worm bin → soil beds.

The app should make those loops legible. The dashboard is not a grid of disconnected gauges; it is a living picture of how water, nutrients, and waste move, with each part showing a status and a next action.

### 2.3 Non-negotiable truths

- **Rainwater is not fish-ready by default.** The app must never offer a one-tap “top up fish tank from rain tank” action. Any top-up is a manual, tested decision with a recorded water test.
- **IR sensors do not automate anything.** They are informational and may raise a “visitor detected” event; no pump, valve, or alarm response is tied to them in H0 or H1.
- **The DHT11 is indicative.** It is not a safety sensor and its failure disables mist automation.
- **No live fish in H0 or H1 default.** A site is configured as `livestock_mode = model` or `live`. Live mode unlocks stricter rules only after a commissioning checklist is complete.
- **Estimated is not measured.** Trial water use derived from runtime × flow rate is always labelled “Estimated”. A measured litre figure requires a flow sensor.
- **Demo is a visible state.** Simulated or seeded data always carries a Demo ribbon, a distinct data source, and a warning in exports.

---

## 3. Vision, mission, and product principles

**Vision:** every small farm can see its water, soil, and nutrient loops clearly enough to waste less and grow more.

**Mission:** give farmers a calm, local-language mobile companion that shows what matters, lets them act safely, and builds a record they can learn from and share.

### Product principles

| Principle | What it means in the app |
|---|---|
| **Truth before polish** | Show stale data, invalid sensors, and estimated values plainly. Never invent a number. |
| **Edge owns safety** | The app can request an action within limits; it can never override an interlock. |
| **One glance, one decision** | The home screen answers “Is anything wrong, and what should I do?” before showing charts. |
| **Farmer language first** | Core flows work in English, Hindi, and Telugu; alert codes are localized on the client. |
| **Low-bandwidth by design** | Small payloads, cached snapshots, graceful offline, no blocking spinners waiting on the network. |
| **Proof, not hype** | Water savings are shown as runtime × measured flow, with method and assumptions visible. |
| **Shared phones are normal** | Sessions are explicit; PIN/biometric lock is optional; no sensitive data on the lock screen. |
| **Accessible in the field** | High contrast, 44 dp targets, one-handed primary actions, large type support, no colour-only meaning. |

---

## 4. Users and personas

### 4.1 Primary persona — Ravi, small farmer

- 38, two acres, mixed vegetables and a small fish tank, Telangana.
- Android phone, 3 GB RAM, intermittent 4G, uses Telugu most comfortably, reads some English.
- Pain: pumps run too long or not at all; doesn’t trust “smart” devices he cannot see; worries about electricity and pump damage.
- Success: opens the app, sees soil and water status in Telugu, gets a clear warning when the rain tank is low, and can show his FPO officer how much pump time was used.

### 4.2 Secondary persona — Lakshmi, FPO field officer

- Manages 40–150 farmer sites for a Farmer Producer Organisation.
- Needs a site list sorted by urgency, alerts, trial reports, and the ability to help an operator without sharing passwords.
- Commercial buyer persona; drives the multi-site, fleet, roles, and export requirements.

### 4.3 Tertiary persona — Arjun, agri-extension / agri-input partner

- Demonstrates Farm Loop at expos and demo farms; may own the hardware or subsidise it.
- Needs a demo mode that never mixes with live data, plus a clean hand-off flow to a farmer owner.

### 4.4 Internal persona — support/technician

- Onboards devices, verifies calibration, updates firmware, diagnoses connectivity.
- Needs device health, last-seen, firmware version, config version/hash, audit trail, and remote diagnostics.

### 4.5 Anti-persona

- A large corporate agronomy team wanting variable-rate prescriptions, satellite imagery, or ERP integration. Out of scope for H1/H2.

---

## 5. Commercial model and packaging (target)

The commercial target is a multi-tenant SaaS with hardware sold or subsidised separately. Prices below are placeholders for validation; they are not public commitments.

| Plan | Buyer | Includes | Notes |
|---|---|---|---|
| **Farm Loop Free** | Individual farmer | 1 site, 1 device, core dashboard, manual control, alerts, basic water log, 30-day data history | Acquisition and trust |
| **Farm Loop Pro** | Progressive farmer / small farm | Up to 3 sites, 5 devices, full trial suite, 24-month history, exports, calibration wizards, SMS/WhatsApp fallback later | Paid via Google Play Billing for in-app features; UPI/card for B2B invoices |
| **Farm Loop FPO** | FPO / cooperative / agri-input partner | Multi-site fleet dashboard, site roles, bulk onboarding, branded reports, priority support, audit export | Per-seat or per-acre pricing; contract billing |
| **Hardware Kit** | All | Controller Rev B, sensors, drivers, enclosure, model accessories | One-time or EMI; not sold inside the app in H1 |

**Commercial guardrails**

- Never paywall safety alerts. Low water, sump low, aeration risk, and device offline warnings are free on every tier.
- No advertising in the app; no selling of farmer water or yield data.
- Farmer owns site data. Export and deletion are available on request and in-app before launch.
- Payment integration, plan enforcement, invoices, and store subscriptions are H2, not H0/H1.

---

## 6. Goals, success metrics, and non-goals

### 6.1 H0 success metrics (demo)

| Metric | Target |
|---|---|
| Cold start to usable cached dashboard | ≤ 3 s on a mid-range emulator/device |
| Live state visible after simulator publishes | ≤ 3 s p95 |
| Manual run command ack round trip | ≤ 2 s p95 on local internet |
| Low-water alert visible after simulator event | ≤ 3 s |
| H0 core journey | All 8 steps in §6.4 pass on a clean install |
| Languages | English, Hindi, Telugu switch works on all H0 screens; no overflow at 360 dp width |
| Demo/live separation | Demo ribbon visible on every screen while demo data is active |
| Automated gates | Contract, RLS isolation, widget, and E2E tests pass |

### 6.2 Pilot success metrics (H1)

- 5–10 farms, 4 weeks; at least 80% of active days have a valid state update.
- Pump runs blocked by low-water or sump-low interlock are logged and reviewed; zero dry-run incidents reported.
- Median time from critical alert to acknowledgement under 10 minutes (where connectivity exists).
- At least 70% of enrolled operators log a water test weekly.
- Trial completion rate ≥ 60%; estimated water use differences are explainable from runtime logs.
- Crash-free sessions ≥ 99.5%; p95 API response < 500 ms on 4G.

### 6.3 Commercial success metrics (H2)

- Monthly recurring revenue, paid conversion from Free to Pro, FPO site count, gross retention, CAC payback.
- Fleet health: ≥ 98% of devices on a supported firmware; ≥ 95% of alerts acknowledged or auto-resolved within SLA.
- Store rating ≥ 4.3; support tickets per 100 devices trending down.
- Data trust: zero cross-tenant data exposures; all RLS tests green on every deploy.

### 6.4 Non-goals

- Not a farm ERP, accounting ledger, tractor marketplace, or crop-price trading app.
- Not a substitute for local extension advice, veterinary advice, or laboratory water testing.
- Not an autonomous fish-life-support system in H0/H1. Model fish only until live-stock prerequisites in doc 03 §14.1 are met.
- Not a social network or community feed.
- No AI/ML recommendations in H0/H1. A future “insights” layer must be explainable and optional.
- No direct MQTT credentials on the phone; no actuator command path that bypasses the backend audit/RBAC layer.
- No background continuous WebSocket; realtime only while the app is in the foreground.

---

## 7. Scope by horizon

Tags: **[H0]** in the 24-hour slice; **[H1]** pilot-ready; **[H2]** commercial.

| Capability | H0 | H1 | H2 |
|---|---|---|---|
| Email/password sign-in | Yes | Yes | Yes + magic link/Google/Apple |
| Organisation/site tenancy schema + RLS | Yes, seeded single org/site | Yes | Yes + org admin UI |
| Site roles | Owner/operator seeded; viewer hidden | Owner/operator/viewer UI | Custom roles, FPO hierarchy |
| Demo mode / simulator | Yes, with Demo ribbon | Yes | Yes + guided demo scripts |
| Device claim via QR + BLE provisioning | No — pre-provisioned | Yes | Yes + bulk provisioning |
| Dashboard with loops and live state | Yes | Yes | Yes + fleet overview |
| Zones list + soil moisture + IR activity | Yes | Yes + trends | Yes + comparisons |
| Manual watering run/stop with safe states | Yes (Zones 1–4, 10/30/60 s) | Yes + mist controls | Yes |
| Mode switch Auto/Manual | Yes | Yes | Yes |
| Maintenance mode UI | No | Yes | Yes |
| Aerator pause / return-pump maintenance | No | Yes, model fish only | Yes after live checklist |
| Automation rule editing | No — seeded defaults, read-only | Yes, validated editor | Yes + templates |
| Fixed-time trial schedule on edge | No — simulator/seeded | Yes, requires clock sync | Yes + real-time clock option |
| Alerts centre + in-app realtime alerts | Yes | Yes | Yes |
| Push notifications (FCM) | No | Yes | Yes + escalation |
| Water tests (pH, ammonia, nitrite) | Yes | Yes + trends/reminders | Yes + export |
| A/B trial | Seeded read-only summary + live today's runtime | Create/start/end trial + observations | Multi-trial, reports, agronomy templates |
| Flow calibration entry | Read-only seeded L/min | Yes | Yes + optional sensor |
| Reports/CSV/PDF | No | CSV | PDF + scheduled reports + branding |
| Calibration wizards | No | Yes | Yes |
| English / Hindi / Telugu | Core H0 screens | 100% of UI | More languages by market |
| Offline reading cache | Yes | Yes | Yes |
| Offline queued notes/tests | No (H1; reads only in H0) | Yes | Yes |
| OTA firmware | No | Manual/assisted | Signed OTA + staged rollout/rollback |
| Billing / subscriptions | No | No | Google Play Billing + B2B invoices |
| Fleet management / audit logs | No | Basic device health | Full fleet, audit export, SLAs |
| Live-stock mode | Config field only (`model`) | Model only | Live after checklist |

---

## 8. H0 scope in detail

H0 is the contract that agents execute against. It is deliberately narrow.

### 8.1 H0 user journey (the only journey that must be perfect)

1. **Sign in** with the seeded demo account on a clean install.
2. **Dashboard** loads cached state immediately, then live `Farm Loop Model Farm` state; Demo ribbon is visible if the simulator or seeded repository is the source.
3. **Run Zone 1 for 30 seconds** from the zone screen. UI: Sending → Running with countdown → Completed. Runtime counter and estimated litres update.
4. **Simulator/hardware raises low rain water.** Within 3 s the home screen shows a critical alert banner; any running irrigation stops; irrigation run actions are disabled; a forced command is rejected with `LOW_RAIN_WATER`.
5. **Log a water test** (pH, ammonia, nitrite). It saves and appears on the Water screen; an out-of-range value raises a warning alert.
6. **Open the trial.** Shows fixed vs sensor arm 7-day history plus live today's runtime, flow rates, and estimated litres with the “Estimated” label and the method note.
7. **Switch language** to Hindi and then Telugu. Core screens remain usable; no clipped primary buttons at 360 dp.
8. **Go offline** (turn off network): cached dashboard remains visible with a stale timestamp; control actions are disabled with a clear explanation; existing edge automation continues on the device.

### 8.2 H0 exclusions (do not build in the 24 hours)

BLE provisioning, push notifications, app store release, iOS, OTA, config editing UI, maintenance UI, trial creation wizard, photo uploads, reports/export, billing, fleet view, audit log UI, password reset, sign-up flow, RTC, local display, flow sensor, live fish, AI/ML. These are specified for later horizons and must not be allowed to delay the eight steps above.

### 8.3 H0 data source modes

| Mode | Source | Visible marker | Allowed in H0 |
|---|---|---|---|
| **Live** | Physical device through MQTT → worker → Postgres | No demo ribbon; shows “Live” with last update time | If physical rig passes HITL checklist |
| **Simulator** | `tools/simulator` implementing the real MQTT contract, tagged `source = simulator` | Persistent “Demo — simulated device” ribbon | Yes, primary H0 path |
| **Seed** | Seeded trial history and water tests marked `is_demo = true` | “Demo — seeded data” labels on affected records | Yes |
| **Offline cache** | Last cached snapshot on device | “Offline — last updated X ago” | Yes (read-only) |

A site is `is_demo = true` if any of its H0 data is simulated/seeded. Live and demo data must not share a site. If a physical device is later connected, create a new live site and rerun/seed a live trial.

---

## 9. Functional requirements and acceptance criteria

Each requirement has an ID, horizon, and testable acceptance criteria. Exact UI copy and layouts are in doc 02; wire contracts are in doc 05.

### 9.1 Accounts, sites, roles

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-AUTH-01 [H0] | Email/password sign-in via Supabase Auth | Valid seeded credentials land on Dashboard within 5 s on 4G; invalid credentials show a localized inline error; no tokens logged. |
| FR-AUTH-02 [H0] | Session persists across app restarts; sign-out clears local cache | Cold restart with valid session shows Dashboard without re-login; after sign-out, cached site data is not visible. |
| FR-AUTH-03 [H0] | Role-aware UI from `site_members` | Operator sees run controls; viewer (H1) does not; a viewer calling the RPC directly receives `FORBIDDEN`. |
| FR-AUTH-04 [H1] | Sign-up, password reset, magic link, Apple/Google | Not in H0; must not block H0. |
| FR-SITE-01 [H0] | Seeded site with timezone `Asia/Kolkata`, metric units, locale options en/hi/te, `livestock_mode = model`, `is_demo` flag | App displays site name, local date/time, and demo marker correctly on first load. |
| FR-SITE-02 [H2] | Create/edit/archive sites; transfer ownership | Owner-only; server-side tenant checks; audit entry written. |
| FR-MEMBER-01 [H1] | Invite/remove members and change site roles | Owner can invite by email; operator cannot; removal revokes access immediately through RLS. |

### 9.2 Dashboard and live state

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-DASH-01 [H0] | Dashboard shows site header, connection/demo/source status, alert banner, three-loop strip, water summary, zone summary, and last update time | All elements render from cached state within 1 s; live indicators update within 3 s of state message. |
| FR-DASH-02 [H0] | Device connectivity is explicit: Live, Stale, Offline, Demo | If `last_seen_at` older than 30 s while online expected, show “Last updated X ago”; if device offline > 90 s, show offline state and disable commands. |
| FR-DASH-03 [H0] | Critical alert banner appears above the fold and deep-links to alert detail | Simulator raises `LOW_RAIN_WATER`; banner appears in ≤3 s; tapping opens detail with explanation and “Refill rain tank” guidance. |
| FR-DASH-04 [H1] | Configurable dashboard cards per role/site | Operator can hide trial card; preference persists locally. |
| FR-DASH-05 [H2] | Fleet dashboard for FPO users | Sortable by urgency, offline, alerts; data isolated per org. |

### 9.3 Zones and irrigation

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-ZONE-01 [H0] | Four zone cards show relative soil moisture %, state (OK / Dry / Watering / Blocked / Sensor fault), and last update | Values match state JSON; invalid sensor shows “Sensor unavailable” not 0%. |
| FR-ZONE-02 [H0] | Zone detail shows moisture, threshold band (on ≤35%, off ≥55%), pump state/countdown, today's runtime, estimated litres, IR status, manual actions | Thresholds come from device config; runtime and litres match worker counters and flow calibration. |
| FR-ZONE-03 [H0] | Manual run sheet offers 10 s, 30 s, 60 s durations, disabled when offline, low water, E-stop, maintenance, or sensor-independent safety block | Selecting 30 s sends one command with idempotency key; UI cannot double-submit; block reason is shown in localized copy. |
| FR-ZONE-04 [H0] | Manual run lifecycle and countdown | Sending → Running with countdown → Completed, or Rejected/Failed/Timed out with reason. Pump stops at 60 s hard cap even if a stop ack is lost. |
| FR-ZONE-05 [H0] | Stop action is always visible while any irrigation/mist is running | Stop sends `stop_actuator` for the running target(s); UI confirms stop within 2 s or shows “Stop requested — waiting for device”. |
| FR-ZONE-06 [H0] | Low rain water blocks all irrigation | When `rain_tank.low` is true, run buttons are disabled, active irrigation stops within one control cycle (≤1 s), and forced commands are rejected. |
| FR-ZONE-07 [H0] | IR readings are informational only | IR detection shows an activity chip/timestamp; no control action changes; device config has no IR-linked automation. |
| FR-ZONE-08 [H1] | 24-hour soil moisture sparkline and threshold band chart | Chart loads ≤1 s from aggregate endpoint; empty state when no data. |
| FR-ZONE-09 [H1] | Soil calibration wizard | Guided dry/wet capture per zone; saves calibration values to config; out-of-range values rejected. |

### 9.4 Water and aquaponics

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-WATER-01 [H0] | Water screen shows rain tank (Low / OK), fish tank temperature with configured band, sump (Low / OK if fitted), E-stop (Engaged / OK), return pump and aerator state | State matches JSON; “model fish” badge visible. No automated heating/cooling control exists. |
| FR-WATER-02 [H0] | Water tests list and “Log test” form capture pH, ammonia (ppm), nitrite (ppm), optional temperature and notes | Required fields validated to plausible numeric ranges; save returns within 2 s; value appears immediately; `tested_at` editable within last 7 days, defaults now. |
| FR-WATER-03 [H0] | Out-of-range water test creates a warning and marks the value | Defaults: pH 6.5–8.5, ammonia ≤0.25 ppm, nitrite ≤0.25 ppm (editable per site; guidance only, confirm for species). Out-of-range value is styled with icon + text, not colour only. |
| FR-WATER-04 [H0] | Prominent safety note: rainwater is not fish-ready; do not top up fish tank without testing | Note appears on Water screen and in the top-up/help content; no “fill fish tank from rain tank” action exists anywhere. |
| FR-WATER-05 [H1] | Water-quality trend chart (30/90 days) and “test due” reminders | Configurable reminder interval; notification generated; no duplicate reminders. |
| FR-WATER-06 [H1] | Maintenance actions: pause aeration for X minutes; pause return pump for X minutes (model mode only, maintenance mode only) | Requires maintenance mode and typed confirmation; auto-resumes at expiry; rejected when `livestock_mode = live`. |
| FR-WATER-07 [H1] | Calibration entry for tank temperature offset and flow rate | Values saved to config/DB; range validated; audit recorded. |

### 9.5 Manual control, modes, and commands

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-CTRL-01 [H0] | Mode chip shows AUTO or MANUAL; switching mode requires confirmation | In MANUAL, irrigation/mist edge automation is paused; return pump and aerator stay protected/on. Mode persists across reboot. |
| FR-CTRL-02 [H0] | App shows “Auto rules run on the device” and that closing the app does not stop automation | Static helper text present on Control/Mode sheet. |
| FR-CTRL-03 [H0] | Commands are online-only, expire after 30 s, are idempotent, and show honest lifecycle states | Button disabled offline; duplicate taps produce one command; expired/unacknowledged commands become “Timed out” and do not later start a pump. |
| FR-CTRL-04 [H0] | Command rejection reasons are localized and actionable | `LOW_RAIN_WATER`, `SUMP_LOW`, `E_STOP_ENGAGED`, `DHT_INVALID`, `SENSOR_INVALID`, `CLOCK_UNSYNCED`, `DURATION_EXCEEDS_LIMIT`, `DEVICE_OFFLINE`, `EXPANDER_FAULT`; each maps to a localized title and action. |
| FR-CTRL-05 [H0] | “Stop watering & mist” action stops all four irrigation pumps and mist but never touches aerator or return pump | After command, state shows irrigation off and mist off; aerator remains on; return pump state unchanged. |
| FR-CTRL-06 [H1] | Maintenance mode with persistent banner and bounded pauses | Entering/exiting requires owner/operator; reboot exits maintenance safely to MANUAL and raises an info event. |
| FR-CTRL-07 [H2] | Custom roles/permissions for control actions | RLS + RPC deny by default; audit log captures actor, command, result. |

### 9.6 Automation configuration

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-AUTO-01 [H0] | H0 shows current thresholds and limits read-only (no config editing UI) | Values match device config; helper text explains each. |
| FR-AUTO-02 [H1] | Validated rule editor for zones, mist, and sample interval; publishes new config version | Client and server validate bounds; device acks applied; if rejected, previous config remains active and UI shows reason. |
| FR-AUTO-03 [H1] | Optimistic concurrency on config | Editing stale version returns `CONFLICT`; user reloads; no silent overwrite. |
| FR-AUTO-04 [H1] | Config diff/preview before applying | Preview lists changed fields in local language; confirm publishes; “out of sync” chip clears only after ack. |

### 9.7 Alerts and notifications

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-ALERT-01 [H0] | Alerts centre lists open, acknowledged, resolved; filter by severity; open detail shows cause, time, recommended action | Tap alert opens detail; acknowledge (operator/owner) updates state; resolved alerts remain visible 30 days. |
| FR-ALERT-02 [H0] | Realtime in-app alert on open/resolve, deduplicated per alert instance | No duplicate banner for repeated state snapshots; resolved alert disappears from banner; ack doesn’t resolve. |
| FR-ALERT-03 [H0] | `LOW_RAIN_WATER` critical flow | Within 3 s banner + disabled irrigation + blocked commands; clears only after device reports water OK stable for 5 s and worker resolves alert. |
| FR-ALERT-04 [H1] | FCM push for critical alerts, warnings, and selected info; quiet hours; per-category preferences | Critical bypasses quiet hours; deep link opens alert detail; tokens removed on sign-out. |
| FR-ALERT-05 [H1] | Device offline alert | Raised after 90 s without heartbeat; resolved on reconnect; critical if `livestock_mode = live`, otherwise warning. |
| FR-ALERT-06 [H2] | Escalation policy and on-call routing for FPO fleets | Unacknowledged critical alerts escalate per org policy; audit trail complete. |

### 9.8 A/B watering trial

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-TRIAL-01 [H0] | Seeded trial screen shows two arms (fixed-time, sensor-based), zones, flow rates (L/min), 7 days history, today's live runtime counters, total runtime, and estimated litres | Numbers reconcile with SQL view/RPC formula: litres = Σ(runtime_s × flow_lpm / 60). “Estimated” label and method note always visible. |
| FR-TRIAL-02 [H0] | Live today's runtime increments when Zone 1/2 pump runs from simulator/device | After a 30 s run, today's runtime for that arm increases by 30 s (±tolerance) within 10 s of completion. |
| FR-TRIAL-03 [H0] | Trial screen states limitations (small sample, no yield claim, runtime-based estimate) | Limitations text present and not hidden behind an info tap. |
| FR-TRIAL-04 [H1] | Trial wizard: select adjacent beds/zones, equal crop/media, randomise arm assignment, set dates, schedule, thresholds, flow rates | Validation prevents same zone for both arms or uncalibrated flow; start writes config to edge; fixed arm requires clock-synced device. |
| FR-TRIAL-05 [H1] | Observations: plant height, leaf count, health note, optional photo, weekly | CRUD per arm per week; photo compressed before upload; visible in trial timeline. |
| FR-TRIAL-06 [H1] | Trial CSV export and summary | Export includes raw runtime per day/daylight window, flow rate, formula, missing-data notes. |
| FR-TRIAL-07 [H2] | Multi-trial comparison and agronomy report packs | FPO-branded PDF; statistically honest language; no unsupported yield claims. |

### 9.9 Localization

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-I18N-01 [H0] | English, Hindi, Telugu selectable in-app and persisted per user/device; default follows device locale if supported, else English | Switching applies immediately to all H0 screens without restart except where platform requires; choice persists. |
| FR-I18N-02 [H0] | Alert/command/status strings localized on client from codes + params | Server never sends only pre-localized prose for H0 alerts; all codes have en/hi/te strings. |
| FR-I18N-03 [H0] | Fonts for Devanagari and Telugu bundled; no tofu boxes | Screenshots on 360 dp width show correct scripts with no clipped primary controls. |
| FR-I18N-04 [H1] | All UI reviewed by native speakers; glossary maintained | Review sign-off recorded; plural/format checks pass. |

### 9.10 Offline, sync, and freshness

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-OFF-01 [H0] | Last state snapshot, site, zones, water tests, and trial summary cached locally | Airplane mode after a successful load still shows data with “Offline — last updated X ago”. |
| FR-OFF-02 [H0] | Actuation controls disabled while offline or stale; explanation visible | No command can be queued for later delivery. Tapping a disabled control explains why. |
| FR-OFF-03 [H0] | Realtime channel reconnect with resubscribe and full refresh on resume | Kill network 30 s, restore: state and alerts refresh within 5 s without app restart. |
| FR-OFF-04 [H1] | Outbox for non-actuation writes (notes, observations, water tests) with idempotency | Queued records sync once on reconnect; conflicts surfaced, not overwritten. |

### 9.11 Setup, calibration, maintenance

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-SETUP-01 [H0] | Read-only “Device info” in More: device ID, firmware, hardware rev, config version, last seen, signal strength | Values from `devices` and state snapshot. |
| FR-SETUP-02 [H1] | BLE provisioning wizard + QR claim | QR has device ID and one-time claim code; BLE writes Wi-Fi creds and short-lived site token; device appears online; claim code expires and cannot be reused. |
| FR-SETUP-03 [H1] | Calibration wizards (soil, tank temp offset, flow rate, float test) | On-device prompts and verification; saved with actor/time. |
| FR-SETUP-04 [H1] | Maintenance checklists and logs | Tasks due/overdue; completed logs stored; optional photo. |
| FR-SETUP-05 [H1] | Demo mode toggle + guided demo scenarios | Separate demo tenant/site; no commands forwarded to live devices; Demo ribbon always visible. |

### 9.12 Reports, fleet, billing (H2)

| ID | Requirement | Summary |
|---|---|---|
| FR-RPT-01 [H2] | Scheduled weekly PDF/CSV report per site | Water tests, runtime, alerts, trial summary, device health. |
| FR-FLEET-01 [H2] | Org fleet dashboard | Site/device health, firmware drift, alert SLA, bulk actions respecting RBAC. |
| FR-OTA-01 [H1/H2] | Firmware rollout management | Signed manifest, staged cohorts, rollback, audit; H1 only manual/assisted. |
| FR-BILL-01 [H2] | Subscriptions and invoices | Google Play Billing for consumer plans; B2B invoices/UPI; entitlements enforced server-side. |

---

## 10. Information architecture and navigation

### 10.1 Bottom navigation (5 destinations)

| Tab | Purpose | H0 |
|---|---|---|
| **Home** | Status, alerts, loop overview, quick actions | Yes |
| **Zones** | Soil, pump, IR, manual watering per zone | Yes |
| **Water** | Rain tank, fish tank, sump, return pump, aerator, water tests | Yes |
| **Insights** | A/B trial, (later) trends, reports | Yes — trial only |
| **More** | Device info, automations read-only, language, alerts settings, help, sign-out | Yes — subset |

A global **Log water test** action appears on Water and as a quick action on Home. Alert banners deep-link to alert detail. The tab bar is hidden on onboarding/sign-in; it remains visible on detail pushes except full-screen run sheets.

### 10.2 Sitemap

```mermaid
flowchart TD
    A[Launch] --> B{Session?}
    B -- no --> C[Sign in]
    C --> D[Home / Dashboard]
    B -- yes --> D
    D --> E[Alerts list]
    D --> F[Alert detail]
    D --> G[Zones list]
    G --> H[Zone detail]
    H --> I[Manual run sheet]
    D --> J[Water]
    J --> K[Log water test]
    J --> L[Water test detail]
    J --> M[Aquaponics help]
    D --> N[Insights / Trial]
    N --> O[Trial detail]
    D --> P[More]
    P --> Q[Device info]
    P --> R[Automations - read only H0]
    P --> S[Language]
    P --> T[Help & safety]
    P --> U[Sign out]
```

---

## 11. System architecture

### 11.1 Components

| Component | Responsibility | H0 implementation |
|---|---|---|
| **Flutter app** | Presentation, local cache, auth session, realtime subscriptions, command intent | Android debug APK / emulator |
| **Supabase Auth** | Email/password identity, JWT | Free tier |
| **Postgres + RLS** | System of record: sites, devices, state snapshots, alerts, commands, water tests, trials, runtime counters | Free tier |
| **Postgres RPCs** | `request_command`, `ack_alert`, `log_water_test`, `get_trial_summary` | SQL migrations |
| **Supabase Realtime** | Postgres changes → app (state, alerts, commands, daily runtime) | Free tier |
| **Managed MQTT broker** | Device transport with TLS, per-device credentials/ACL, retained state/status/config, LWT | Free tier (e.g., EMQX Serverless or HiveMQ Cloud; verify quotas) |
| **Bridge worker** | MQTT ↔ Postgres: ingest state/events, reconcile alerts, dispatch commands, sync config, aggregate daily runtime, offline sweeper | Python worker on free host; laptop fallback with outbound-only access |
| **Device simulator** | Reference implementation of the MQTT contract; scenario injection; no hardware needed | Python CLI |
| **ESP32 Rev B firmware** | Sensors, safety interlocks, local automation, MQTT, config/counters | MicroPython; code complete + logic tests in H0; physical HITL separate |

### 11.2 Why this stack

- **Managed auth/Postgres/Realtime** removes the need for agents to build and operate a custom API server in 24 hours while preserving a clean path to scale.
- **MQTT** is the right fit for constrained devices, intermittent links, retained state, and last-will offline detection.
- **A small bridge worker** is unavoidable for command dispatch, alert reconciliation, and telemetry aggregation; keeping it separate from Supabase Edge Functions avoids long-lived connection problems.
- **Direct PostgREST/RPC + RLS** from Flutter minimizes custom code while enforcing tenant isolation in the database.
- **No phone→MQTT connection** keeps broker credentials off devices and makes RBAC/audit enforceable.
- **Python for worker/firmware** reduces the number of languages agents must context-switch between; Flutter remains Dart.

### 11.3 Data-flow rules

1. **Device → cloud:** device publishes `state` snapshots and `events`; worker validates schema, deduplicates by `device_id + seq`, writes `device_state_latest`, `actuator_daily`, `actuator_events`, and reconciles alerts (the `sensor_readings` time-series table is H1+, not H0). Worker uses the service role; the app never does.
2. **Cloud → device:** app calls RPC `request_command`; RPC checks role, device online, target, and limits, then inserts `pending`; worker publishes to MQTT with a 30 s expiry; worker updates command status from `ack`.
3. **Config:** desired config lives in `device_configs` with monotonic `config_version`; worker publishes retained `config`; device applies, validates, and acks with hash + version; state reports applied version.
4. **App reads:** initial load from PostgREST/cached Drift; live updates via Realtime; fallback refresh on resume and every 15 s while foregrounded if realtime is disconnected.
5. **Freshness:** every screen that shows device data shows a short last-updated label; stale/offline state overrides optimistic UI.

---

## 12. Mobile technical architecture

### 12.1 Flutter project structure

```text
app/
  lib/
    main.dart
    app/
      app.dart
      router.dart
      theme/
        app_theme.dart
        tokens.dart            # generated from design/tokens.json
      l10n/
        app_en.arb
        app_hi.arb
        app_te.arb
    core/
      config/env.dart
      supabase/supabase_client.dart
      network/error_mapper.dart
      cache/database.dart      # Drift
      realtime/site_realtime.dart
      models/                  # shared domain models (freezed/json)
      widgets/                 # design-system primitives
      utils/                   # result, clock, formatters
    features/
      auth/
      site/
      dashboard/
      zones/
      water/
      trial/
      alerts/
      device/
      settings/
    l10n/ (generated)
  test/
  integration_test/
```

**Rules:** feature-first; `core/widgets` holds only generic design-system primitives; feature widgets stay inside their feature; no feature imports another feature's internals (go through `core` or domain services). Shared contracts live in doc 05, not copied into ad-hoc strings.

### 12.2 Packages (reference choices; pin exact versions at implementation)

| Need | Package | Notes |
|---|---|---|
| State management | `flutter_riverpod` (Notifier/AsyncNotifier) | No code generation required if it slows agents; use simple providers. |
| Routing | `go_router` | Deep links for `/alerts/:id`, `/zones/:n`, `/water`, `/trial`. |
| Backend SDK | `supabase_flutter` | Auth, PostgREST, RPC, Realtime. |
| Local cache | `drift` + `sqlite3_flutter_libs` | Tables mirroring site, zones, state snapshot, alerts, water tests, trial summary. |
| Models | `freezed` + `json_serializable` or hand-written immutable classes | Prefer hand-written if codegen blocks agents in 24 h; validate with tests. |
| Charts | `fl_chart` | Only sparkline/bar charts needed for H0. |
| Formatting | `intl` | en_IN, hi_IN, te_IN; numbers, dates, litres. |
| Secure storage | `flutter_secure_storage` | Supabase session tokens; never SharedPreferences. |
| Connectivity | `connectivity_plus` | UI hint only; never the sole source of online truth. |
| Notifications | `firebase_messaging` + `flutter_local_notifications` | H1; not H0. |
| BLE provisioning | `flutter_blue_plus` + `mobile_scanner` | H1; not H0. |
| Crash/analytics | `sentry_flutter` (or equivalent) | H1; optional H0 if credentials/time permit. |
| Localization | `flutter_localizations` + `intl` ARB workflow | H0 core strings in en/hi/te. |
| Fonts | Bundled `Manrope`, `Inter`, `Noto Sans Devanagari`, `Noto Sans Telugu` | Assets in `app/assets/fonts`. |

### 12.3 State and data flow

- Each feature exposes an `AsyncNotifier`/`Notifier` that reads from repository classes.
- Repositories read first from Drift cache, then trigger a network refresh; realtime events update both Supabase-backed cache and UI state.
- **No optimistic actuator “on” state.** Commands have explicit states: `sending` (local only, milliseconds) → `pending` (server row) → `accepted` (device ack) → `running` from authoritative device state → `completed`/`rejected`/`failed`/`expired`. The displayed pump state comes from device state, never from a tap.
- Commands are created only on tap + confirmation; no offline queue. An `Idempotency-Key`/client-generated UUID is passed to the RPC; duplicate tap is blocked by a per-zone in-flight flag.
- The dashboard builds one derived view model from cached state + site + active alerts; the widget tree renders states, not raw JSON maps.
- On realtime disconnect: show a subtle “Reconnecting…” chip; retry with backoff 1, 2, 4, 8, 15 s; on reconnect do a full refresh. On app resume, refresh site state, alerts, commands, and trial summary.

### 12.4 Local cache (Drift) — H0 tables

| Table | Contents | Notes |
|---|---|---|
| `cache_site` | site row, role, `is_demo`, fetched_at | One active site in H0 |
| `cache_state` | latest state snapshot JSON + received_at | Keyed by device_id |
| `cache_zones` | derived zone view: moisture, state, blocked_by, runtime today, flow_lpm | Derived, rebuilt from state/config |
| `cache_alerts` | alert list (open/ack/recent resolved) | Upsert from realtime + refresh |
| `cache_water_tests` | last 50 tests | Read-only cache; write via RPC when online |
| `cache_trial_summary` | trial summary JSON + fetched_at | Rebuild on realtime daily runtime changes |
| `cache_meta` | last full refresh, locale, source mode | Used for stale labels |

H0 does **not** queue water tests created offline; the form disables save with a clear message when offline. H1 adds an outbox.

### 12.5 Real-time and refresh strategy

| Channel | Mechanism | H0 tables/events |
|---|---|---|
| `site:{site_id}` | Supabase Realtime Postgres changes | `device_state_latest`, `alerts`, `commands`, `actuator_daily` |
| Fallback | Foreground polling every 15 s if realtime disconnected | Same data via PostgREST |
| Resume | Full refresh on app resume | Site, state, alerts, water tests, trial summary, device |

RLS applies to Realtime: a client must only receive changes for sites it belongs to. Realtime authorization must be tested, not assumed.

### 12.6 Error handling and edge cases

- Map every API/RPC/device error code to a localized title, body, and next action. Unknown codes fall back to a generic message with a support code, never a raw stack trace.
- Network errors: keep cached data visible; mark stale; retry button; no blocking full-screen spinner after first load.
- Command timeout: if no ack within 10 s (H0), UI moves to “Timed out — check device” but still displays authoritative state; command row expires at backend TTL 30 s. Never retry automatically.
- Device offline: disable all actuation; show last update; low-water/other open alerts remain visible with context.
- Config/state mismatch: show “Settings syncing” or “Out of sync” chip; never show desired values as if applied.
- Missing sensor fields: render “Unavailable” and suppress derived claims (e.g., no “Soil OK” from invalid sensor).
- Unexpected app restart during a command: command state reloads from server; no local-only “Running” state survives.

### 12.7 Background behaviour, permissions, and device support

- H0: no background execution beyond normal Android lifecycle; realtime subscriptions are cancelled on sign-out; no location permission required; internet permission only.
- H1 permissions: notifications (Android 13+ runtime), camera (QR scan, photos, with rationale), BLE scan/connect (Android 12+; fine location only for older Android BLE scanning), photos (system picker). None are requested at first launch; each is requested in context.
- Minimum Android 8.0 (API 26); target current Play requirement at build time. Test on a 360×800 dp, 3 GB RAM device/emulator; iOS 16+ later.
- App size budget: H0 debug APK only; release target ≤ 35 MB Android arm64 (fonts included), excluding debug symbols.

---

## 13. Multi-tenancy, roles, security, and privacy

### 13.1 Tenancy model (target)

```text
orgs 1 ──< org_members >── 1 auth.users
orgs 1 ──< sites 1 ──< site_members >── 1 auth.users
sites 1 ──< devices 1 ──< device_state_latest / alerts / commands / water_tests / trials ...
```

- Every site-scoped row is reachable only through `site_members` (or org-level role, H2).
- RLS is enabled on every table in exposed schemas. Default deny. Helper functions are `security definer` with fixed `search_path` to avoid recursive policies.
- The worker uses the service-role key or a dedicated Postgres role and is the only writer for device-originated tables. The Supabase service-role key never ships to the app or firmware.
- Tenant isolation tests create two orgs, two sites, two users, and attempt every table/RPC as the wrong user; all must fail.

### 13.2 Roles and permissions (H0 effective matrix)

| Action | Owner | Operator | Viewer (H1) |
|---|---|---|---|
| View site, state, alerts, water tests, trial | Yes | Yes | Yes |
| Acknowledge alerts | Yes | Yes | No |
| Run/stop irrigation or mist, set mode | Yes | Yes | No |
| Log/edit water tests | Yes | Yes | No |
| Create/edit trials & observations (H1) | Yes | Yes | No |
| Edit automation config (H1) | Yes | Yes | No |
| Enter/exit maintenance, pause aeration/return (H1) | Yes | Yes | No |
| Manage members | Yes | No | No |
| Claim/remove device, OTA | Yes | No | No |
| Billing (H2) | Org owner | No | No |

### 13.3 Security controls

| Area | Control |
|---|---|
| Transport | TLS 1.2+ for all endpoints; MQTT over TLS 8883; certificate validation on ESP32 (store broker CA; SNTP time required for validity). |
| App auth | Supabase JWT; tokens in secure storage; refresh handling; sign-out clears tokens and cache. |
| Broker auth | Unique username/password per device; bridge credentials separate; ACLs restrict device to its own topic prefix; no wildcard subscriptions for devices. |
| Command path | App never publishes MQTT; RPC validates role/site/device/limits; worker only publishes backend-created commands; device additionally checks expiry, TTL, mode, interlocks, and idempotency. |
| Secrets | No secrets in source, ARB, logs, or analytics. `.env` for local dev; worker host secrets in environment. Demo credentials are demo-only and rotated before any real pilot. |
| Device claim (H1) | One-time claim code hashed server-side, short expiry, bound to org/site on first use; BLE provisioning token short-lived and site-scoped. |
| Input validation | Zod/Pydantic/SQL checks on worker; Postgres constraints; Flutter form validation; device config bounds check. Defense in depth, not one layer. |
| Privacy | Collect only account email/name, site name, device telemetry, water tests, trial notes/photos. No contacts, location tracking, SMS, or call logs. |
| Logging | No passwords/tokens/Wi-Fi credentials in logs. Device logs contain IDs and reason codes, never credentials. |
| Rate limiting (H2) | RPC limits per user/device; alert notification throttles; broker connection limits. H0 relies on role checks + expiry. |

### 13.4 India privacy and store readiness (H2 launch gate)

- **DPDP Act 2023 readiness:** clear notice at collection, purpose limitation, consent for optional photos/notes, data principal rights (access, correction, erasure), retention schedule, breach handling, grievance contact. Take local counsel before launch; this plan is not legal advice.
- **Google Play:** Data Safety form, privacy policy URL, account deletion path (in-app and web), permission declarations (camera, BLE, notifications), foreground service justification if any, target API compliance, ads declaration (none).
- **Data residency/region:** choose Supabase/broker region closest to India (e.g., Mumbai/Singapore where available) and document cross-border transfers; verify provider options at build time.
- **Children:** not directed at children.
- **Accessibility/store listing:** localized store listing for en-IN, hi-IN, te-IN; screenshots in all three; no unverifiable water-saving claims.

### 13.5 Data retention (target)

| Data | H0 | H2 target |
|---|---|---|
| Latest state snapshot | Kept | Kept |
| Raw state/telemetry | Not persisted historically in H0 (latest only; optional 7-day sample if cheap) | 90 days raw, then 15-min aggregates 24 months |
| Actuator events | Kept | 24 months |
| Daily runtime counters | Kept | 36 months |
| Alerts | Kept | 24 months resolved |
| Water tests / trials | Kept | Until user deletes site; export available |
| Audit logs | Not H0 | 36 months |
| Device logs/events | Last 200 ring buffer on device | Uploaded error logs 30 days |

---

## 14. Non-functional requirements

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-PERF-01 | Cold start to interactive (cached session) | ≤ 3 s p75 on mid-range Android / emulator |
| NFR-PERF-02 | Cached dashboard first paint | ≤ 1 s after app frame available |
| NFR-PERF-03 | Realtime state freshness | ≤ 3 s p95 from simulator publish to UI |
| NFR-PERF-04 | RPC command creation | ≤ 500 ms p95; UI shows pending immediately |
| NFR-PERF-05 | API reads | ≤ 500 ms p95 on 4G; dashboard aggregates ≤ 3 queries |
| NFR-REL-01 | Realtime reconnect | Restores within 5 s after network returns; full refresh on resume |
| NFR-REL-02 | Crash-free sessions (H1) | ≥ 99.5% |
| NFR-SEC-01 | Tenant isolation | 100% RLS tests pass on every migration |
| NFR-SEC-02 | Device ACL | Device cannot publish to another device prefix or subscribe to another device's `cmd`; tested with mosquitto clients |
| NFR-SEC-03 | Commands expire | No command executes after `expires_at`; tested at device/simulator boundary |
| NFR-A11Y-01 | Accessibility | WCAG 2.2 AA for contrast, labels, focus order; 44 dp targets; text scale 200% on core screens; no colour-only meaning |
| NFR-I18N-01 | Localization | No hard-coded user-facing strings in H0 features; all three locales complete for H0 keys; 1.3× text expansion handled |
| NFR-OBS-01 | Observability (H1) | Crash reports, RPC error rates, worker lag, MQTT reconnect count, alert delivery latency dashboards |
| NFR-MAINT-01 | Code quality | `flutter analyze` zero errors; formatter clean; tests green before handoff |
| NFR-COMP-01 | Accessibility/device compatibility | Works on Android 8+ API 26; no iOS in H0; tablet layout H1 |
| NFR-COST-01 | H0 cloud cost | ₹0 on free tiers; no paid add-ons enabled |

---

## 15. Observability and analytics

### 15.1 H0 (minimal, privacy-safe)

- Structured backend logs with request/command IDs (no secrets, no message bodies with credentials).
- Worker metrics written to logs: MQTT connected/disconnected count, messages ingested, validation failures, commands sent/acked/rejected/expired, alert open/resolve counts, sweeper run result.
- App debug logs gated to debug builds; no PII.
- Contract tests and E2E logs are the evidence for H0 acceptance.

### 15.2 H1/H2 product analytics

Track only what improves the product, with no sensitive content:

- `app_open`, `sign_in_success`, `dashboard_viewed`, `zone_run_requested`, `zone_run_completed/rejected`, `alert_opened`, `alert_acknowledged`, `water_test_logged`, `trial_viewed`, `observation_added`, `language_changed`, `offline_banner_shown`, `realtime_reconnected`.
- Never send water-test notes, photos, email addresses, or exact device credentials to analytics.
- Operational dashboards: state freshness p95, command success rate by reason, alert open→ack latency, worker restart count, free-tier quota usage.

---

## 16. Testing strategy summary

| Level | H0 scope | Evidence |
|---|---|---|
| **SQL/RLS tests** | Two-tenant isolation across every exposed table/RPC; role checks; RPC validation | `supabase/tests/*.sql` or pytest against local/remote DB; output logged |
| **Worker contract tests** | Ingest golden state snapshots; command publishing; ack handling; expiry; alert open/resolve; runtime aggregation | `pytest services/worker/tests` |
| **Simulator E2E** | Simulator + worker + broker + DB: connect, state visible, run command, low-water block, water test, trial math, offline | Script/CI job; log transcript |
| **Firmware logic tests** | Pure logic modules on CPython: thresholds, hysteresis, cooldown, low-water, sump, aerator pause, command expiry/idempotency, config validation | `pytest firmware/tests`; HITL checklist flagged pending |
| **Flutter unit/widget tests** | Models/parsers, command state machine, zone card states, localized strings, blocked actions, trial math display | `flutter test` |
| **Flutter E2E** | Eight-step H0 journey with seeded backend/simulator | `integration_test` on emulator (or manual script with screenshots if integration_test infrastructure fails) |
| **Accessibility & localization review** | Contrast check, text scale 200%, 360 dp screenshots in en/hi/te | Checklist + screenshots in handoff |
| **Security checks** | No secrets in repo/app; MQTT ACL negative tests; direct RPC as viewer/other tenant fails | Command outputs in handoff |
| **Physical HITL** | Wiring, power, calibration, float/E-stop/aerator fail-safe tests | Human-signed checklist in doc 04 BP-09; not agent-verifiable |

Full test matrix is in doc 07 §3.

---

## 17. Roadmap summary

| Horizon | Duration | Focus | Exit gate |
|---|---|---|---|
| **H0** | 24 hours | Vertical slice described in §8; simulator-driven demo; firmware logic + source; free tiers | Eight-step journey passes; APK + runbook + handoffs; no unresolved P0 bugs |
| **H1** | 2–4 calendar weeks after H0 with 2–4 agents + human | Physical rig commissioning; BLE provisioning; config editor; maintenance mode; edge trial schedules; FCM push; calibration wizards; CSV export; pilot on 3–5 sites; account deletion/privacy basics | 5 sites running 7 consecutive days; zero tenant leaks; interlocks verified physically; crash-free ≥99.5% |
| **H2** | 8–16 weeks | Commercial multi-farm fleet, billing, OTA staged rollout, audit/export, custom roles, DPDP/store compliance, support/SLAs, scale hardening | Store launch gate; security review; paid pilot with an FPO; backup/DR tested |

Detailed roadmaps, costs, risks, and the commercial scale architecture are in doc 07.

---

## 18. Risks, assumptions, and open decisions

| Risk / assumption | Impact | Mitigation / owner |
|---|---|---|
| 24 hours is not enough for a commercial platform | Scope explosion; demo fails | H0 is explicitly limited to §8; commercial items gated; agents follow doc 06 ownership and timeboxes. Owner must not add features during H0. |
| Cloud/broker credentials not ready at Hour 0 | Integration blocked | Human prerequisite checklist; fallback to local worker only; if no broker/DB at all, demo falls back to visible Demo/seed mode and H0 gate is marked not met, not faked. |
| Free-tier worker sleeps/cold starts or broker limits | Missed realtime steps | Verify availability; keep worker on a host with background workers; laptop fallback with outbound connection; simulator runs locally so network dependency is only broker/DB. |
| Physical hardware not wired/tested | Demo on simulator only | Simulator is first-class; firmware HITL checklist is separate; never show simulator as live hardware. |
| Relay logic polarity differs from assumed active-high | Pumps inverted or stuck on | Verify at bench before connecting loads; config flag; blueprint specifies active-high 3.3 V-compatible board; HITL test TP-04. |
| Rain float wired “open = OK” | Dry-run risk | Blueprint mandates fail-safe orientation: switch closed when water OK; open/broken = LOW_WATER. HITL test lifts float. |
| E-stop does not cut mist supply | Mist continues in emergency | E-stop must switch the mist branch too; if mist voltage differs from 12 V, use extra contact block/contactor. Verify TP-07. |
| No RTC; Wi-Fi/NTP unavailable | Fixed-time trial arm cannot run | H0 trial is seeded/simulator; H1 requires `clock_synced` for schedules and flags gaps; optional RTC later. |
| Runtime × flow estimate mistaken for measured water | False claims | Permanent “Estimated” label; method note; flow calibration; optional flow sensor later; no yield claims from a 7-day demo trial. |
| Hindi/Telugu copy poor or overflowing | Trust and usability damage | Agent draft allowed for H0, labelled “needs native review”; bundle fonts; screenshot tests at 360 dp; native review before pilot/public. |
| RLS/Realtime misconfiguration leaks sites | Severe commercial/legal harm | Default-deny RLS, helper functions, two-tenant negative tests on every table/RPC, no service key in app. |
| Scope creep during the 24 hours | Nothing finishes | Change control in doc 06: new requests go to H1 backlog unless they block an H0 gate. |
| Demo data mixed with live data | Trust damage | `is_demo` at site level, separate sites, persistent ribbon, separate seed; no mixing. |

### Open decisions requiring the human owner

| ID | Decision | Needed by | Default if silent |
|---|---|---|---|
| OD-01 | Exact Supabase project, MQTT provider, and worker host accounts/credentials | H0 Hour 0 | Use whatever free provider is available; document in handoff |
| OD-02 | Demo account email/password | H0 Hour 1 | Agents create seed via migration; human rotates before sharing |
| OD-03 | 5th pump for aquaponics return | H1 physical build | Allocate a fifth pump; do not repurpose a zone |
| OD-04 | Mist-maker voltage/current and e-stop contact arrangement | H1 physical build | Assume 12 V mist module switched on pump bus; verify before power |
| OD-05 | Default water-quality thresholds per species | H1 pilot | Use generic editable defaults (pH 6.5–8.5, NH₃ ≤0.25, NO₂⁻ ≤0.25 ppm); display “guidance only” |
| OD-06 | Live-fish timeline | Before any live stocking | Remain model-fish only until doc 03 §14.1 checklist met |
| OD-07 | Native reviewer names for Hindi and Telugu | H1 before pilot | Ship H0 with “needs native review” label; do not market translations as reviewed |
| OD-08 | Final Android application ID and brand assets | H1 before first APK shared outside team | `com.farmloop.app`; placeholder icon from design doc |

---

## 19. Definition of done for the mobile app (commercial target, cumulative)

- **Safety:** every actuator control is gated by role, online status, command expiry, idempotency, and edge interlocks; no unsafe command can bypass the device.
- **Truth:** stale, invalid, estimated, simulated, and offline states are visibly distinct; no fabricated or inferred numbers.
- **Tenancy:** every exposed table/RPC has tested RLS; service credentials exist only server-side.
- **Localization:** all user-facing strings externalized; en/hi/te complete and reviewed for release; fonts render; layouts survive text expansion.
- **Accessibility:** WCAG 2.2 AA checks pass on core journeys; screen reader labels exist on icons/status chips; no colour-only meaning.
- **Reliability:** realtime reconnect, offline cache, command timeout, and server error paths are implemented and tested.
- **Operability:** structured logs, metrics/dashboards, alerting on worker/broker failure, backup/restore tested (H2).
- **Compliance:** privacy policy, data safety, account deletion, DPDP notice, and consent records ready for store submission (H2).
- **Commercial:** billing/entitlements, fleet management, audit exports, and support runbooks delivered (H2).
- **Documentation:** runbook, environment configuration, seeded demo, and known limitations kept current in the repo.
