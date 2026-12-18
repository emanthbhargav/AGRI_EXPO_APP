# Farm Loop — Master Planning Pack

**Status:** Planning pack only. No app, backend, firmware, or hardware has been implemented or modified.
**Prepared for:** coding agents and the human owner/integrator.
**Baseline read:** `D:/Agri_Expo_Hardware/MAIN_CONTROL_UNIT.py` was read in read-only mode to anchor the robotics plan.
**Deadline framing:** a **24-hour vertical slice** for the exhibit/submission, inside a **commercial multi-farm** target architecture.

---

## 1. Read this first: the one-day truth

A commercial, multi-tenant, localized, firmware-integrated farm platform cannot be finished in 24 hours. Any plan that claims otherwise is lying.

This pack therefore separates two things that are often mixed together:

| Layer | What it means | When |
|---|---|---|
| **H0 — 24-hour vertical slice** | A demo-worthy, architecturally aligned product: Flutter app + Supabase/Postgres + managed MQTT + bridge worker + device simulator + Rev B firmware source. One model farm, one device, live dashboard, safe manual watering, low-water interlock alert, water-test logging, seeded A/B trial, English/Hindi/Telugu, visible demo-mode ribbon. | The 24-hour deadline |
| **Commercial target — H1/H2** | Multi-organisation, multi-site tenancy, billing, fleet OTA, BLE provisioning, push notifications, calibration wizards, full trial scheduling, audit/compliance, live-stock safeguards, store launch. | After the demo, in gated phases |

Everything in H0 must be built on the same contracts, tenancy model, alert codes, and safety rules as the commercial target. Nothing in H0 should need to be thrown away. At the same time, **H0 is explicitly not the commercial product** and must not be described to judges, farmers, or investors as one.

The detailed hour-by-hour agent schedule is in [`docs/06-24h-agent-execution-plan.md`](docs/06-24h-agent-execution-plan.md).

---

## 2. Decisions locked from the clarification round

| Decision area | Locked choice |
|---|---|
| **Deliverable** | Plan pack only: Markdown plans, Mermaid diagrams, SVG blueprints, design tokens, checklists. No code. |
| **Product maturity** | Commercial multi-farm platform as the target; H0 is the 24-hour exhibit slice. |
| **Mobile stack** | Flutter; Android 8+ first; iOS 16+ before public launch. |
| **Connectivity** | Wi-Fi + BLE provisioning target; cloud relay when online; all safety and automation run on the edge; app control commands are online-only. |
| **Backend** | Managed low-cost stack: Supabase (Auth/Postgres/Realtime) + managed MQTT broker + small bridge worker. Free tiers only during H0. |
| **Controller topology** | One classic ESP32-WROOM-32 DevKit + one MCP23017 I²C I/O expander. |
| **Fish** | Model fish only for now. Aeration is still wired fail-safe so live fish can be supported later after extra safeguards. |
| **Trial measurement** | Pump runtime × measured flow rate (L/min). Optional flow sensor is future work, not baseline. |
| **Rev B optional hardware** | Sump low-level float **included**; pump/mist emergency stop **included**. No local display, no RTC in baseline. |
| **Builder model** | The plan is consumed by other coding agents; work packages have file ownership, frozen contracts, commands, and acceptance gates. |
| **Deadline** | 1 day (24 hours) to the exhibit/submission/pilot launch. |
| **Cloud budget** | Free tiers only for H0. |
| **Hardware budget** | Use parts already listed in the supplied context. Only a small set of items not named in the context must be sourced (listed in §5). |
| **Audience and languages** | Indian farmers; English, Hindi (Devanagari), and Telugu (Telugu script) from day one of the app shell; metric units; INR for commercial pricing. |
| **Brand and design** | “Farm Loop”, calm agri-tech direction: deep green/teal, water blue, soil amber, warm neutrals. |

---

## 3. What is in this pack

