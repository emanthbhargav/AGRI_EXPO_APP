# 07 — Commercial Roadmap, Test Strategy, Budget, and Risk

**Purpose:** explain how the 24-hour H0 slice becomes a commercial multi-farm product, how it will be tested at every horizon, what it costs, and what can go wrong.
**Status:** planning baseline. All prices and free-tier limits are indicative and must be re-verified at purchase/build time. Nothing here is a public price commitment or legal advice.
**Companions:** doc 01 (product/requirements), doc 02 (UX), doc 03/04 (robotics), doc 05 (frozen H0 contract), doc 06 (H0 execution).

---

## 1. From H0 to commercial: the honest baseline

| Area | What H0 delivers | What is real and reusable | What is missing for commercial |
|---|---|---|---|
| **Contracts** | Frozen `schema 1` MQTT topics, state/event/ack/config payloads, command types, reason codes, alert catalog | All of it; simulator, worker, firmware and app share the same contract | Additive H1 fields (trial schedules, trends, push events); versioning discipline in doc 05 §1 |
| **Data model** | Postgres schema with orgs → sites → devices, commands, alerts, water tests, flow calibrations, trials, daily runtime, actuator events, RLS and RPCs | Tenancy, RLS helpers, RPC patterns, alert dedupe keys | Org/site admin UI, member management, org-level roles, audit tables, time-series storage, subscriptions, push tokens, maintenance tables |
| **Backend** | Single Python worker on free host; polling dispatchers/sweepers | Worker module boundaries and algorithms | Sharding/high availability, outbox instead of polling, metrics/alerting, dead-letter queue, backpressure, staged rollouts |
| **Mobile** | H0 screens, three languages, offline read cache, realtime, manual zone run, water test, seeded trial | Flutter architecture, design system, tokens, ARB workflow, cache pattern | Sign-up/reset, BLE provisioning, config editor, maintenance flows, trial wizard/observations, push, calibration wizards, CSV export, trends, iOS, tablet, store compliance |
| **Firmware** | Rev B logic modules with CPython tests + MicroPython source; simulator proves protocol | Pin map, safety rules, state machines, payload builders, config validation | Physical HITL sign-off, Wi-Fi/BLE provisioning, field calibration, reconnect tuning, signed OTA, long-duration soak, live-stock safeguards |
| **Hardware** | Rev B blueprint set, BOM gaps, commissioning tests | Design intent and test plan | Built, fused, measured rig; enclosure; model plumbing; spare parts; pilot kits |
| **Commercial** | Demo story and pricing hypotheses | Problem framing, personas, trial methodology | Billing/entitlements, invoices, FPO contracts, support/SLA, DPDP/Play compliance, unit-economics validation |

**Rule:** nothing in H0 is a throwaway prototype. But H0 is also **not** a pilot-ready product until H1 gates in §2.2 pass.

---

## 2. Roadmap H1 and H2

### 2.1 H1 — pilot-ready (weeks 1–4 after H0)

**Goal:** 3–5 friendly sites (or 5–10 sites maximum) run the physical rig or a supervised simulator for 7 consecutive days without a safety failure, tenant leak, or unrecoverable device state.

| Workstream | H1 deliverables | Exit criteria |
|---|---|---|
| **W1 — Physical rig & commissioning** | Build Rev B; complete BP-09 TP-01..TP-13; record measured currents, pump flow, mist voltage, DS18B20 offset; enclosure and model plumbing; photo log | Human-signed HITL checklist; 24 h soak with Wi-Fi/broker/power interruptions; no stuck outputs |
| **W2 — Provisioning & device lifecycle** | QR claim code (hashed, one-time, site-bound); BLE GATT provisioning with Wi-Fi + short-lived site token; fallback USB serial provisioning script; device rename/remove; `device_claim_codes` table/RPCs | Unbox → claim → online in ≤10 min by a non-developer; claim code cannot be reused; wrong-site claim fails |
| **W3 — Automation & maintenance** | Config editor with validation, preview/diff, optimistic concurrency, `update_device_config`; AUTO/MANUAL/MAINTENANCE UI; bounded aerator/return pauses (model mode only); calibration wizards (soil dry/wet, tank offset, float test, flow rate) | Stale config returns `FL:CONFLICT`; rejected config leaves old config active; pause auto-resumes at expiry, mode exit, reboot; live mode blocks pause |
| **W4 — Trials on the edge** | Trial wizard (two adjacent zones, equal crop/media, dates, fixed schedule vs sensor thresholds, mandatory flow calibration); edge executes fixed arm only when `clock_synced=true`; flags schedule gaps when unsynced; trial observations; CSV export | Completed 14-day model trial with no missing-day ambiguity; exported CSV reproduces trial summary within rounding; clock-unsynced gaps explicitly flagged, never back-filled |
| **W5 — Alerts & notifications** | FCM push for critical/warning with deep links, per-category preferences, quiet hours (critical bypass); device-offline and water-test-due reminders; alert SLA timestamps | Push arrives ≤30 s p95 with app backgrounded; token removed on sign-out; preferences respected; safety alerts never paywalled |
| **W6 — Auth, members & account** | Sign-up, password reset, member invite/remove, role management UI (viewer read-only), account deletion request path, privacy notice, basic support contact | Viewer cannot call write RPCs directly; removed member loses access immediately; account deletion verified end-to-end |
| **W7 — Observability & operations** | Structured logs with request/command IDs, uptime/health checks, worker restart alerting, dashboards for freshness/command success/alert latency/quota, error reporting in app, backup/restore runbook | On-call can detect worker/broker outage within 2 min; restore test passes in a staging project |
| **W8 — Pilot readiness** | Native Hindi/Telugu review of all strings; 360 dp + 200% text screenshots; closed testing track; feedback loop; pilot onboarding guide (EN/HI/TE); spare-parts kit | 5 sites onboarded; pilot metric dashboard live; known-issues list accepted by owner |