| # | Document | What it answers | Primary readers |
|---|---|---|---|
| 00 | This README | Orientation, decisions, baseline reality, human prerequisites | Everyone |
| 01 | [`docs/01-mobile-app-master-plan.md`](docs/01-mobile-app-master-plan.md) | Product strategy, personas, commercial model, scope by horizon, feature requirements with acceptance criteria, mobile architecture, multi-tenancy, security, metrics | Product, Flutter agents, backend agents, QA |
| 02 | [`docs/02-mobile-design-system-and-ux.md`](docs/02-mobile-design-system-and-ux.md) | Brand, design tokens, typography for three scripts, component library, screen-by-screen specs, wireframes, accessibility, content design, Telugu/Hindi glossary, handoff checklist | Flutter UI agents, design reviewers, QA |
| 03 | [`docs/03-robotics-plan.md`](docs/03-robotics-plan.md) | As-is firmware analysis, requirements, sensor plan, actuator plan, edge control rules, safety interlocks, state machines, commissioning, calibration, maintenance, extensions | Firmware/hardware agents, human integrator, QA |
| 04 | [`docs/04-robotics-blueprints.md`](docs/04-robotics-blueprints.md) | Blueprint sheets: system loops, power single-line, pin map, relay/output wiring, sensor field wiring, MCP23017 expander, enclosure layout, model field layout, harness schedule, bring-up tests | Firmware/hardware agents, human builder |
| 05 | [`docs/05-api-data-and-firmware-contract.md`](docs/05-api-data-and-firmware-contract.md) | Frozen MQTT topics and JSON schemas, command/config protocols, Supabase schema and RLS, RPCs, alert catalog, worker algorithms, error codes, contract tests | Backend, firmware, Flutter, QA agents |
| 06 | [`docs/06-24h-agent-execution-plan.md`](docs/06-24h-agent-execution-plan.md) | H0 scope in/out, agent roles, file ownership, hour-by-hour gates, work packages, fallback playbook, human HITL checklist, judge demo script | All agents, human integrator |
| 07 | [`docs/07-commercial-roadmap-test-budget-risk.md`](docs/07-commercial-roadmap-test-budget-risk.md) | Post-demo H1/H2 roadmap, commercial model and scale architecture, full test strategy, BOM and free-tier limits, risk register, decision log, expo-day checklist | Owner, product/tech leads, QA, finance |
| — | [`design/tokens.json`](design/tokens.json) | Machine-readable colour, type, spacing, radius, and motion tokens for Flutter theme generation | Flutter UI agents |
| — | [`blueprints/`](blueprints/) | Four printable SVGs: system/data flow, power & I/O wiring, enclosure layout, model field layout | Humans, reviewers |

---

## 4. System at a glance

```mermaid
flowchart LR
    subgraph FIELD["Farm Loop model / farm"]
        subgraph LOOPS["Three material loops"]
            R[Rain collector] --> FT[Leaf screen + first flush] --> RT[Covered rain cistern]
            RT -->|irrigation pump, only when rain float OK| SB[Soil beds 1-4]
            FISH[Fish tank - model fish] --> SF[Solids filter] --> BF[Biofilter] --> GB[Aquaponic grow bed] --> SUMP[Sump]
            SUMP -->|MCP23017 K6 return pump| FISH
            GB -->|trimmings| CMP[Compost / worm bin] --> SB
            SF -->|settled solids, composted safely| CMP
        end
        SENS[Soil x4, IR x4, DHT11, rain float, sump float, DS18B20, E-stop sense] --> FCU
        FCU[ESP32 + MCP23017<br/>Farm Control Unit Rev B<br/>edge safety + rules] --> DRV[8-channel driver board K1-K8]
        DRV --> PUMPS[Irrigation pumps Z1-Z4, mist, return pump, aerator NC fail-safe]
    end

    subgraph CLOUD["Managed cloud - free tier for H0"]
        MQTT[MQTT broker<br/>TLS, per-device ACL]
        WORKER[Bridge worker<br/>ingest, commands, alerts, config, counters]
        DB[(Supabase Postgres + RLS + RPC + Realtime + Auth)]
        MQTT <--> WORKER
        WORKER <--> DB
    end

    subgraph PHONE["Flutter app - Android first"]
        APP[Dashboard / Zones / Water / Insights / More<br/>EN - HI - TE]
    end

    FCU <-->|MQTT over TLS 8883| MQTT
    DB <-->|Auth, PostgREST, RPC, Realtime| APP
```

**Authority rule:** the ESP32 owns safety and automation. The cloud and app own presentation, configuration, audit, and remote intent. If the cloud disappears, the edge keeps watering within its rules, keeps aeration fail-safe, and reconnects. If the edge disappears, the app shows stale data and refuses to pretend a command succeeded.

---

## 5. Baseline reality: current file vs. plan

`D:/Agri_Expo_Hardware/MAIN_CONTROL_UNIT.py` is a single-file MicroPython controller for a classic ESP32. It was read; it was **not** edited.