**H1 entry gate:** H0 G6 met, HITL checklist signed (or every unsigned item explicitly deferred with pilot scope restricted to simulator-only), no open P0, native reviewer named.
**H1 exit gate:** 5 sites running 7 consecutive days; zero tenant leaks; interlocks physically verified; crash-free ≥99.5%; all pilot sites can complete the core journey unaided; incident/feedback log reviewed.

**H1 explicit non-goals:** live fish, billing, fleet UI, OTA, iOS, multi-language beyond EN/HI/TE, custom roles, PDF reports, AI recommendations.

### 2.2 H2 — commercial multi-farm (weeks 5–16, phased)

| Phase | Weeks | Focus | Exit gate |
|---|---|---|---|
| **H2-A — Multi-farm operations** | 5–8 | Org/site/member admin UI; org-level roles and FPO hierarchy; fleet dashboard (site/device health, urgency sort, offline list, firmware drift); custom roles; audit log; org-wide alert policies | Two-org/three-site tests; org owner can manage sites without seeing another org; fleet dashboard queries ≤2 s p95 for 100 sites |
| **H2-B — Trial & reporting depth** | 6–10 | Multi-trial comparison, observations with compressed photos, CSV/PDF reports, FPO-branded report packs, scheduled weekly reports, agronomy templates, 24-month history | Report matches DB totals; scheduled report delivery works; no unsupported yield claims in templates |
| **H2-C — Firmware lifecycle & scale** | 7–12 | Signed OTA manifest, staged cohorts, rollback, firmware release table; broker/worker scaling; time-series storage/retention; regional deployment (India); rate limits; backup/DR | Canary 5 devices → 100% rollout; rollback ≤15 min; 100-device load test passes; DR restore tested within RTO/RPO |
| **H2-D — Commercial & compliance** | 8–16 | Google Play Billing (consumer) and B2B invoices/UPI; entitlements enforced server-side; DPDP notice/consent/records, data export/deletion; Play Data Safety and privacy policy; support/SLA tiers; iOS 16+ build before public launch | Store launch gate; external security review; paid FPO pilot; crash-free ≥99.7%; support runbook and escalation tested |
| **H2-E — Live-stock readiness (only if pursued)** | after H2-C, separate gate | Aerator actual-flow/current feedback, return-pump feedback, backup power, redesigned live-safe E-stop (keep return + aerator powered), alarm escalation with SMS/WhatsApp, local advisor sign-off | Doc 03 §14.1 checklist fully signed and verified; NOT part of standard H2 launch |

### 2.3 Scale architecture (what changes at volume, and when)

H0 runs everything on free tiers with one worker and one site. The architecture remains valid as volume grows if these seams are respected:

| Stage | Trigger (verify limits) | Architecture change |
|---|---|---|
| **S0 — Demo/H0** | 1 site, 1 device | Supabase free + free MQTT broker + single worker + laptop/free host; polling + LISTEN/NOTIFY optional |
| **S1 — Pilot** | 5–25 devices; egress approaching free tier | Upgrade Supabase and broker to paid entry tiers or keep free with lower state publish rate; deploy worker on small always-on host (container); turn on metrics, log retention, backups |
| **S2 — Early commercial** | 100–1,000 devices; 10–100 GB/month egress | Broker cluster/region (India/Singapore); worker horizontal scale with device-keyed sharding; sweepers use leader election/lease; command dispatch via outbox table + `LISTEN/NOTIFY` (keep 1 s polling as safety net); separate hot state table from raw time-series (partitioned Postgres/partner store); object storage + CDN for photos/reports; cache dashboard aggregates; per-device rate limits |
| **S3 — FPO fleet** | 1,000–10,000+ devices | Dedicated broker/EMQX cluster or cloud IoT endpoint; streaming ingest (Kafka/Kinesis/PubSub equivalent) if state volume demands; read replicas; regional data residency; feature-based worker autoscaling; 24×7 monitoring/on-call; staged firmware rollout cohorts; RTO/RPO tested |

**Non-negotiable invariants while scaling:**
- App never connects to MQTT; `request_command` remains the only actuation entry point and role/online/TTL checks stay server-side.
- RLS and default-deny remain on every exposed table; service-role access stays worker-only.
- Edge remains the safety authority; cloud outage never stops local automation or aeration fail-safe.
- Demo and live sites are separated by `is_demo` and never share commands or devices.
- Contracts version additively; breaking changes run in parallel on `/v2/` topics or schema 2.

**Telemetry volume sanity check (planning math):** one state snapshot (~1.5–2.5 KB JSON) every 5 s ≈ 17,280 messages/day ≈ 30–45 MB/day ≈ 0.9–1.4 GB/month before protocol overhead. For a 100-device fleet, that is ~90–140 GB/month ingress and comparable or larger egress to apps if raw states are streamed. H1/H2 must therefore (a) reduce cloud state publish rate or send deltas, (b) avoid persisting raw states beyond latest (H0) or short retention (H2), and (c) set broker/storage budgets. Verify free-tier message/egress limits before the demo and pilot.

### 2.4 Commercial model and unit economics

Detailed packaging is in doc 01 §5. For planning, treat these as **validation hypotheses**, not prices:

| Plan | Target | Hypothesis | Notes |
|---|---|---|---|
| **Free** | Individual farmer | ₹0 | 1 site, 1 device, core dashboard/control, **all safety alerts**, 30-day history; acquisition and trust |
| **Pro** | Progressive farmer / small farm | ₹199–₹399/month or ₹1,999–₹3,999/year (test) | 3 sites, 5 devices, trials, 24-month history, exports, calibration wizards, reminders |
| **FPO** | FPO/cooperative/agri-input partner | Per-site or per-acre annual contract (quote-based) | Fleet dashboard, roles, bulk onboarding, branded reports, priority support, audit export |
| **Hardware Kit** | All | Cost-plus margin once full BOM is measured | Sold separately; not via Play Billing in H1; EMI options later |

**Cost-to-serve framework (per active site/month, pilot stage, verify with invoices):**
- Cloud/broker/host at pilot scale: roughly **₹60–₹150 per device-month** on paid entry tiers when shared across 10–25 devices (dominated by fixed monthly plan fees); near ₹0 marginal on free tiers.
- Push notifications (FCM): ₹0.
- Payment fees: ~2% + taxes for Play Billing / payment gateway.
- Support, field visit, hardware replacement, and warranty: the real cost drivers — track per ticket and per kit; do not price from cloud cost alone.
- Guardrail: at least 70% gross margin on Pro subscription after cloud and payment fees once support is averaged; FPO contracts priced with a support floor.

### 2.5 Free-tier limits and exit triggers (verify at build time)

| Service | Typical free-tier shape (verify) | H0 budget | Exit trigger → action |
|---|---|---|---|
| **Supabase** | Free: limited DB/storage/egress/MAU; projects may pause after inactivity | 1 org/site/device, tiny data | DB >60% or egress >60% of quota, project pauses, or real pilot users → upgrade to paid entry tier; enable PITR/backups before pilot |
| **MQTT broker** | Free serverless tiers limit connections, messages or data transfer | 1 device + 1 bridge | >60% of any quota or ACL/ TLS limitations → paid broker tier or alternate verified provider |
| **Worker host** | Free web/background tiers may sleep, cold-start, or limit background hours | Laptop or always-on free background worker | First-command latency >2 s or sleep during demo/pilot → small always-on host (₹400–₹900/month) |
| **Google Play Console** | One-time registration fee (not free) | Not needed for H0 debug APK | Required before H1 closed testing; budget one-time fee |
| **Firebase/FCM** | Free | Not in H0 | H1; no cost at pilot scale |

---

## 3. Full test strategy

### 3.1 Test levels and ownership

| Level | What it proves | Tools / method | Owner | H0 | H1 | H2 |
|---|---|---|---|---|---|---|
| **Static analysis** | Type/syntax/lint cleanliness | `flutter analyze`, `dart format --set-exit-if-changed`, `ruff`/`mypy` optional for Python, SQL migration lint | Feature owners | Yes | Yes | Yes |
| **Unit — firmware logic** | Thresholds, hysteresis, cooldown, blocks, TTL, idempotency, config validation, aerator pause, counter rollover | `pytest firmware/tests` on CPython with fake HAL | A4 | UT-01..UT-08 | + provisioning/BLE state tests, schedule-gap tests | + OTA signature/rollback tests |
| **Unit/contract — worker** | Pydantic models, ingest, dedupe, command lifecycle, timeout sweeper, alert open/resolve, offline sweeper, config sync | `pytest services/worker/tests` with fakes + live broker integration | A2 | Yes | + sharding/lease/outbox tests | + load/soak harness |
| **Contract — simulator/device** | Golden fixtures CT-01..CT-16 (doc 05 §14) | Shared fixtures, schema validators, invariant checks every emitted state | A3/A8 | Yes | + trial schedule fields, config v2 | + OTA manifest |
| **Database/RLS/RPC** | Tenancy isolation, role checks, constraints, RPC error codes, trial math, water test alerts | SQL/pytest against local/remote Supabase with two orgs/users/roles | A1/A8 | Yes | + new tables/RPCs, account deletion | + audit immutability, rate limits |
| **App unit/widget** | Models, cache, error mapper, command state machine, blocked states, localized strings, trial math display, accessibility semantics | `flutter test`, golden screenshots at 360 dp and 200% text | A5–A7 | Yes (core screens) | + all new screens | + tablet layouts |
| **App E2E** | Eight-step H0 journey; H1 provisioning → config → maintenance → trial → export; H2 billing/entitlements | `integration_test` on emulator/device against seeded backend + simulator | A8 | Yes | Yes | Yes |
| **Security** | Secret scan, MQTT ACL negative tests, no service key in app/firmware, RLS negative tests, dependency audit | `qa/check_no_secrets.py`, `qa/test_mqtt_acl.py`, `pip-audit`/`flutter pub outdated` review | A8 | Yes | + penetration test before store launch | + external security review |
| **Physical HITL** | BP-09 TP-01..TP-13: rails, boot states, polarity, floats, E-stop, aerator pause, expander fault, DS18B20 accuracy, MQTT/TLS, low-water/expiry, 24 h soak | Human with DMM, bench supply, water rig, signed checklist | H + A4 | Pending if rig absent | **Required** | + fleet sampling audit |
| **Performance/load** | Freshness, RPC latency, cold start, fleet dashboard, worker throughput | Scripted simulator load, Flutter profile mode, broker metrics | A8/A2 | Basic latency checks | Pilot telemetry | 100 → 1,000-device load test, DR drill |
| **Accessibility/localization** | WCAG 2.2 AA contrast/labels/order, 200% text, 360 dp, en/hi/te scripting and native review | Manual checklist, golden screenshots, TalkBack smoke, native reviewer sign-off | A5/A8 + reviewer | Draft + screenshots | Native-reviewed all strings | Store listing localization |
| **Field pilot** | Real farms, connectivity loss, power cuts, farmer usability, alert acknowledgement, trial completion | 5–10 sites × 4 weeks; onboarding script, daily health check, feedback log | Owner + support | — | Required | Paid FPO pilot |