| Capability | Current file (as read) | Gap to the plan | Horizon |
|---|---|---|---|
| Soil moisture ×4 | ADC on GPIO 32, 33, 34, 35; 10-sample average; linear dry/wet calibration constants | Per-probe calibration workflow; plausibility/fault detection | Rev B / H1 UI |
| Irrigation pumps ×4 | GPIO 16, 17, 18, 19; active-high config; per-zone thresholds 35/55%; max run 8 s; cooldown 30 s | Add low-water block, daily cap, soak cooldown (recommend 300 s), runtime counters, command/ack, safe boot | Rev B / H0 core |
| IR ×4 | GPIO 25, 26, 27, 14; active-low; reported only | Keep informational only; move zone 4 from strapping pin GPIO 14 to GPIO 39 | Rev B |
| DHT11 | GPIO 4; read every 2 s; invalid → mist off | Keep; alert after repeated failures; mark as indicative, not safety-grade | Rev B |
| Mist maker | GPIO 23 via driver; RH 55/65%, max 30 s, cooldown 60 s | Add driver channel K5, E-stop bus, DHT-fault block, command path | Rev B / H0 core |
| Rain cistern float | Not present | Add fail-safe low-water switch on GPIO 36; blocks all irrigation | Rev B / H0 core |
| Fish-tank water temperature | Not present | Add DS18B20 on GPIO 5; warning band only; no automatic heating/cooling | Rev B / H0 core |
| Aquaponics return pump | Not present | Add K6 through MCP23017 GPA0; normally on; blocked by sump-low | Rev B / H0 core |
| Aerator | Not present | Add K7 through MCP23017 GPA1, wired NC so de-energised/power-loss = aerator runs | Rev B / H0 core |
| Sump low-level float | Not present | Add to MCP23017 GPB0; blocks return pump; expander fault also turns return pump off | Rev B / H0 core |
| Pump/mist emergency stop | Not present | Hardware NC contact cuts pump/mist/return bus; aerator stays powered; second NC contact read by MCP23017 GPB1 | Rev B / H0 core |
| Mode control | `AUTO_MODE_AT_START = False`; serial commands `status`, `auto on`, `auto off`, `help` | Replace local serial-only UX with persisted AUTO/MANUAL/MAINTENANCE state, MQTT commands, app | Rev B / H0 |
| Connectivity / cloud | None | Wi-Fi + MQTT/TLS telemetry, commands, config, ack, LWT | Rev B / H0 |
| BLE provisioning | None | Target BLE GATT provisioning with QR claim; fallback SoftAP/USB serial. **Not in H0** (pre-provisioned device). | H1 |
| Local display / RTC | None | Not in Rev B baseline. Clock via SNTP; fixed-time schedules pause when unsynchronised. | Later |
| OTA updates | None | Signed OTA with rollback after H0; not in H0. | H1/H2 |
| Water tests / A/B trial | None | App/backend features; edge only logs runtime counters (H0 simulator; edge schedules H1). | H0 app slice / H1 edge |

### 5.1 Items required beyond the supplied parts context

The supplied context already covers ESP32, soil sensors, IR sensors, pumps, DHT11, mist maker, buck converter, Peltier (optional, not baseline), rain float, relay/MOSFET drivers, external power supply, enclosure, air pump/air stone, DS18B20, media, tubing, compost bin, and labels. The following are **not clearly named** and must be sourced or confirmed by the human:

| Item | Why it is needed | Indicative INR (verify locally) |
|---|---|---|
| MCP23017 I²C expander module (or bare IC + breakout), address 0x20 | Extra outputs for return pump and aerator; inputs for sump float and E-stop sense | ₹150–250 |
| Latching emergency-stop switch, **2NC**, ≥10 A contacts | One NC contact cuts pump/mist/return bus; second NC contact gives fail-safe E-stop feedback; aerator stays on a separate fused branch | ₹200–400 |
| Sump low-level float switch | Dry-run protection for return pump | ₹150–250 |
| Confirm a 5th pump for aquaponics return (or allocate one) | Four irrigation zones already consume four pump channels; context says “water pumps” plural | Already owned — verify |
| Confirm mist-maker module voltage/current | Blueprint switches it through K5; if not 12 V it needs its own fused/E-stop-switched supply or extra contact block | Already owned — read nameplate |
| Confirm buck converter rating ≥5 V, 5 A (or equivalent separate 5 V supply) | Relay board coils, ESP32 5 V input, logic | Already owned — verify |
| 8-channel active-high 3.3 V-compatible relay/driver board (or equivalent 5 + 2 channels) | K1–K4 irrigation, K5 mist, K6 return, K7 aerator NC, K8 spare | Context lists drivers; verify channel count/logic polarity |