### 3.2 Frozen test IDs to preserve

- **CT-01..CT-16** — contract tests in doc 05 §14. Any contract addition updates this list.
- **UT-01..UT-08** — firmware logic unit tests in doc 03 §12.3.
- **TP-01..TP-13** — physical bring-up and soak tests in doc 04 BP-09.
- **Eight-step H0 journey** — demo script in doc 06 §10; automated as `integration_test/h0_journey_test.dart`.

### 3.3 Test environments

| Environment | Purpose | Data | Notes |
|---|---|---|---|
| **Local unit** | Fast tests, no network | Fakes/golden fixtures | Must run without secrets |
| **Local/remote staging** | RLS/RPC/worker/simulator integration | Seeded demo org + second test org | Separate Supabase project or schema; never production pilot data |
| **Demo environment** | Expo/demo | Demo org/site only, simulator | Seeded, reset/reseed runbook; no live devices |
| **Pilot environment** | Real pilot sites | Real sites, `is_demo=false`; optional demo site clearly separated | Backups on, monitoring on, restricted access |
| **Production** | Paid customers (H2) | Live data | Change management, migrations tested on staging first, audit logs |

### 3.4 CI and release gates

- **Every change:** lint/analyze + unit tests + contract fixtures for touched layers + secret scan.
- **Every merge to main (H1+):** migrations on staging + RLS suite + worker/simulator integration + Flutter widget tests + debug build.
- **Release candidate:** full E2E on emulator/device, RLS two-tenant, broker ACL negative, accessibility/i18n screenshots, dependency review, signed checklist for firmware/HITL (H1+), release notes and rollback plan.
- **No-go conditions:** any open P0; failing RLS/ACL test; safety-interlock test failure; secrets in artifact; demo data mixed with live site; unresolved translation blocker on core flow.

### 3.5 Defect severity and response

| Severity | Definition | Examples | H0 response | H1/H2 response |
|---|---|---|---|---|
| **P0 — Safety/security/demo-blocker** | Cross-tenant leak, unsafe actuation, bypassed interlock, credential leak, core journey dead, data loss | Viewer runs pump; low-water doesn't block; 7th device sees another org's site; live config accepts invalid mode | Stop-the-line; fix immediately; gate cannot pass | Hotfix; incident note; post-mortem within 48 h |
| **P1 — Major** | Core feature wrong or unreliable but workaround exists | Trial litres off by >rounding; alert ack not reflected; Hindi overflow on one card | Fix before G4 | Fix in current sprint |
| **P2 — Minor** | Cosmetic or edge case | Spacing off, awkward copy, rare reconnect hiccup | Fix only if time remains after G4 | Backlog with triage |
| **P3 — Nice to have** | Enhancement request | Extra chart type, animation polish | Move to H1 backlog | Backlog |

Every bug report includes severity, environment, steps, expected/actual, evidence (screenshot/log/command ID), and whether it reproduces on a clean install.

---

## 4. Budget and bill of materials

### 4.1 Hardware already in the supplied context (verify counts and condition)

ESP32-WROOM-32 DevKit; 4 capacitive soil moisture sensors; 4 IR proximity sensors; 4 irrigation pumps; DHT11; mist maker; buck converter (verify ≥5 A rating); rain float; relay/MOSFET driver channels; 12 V power supply; enclosure; air pump + air stone; DS18B20; grow media; tubing; compost bin; labels/wire/connectors assumed in workshop stock. Peltier cooler is **not** in the baseline. One 12 V 8 A (96 W) power supply is assumed sufficient per BP-02.2; if measured total exceeds ~65 W or the existing supply is smaller, source a 12 V 10 A SELV adapter.

### 4.2 Items to source or confirm (not clearly in context)

| # | Item | Qty | Indicative INR (unit) | Why | Verification |
|---|---|---|---|---|---|
| B-01 | MCP23017 I²C I/O expander module/breakout (0x20) | 1 | ₹150–250 | GPA0–GPA2 extra outputs, GPB0–GPB1 inputs | Address solder pads; pull-ups present or added |
| B-02 | Latching emergency-stop switch, 2NC, ≥10 A contacts | 1 | ₹200–400 | NC1 cuts pump/mist/return bus; NC2 is sense input | Contacts actually 2NC; enclosure/lid mount |
| B-03 | Sump low-level float switch | 1 | ₹150–250 | Blocks return pump on low sump | NO/NC orientation; closed when water OK |
| | **Subtotal to source** | | **₹500–900** | ±30%, excluding shipping/taxes; verify locally | |
| B-04 | 5th pump for aquaponics return | 1 | Already owned — verify | 4 irrigation pumps already use K1–K4 | Allocate a pump or purchase; do not repurpose a zone |
| B-05 | Mist-maker voltage/current check | 1 | ₹0 if 12 V; extra contactor/PSU ₹300–900 if not | K5 and E-stop arrangement depend on voltage | Read nameplate and measure; if non-12 V, add rated supply and NC contact/contactor |
| B-06 | Buck converter rating ≥5 V, 5 A | 1 | Already owned — verify; replacement ₹250–500 if undersized | 8 relay coils + ESP32 + margin | Measure 5 V rail with all relays energised (TP-02) |
| B-07 | 8-channel active-high, 3.3 V-compatible relay board | 1 | Already owned — verify; replacement ₹300–600 if not | K1–K4 irrigation, K5 mist, K6 return, K7 aerator NC, K8 spare | Channel count, logic polarity, 3.3 V trigger, screw terminals |
| B-08 | Fuses/fuse holders (F0–F9), terminal blocks, glands, ferrules, 18–24 AWG wire, heat-shrink labels, 470 µF/100 µF/10 µF caps, resistors, 0.1 µF caps, spare 12 V relay | Lot | ₹300–700 if not in workshop stock | BP-02/BP-04/BP-06/BP-08 | Workshop inventory before buying |
| B-09 | Enclosure IP65 ≥360×260×140 mm with mounting plate/DIN rail, desiccant | 1 | Already in context — verify size/rating | BP-06 | If existing box is smaller, lay out alternative before wiring |
| B-10 | Optional H1: DS3231 RTC module, flow sensor, SHT31 | — | Not H0 baseline | Future upgrades | Decide after pilot |

**Realistic expo/H0 hardware spend:** ₹500–900 for the three mandatory missing items, plus up to ~₹2,000–₹2,500 contingency for B-04..B-08 and shipping if context parts are unavailable or undersized. Anything beyond that needs explicit owner approval because there is no extra hardware budget.

### 4.3 Cloud and software costs

| Item | H0 (24 h / demo) | H1 pilot (3–5 sites, ~1–2 months) | H2 early commercial (100 sites) |
|---|---|---|---|
| Supabase | ₹0 free | ₹0 if quotas hold, else Pro ≈ $25/mo (~₹2,200) | Pro/Team + compute add-ons ≈ $60–$150/mo (~₹5,300–₹13,200) |
| MQTT broker | ₹0 free | ₹0 or entry paid ≈ $10–$25/mo (~₹900–₹2,200) | ≈ $50–$150/mo (~₹4,400–₹13,200) |
| Worker host | ₹0 laptop/free host | ₹0–₹900/mo small VPS/host | ₹2,000–₹6,000/mo containers/HA |
| Domain/email/Play Console | ₹0 (debug APK) | Play Console one-time $25 (~₹2,200); domain/email optional ~₹1,000–₹2,000/yr | Same + support tooling |
| Push (FCM) | — | ₹0 | ₹0 at typical volume |
| Object storage/reports (H2) | — | — | ₹500–₹2,000/mo |
| **Indicative monthly total** | **₹0** | **₹0–₹4,000/mo during pilot** | **₹12,000–₹35,000/mo** before labor, support, and payment fees |

*Assumptions: USD→INR ≈ ₹88 (verify); prices exclude GST/taxes and labor; free-tier limits change. Recalculate from invoices before pricing decisions.*

**Non-cash costs:** 24 h H0 requires 8 agents + human integrator; H1 requires 2–4 agents + human for 2–4 weeks; physical build time (estimated 2–4 working days for a careful builder, more for enclosure/plumbing); native translation review; pilot support. These are real costs and must be in any commercial budget.

---

## 5. Risk register

Scoring: Likelihood (L) and Impact (I) each 1–5; score = L×I; ≥15 critical, 8–14 high, 4–7 medium, ≤3 low. Re-score at each gate; add new risks.