Hardware total to source: roughly **₹500–900** (±30%, excluding shipping and any replacement pumps). The detailed BOM is in [`docs/07-commercial-roadmap-test-budget-risk.md`](docs/07-commercial-roadmap-test-budget-risk.md).

---

## 6. Human-owned prerequisites coding agents cannot create

Agents can write and test code, but the following must exist before the H0 integration gates can pass. If any are missing at Hour 1, apply the fallback in `06` rather than silently faking production.

1. A Supabase project (free tier) with URL, anon key, service-role key, and database access for migrations.
2. A managed MQTT broker (free tier, TLS 8883) with one device credential for `fl-esp32-001` and bridge credentials, plus ACLs as specified in `05`.
3. A worker host on a free tier (or a laptop that can run the worker with outbound-only access). The worker needs no inbound ports.
4. A Flutter/Android build environment and either an Android device or emulator.
5. For physical verification only: the wired Rev B rig, ESP32 flashed with firmware, bench power supply, water, and a safe test area. H0 can pass its software gates on the simulator; physical sign-off remains **not verified** until the HITL checklist is completed.
6. A seeded demo account (`demo@farmloop.local` or equivalent) and demo credentials shared only inside the demo team.
7. A human reviewer for Hindi and Telugu copy before any public release. Agent-drafted translations are allowed for H0 but must be labelled “needs native review” in the handoff.

---

## 7. Definition of H0 done (summary)

H0 is done only when all of the following are true on a clean install using the Android debug build:

- A user signs in, sees the Farm Loop Model Farm dashboard, and live state updates arrive within 3 seconds from the simulator (or physical rig).
- “Run Zone 1 for 30 s” transitions through Sending → Running with countdown → Completed; the pump runtime counter increases; the command is rejected when offline or unsafe.
- Raising `LOW_RAIN_WATER` shows a critical alert in-app within 3 seconds, stops any running irrigation, disables manual irrigation, and rejects new irrigation commands with the reason “Rain tank is low”.
- Logging a water test saves pH/ammonia/nitrite, shows an out-of-range warning when applicable, and appears in the water quality screen.
- The seeded A/B trial shows fixed vs sensor arm runtime and estimated litres using runtime × calibrated flow, clearly labelled **Estimated**.
- Switching language between English, Hindi, and Telugu changes the core H0 screens without layout overflow on a 360 dp-wide screen.
- The Demo ribbon is visible whenever data comes from the simulator or seeded demo repository; live and demo data are never mixed.
- Automated contract, RLS tenant-isolation, Flutter widget, and end-to-end tests pass; the APK and demo runbook exist; handoff notes list anything not verified on physical hardware.

The full acceptance gates are in `docs/06-24h-agent-execution-plan.md`.

---

## 8. Recommended reading order by agent role

| Role | Read in this order |
|---|---|
| **All agents** | README → 06 → your work package → 05 contract sections you touch |
| **Backend / platform agent** | README → 05 → 01 §10–§14 → 03 §8–§9 → 06 |
| **Firmware agent** | README → 03 → 04 → 05 §4–§9 → 06 → legacy `MAIN_CONTROL_UNIT.py` |
| **Flutter core / UI agents** | README → 01 §7–§13 → 02 → 05 §8–§12 → 06 |
| **QA / integration agent** | README → 06 → 05 §14 → 02 §16 → 03 §12 → 04 BP-09 |
| **Human owner / integrator** | README → 06 §10–§11 → 04 → 07 |

---

## 9. Known limitations of this pack

- The firmware has not been run on physical hardware. All physical safety claims are design requirements and commissioning tests, not measured results.
- The current firmware file has known legacy quirks (GPIO 14 strapping pin, 30 s irrigation cooldown, no connectivity or safety expansion). The Rev B pin map and firmware design supersede it; the legacy file must not be treated as production-ready.
- Pump flow, mist-maker voltage, relay logic polarity, and buck-converter current rating are assumed or flagged for measurement. Any mismatch invalidates the affected blueprint sheet until corrected.
- No legal advice is provided. India’s DPDP Act 2023, Play Store policy, and food/fish welfare guidance must be checked by the owner before commercial launch.
- Free-tier quotas and provider limits change; verify them at build time. The plan specifies exit triggers rather than relying on permanently free services.
- The commercial multi-farm scope is complete as a target architecture and roadmap, not as a 24-hour deliverable.