| ID | Risk | L | I | Score | Horizon | Mitigation | Owner | Early warning trigger |
|---|---|---|---|---|---|---|---|---|
| R-01 | Credentials/accounts (Supabase, broker, host) missing at H0 | 3 | 5 | 15 | H0 | Human prerequisite list; fallback simulator-only/unit tests; no fake green | H | G0 not passed at H1 |
| R-02 | Scope creep during 24 h | 4 | 4 | 16 | H0 | Frozen H0 scope; change control via deviations.md; new ideas to H1 backlog | H/A8 | Any unplanned feature request after H2 |
| R-03 | Relay board active-low / not 3.3 V compatible → inverted or stuck outputs | 3 | 5 | 15 | H0/H1 | TP-04/05 before loads; 10 kΩ pulldowns; config `active_high`; replacement board in B-07 | A4/H | Boot continuity differs from BP-04 table |
| R-04 | E-stop doesn't cut mist maker (non-12 V) or wired normally-open | 3 | 5 | 15 | H1 physical | Nameplate check; extra NC contact/contactor; TP-07; fail-safe sense NC2 | H | Mist runs while E-stop pressed |
| R-05 | Rain float orientation inverted or stuck → pumps run dry | 3 | 4 | 12 | H0 sim/H1 | Fail-safe open=LOW; debounce; lift+open-wire test TP-06; simulator scenario CT-07 | A4/H | Float state does not change when lifted |
| R-06 | RLS/Realtime misconfiguration leaks sites | 2 | 5 | 10 | H0–H2 | Default-deny, helper functions, two-tenant tests every migration, no service key in app, broker ACL negative tests | A1/A8 | Any RLS/ACL test failure |
| R-07 | Worker host sleeps/cold-starts; command latency >5 s in demo | 3 | 4 | 12 | H0 | Test host at H8; laptop fallback with outbound-only worker; keep-alive; demo runbook | A2/A8 | Missed heartbeat or >2 s round trip at H16 |
| R-08 | Free-tier quota/egress exceeded (Supabase/broker) | 3 | 3 | 9 | H0–H1 | State every 5 s only; latest state only in DB; monitor quota; exit triggers §2.5 | A1/A2 | Any quota >60% |
| R-09 | Physical rig not ready or fails HITL | 3 | 4 | 12 | H0/H1 | Simulator-first H0; HITL clearly marked pending; H1 physical workstream W1; schedule bench day early | H | TP-01..TP-05 not passed by H18 |
| R-10 | TLS/MQTT unstable on ESP32 (memory/time) | 3 | 4 | 12 | H1 | Minimal MQTT client, CA-only cert store, no verbose logs, reconnect/backoff tests, 24 h soak | A4 | Reconnect count >5/hour in soak |
| R-11 | No RTC and NTP unavailable → fixed-time trial arm gaps | 3 | 3 | 9 | H1 | Schedules only when `clock_synced`; gaps flagged; H1 optional DS3231 | A4/A1 | `clock_synced=false` for >5 min at pilot site |
| R-12 | Runtime × flow labelled or perceived as measured water | 2 | 4 | 8 | H0–H2 | Permanent “Estimated” chip, formula and limitations on Trial screen; flow sensor future; no yield claims in marketing | A7/H | Any screenshot/report missing Estimated label |
| R-13 | Hindi/Telugu errors, overflow, or unreviewed copy shipped publicly | 3 | 3 | 9 | H0–H1 | Bundle fonts; 360 dp/200% screenshot gates; native review before H1 exit; label H0 drafts “needs native review” | A5/H | Screenshot overflow or reviewer rejection |
| R-14 | Demo simulated data mistaken for live hardware | 2 | 5 | 10 | H0 | Demo ribbon on every screen; `is_demo` site; separate demo env; simulator source field; narrator honesty | A5/H | Any demo screen without ribbon |
| R-15 | Soil probes/readings unreliable (resistive probes, calibration) | 3 | 3 | 9 | H1 | Capacitive probes; per-zone dry/wet calibration; plausibility checks; invalid flag blocks auto only | H/A4 | `SOIL_SENSOR_FAULT` >3×/week |
| R-16 | Water damage/leaks/electrical fault in model rig | 3 | 5 | 15 | H1 | Splash-separated enclosure, glands + drip loops, fuses, SELV only, secure tubing/check valve, supervised commissioning | H | Any moisture in box, heat, or leak |
| R-17 | No 5th pump / undersized buck / mist voltage mismatch | 3 | 3 | 9 | H1 | Resolve B-04..B-07 in W1 before wiring; BOM contingency | H | Nameplate checks fail at bench |
| R-18 | Live-stock harm if someone stocks fish despite model-only design | 2 | 5 | 10 | H1–H2 | `livestock_mode=model` enforced; pauses blocked in live until redesign; labels/docs state “not life-support”; live checklist gate | H/Product | A real fish tank appears at a pilot site |
| R-19 | Worker/command bugs fail to expire or double-execute | 2 | 5 | 10 | H0–H2 | Edge TTL + dedupe + TTL tests CT-05/06/CT-12; sweeper timers; idempotent ack handling | A2/A4 | Any duplicate actuator event or expired execution |
| R-20 | DPDP/Play compliance missed before launch | 3 | 4 | 12 | H2 | Privacy notice, consent, deletion/export, Data Safety form, counsel review; treat as launch gate | H | Store submission date set without checklist |
| R-21 | Cloud costs outrun subscription revenue at scale | 3 | 4 | 12 | H2 | Exit triggers, telemetry rate reduction, per-site COGS dashboard, pricing review, FPO support floor | H | Cloud COGS >30% of subscription revenue |
| R-22 | Single worker/DB outage during pilot | 3 | 3 | 9 | H1–H2 | Health checks/alerting, restart policy, Supabase backups, laptop/alternate host, documented manual stop (E-stop/breaker) | A2/H | Worker down >5 min |
| R-23 | Firmware OTA bricks devices or rollback untested | 2 | 5 | 10 | H2 | Signed manifests, canary cohort, watchdog, A/B partition or rollback image, H2-C gate | A4 | Canary error rate >0 |
| R-24 | Broker limits or TLS certificate expiry cut device fleet | 2 | 4 | 8 | H1–H2 | Certificate expiry owner + calendar reminder, LWT/offline alerts, broker quota monitoring | A2 | DEVICE_OFFLINE alert spike |
| R-25 | Key-person dependency / agent handoffs incomplete | 3 | 3 | 9 | H0–H1 | Handoff index, runbooks, recorded demo, pair review of critical paths | A8/H | Any module with no owner docs |

---

## 6. Decision log

### 6.1 Locked decisions (D-*)

| ID | Decision | Rationale | Where reflected |
|---|---|---|---|
| D-01 | Flutter app, Android 8+ (API 26) first; iOS 16+ before public launch | Single codebase for low-end Android reach; iOS not needed for H0/pilot | Doc 01 §12, doc 06 |
| D-02 | Planning pack only in this phase; other agents implement | The user asked for a complete plan before code | README |
| D-03 | H0 = 24-hour vertical slice; H1/H2 commercial roadmap | One day cannot deliver a commercial multi-farm platform | README, doc 06, this doc |
| D-04 | App never connects to MQTT; app → Supabase RPC → worker → MQTT → device | Keeps broker credentials off phones; central RBAC/audit/expiry | Doc 05 §3, §7 |
| D-05 | Edge owns safety and automation; app commands online-only | Cloud outage must not stop watering rules or aeration fail-safe | Doc 03 §7, doc 05 §1 |
| D-06 | Managed stack: Supabase (Auth/Postgres/Realtime/RPC) + managed MQTT TLS + Python bridge worker; free tiers only for H0 | Fastest safe path within one day; no custom API server in H0 | Doc 01 §11, doc 05 §10 |
| D-07 | Worker and firmware in Python (MicroPython on ESP32); simulator Python | Fewer languages for agents; shared reference logic/contracts | Doc 05, doc 06 |
| D-08 | Controller Rev B = classic ESP32-WROOM-32 + one MCP23017 (0x20); 8-channel active-high driver K1–K8 | Needed I/O for return pump, aerator, sump float, E-stop sense | Doc 03 §4–6, doc 04 |
| D-09 | IR zone 4 moves GPIO14 → GPIO39; GPIO14/12/15/0/2/1/3/6–11 unused | Avoids strapping/boot/flash conflicts; GPIO36/39 get external pull-ups | Doc 04 BP-03 |
| D-10 | Fail-safe orientations: rain/sump floats closed-to-GND = OK; aerator K7 NC de-energised = ON; E-stop NC cuts pump/mist/return bus and NC2 is sense | Broken wire/power loss must fail toward safety (no dry run, aerated tank) | Doc 03 §6–7, doc 04 BP-02/04 |
| D-11 | Cooldown default 300 s (supersedes legacy 30 s); auto max run 8 s; manual max 60 s; daily cap 360 s per zone; mist RH 55/65, max 30 s, cooldown 60 s; command TTL 30 s; no commands when clock unsynced | Prevents rapid cycling and stale-command actuation | Doc 03 §7, doc 05 §6–7 |
| D-12 | Model fish only; aeration wired fail-safe; live fish requires doc 03 §14.1 checklist; no auto rain→fish top-up | Rev B is not a life-support system; protecting future livestock and scope | Doc 03 §14.1, doc 05 §7 |
| D-13 | Sump float and latching 2NC E-stop are included in Rev B; no local display, no RTC baseline | User hardware decisions; clock from SNTP; schedules need sync | Doc 03, doc 04 |
| D-14 | Water use = runtime × calibrated flow (L/min), labelled **Estimated**; flow sensor future | Only runtime is measured in baseline; honesty about estimate | Doc 01, doc 02, doc 05 |
| D-15 | Languages EN/HI/TE from day one; metric units; INR pricing; Indian farmer audience | User locale requirement | Doc 02 §7, doc 07 §2.4 |
| D-16 | Demo data isolated via `is_demo` sites + always-visible Demo ribbon; H0 simulator is a first-class contract implementation | Never present simulated data as live hardware | Doc 05 §8, doc 06 |
| D-17 | H0 auth = seeded email/password owner/operator; viewer exists in schema only; no sign-up/reset | Minimizes scope while keeping roles/RLS real | Doc 01 §8, doc 05 §8.4 |
| D-18 | H0 exclusions locked (BLE provisioning, push, iOS, store release, OTA, config editor, maintenance UI, trial wizard, reports/export, billing, fleet UI, audit UI, live fish, AI) | Protect 24-hour delivery | Doc 01 §7–8, doc 06 §1.2 |
| D-19 | Design tokens in `design/tokens.json` are the source of truth; calm agri-tech palette deep green/teal, water blue, soil amber, warm neutrals | Aligns app and docs; machine-readable for Flutter | Doc 02 §3, `design/tokens.json` |
| D-20 | No secrets in repo/docs/app; service-role keys worker/seed only; RLS default-deny with two-tenant tests | Security and tenancy must be real from H0 | Doc 05 §8.4, §13, doc 06 §2 |

### 6.2 Open decisions (to be closed by the named owner)

| ID | Decision | Owner | Needed by | Default if silent |
|---|---|---|---|---|
| OD-01 | Supabase project, MQTT provider, worker host accounts and credentials | H | H0 Hour 0 | Use available free providers; record in handoff |
| OD-02 | Demo account email/password and rotation plan | H | H0 Hour 1 | Seed via env; rotate before sharing broadly |
| OD-03 | Confirm/allocate 5th pump for return | H | H1 W1 | Allocate a fifth pump; do not repurpose a zone |
| OD-04 | Mist-maker voltage/current and E-stop contact arrangement | H | H1 W1 | Assume 12 V on switched bus only after measuring; else add rated supply + NC contact/contactor |
| OD-05 | Relay board polarity/3.3 V compatibility and buck rating | H | H1 W1 (H0 if physical demo) | Replace with active-high 3.3 V-compatible 8-ch board and ≥5 A buck; verify TP-04/05 |
| OD-06 | Water-quality thresholds per species | H + local advisor | H1 pilot | Generic editable defaults pH 6.5–8.5, NH₃ ≤0.25, NO₂⁻ ≤0.25 ppm; “guidance only” |
| OD-07 | Live-fish timeline | H | Before any live stocking | Remain model-only until doc 03 §14.1 signed |
| OD-08 | Native reviewer(s) for Hindi and Telugu | H | H1 before pilot/week 2 | H0 drafts labelled “needs native review”; do not market as reviewed |
| OD-09 | Final Android application ID, signing key, brand assets | H | H1 before closed testing | `com.farmloop.app`; placeholder icon from design doc |
| OD-10 | Commercial price points and FPO contract structure | H | H2-A planning (before billing build) | Validate with 5–10 farmer/FPO interviews; keep Free tier + safety alerts free |
| OD-11 | Whether to pursue live-stock mode at all | H | H2-E gate | Do not; model fish and crop-loop focus |
| OD-12 | Data region (Mumbai/Singapore) and paid tiers timing | H | H1 upgrade trigger | Choose nearest available region; upgrade when any exit trigger fires |

**Decision process:** new decisions are appended here with ID, date, owner, and status; locked decisions change only through `docs/handoffs/deviations.md` during H0, or a new ADR-style entry in H1/H2.

---

## 7. Expo and launch checklists

### 7.1 Kit and build checklist (T-48 h to T-0)

- [ ] Mandatory parts B-01, B-02, B-03 received and bench-checked; B-04..B-07 verified or replacements sourced.
- [ ] Fuses fitted to BP-02 schedule; 12 V polarity and E-stop NC1/NC2 continuity verified with DMM (loads disconnected).
- [ ] TP-01..TP-05 passed if physical rig is shown; HITL checklist signed or explicitly marked pending (simulator demo only).
- [ ] Model plumbing leak test; mist cup filled; electronics box dry and above splash line; model fish only.
- [ ] Firmware flashed with non-secret NVS credentials; serial number/device ID label matches `fl-esp32-001`.
- [ ] Simulator hotkeys (`w`, `s`, `e`, `f`, `p`, `q`) tested; low-water scenario rehearsed.
- [ ] Worker running and health-checked; Supabase seeded; trial summary RPC returns expected numbers.
- [ ] Phone/emulator: latest APK installed, signed in, Demo ribbon visible, en/hi/te tested, cached data warmed.
- [ ] Backup battery/power bank for phone and laptop; charging cables; hotspot/4G SIM with data.
- [ ] Offline screenshots and short screen recording stored on device for fallback.

### 7.2 Demo-day checklist

- [ ] Arrive early; check venue power and network (or use hotspot); confirm broker TLS 8883 outbound allowed.
- [ ] Start worker first, then simulator; verify Home shows state updated in the last few seconds.
- [ ] Run one 10 s Zone 1 test before the audience; confirm command completed and runtime incremented.
- [ ] Confirm simulator starts with all-clear state (no lingering low water/E-stop); if alerts remain, clear and wait for debounce.
- [ ] Reset demo water-test/trial state only via documented seed/reset script — never hand-edit tables during demo.
- [ ] Assign roles: presenter drives phone; second person drives simulator hotkeys; third watches worker/network and can switch to fallback.
- [ ] Know the honest fallback line and when to stop if a P0 safety-contract bug appears.
- [ ] After demo: collect judge/visitor questions, note feature requests for H1/H2, rotate demo credentials if shared.

### 7.3 H1 pilot onboarding checklist (per site)

- [ ] Site agreement, data notice/consent, emergency contact and escalation numbers recorded.
- [ ] Physical site readiness: water source, power, dry mounting location, safe access, model-only or approved crop plan.
- [ ] Kit installed and TP-01..TP-13 signed by a competent human; photos archived.
- [ ] Flow calibration measured and entered; soil dry/wet and tank offset calibrated; float tests passed.
- [ ] App accounts created with least-privilege roles; owner trained on Demo vs Live, alert acknowledgement, E-stop, water testing, manual stop.
- [ ] Device claimed via QR + BLE, online, config applied version = desired version.
- [ ] Support channel and visit cadence agreed; baseline metrics captured (state freshness, alert delivery).
- [ ] Weekly check-in scheduled for 4 weeks; exit/removal procedure (revoke members, remove device, export/delete data) explained.

---

## 8. Post-demo backlog (prioritized for H1)

| Priority | Item | Why | Depends on |
|---|---|---|---|
| 1 | Physical HITL commissioning and fixes | Claims are unverified until measured; safety foundation | Rig + human |
| 2 | Native Hindi/Telugu review + screenshot overflow fixes | Trust and usability for target users | Reviewer |
| 3 | BLE provisioning + QR claim | Real farms cannot use pre-provisioned demo devices | W2 |
| 4 | Worker host hardening, monitoring, backups | Pilot reliability | W7 |
| 5 | Config editor + maintenance mode UI + bounded pauses | Farmers must tune thresholds and service the rig safely | W3 |
| 6 | Edge fixed-time trial schedules + clock-sync gating | Makes the A/B trial real, not seeded | W4 |
| 7 | Push notifications | Alerts only matter when someone sees them | W5 |
| 8 | Auth members/roles + account lifecycle | Multi-user farms and viewer access | W6 |
| 9 | Trial observations + CSV export | Completes trial credibility | W4 |
| 10 | State publish rate/telemetry efficiency and quota dashboards | Cost control before scaling | A2/A1 |
| 11 | Fleet dashboard, org admin, audit logs | Multi-farm commercial requirement | H2-A |
| 12 | Billing, entitlements, DPDP/Play compliance, iOS | Public commercial launch | H2-D |

---

## 9. Pack limitations and maintenance

- This pack contains no implementation; all commands, test IDs, and file paths are targets for the coding agents.
- Physical hardware, relay polarity, mist voltage, pump flow, 5 V buck capacity, and MQTT/TLS behaviour on the ESP32 are **not verified**. Treat them as assumptions until the BP-09 checklist is signed.
- Prices, free-tier quotas, Play Console fees, and provider capabilities change; re-verify before purchase, pilot upgrade, or pricing decisions.
- The Hindi/Telugu glossary and H0 strings are agent-drafted and need native review before pilot or public release.
- India DPDP Act compliance, food/fish welfare, and Google Play policy are owner responsibilities with qualified local advice; nothing here is legal advice.
- Update this document after each pilot gate with actual invoice costs, incident lessons, quota usage, and revised risk scores.
