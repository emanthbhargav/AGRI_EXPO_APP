# 03 — Robotics, Sensors, and Control Units Plan

**System:** Farm Loop Control Unit Rev B
**Controller:** one classic ESP32-WROOM-32 DevKit (MicroPython) + one MCP23017 I²C I/O expander
**Baseline:** `D:/Agri_Expo_Hardware/MAIN_CONTROL_UNIT.py` (read-only reference; not production firmware)
**Wiring and physical drawings:** [`04-robotics-blueprints.md`](04-robotics-blueprints.md) and [`blueprints/`](../blueprints/)
**Wire contracts:** [`05-api-data-and-firmware-contract.md`](05-api-data-and-firmware-contract.md)
**Status:** engineering plan. Nothing here has been run on physical hardware. `HITL` items require a human with the rig.

---

## 1. Executive summary

Rev B keeps the existing ESP32 pin assignments wherever they are safe and extends the controller rather than replacing it:

- Four soil-moisture zones remain on ADC1 pins (32, 33, 34, 35) and four irrigation pump channels remain on GPIO 16, 17, 18, 19.
- DHT11 stays on GPIO 4; the mist-maker driver stays on GPIO 23.
- Four IR sensors move zone 4 from strapping pin GPIO 14 to GPIO 39. IR remains informational only.
- A DS18B20 waterproof probe on GPIO 5 monitors fish-tank temperature.
- A rain-cistern float switch on GPIO 36 provides fail-safe low-water detection and blocks irrigation.
- An MCP23017 on I²C (SDA 21, SCL 22) adds the aquaponics return pump, the fail-safe aerator channel, a sump-low float, and emergency-stop feedback.
- All loads switch through one 8-channel, 3.3 V-compatible, **active-high** relay/driver board: K1–K4 irrigation, K5 mist, K6 return pump (NO), K7 aerator (NC fail-safe), K8 spare.
- A latching 2NC emergency stop cuts the pump/mist/return load bus in hardware while the aerator stays on a separate fused branch.
- No RTC and no local display in Rev B. Time comes from SNTP; schedules that need wall-clock time refuse to run when the clock is not synchronised.

The edge owns safety. The cloud/app can request actions, change validated configuration, acknowledge alerts, and display state, but cannot override a single interlock.

---

## 2. As-is baseline: what the current file actually does

### 2.1 Observed behaviour

`MAIN_CONTROL_UNIT.py` implements a single-threaded loop for a classic ESP32:

| Area | Current implementation | Assessment |
|---|---|---|
| Soil sensors | `SOIL_PINS = (32, 33, 34, 35)`; `ADC.ATTN_11DB`, 12-bit; 10-sample average; linear map from `SOIL_DRY_RAW=3000` to `SOIL_WET_RAW=1400`, clamped 0–100% | Pins are ADC1 → safe with Wi-Fi. Raw calibration constants are placeholders and must be replaced per probe. No plausibility check. |
| Pumps | `PUMP_PINS = (16, 17, 18, 19)`; active-high default; one pump per zone | Works only on WROOM-32 modules; GPIO 16/17 are used by PSRAM on WROVER modules. No dry-run protection, no runtime counters, no command/ack. |
| Auto irrigation | ON when moisture ≤35%, OFF when ≥55%; max run 8 s; cooldown 30 s after stop | The 30 s cooldown is too short for water to reach the probe; repeated 8 s pulses can over-water. Rev B default becomes 300 s. |
| IR | `IR_PINS = (25, 26, 27, 14)`, active-low with internal pull-up; only reported | GPIO 14 is a strapping pin that outputs PWM at boot and can produce false triggers. Move zone 4 to GPIO 39. Keep informational only. |
| DHT11 | `DHT_PIN = 4`; read every 2 s; invalid reading turns mist off | Reasonable. Rev B adds an alert after 3 consecutive failures and keeps mist off while invalid. |
| Mist maker | `MIST_PIN = 23`; active-high; RH ON ≤55%, OFF ≥65%; max 30 s; cooldown 60 min | Works as a driver input only. Never connect the mist module directly to the GPIO. Add hardware E-stop cut and water-in-cup checks. |
| Modes | `AUTO_MODE_AT_START=False`; serial commands `status`, `auto on`, `auto off`, `help` | Not networked; `auto off` stops pumps and mist but there is no persisted mode, maintenance mode, or command audit. |
| Connectivity | None | Entire telemetry/command/config layer must be added. |
| Water safety | None | No float switches, no tank temperature, no return pump, no aerator, no e-stop sense. |

### 2.2 Defects and risks in the legacy file (to fix in Rev B, not necessarily in the legacy file)

| ID | Finding | Risk | Rev B treatment |
|---|---|---|---|
| LEG-01 | GPIO 14 used as IR input | Boot-time false trigger; strapping behaviour | Remap IR zone 4 to GPIO 39; leave GPIO 14 unconnected |
| LEG-02 | Cooldown 30 s | Repeated pumping before moisture equalises; water waste | Default `cooldown_s = 300`; configurable 30–3600 s |
| LEG-03 | No low-water block | Pump dry-run and burnout | Rain float fail-safe on GPIO 36; hard block; HITL test |
| LEG-04 | No physical output pulldown documented | Floating driver inputs at reset may energise loads | 10 kΩ pulldowns on all relay inputs; board choice active-high; boot test |
| LEG-05 | Active-high assumed | Many relay boards are active-low | Rev B specifies active-high 3.3 V-compatible board; config flag still exists; bench verification TP-04 |
| LEG-06 | `SOIL_DRY_RAW`/`WET_RAW` placeholders | Percentages are wrong or inverted | Per-probe calibration; reject invalid calibration (`dry - wet < 300` counts) |
| LEG-07 | No sensor validity except DHT | Disconnected probe may read 0%/100% and trigger watering | Range/plausibility checks; invalid blocks automatic watering |
| LEG-08 | One pump per zone; no return/aerator | Aquaponics loop and aeration are uncontrolled | MCP23017 outputs K6/K7; fail-safe NC aerator |
| LEG-09 | No runtime persistence | No trial, no dry-run evidence, no water accounting | Daily runtime counters persisted to NVS; included in state snapshots |
| LEG-10 | Blocking serial polling in main loop | Not relevant to MQTT, but blocking calls would starve control | Cooperative `asyncio` design; MQTT never blocks the control loop; watchdog |
| LEG-11 | No command expiry/idempotency | Replayed stale commands could start pumps | 30 s TTL, `cmd_id` dedupe cache, state machine |
| LEG-12 | No rain → fish top-up guard | Unsafe water could be sent to fish | No plumbing action exists; app and firmware expose no such command |

**Do not deploy the legacy file to a real pump system.** It is a starting reference for pin choices and simple control logic only.

---

## 3. Requirements

### 3.1 Functional requirements

| ID | Requirement |
|---|---|
| ROB-F-01 | Sample four soil probes, four IR sensors, DHT11, DS18B20, rain float, sump float, and E-stop feedback with per-sensor validity. |
| ROB-F-02 | Drive irrigation pumps Z1–Z4, mist maker, aquaponics return pump, aerator, and one spare channel through safe drivers. |
| ROB-F-03 | Run automatic irrigation and mist rules locally with hysteresis, max run time, soak cooldown, daily cap, and safety blocks. |
| ROB-F-04 | Publish full state snapshots over MQTT/TLS; receive commands and config; publish acknowledgements and events. |
| ROB-F-05 | Persist daily runtime counters, mode, config version/hash, and boot count; restore safely after power loss. |
| ROB-F-06 | Support AUTO, MANUAL, and MAINTENANCE modes with the transitions in §8. |
| ROB-F-07 | Raise and clear local alarms and events with reason codes; mirror them in state snapshots and MQTT events. |
| ROB-F-08 | Support calibration constants for each soil probe and a tank-temperature offset. |
| ROB-F-09 | Keep IR informational: log rate-limited detection events, never actuate from IR. |
| ROB-F-10 | Expose raw + calibrated readings and applied config version in state so the app can detect drift/staleness. |

### 3.2 Safety requirements (hard, testable)

| ID | Safety rule | Enforcement | Verification |
|---|---|---|---|
| **SAFE-01** | Low rain water blocks all irrigation pumps. Any running irrigation stops within one control cycle (≤200 ms after debounce). New irrigation commands are rejected with `LOW_RAIN_WATER`. | Edge logic + direct GPIO 36 float, fail-safe open = low | Logic test + simulator + HITL lift float |
| **SAFE-02** | Sump low blocks the aquaponics return pump; a running return pump stops within one control cycle; commands cannot start it. | Edge logic + MCP23017 GPB0, fail-safe | Logic test + HITL |
| **SAFE-03** | E-stop engaged physically removes power from irrigation pumps, mist maker, and return pump. Aerator stays powered. The edge detects the E-stop through the second NC contact and blocks all pump/mist/return commands with `E_STOP_ENGAGED`. | Hardware NC contact + GPB1 sense | HITL TP-07; logic test |
| **SAFE-04** | Aerator is fail-safe ON: its relay K7 is wired through NC, is de-energised at reset/power loss/expander fault, and only energises to pause aeration. Pause is allowed only in MAINTENANCE, max 600 s, auto-resume on expiry or mode exit, and never when `livestock_mode=live`. | Hardware NC + firmware state machine | HITL TP-08; logic test |
| **SAFE-05** | Aeration pause must not be possible from ordinary manual-run UI or by a stale/replayed command. | Command validation + TTL + maintenance mode + bounded duration | Contract + logic test |
| **SAFE-06** | All relay/driver inputs are pulled inactive (10 kΩ pulldown) so reset/power-up leaves irrigation, mist, return pump, and spare off, and aerator on through NC. | Hardware + firmware asserts outputs low before enabling | HITL TP-04/TP-05 |
| **SAFE-07** | Any MCP23017/I²C fault blocks all actuation except the hardware fail-safe aerator ON. Irrigation, mist, and return pump stop; state/alerts report `IO_EXPANDER_FAULT`. | Firmware + hardware defaults | HITL TP-09; logic test |
| **SAFE-08** | DHT invalid → mist off immediately; mist automation stays disabled until valid. | Edge logic | Logic test |
| **SAFE-09** | Soil sensor invalid → no automatic watering for that zone. Manual watering remains possible if no other safety block. | Edge logic | Logic test |
| **SAFE-10** | Automatic irrigation run is clamped to `max_run_s` (default 8 s); manual run is clamped to 60 s; fixed-time trial schedule run is clamped to 60 s. No path can latch a pump on indefinitely. | Edge logic + command validation | Logic test |
| **SAFE-11** | Automatic irrigation start requires soak cooldown elapsed (default 300 s) and daily runtime below cap (default 360 s). | Edge logic | Logic test |
| **SAFE-12** | Commands expire. Commands received without a synchronised clock are rejected (`CLOCK_UNSYNCED`). Duplicate `cmd_id` is not re-executed. | Edge logic | Contract + simulator test |
| **SAFE-13** | No automatic or remote path connects the rain cistern to the fish tank. | Product/contract absence + plumbing design | Code/UI review |
| **SAFE-14** | Watchdog resets a hung controller. On boot, outputs stay inactive, aerator is on, mode becomes MANUAL, and no automatic or manual pump restarts until control loop and sensor validity checks pass. | WDT + boot sequence | HITL power-cycle test |
| **SAFE-15** | Pause return pump is allowed only in MAINTENANCE, `livestock_mode=model`, max 600 s, auto-resume; rejected when `live`. | Firmware + RPC + app | Contract + logic test |

### 3.3 Non-functional requirements

| ID | Requirement |
|---|---|
| ROB-NF-01 | Control loop period ≤ 200 ms; safety reactions ≤ 1 control cycle after debounce. |
| ROB-NF-02 | Command ack ≤ 1 s after MQTT receipt; state snapshot every 5 s (QoS 0), retained state every 30 s or immediately on important changes (QoS 1). |
| ROB-NF-03 | Survive 24 h continuous operation, Wi-Fi drops, broker disconnects, and power cycles without losing config/counters (within the persistence interval). |
| ROB-NF-04 | Watchdog 30 s, fed only by the main loop when critical tasks have run recently. |
| ROB-NF-05 | Boot-to-safe-outputs at reset (hardware), controller init ≤ 5 s, first telemetry ≤ 10 s after Wi-Fi connects. |
| ROB-NF-06 | Logic modules testable on CPython with fake HAL; hardware modules isolated. |
| ROB-NF-07 | TLS 1.2+ on MQTT; credentials and Wi-Fi secrets stored in NVS, never logged. |
| ROB-NF-08 | Enclosure protects electronics from splashes; cable glands and drip loops on every field cable. |
| ROB-NF-09 | No GPIO direct drive of pumps, mist maker, or relay coils. Only driver inputs. |
| ROB-NF-10 | Memory budget: ESP32 classic WROOM-32; avoid dynamic JSON blow-up; snapshot serialization under ~2 KB per publish; no OTA in H0. |

---

## 4. Architecture and topology

### 4.1 Decision: one ESP32 + MCP23017

| Option | Pros | Cons | Decision |
|---|---|---|---|
| **One ESP32 + MCP23017** | Keeps existing pin map, one firmware/MQTT client/config, fewer failure domains, lowest cost, fits 24 h | I²C expander is a single point for return pump, aerator control, sump float, and E-stop sense; mitigated by fail-safe defaults and `IO_EXPANDER_FAULT` handling | **Selected** |
| Two ESP32s | Physical isolation of aquaponics life support; more direct pins | Two firmware images, two provisioning/config/telemetry paths, more cost and wiring, slower H0 | Rejected for Rev B; documented as future scale variant |
| ESP32 only, no expander | Simplest hardware | Not enough safe pins for return pump, aerator, sump float, E-stop sense; extra pins are strapping/input-only conflicts | Rejected |

### 4.2 Block diagram

```mermaid
flowchart TB
    subgraph SENS["Sensors - all 3.3 V logic"]
        SOIL[4x soil probes<br/>ADC1 GPIO 32/33/34/35]
        IR[4x IR sensors<br/>GPIO 25/26/27/39]
        DHT[DHT11<br/>GPIO 4]
        RAIN[Rain tank low float<br/>GPIO 36, fail-safe]
        TANK[DS18B20 tank temp<br/>GPIO 5, 4.7k pull-up]
        SUMF[Sump low float<br/>MCP GPB0, fail-safe]
        ESTOP[E-stop sense NC<br/>MCP GPB1, fail-safe]
    end

    subgraph CTRL["Control unit - splash-protected enclosure"]
        ESP[ESP32-WROOM-32 DevKit<br/>MicroPython asyncio<br/>safety + rules + MQTT/TLS]
        MCP[MCP23017 0x20<br/>I2C SDA21/SCL22<br/>GPA outputs, GPB inputs]
        RLY[8-channel active-high driver board<br/>K1..K8, 10k pulldowns on inputs]
        ESP -->|I2C| MCP
        ESP -->|GPIO16/17/18/19/23| RLY
        MCP -->|GPA0/GPA1/GPA2| RLY
    end

    SOIL --> ESP
    IR --> ESP
    DHT --> ESP
    RAIN --> ESP
    TANK --> ESP
    SUMF --> MCP
    ESTOP --> MCP

    RLY -->|K1-K4 NO| P1[Irrigation pumps Z1-Z4]
    RLY -->|K5 NO| MIST[Mist maker module]
    RLY -->|K6 NO| RET[Aquaponics return pump]
    RLY -->|K7 NC fail-safe| AIR[Aerator]
    RLY -->|K8 NO| SPARE[Spare - disabled]

    PWR[12 V SELV PSU + fuses + E-stop] --> RLY
    BUCK[12 V to 5 V buck] --> ESP
    BUCK --> RLY
    ESP -->|3.3 V| SENS
    ESP -->|3.3 V| MCP
```

### 4.3 Pin map (Rev B recommended)

| Function | ESP32 GPIO / expander pin | Direction / electrical | Rev A legacy | Notes |
|---|---|---|---|---|
| Soil probe zone 1 | GPIO 32 (ADC1_CH4) | Analog in 0–3.3 V, RC filter | GPIO 32 | ADC1 is usable while Wi-Fi is active |
| Soil probe zone 2 | GPIO 33 (ADC1_CH5) | Analog in | GPIO 33 | Same |
| Soil probe zone 3 | GPIO 34 (ADC1_CH6) | Analog in, input-only | GPIO 34 | No internal pull-up/down; not needed |
| Soil probe zone 4 | GPIO 35 (ADC1_CH7) | Analog in, input-only | GPIO 35 | Same |
| DHT11 data | GPIO 4 | 1-wire bidirectional, 3.3 V | GPIO 4 | 10 kΩ pull-up to 3.3 V (module often includes it) |
| IR zone 1 | GPIO 25 | Digital in, active-low | GPIO 25 | Internal pull-up enabled |
| IR zone 2 | GPIO 26 | Digital in, active-low | GPIO 26 | Internal pull-up enabled |
| IR zone 3 | GPIO 27 | Digital in, active-low | GPIO 27 | Internal pull-up enabled |
| IR zone 4 | **GPIO 39** | Digital in, input-only, active-low | GPIO 14 | **Remapped.** External 10 kΩ pull-up + optional 100 nF; GPIO 14 left unconnected |
| DS18B20 DQ | GPIO 5 | 1-Wire, 3.3 V | — | 4.7 kΩ pull-up DQ–3.3 V; 3-wire mode, not parasite power |
| Rain tank low float | GPIO 36 | Digital in, input-only, fail-safe | — | External 10 kΩ pull-up + 100 nF; LOW = water OK, HIGH = LOW_WATER/open |
| I²C SDA | GPIO 21 | I²C, 3.3 V | — | 4.7 kΩ pull-up to 3.3 V |
| I²C SCL | GPIO 22 | I²C, 3.3 V | — | 4.7 kΩ pull-up to 3.3 V |
| Irrigation pump Z1 driver | GPIO 16 → relay IN1 → K1 | Digital out, active-high | GPIO 16 | 10 kΩ pulldown at relay input. WROOM only |
| Irrigation pump Z2 driver | GPIO 17 → IN2 → K2 | Digital out | GPIO 17 | Same |
| Irrigation pump Z3 driver | GPIO 18 → IN3 → K3 | Digital out | GPIO 18 | Same |
| Irrigation pump Z4 driver | GPIO 19 → IN4 → K4 | Digital out | GPIO 19 | Same |
| Mist maker driver | GPIO 23 → IN5 → K5 | Digital out | GPIO 23 | 10 kΩ pulldown; K5 NO contact switches mist supply on the E-stop bus |
| Return pump driver | MCP GPA0 → IN6 → K6 | Digital out (expander) | — | 10 kΩ pulldown; K6 NO; on E-stop-switched 12 V bus |
| Aerator driver | MCP GPA1 → IN7 → K7 | Digital out (expander) | — | 10 kΩ pulldown; **K7 NC**; on separate always-hot fused branch; relay de-energised = aerator ON |
| Spare driver | MCP GPA2 → IN8 → K8 | Digital out (expander) | — | K8 NO; disabled in firmware/config until assigned |
| Spare | MCP GPA3 | Digital out (expander) | — | Unused |
| Sump low float | MCP GPB0 | Digital in, fail-safe, active-low | — | External 10 kΩ pull-up + 100 nF; switch closes to GND when sump OK; HIGH = SUMP_LOW/open |
| E-stop sense | MCP GPB1 | Digital in, fail-safe | — | 3.3 V → 10 kΩ → GPB1 → second NC contact → GND; HIGH = E_STOP engaged or wire open |

**Pins deliberately not used:** GPIO 0, 2, 12, 15 (strapping/boot behaviour), GPIO 6–11 (SPI flash), GPIO 14 (legacy strapping IR), GPIO 1/3 (UART0 USB serial), GPIO 13/2 for outputs (boot glitch risk). If a WROVER module is used, GPIO 16/17 are unavailable for PSRAM; move K1–K4 driver inputs to MCP23017 spare pins GPA3–GPA6 and update firmware/config before using.

**Expander pin budget:** MCP23017 has 16 I/O. Rev B uses GPA0–GPA3 (GPA2 spare, GPA3 free) and GPB0–GPB1; remaining pins are free for future sensors (flow, current, door, button) without changing the ESP32 pin map.

---

## 5. Sensor plan

### 5.1 Summary

| Sensor | Qty | Measures | Interface / pin | Sample rate | Valid range / calibration | Failure behaviour |
|---|---|---|---|---|---|---|
| Capacitive soil moisture probe | 4 | Relative soil moisture 0–100% | ADC1 GPIO 32/33/34/35 via 10 kΩ + 100 nF RC | Every 2 s, median of 7 | Per-probe dry/wet counts; require dry − wet ≥ 300; raw within 500–4000; moisture clamp 0–100 | `valid=false` → no auto watering for that zone; alert after 30 s |
| IR obstacle/proximity sensor | 4 | Entry/row activity (boolean) | GPIO 25/26/27/39, active-low | Every 100 ms; event rate-limited 1 per 10 s | Debounce 100 ms | `valid=false` only if pin read fails; informational only |
| DHT11 | 1 | Air temperature °C, relative humidity % | GPIO 4, 3.3 V | Every 2 s (DHT11 minimum 1 s) | −10…60 °C, 5…95% RH from datasheet; any exception invalid | Mist OFF immediately; alert `DHT_FAULT` after 3 consecutive failures; clears after 3 valid reads |
| Rain-tank float switch | 1 | Low stored irrigation water | GPIO 36, fail-safe | Every 100 ms; debounce 3 s | Closed to GND = OK; open = LOW_WATER/FAULT | Immediate irrigation block; alert `LOW_RAIN_WATER`; recovery after 5 s stable OK |
| DS18B20 waterproof probe | 1 | Fish-tank water temperature °C | GPIO 5, 1-Wire, 3.3 V, 4.7 kΩ pull-up | Every 5 s, 12-bit | −5…50 °C plausible; CRC required; optional offset ±3 °C | `valid=false`; `TANK_TEMP_*` alarm not evaluated; alert `SENSOR_INVALID`? Use `TANK_TEMP_SENSOR_FAULT`; no automation depends on it |
| Sump low-level float | 1 | Sump water present | MCP23017 GPB0, fail-safe | Every 200 ms; debounce 3 s | Closed to GND = OK; open = SUMP_LOW/FAULT | Return pump blocked/stopped; alert `SUMP_LOW`; recovery after 5 s stable OK |
| E-stop auxiliary NC contact | 1 | E-stop latch state | MCP23017 GPB1, fail-safe | Every 100 ms; debounce 200 ms | Closed to GND = released/OK; open = ENGAGED/FAULT | Block all pump/mist/return actuation; alert `E_STOP_ENGAGED`; aerator stays on |

**Sensors deliberately not in Rev B baseline:** flow sensor (optional future), dissolved oxygen probe (future live-stock), pH/ammonia/nitrite electronic probes (manual test kit only; electronic probes are expensive and need maintenance), RTC (future), current/airflow sensor for aerator (required before live fish), local display (future).

### 5.2 Soil moisture probes

- **Preferred type:** capacitive probe (corrosion-resistant). If the supplied probes are resistive, they may be used only for the H0 demo with short-term readings; they corrode under continuous DC bias and are not acceptable for a pilot. Rev B specifies capacitive.
- **Placement:** in the root zone of each soil bed, 50–70 mm deep in a small model bed (mid-root depth in a real bed), midway between the plant stem and a drip outlet — not directly beside the emitter (local saturation causes false “wet” readings), not against the container wall (air gaps), not in standing water.
- **Power:** 3.3 V only. Never power a 5 V-only module from 5 V and feed its analog output into the ESP32. If a module requires 5 V, use a divider/buffer so ADC ≤ 3.3 V; verify with a multimeter before connecting.
- **Signal conditioning:** 10 kΩ series resistor from AOUT to ADC pin + 100 nF from ADC pin to GND (RC low-pass, protects ADC from cable noise/ESD). Keep sensor cable away from pump cables; use shielded 3-core cable if longer than 1 m; ground shield at controller only.
- **Sampling:** discard first conversion; read 7 values ~4 ms apart; use the median (rejects spikes from relay switching). Convert with per-zone calibration:
  `pct = clamp(100 × (raw − dry_raw) / (wet_raw − dry_raw), 0, 100)` — works for either polarity as long as dry ≠ wet.
- **Validity:** raw outside 500–4000 → invalid; `abs(dry_raw − wet_raw) < 300` → calibration invalid → invalid; probe stuck at a rail (near 0 or 4095) → invalid. Do not raise a soil-dry alarm for invalid data; raise `SOIL_SENSOR_FAULT` after 30 s invalid.
- **Interpretation:** this is a **relative moisture index**, not volumetric water content. The app labels it as calibrated relative index. Do not present it as a lab-grade soil measurement.
- **Calibration procedure:**
  1. Dry calibration: insert probe into dry, representative soil/media (or dry air for a model) for 5 min; record raw median over 10 readings as `dry_raw`.
  2. Wet calibration: saturate the same media, let free water drain for 10 min, insert probe in the same way; record `wet_raw`.
  3. Ensure `dry_raw > wet_raw` for typical capacitive modules and separation ≥ 300 counts. Save per zone with actor/time.
  4. Verify: dry reading ≤ 10%, saturated reading ≥ 90%, intermediate soil ≈ 40–60%.
- **Fault handling:** `valid=false` → no automatic pump start for that zone; if a pump is already running in AUTO, stop when validity is lost (safe). Manual watering is allowed if no other safety block, with a visible warning chip.

### 5.3 IR proximity sensors

- Four sensors at the model greenhouse/field entrance and crop-row boundaries (one per zone boundary for wiring convenience). They detect movement/intrusion only.
- **No farm action is triggered by IR.** Firmware logs a rate-limited `ir.detected` event and shows an activity timestamp in the app. It must not start pumps, stop aeration, trigger mist, or raise a critical alert.
- **Wiring:** 3.3 V, GND, OUT active-low to GPIO 25/26/27; zone 4 to GPIO 39 with external 10 kΩ pull-up (input-only pin has no internal pull-up) and 100 nF. Adjust each module’s sensitivity potentiometer in situ; avoid pointing at reflective surfaces or direct sunlight.
- **Debounce/filter:** 100 ms stable state; event emitted on rising edge of detection with 10 s minimum per sensor.
- **Validity:** pin reads are always valid; if a sensor is powered down its output may float and read false/true randomly, which is indistinguishable from real detections. Treat IR as low-trust, informational data.

### 5.4 DHT11 air temperature and humidity

- **Placement:** shaded, ventilated at crop-canopy height; use a radiation shield or a small white louvered cover if in a bright exhibit. Keep away from direct sun, ESP32/relay heat, pump motors, and the mist stream. Mount on a short bracket outside the electronics box, cable through a gland with a drip loop.
- **Wiring:** 3.3 V, GND, DATA to GPIO 4 with 10 kΩ pull-up to 3.3 V (most 3-pin modules include it; verify). Cable ≤ 1 m recommended; 2 m maximum with a twist/shield for the model.
- **Sampling:** every 2 s; catch all exceptions; do not sample during the same 10 ms window as relay switching if avoidable.
- **Validity/alert:** mark invalid on any exception or out-of-datasheet range; turn mist OFF immediately; raise `DHT_FAULT` after 3 consecutive failures; clear after 3 consecutive valid reads. Alert hysteresis prevents flapping.
- **Use:** mist automation only. It is indicative; DHT11 accuracy (±2 °C, ±5% RH typical) is not suitable for safety, livestock, or compliance claims. Future upgrade: SHT31/DHT22 on I²C (optional, not baseline).

### 5.5 DS18B20 fish-tank water temperature

- **Placement:** submerged in the fish tank, at least 50 mm below the lowest normal water level, away from the tank wall, heater (none), return-pump outlet, and aerator bubbles. Secure the stainless/plastic probe with a cable clip; strain-relieve the cable at the tank rim; drip loop before entering the enclosure.
- **Wiring:** 3-wire (VDD 3.3 V, GND, DQ GPIO 5) with 4.7 kΩ DQ–3.3 V. Do not use parasite power. Shielded cable if > 2 m; shield drain to GND at controller only. 100 nF across VDD–GND near the probe if noise is observed.
- **Sampling:** request conversion, wait 750 ms asynchronously, read scratchpad, verify CRC, apply stored offset. Every 5 s. Reject readings outside −5…50 °C or with bad CRC. If two consecutive reads fail → `valid=false`, add event; alert `TANK_TEMP_SENSOR_FAULT` after 15 s invalid; clear after 3 valid reads.
- **Use:** informational + configured warning band (default 22–30 °C, warning hysteresis 0.5 °C). **No automatic heating or cooling**. Peltier is not integrated. The band is a placeholder and must be set for the species; app displays “confirm for your fish”.
- **Calibration:** compare with a trusted thermometer in the same water; set offset = reference − measured, clamp ±3 °C; save and audit. Re-verify every 6 months or after probe replacement.

### 5.6 Rain-cistern low-water float (fail-safe)

- **Orientation:** mount so the switch is **closed when water is above the low mark**, and **opens when water falls below it or the wire breaks/is unplugged**.
- **Circuit:** 3.3 V → 10 kΩ → GPIO 36 node → float switch COM; switch NO (chosen so it is closed in the normal/up position) → GND. 100 nF from GPIO 36 to GND. Result: LOW = water OK; HIGH = LOW_WATER or broken wire/unplugged switch.
- **Debounce:** 3 s both directions; clear only after 5 s stable OK. On LOW_WATER: immediate stop of all irrigation pumps and rejection of new irrigation starts. It does **not** stop the aquaponics return pump, mist maker, or aerator, because those are separate water circuits in the baseline.
- **Placement:** at the low-water mark above the pump inlet, protected from splashing/float tangling, mounted to the cistern wall or a fixed rod. Verify the float cannot sink or jam.
- **Test:** lift the float to simulate low water; confirm alert within 5 s and pump block; disconnect one wire and confirm the same alert (fail-safe test); refill and confirm clear after 5 s.
- **App copy:** rain tank low = irrigation paused; refill the tank. The app must not offer fish-tank top-up from the rain tank.

### 5.7 Sump low-level float (fail-safe)

- Same electrical orientation as the rain float, but read through MCP23017 **GPB0** with external 10 kΩ pull-up to 3.3 V and 100 nF. Closed to GND = sump OK; HIGH/open = SUMP_LOW.
- Mount at the minimum safe sump level above the return-pump inlet. When low: stop/block return pump, raise `SUMP_LOW` warning/critical (H0 treats as critical because return pump is unavailable; model fish only), clear after 5 s stable OK; return pump may resume automatically in AUTO/MANUAL if no other block.
- **Expander fault:** GPB0 is unreadable, so return pump is blocked/off and alert `IO_EXPANDER_FAULT` is raised; aerator stays fail-safe on.

### 5.8 E-stop feedback

- A 2NC latching emergency-stop switch is required. First NC contact is wired in series with the pump/mist/return load bus (hardware power cut). Second NC contact provides feedback: 3.3 V → 10 kΩ → GPB1 → NC contact → GND; 100 nF at GPB1.
- Released/reset = contact closed = GPB1 LOW = OK. Pressed/latched = contact open = GPB1 HIGH = E_STOP. Broken wire = HIGH = E_STOP (fail-safe).
- Debounce 200 ms. On engagement: block irrigation, mist, and return pump; alert `E_STOP_ENGAGED`; do not touch the aerator branch. On release/reset: clear after 200 ms stable LOW; AUTO rules may resume; interrupted manual commands do not resume.
- If the selected E-stop has only one NC contact, an auxiliary contact block or a separately powered sense relay is required; do not skip E-stop feedback in a safety build.

---

## 6. Actuator and driver plan

### 6.1 Output channel table

| Channel | Relay board input | Driven by | Contact | Load | Safe state at reset | Notes |
|---|---|---|---|---|---|---|
| K1 | IN1 | GPIO 16 | NO | Irrigation pump Z1 | OFF | E-stop-switched 12 V bus; branch fuse |
| K2 | IN2 | GPIO 17 | NO | Irrigation pump Z2 | OFF | Same |
| K3 | IN3 | GPIO 18 | NO | Irrigation pump Z3 | OFF | Same |
| K4 | IN4 | GPIO 19 | NO | Irrigation pump Z4 | OFF | Same |
| K5 | IN5 | GPIO 23 | NO | Mist maker module supply | OFF | Same E-stop-switched bus **only if** mist module is 12 V; otherwise use its rated supply switched through an additional E-stop NC contact/contactor |
| K6 | IN6 | MCP GPA0 | NO | Aquaponics return pump | OFF | E-stop-switched 12 V bus; branch fuse; sump interlock |
| K7 | IN7 | MCP GPA1 | **NC** | Aerator | **ON** | Always-hot fused branch **not** cut by E-stop; relay energised only to pause aeration in MAINTENANCE |
| K8 | IN8 | MCP GPA2 | NO | Spare (disabled) | OFF | Future refill/Peltier/aux; not used in H0 |

### 6.2 Driver board requirements

- 8 channels (or 4+4 / 4+2+2 equivalent) with **active-high, 3.3 V-compatible inputs**, 5 V coils, opto-isolation preferred, flyback diodes on coils, screw terminals, and 10 kΩ pulldowns on every input. If the available board is active-low, fit 10 kΩ pull-ups and set `DRIVER_ACTIVE_HIGH=False` and invert MCP outputs in one place; verify with TP-04 before connecting pumps. Never mix assumptions.
- Relay contact rating ≥ 2× the load’s steady current and ≥ its inductive inrush; for small 12 V DC pumps, 10 A contacts are ample. For higher-current pumps, use a properly rated MOSFET module with flyback diode instead of a small relay board.
- The ESP32 GPIO or MCP23017 drives only the driver input (opto/LED/transistor), never a relay coil or load directly.
- The relay board gets 5 V coil/logic power from the 5 V buck; its logic GND is common with ESP32 GND and 5 V buck GND. Load contacts switch the 12 V load supplies; load returns go to the PSU negative star point.
- The driver board must be mounted so a relay contact failure cannot energise the aerator branch incorrectly. K7 NC wiring means a broken coil, removed jumper, or unpowered board leaves the aerator on.

### 6.3 Fail-safe aerator logic

Firmware logical state `aerator.on`:

- **Normal:** relay K7 de-energised (IN7 LOW) → NC closed → aerator powered → `on=true`, `paused=false`.
- **Maintenance pause:** only in MAINTENANCE mode, `livestock_mode=model`, 30 ≤ duration ≤ 600 s → IN7 HIGH → relay energised → NC opens → `on=false`, `paused=true`, `remaining_s` counts down. On expiry, mode exit, E-stop, reset, or communication loss → IN7 LOW → aerator ON.
- **Reset/power loss/expander fault:** MCP outputs are inputs; 10 kΩ pulldowns hold IN7 LOW; recompute: K7 de-energised → aerator ON.
- There is no current/airflow feedback sensor in Rev B. `on=true` means “power is being supplied via the fail-safe path”, not “airflow measured”. A live-stock build requires an airflow/current switch (see §14.1).

### 6.4 Return pump logic

- **Normal:** IN6 HIGH in AUTO or MANUAL, subject to: E-stop released, sump OK, expander healthy, not in maintenance pause, and not `livestock_mode` restrictions. It is life-support-adjacent and default ON; a manual mode switch does not stop it.
- **Pause:** MAINTENANCE + `livestock_mode=model` + duration ≤ 600 s only; auto-resume on expiry/mode exit. Rejected in `live` mode.
- **Blocks:** `SUMP_LOW`, `E_STOP_ENGAGED`, `IO_EXPANDER_FAULT` → IN6 LOW, K6 off.

### 6.5 Irrigation pumps and mist maker

- **Pumps:** each zone pump runs only from AUTO rule, manual `run_actuator` command, or H1 fixed trial schedule; always clamped by `max_run_s`/manual 60 s; always blocked by `LOW_RAIN_WATER`, `E_STOP_ENGAGED`, `IO_EXPANDER_FAULT`, and (for AUTO) invalid sensor/daily cap/cooldown. Pumps must be primed and must not run dry. Keep pump inlets below the rain tank low-water mark and inside a strainer.
- **Mist maker:** ultrasonic modules must never run without water in their cup. Rev B has no cup-level sensor; the safety case relies on max 30 s run, 60 s cooldown, physical cup-level check before each demo, and DHT-fault shutdown. For a pilot, add a cup low-level sensor or a self-contained mist maker with built-in dry-run protection. Keep the mist stream away from the DHT11, ESP32 enclosure, and relay board. Use the water type specified by the module manufacturer to avoid scale/mineral buildup.
- **Mist and rain tank:** baseline assumes the mist cup is manually filled / self-contained. If it is fed from the rain cistern, wire its enable through the same `LOW_RAIN_WATER` block and update the app copy.

### 6.6 Emergency stop and load bus

- The E-stop first NC contact is in series with the +12 V feed to the pump/mist/return bus. It does **not** cut the aerator branch, the ESP32/5 V logic, or sensors. So pressing E-stop stops watering and mist and the return pump, while aeration continues.
- If the mist maker is not a 12 V module, its supply must also be cut by the E-stop through an additional NC contact or contactor; the baseline 2NC switch has one NC for the 12 V bus and one for sense. Use a 3NC/4NC contact block or a contactor if needed. This is a **hardware build gate** before powering the mist module.
- Label the switch “PUMP/MIST STOP — AERATOR STAYS ON” (English; add Hindi/Telugu labels for the exhibit).
- Do not put mains voltage through the E-stop on the low-voltage side; the mains adapter stays upstream and outside the enclosure.

---

## 7. Edge control logic and limits

### 7.1 Default parameters (Rev B)

| Parameter | Default | Allowed range | Notes |
|---|---|---|---|
| `irrigation.on_below_pct` | 35 | 20–50 | Start auto watering at or below |
| `irrigation.off_above_pct` | 55 | 40–80, and ≥ on + 10 | Hysteresis must be ≥ 10 points |
| `irrigation.max_run_s` | 8 | 3–30 (hard cap 60) | Auto run clamp |
| `irrigation.cooldown_s` | **300** | 30–3600 | Soak time after stop before next auto start; legacy was 30 |
| `irrigation.max_runtime_per_day_s` | 360 | 60–1800 | Per zone; additional automatic starts blocked and alert/counter flag |
| `irrigation.manual_max_s` | 60 | fixed | Command validation; presets 10/30/60 s |
| `mist.on_below_rh` | 55 | 30–70 | DHT11 reading |
| `mist.off_above_rh` | 65 | 50–90, and ≥ on + 5 | |
| `mist.max_run_s` | 30 | 5–60 | |
| `mist.cooldown_s` | 60 | 30–600 | |
| `mist.max_runtime_per_day_s` | 1200 | 60–3600 | |
| `aquaponics.aerator_pause_max_s` | 600 | 60–600 | Maintenance + model only |
| `aquaponics.return_pump_pause_max_s` | 600 | 60–600 | Maintenance + model only |
| `sampling.sensor_ms` | 2000 | 1000–5000 | |
| `sampling.temp_ms` | 5000 | 2000–30000 | DS18B20 |
| `sampling.state_publish_s` | 5 | 2–60 | Non-retained snapshot |
| `sampling.state_retain_s` | 30 | 10–300 | Retained snapshot cadence / on change |
| `float_debounce_ms` | 3000 | fixed | Rain and sump low; clear 5 s stable |
| `estop_debounce_ms` | 200 | fixed | |
| `tank_temp_min_c` / `max_c` | 22 / 30 | 5–40 / min+2–45 | Warning band only; verify for species; 0.5 °C hysteresis |
| `command_ttl_s` | 30 | fixed | Backend + device |
| `livestock_mode` | `model` | `model` / `live` | From site config; live blocks return-pump pause and upgrades offline alert |
| `timezone` | `Asia/Kolkata` | IANA/POSIX string | For schedules/trial (H1); threshold rules do not need clock |
| `driver_active_high` | true | bool | Must match hardware; bench-verified |

### 7.2 Control loop (every 100 ms; sensor tasks at their own cadence)

```text
loop every 100 ms:
  feed_watchdog_if_tasks_healthy()
  now = ticks_ms()

  if due(now, 2000):  read_soil_all(); read_dht(); read_ir()
  if due(now, 5000):  read_tank_temperature()
  if due(now, 100):   read_rain_float(); read_estop_sense()
  if due(now, 200):   read_sump_float()
  update_debounce_and_alarm_states(now)
  handle_expander_health(now)
  handle_mode_and_command_deadlines(now)
  apply_safety_blocks()                  # hard overrides first
  if mode == AUTO:      run_auto_rules(now)
  elif mode == MANUAL:  run_manual_deadlines(now)   # commands run_for are timed; no latching
  else:                 run_maintenance_limits(now) # mode MAINTENANCE
  if mode == MAINTENANCE: allow bounded pauses only
  drive_outputs()
  update_runtime_counters(now)
  if due(now, 5000): publish_state(retain=False)
  if due(now, 30000) or state_changed_importantly(): publish_state(retain=True)
  if due(now, 60000): persist_counters_if_changed()
```

**Order matters:** safety blocks are computed before rules and before outputs. A manual command never bypasses `apply_safety_blocks()`.

### 7.3 Hard overrides (computed every cycle, highest priority)

```text
blocks = {}
if expander_fault:        blocks += {irrigation, mist, return_pump, spare}   # aerator stays ON
if e_stop_engaged:        blocks += {irrigation, mist, return_pump, spare}
if rain_tank_low:         blocks += {irrigation}
if sump_low:              blocks += {return_pump}
if estop_unknown:         blocks += {irrigation, mist, return_pump, spare}
# DHT invalid blocks only mist automation and mist manual runs? -> mist OFF (SAFE-08)
if not dht_valid:         blocks += {mist}
# Soil invalid blocks only automatic watering for that zone (handled in AUTO rules)
# Aerator has no normal block: it is ON unless a valid maintenance pause is active
```

On any new block: immediately set affected outputs OFF, cancel affected manual commands (mark failed/rejected), and publish an event `alarm.raised` + an immediate retained state. On block clear: evaluate normal rules again in AUTO; manual commands never resume.

### 7.4 Automatic irrigation rules (AUTO only)

For each zone `z` with `enabled`, valid sensor and valid calibration:

```text
if pump[z] is ON:
    if moisture[z] >= off_above or run_elapsed >= max_run_s or blocked(z):
        stop_pump(z, reason)
        cooldown_started[z] = now
        # stopping due to threshold satisfies hysteresis; stopping due to max_run
        # still requires full cooldown before another auto start
elif not blocked(z):
    if moisture[z] <= on_below
       and now - cooldown_started[z] >= cooldown_s
       and runtime_today[z] < max_runtime_per_day_s:
        start_pump(z, "auto")
```

- If `runtime_today[z] >= max_runtime_per_day_s`, do not start; expose `blocked_by = "DAILY_LIMIT"` in state (not a persistent alert by default; app shows helper). Raise a warning once per day if dry persists? H1; H0 state flag is enough.
- On invalid sensor: stop an active auto pump for that zone; set `blocked_by = "SENSOR_INVALID"`; no auto start. Manual runs remain allowed (SAFE-09).
- On `LOW_RAIN_WATER`: all active irrigation pumps stop immediately, regardless of source; `blocked_by = "LOW_RAIN_WATER"`.
- Cooldown runs from any pump stop (auto or manual) to avoid immediate auto re-trigger after a manual run; manual commands themselves ignore cooldown but cannot exceed 60 s and still respect safety blocks.

### 7.5 Mist rules (AUTO only)

```text
if not dht_valid: stop_mist("DHT_INVALID")
elif mist is ON:
    if humidity >= off_above or run_elapsed >= max_run_s:
        stop_mist(reason); cooldown_started = now
else:
    if humidity <= on_below
       and now - cooldown_started >= cooldown_s
       and runtime_today < max_runtime_per_day_s:
        start_mist("auto")
```

E-stop/expander fault override stops mist immediately. Mist is not blocked by rain float in baseline (separate cup); DHT invalid blocks it. Manual mist runs (H1 UI; API supports 5–30 s) are allowed only in MANUAL/AUTO, blocked by DHT invalid, E-stop, expander fault, and not in MAINTENANCE.

### 7.6 Aquaponics default states

- **Return pump:** in AUTO or MANUAL, requested ON unless `blocks` contains `return_pump` or a valid maintenance pause is active. In MAINTENANCE, keep ON unless explicitly paused (model only, ≤600 s). In `live` mode, pause commands are rejected.
- **Aerator:** requested ON always. `pause_aerator` only in MAINTENANCE + model + duration 60–600 s; auto-resume. `aerator.on=false` is possible only while `paused=true`; any other path that would set `on=false` is a bug. On block/exit/reset, force relay de-energised (ON).
- Mode changes: entering MAINTENANCE does not itself stop pumps; it pauses automatic rules; app must show that return/aerator remain on. Exiting MAINTENANCE clears pauses and restores return pump/aerator.
- Leaving AUTO to MANUAL: irrigation/mist auto rules stop (any running auto pump stops immediately), return pump and aerator remain ON. This is a common misunderstanding; the UI must state it.

### 7.7 Daily runtime counters and clock

- Counters exist per actuator (irrigation Z1–Z4, mist, return pump, aerator) with `day`, `runtime_s`, persisted to NVS at most every 60 s and on every stop, so flash wear is bounded.
- If the clock is synchronised: `day` = local date in site timezone; counters reset on local midnight.
- If the clock is not synchronised (no Wi-Fi/NTP yet): counters use the last persisted `day` if present; if none, use a boot-relative counter and publish `clock_synced=false`, `day=null`. Daily caps use these counters. Schedules do not run. Commands are rejected (`CLOCK_UNSYNCED`). Once synced, counters roll to the correct local day.
- Telemetry includes `today_runtime_s` and `day`; worker upserts `actuator_daily`. Missed MQTT messages do not lose runtime because the next snapshot carries the counter.

### 7.8 Command validation at the edge

For every inbound `cmd`:

1. Parse JSON; reject malformed/large payloads (`INVALID_COMMAND`).
2. Require `schema == 1`, `cmd_id`, `type`, `target` (if applicable), `expires_at`, valid integer duration.
3. Require `clock_synced == true`; otherwise reject `CLOCK_UNSYNCED`.
4. If `now_utc > expires_at` → reject `COMMAND_EXPIRED`.
5. If `cmd_id` in dedupe cache → re-send stored ack; do not execute again.
6. Check allowed type/target/mode/duration ranges → reject with specific reason (`DURATION_EXCEEDS_LIMIT`, `MODE_NOT_ALLOWED`, `UNKNOWN_TARGET`, `LIVESTOCK_PROTECTED`, `MAINTENANCE_REQUIRED`, etc.).
7. Compute blocks; if target blocked → reject with block reason.
8. Accept: store in dedupe cache (last 32 IDs for 10 min), publish ack `accepted`, begin action.
9. On action start/stop/completion, publish events and ack `completed`/`failed` as specified in doc 05. For `run_actuator`, a timer stops the pump at `duration_s` even if no further message arrives.
10. `stop_actuator` is always accepted for an active target except malformed/expired; it may stop a running manual action. `stop_irrigation` stops all irrigation + mist, never return/aerator.

### 7.9 Configuration validation at the edge

- Validate full config against bounds in doc 05 §6. If invalid or hash mismatch → reject with `CONFIG_INVALID`, keep the previous valid config, publish `config_ack` rejected, alert `CONFIG_REJECTED` (warning) to operator.
- Apply atomically; persist to NVS with version/hash before acknowledging. If NVS write fails, do not apply; reject `STORAGE_ERROR`.
- On first boot with no stored config, use compiled safe defaults and report `config_version=0` until the backend publishes version 1.

---

## 8. State machines

### 8.1 System mode

```mermaid
stateDiagram-v2
    [*] --> BOOT
    BOOT --> SELF_TEST: outputs safe; aerator NC on
    SELF_TEST --> MANUAL: boot ok, mode MANUAL (safe default)
    SELF_TEST --> MANUAL: boot ok, restore stored mode AUTO if valid
    MANUAL --> AUTO: command set_mode AUTO (online, clock synced)
    AUTO --> MANUAL: command set_mode MANUAL
    AUTO --> MAINTENANCE: enter_maintenance (owner/operator)
    MANUAL --> MAINTENANCE: enter_maintenance (owner/operator)
    MAINTENANCE --> AUTO: exit_maintenance / timeout restore previous AUTO
    MAINTENANCE --> MANUAL: exit_maintenance / timeout restore previous MANUAL
    AUTO --> MANUAL: invalid config / repeated expander fault
    note right of MAINTENANCE
      Aerator pause and return-pump pause allowed here only,
      livestock_mode=model, bounded <= 600 s, auto-resume.
      Reboot during maintenance always boots to MANUAL.
    end note
```

- **BOOT/SELF_TEST:** outputs inactive (pumps/mist/return off, aerator on via NC); initialise I²C, MCP23017 (write outputs low before configuring as outputs), sensors, NVS, Wi-Fi, SNTP; if expander fails, raise `IO_EXPANDER_FAULT` and continue in MANUAL with all actuation blocked.
- **Stored mode:** mode is persisted on each change. A stored `MAINTENANCE` is never restored; boot goes to MANUAL and emits `maintenance_aborted_on_boot`.
- **MAINTENANCE timeout:** not strictly required (no RTC); app or device may auto-exit after 30 min by uptime if desired. Bounded pauses always auto-resume regardless of mode. H1 UI shows exit action.

### 8.2 Command lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: app RPC request_command
    pending --> sent: worker publishes MQTT cmd
    pending --> expired: now > expires_at before publish
    pending --> failed: publish error
    sent --> accepted: device ack accepted
    sent --> rejected: device ack rejected(reason)
    sent --> expired: now > expires_at, no accept
    accepted --> running: device state shows action active
    accepted --> completed: ack completed (for short atomic actions)
    running --> completed: duration elapsed / stop confirmed
    running --> failed: block interrupted action / ack failed
    accepted --> failed: ack failed
```

- Backend TTL and device `expires_at` are both 30 s. Once expired, a command must never execute even if delivered later.
- `stop_actuator` and `stop_irrigation` are high-priority: validate expiry/idempotency, then execute even if mode changed to MANUAL/MAINTENANCE.

### 8.3 Aerator pause state

```mermaid
stateDiagram-v2
    [*] --> ON: normal; relay de-energised; NC closed
    ON --> PAUSED: pause_aerator in MAINTENANCE + model + 60-600 s
    PAUSED --> ON: duration elapsed
    PAUSED --> ON: exit_maintenance / mode change
    PAUSED --> ON: E-stop / expander fault / reboot / watchdog
    PAUSED --> ON: explicit resume command
```

### 8.4 Alert lifecycle

`OPEN → ACKNOWLEDGED → RESOLVED`, or `OPEN → RESOLVED` on condition clear. Acknowledge never resolves. Device/worker may reopen a new alert instance if the condition reoccurs after resolution. Resolution on device condition clear must be stable (see debounce). Backend-generated alerts (water tests, device offline) follow doc 05 §13.

---

## 9. Firmware architecture

### 9.1 Modules

```text
firmware/
  boot.py
  main.py
  config/
    defaults.json
  farmloop/
    __init__.py
    config.py              # load/validate/apply config, version+hash
    clock.py               # SNTP, timezone, clock_synced, day key
    hal/
      board.py             # pin constants, safe boot, watchdog
      adc.py               # soil ADC sampling/filter
      dht11.py
      ds18b20.py
      float_switch.py      # rain + sump debounce
      ir.py
      mcp23017.py          # register-level driver, output/input helpers
      outputs.py           # K1..K8 mapping, logical->electrical inversion for K7
    domain/
      model.py             # plain data classes
      safety.py            # blocks, overrides, validity
      rules.py             # irrigation, mist, aquaponics logic
      modes.py             # mode transitions, maintenance pauses
      commands.py          # validation, dedupe, command state
      counters.py          # daily runtime persistence
      alarms.py            # alarm raise/clear with hysteresis
    services/
      sensors.py           # scheduled sampling
      control.py           # control loop
      telemetry.py         # state snapshot, retained/change publish
      events.py            # ring buffer, MQTT events
      mqtt_service.py      # TLS MQTT, LWT, subscribe, reconnect
      wifi_service.py      # STA connect, backoff, SNTP trigger
      provisioning.py      # H1 BLE/SoftAP; stub in H0
    store/
      nvs.py               # persisted config/mode/counters/dedupe/boot count
  tests/                   # CPython tests for domain + fake HAL
```

- **Testability:** `domain/` and pure state logic must import no `machine`, `network`, or hardware modules. HAL classes are injected. CPython tests exercise every safety rule, command path, and mode transition; MicroPython smoke test runs on the device/HITL.
- **Concurrency:** one `asyncio` control task at 100 ms, sensor sampling scheduled inside it, MQTT/Wi-Fi in separate tasks communicating via queues. MQTT publish failures never block the control task (bounded queue + drop-oldest telemetry; events use a small persistent/ring buffer and are retried). Watchdog fed only by control task when all critical tasks ran within 2 s.
- **Boot:** assert driver pins low as early as possible; init MCP (write `OLAT=0x00`, then `IODIR` outputs; configure GPB pull-ups); K7 low = aerator ON. Load persisted config; if invalid use compiled defaults; set mode MANUAL unless valid stored AUTO/MANUAL. Start Wi-Fi/MQTT after outputs are safe and control loop runs.
- **Memory/performance:** preallocate snapshot buffer; build JSON with `ujson`; avoid large f-strings in loop; publish snapshot ≤ 2 KB; disable verbose debug in production. If `MemoryError`, log boot reason and reset after forcing outputs safe.
- **Persistence:** NVS keys with CRC; write counters at most every 60 s or on stop; config on change; boot count each boot; mode on change. Unknown/corrupt NVS → safe defaults + MANUAL + event.
- **OTA:** not in H0/H1 manual; H2 signed OTA with two app partitions/rollback; verify against the exact MicroPython ESP32 build before committing. Do not claim OTA until hardware-verified.

### 9.2 MicroPython-specific implementation notes

- `asyncio` (`uasyncio` alias) is available in modern ESP32 MicroPython; pin the firmware version used by the human. Use `time.ticks_ms()` / `ticks_diff()` for monotonic intervals; wall-clock UTC only from SNTP/RTC-filtered time.
- MQTT: `umqtt.robust`/`umqtt.simple` over `ssl` with broker CA certificate; enable `clean_session=False` with client ID `fl-esp32-001` so QoS 1 commands/config queued during short disconnects are delivered (subject to broker session expiry). Check TLS certificate/hostname validation support in the chosen build; if hostname verification is unavailable, document the gap and use a broker/CA configuration that still validates the chain; do not silently switch to plaintext.
- SNTP: `ntptime.settime()` after Wi-Fi; update `clock_synced` only when RTC year is plausible (≥ 2025) and drift checks pass. Re-sync periodically.
- DHT11: `dht.DHT11(Pin(4))`, `measure()` blocks briefly; call from control task at 2 s cadence and catch `OSError`.
- DS18B20: 1-Wire driver in `rom`/`onewire` or custom; start conversion (`0x44`), wait 750 ms asynchronously, read scratchpad (`0xBE`), verify CRC8; handle absent device and bus short.
- MCP23017: write `OLAT` before changing `IODIR` to outputs; set `IOCON.BANK=0`, `SEQOP=0`; use `GPIO`/`OLAT` registers; read `GPIOB` for GPB0/GPB1; configure `GPPUB` bits 0/1 if relying on internal weak pull-ups in addition to external 10 kΩ (external is primary).
- Watchdog: `machine.WDT(timeout=30000)`; feed by control task only; if MQTT task blocks, reset should occur rather than freeze outputs.
- Reset cause: log `machine.reset_cause()`; repeated brownouts (`PWRON_RESET`/`BROWNOUT_RESET` > 3 in 10 min) → MANUAL, pumps/mist off, alert `REPEATED_RESETS`.

### 9.3 Connectivity and time

- **Wi-Fi:** station mode, 2.4 GHz only on classic ESP32; reconnect with exponential backoff (2, 4, 8, 16, 30 s + jitter). Do not block control task during connect. Store SSID/password in NVS; never log them.
- **Time:** SNTP after Wi-Fi; site timezone from config; schedules only when `clock_synced=true`. H0 has no schedules on the edge (trial is seeded/simulator); H1 adds trial fixed-time schedules.
- **Provisioning (target H1, not H0):** BLE GATT service with device info, claim challenge, Wi-Fi scan/credentials write, site token write, and status notify; short-lived token from backend; disable BLE after success; fallback SoftAP captive portal and USB serial CLI. H0 firmware is pre-provisioned via `config/secrets.py` (not committed) or serial CLI; `secrets.example.py` in repo.
- **MQTT topics/payloads:** doc 05. Device publishes LWT offline on `status`, online on connect, subscribes `cmd` and `config`, publishes `state`, `events`, `ack`, `events`, `config_ack`.

---

## 10. Power and electrical design (summary)

Full single-line and load budget are in doc 04 BP-02. Key rules:

- **Primary:** certified 12 V SELV adapter sized for all loads with ≥ 40% headroom. Example budget: 4 irrigation pumps 0.4 A each = 1.6 A; return pump 0.6 A; aerator 0.5 A; mist 1.0 A (if 12 V); total wet-load 3.7 A (44 W). Logic 5 V bus ≤ 1.2 A (relays + ESP32 + margin) ≈ 6 W / 0.9 ≈ 7 W. Total ≈ 51 W → **12 V 8 A (96 W)** supply gives ~47% headroom. **Measure actual nameplates**; if mist is not 12 V, size its own supply and E-stop arrangement; do not exceed PSU rating.
- **Protection:** F0 main 8 A slow-blow; 5 V buck branch F1 2 A; pump/mist bus F2 5 A; per-pump branch F3–F6 1 A; F7 return 1 A; F8 aerator 2 A on always-hot branch; F9 mist 1.5 A (if on 12 V bus). Fuses on the + side, as close to the source/bus as practical.
- **Buck:** 12 V → 5 V ≥ 5 A isolated/non-isolated SELV module; output 5 V to relay board VCC/VCC-JD (per board) and to ESP32 5V pin through service jumper JP1. Open JP1 before connecting USB for flashing to avoid back-feeding; add a Schottky diode if the board lacks one. Bulk capacitor 470 µF at buck output; 100 µF near relay board.
- **3.3 V:** from the ESP32 DevKit regulator to sensors, MCP23017, pull-ups. Estimate: soil 4×5 mA = 20 mA; IR 4×20 mA = 80 mA; DHT 2.5 mA; DS18B20 1.5 mA; MCP 1 mA; pull-ups ~5 mA → ~110 mA plus ESP32 Wi-Fi peaks (~240 mA). DevKit regulator must handle ≥ 500 mA total; verify board. If a weak clone brownouts, use a dedicated 3.3 V 1 A buck for sensors (common ground) rather than overloading.
- **Grounding:** star ground at PSU negative; separate high-current pump returns from sensor ground return until the star point; relay board logic GND common with ESP32/5 V buck; contacts isolate loads.
- **Noise/EMC:** flyback diodes on relay coils (on board) and DC motor suppression (0.1 µF across pump terminals if needed, or ferrite on pump leads); keep sensor cables away from pump/relay cables, cross at 90° if unavoidable; 100 nF at each ADC pin and at MCP VDD; 10 µF + 100 nF at MCP23017 VDD.
- **Safety:** mains adapter outside enclosure or in a certified sealed inlet; no mains wiring on prototyping boards; strain relief; splash-proof glands; drip loops; desiccant; keep water containers above or beside, never directly over, the electronics box.

---

## 11. Enclosure, wiring, and physical build

- **Enclosure:** IP65 ABS box ≥ 300×220×120 mm with transparent or screwed lid; DIN rail or ABS mounting plate; cable glands: 4× sensor gland (or one multi-hole grommet for sensor cables), 2× pump/load gland, 1× 12 V DC inlet gland, 1× USB/service access (keep sealed when not in use).
- **Panel layout:** 12 V inlet + F0 + E-stop terminal at top-left; 5 V buck + fuse at top-centre; ESP32 on standoffs top-right with USB accessible and antenna at the edge, not over copper; MCP23017 breakout near ESP32; relay board centre-right separated from ESP32 antenna; terminal blocks bottom rail; ferrules and numbered wire labels.
- **Cable labels:** use the harness schedule in doc 04 BP-08: `S-RAIN`, `S-SUMP`, `S-ESTOP`, `S-TANK`, `S-DHT`, `S-SOIL-1..4`, `S-IR-1..4`, `L-P1..P4`, `L-MIST`, `L-RET`, `L-AIR`, `P-12V-IN`, `P-5V`, `P-3V3`.
- **Water protection:** electronics box mounted high and away from mist/plumbing; every cable enters through a gland with a drip loop; sensors’ exposed pins/enclosures protected with heat-shrink or conformal coating (except sensing areas); no bare mains in the box; desiccant pack; drip tray under fish tank/sump.
- **E-stop placement:** on the enclosure lid or a separate small box reachable by the operator, red mushroom on yellow background, labelled in English + Hindi + Telugu. Aerator branch label: “AERATOR KEEPS RUNNING WHEN STOP IS PRESSED”.
- **Display/RTC:** not fitted in Rev B; leave I²C bus accessible via a 4-pin header (3.3 V, GND, SDA, SCL) for future display/RTC at addresses 0x27/0x3F/0x68, after checking address conflicts.

---

## 12. Commissioning, calibration, and verification

### 12.1 Bench bring-up order (HITL — do not skip)

1. **Visual/electrical inspection:** no power; verify no shorts, correct relay input pulldowns, NC wiring on K7, E-stop contacts, fuse values, polarity. Continuity-check each load branch.
2. **Logic-only power:** 12 V PSU through current-limited bench supply if available; buck output 5.0 V ±5%; ESP32 powered; no loads connected. Measure 3.3 V rail.
3. **Flash firmware:** verify boot log, mode MANUAL, outputs inactive; measure IN1–IN8 all LOW, K7 de-energised (aerator load terminal continuity through NC), K1–K6/K8 open.
4. **Expander check:** I²C scan shows 0x20; read GPIOB with E-stop released and floats in known state; lift floats/disconnect wires and verify fail-safe HIGH; verify `IO_EXPANDER_FAULT` if SDA/SCL disconnected.
5. **Sensor bench check:** soil in dry and wet media; DHT read; DS18B20 in warm/cool water against thermometer; IR with hand; validate raw/calibrated values in state JSON/logs.
6. **Driver check with low-voltage indicators first (or test lamp):** manually toggle each channel from service CLI only in MANUAL; verify K1–K4 map to Z1–Z4, K5 mist, K6 return, K7 aerator de-energised = ON and energised = paused (only via maintenance command), K8 spare.
7. **Connect pumps in water:** prime pumps; verify flow direction; check for leaks; verify low-water interlock stops each pump within 1 s; verify E-stop cuts K1–K6 and leaves K7/aerator powered.
8. **Aerator/return:** verify aerator runs at reset and after power loss; pause only with maintenance command and auto-resume after expiry (set 60 s for test); verify sump low stops return pump; verify restart after sump OK.
9. **Network:** connect Wi-Fi, verify SNTP, MQTT TLS, state snapshot, retained state, LWT offline/online, command round trip, config apply/ack, reconnect after AP disconnect.
10. **24-hour soak:** run with loads in water, cycle pumps on schedule, disconnect Wi-Fi/broker/power, verify safe recovery and counters; record results.

### 12.2 Calibration procedures

| Item | Procedure | Acceptance |
|---|---|---|
| Soil probe (per zone) | Dry and wet raw capture as §5.2; save `dry_raw`/`wet_raw` | Dry ≤10%, saturated ≥90%, separation ≥300 counts, no inversion |
| Fish tank temperature offset | Compare DS18B20 with reference thermometer after 5 min stirring; offset = ref − measured | Error ≤0.5 °C after offset; clamp ±3 °C |
| Flow rate (app/DB, not firmware) | Prime line; run pump into measuring jug for 30 s; measure volume; L/min = volume × 2; repeat 3× and average | Repeatability within ±10%; recorded per zone with actor/time; used for trial estimate |
| Float switch functional test | Raise/lower float; open wire; observe state and alert | Low-water state appears within 5 s; pump stops; open wire produces same alarm |
| E-stop functional test | Press while irrigation running; observe pump stop, aerator still running, alert; reset | Pumps stop immediately; aerator runs; E-stop alert clears on reset |
| Aerator pause test | Enter MAINTENANCE, pause 60 s, observe relay energise/app pause state, wait expiry | Aerator resumes at expiry; exiting maintenance resumes immediately; reboot resumes |
| Command TTL test | Publish expired command via test tool; publish duplicate | Expired rejected with no actuation; duplicate acked once, no second run |

### 12.3 Verification matrix

| Test ID | Type | Covers | Expected | Agent or HITL |
|---|---|---|---|---|
| UT-01 | CPython unit | Soil conversion, clamp, invalid calibration | Correct percent; invalid flagged | Agent |
| UT-02 | CPython unit | AUTO irrigation hysteresis, max run, cooldown, daily cap | Starts/stops at exact conditions; no oscillation | Agent |
| UT-03 | CPython unit | Low rain water block | Stop within one cycle; reject new starts | Agent |
| UT-04 | CPython unit | Sump low / E-stop / expander fault blocks | Correct targets blocked; aerator stays on | Agent |
| UT-05 | CPython unit | Aerator pause boundaries | Only maintenance + model + 60–600 s; auto-resume | Agent |
| UT-06 | CPython unit | Command expiry, dedupe, duration, modes, target validation | Correct reason codes, no execution after expiry | Agent |
| UT-07 | CPython unit | Mist DHT invalid and hysteresis | Mist off on invalid; starts/stops at thresholds | Agent |
| UT-08 | CPython unit | Config bounds and atomic reject | Previous config retained; reject reason | Agent |
| CT-01 | Contract test | MQTT topic/payload validation | Valid messages accepted; malformed rejected; ACLs enforced | Agent |
| SIM-01 | Simulator E2E | H0 journey with worker/DB/app | All eight steps pass | Agent |
| TP-01..TP-12 | HITL test points | See doc 04 BP-09 | Measured values recorded, signed | Human |

---

## 13. Maintenance schedule

| Interval | Task |
|---|---|
| Every demo day | Check water levels (rain tank, fish tank, sump, mist cup); inspect leaks; verify aerator bubbling; verify float moves freely; clean DHT/dust; confirm E-stop reset; check state freshness in app. |
| Weekly (pilot) | Clean soil probes; inspect cables/glands; test rain and sump floats (lift/disconnect); test E-stop; verify flow calibration; backup/export logs (H1). |
| Monthly | Tighten terminals; inspect relay contacts/heat; clean enclosure vents/desiccant; inspect pump strainers/impellers; compare DS18B20 with thermometer. |
| Every 6 months | Recalibrate soil probes and temperature offset; replace corroded probes/cables; replace desiccant; inspect PSU/buck output voltages; firmware/config review. |
| Before live fish | Complete §14.1 prerequisites; do not stock fish on model-fish hardware. |

---

## 14. Extensions and live-stock prerequisites

### 14.1 Before any live fish are added (blocking checklist)

Rev B is **not** a live-life-support system as designed. Before live stocking, all of the following are required and must be verified by a competent human:

1. Aerator actual-operation feedback (airflow switch or current sensor on the aerator) with an alert and battery-backed or independent power path; NC relay is necessary but not sufficient.
2. Return-pump run feedback (flow or current sensor) and dry-run protection reviewed.
3. Verified sump low, E-stop, and power-loss behaviour with live-safe bypass; an E-stop that stops the return pump while fish are stocked is itself a hazard — for live mode, the E-stop strategy must be redesigned (e.g., stop only irrigation/mist, keep return + aerator powered) and documented.
4. Water-quality monitoring protocol (ammonia, nitrite, pH, temperature) with test logging and stocking-density guidance from local extension/aquaculture advisor.
5. Backup power for aerator and return pump sized for expected outages; alarm escalation with push/SMS.
6. No automated rain-to-fish top-up; any top-up manual and tested.
7. Site config `livestock_mode=live`; firmware automatically rejects return-pump and aerator pauses.
8. A written emergency procedure and someone responsible for the tank.

Until then: `livestock_mode = model`; use model fish; aeration failsafe is still built and tested.

### 14.2 Future options

| Option | Benefit | Notes |
|---|---|---|
| Flow sensor (e.g., Hall-effect) | Measured litres instead of runtime estimate; pump fault detection | Needs 3.3 V-compatible output/divider and pulse input; one per trial line or shared on pump manifold; H1/H2. |
| DS3231 RTC on I²C 0x68 | Reliable schedules across Wi-Fi/NTP outages | Battery CR2032; H1 optional. |
| I²C display (PCF8574 0x27 or SSD1306 0x3C) | Local mode/fault display | Shares SDA/SCL; no address clash with MCP 0x20; H2. |
| SHT31 / DHT22 | Better air temp/humidity than DHT11 | I²C 0x44; optional upgrade; not safety-grade. |
| Second ESP32 | Isolate aquaponics life support | Separate firmware/provisioning; future certified live build. |
| Peltier cooler | Possible temperature experiment | Needs its own driver, heatsink+fan, separate power, water temp probe, and condensation management; not part of safety or main loop; do not add to Rev B PSU without re-budgeting. |
| Camera / computer vision | Plant observation | Not in H1/H2 roadmap core; privacy/store review needed. |
| Current sensors on pumps | Detect dry-run, failed pump, relay weld | Improves diagnostics; H2. |

---

## 15. Horizon mapping

| Feature | H0 (24 h) | Rev B full / H1 | H2 commercial |
|---|---|---|---|
| Rev B pin map + sensor/actuator contracts | Firmware logic modules + tests; simulator | Physical HITL commissioning | Certified hardware rev as needed |
| Soil, DHT, pumps, mist, IR | Simulator + firmware logic; legacy compatibility | Physical calibration + HITL | Fleet calibration records |
| Rain float, DS18B20, return pump, aerator, sump float, E-stop | Firmware logic + simulator state/flags | Physical wiring + HITL tests | Fleet health diagnostics |
| MQTT/TLS state, commands, config, events | Implemented in firmware + simulator | Field-proven, reconnect tuning | OTA, fleet rollout |
| Modes AUTO/MANUAL | Commands + app | Maintenance mode UI + bounded pauses | Custom roles/audit |
| Trial fixed-time schedules on edge | No (trial seeded/simulator) | Yes, requires clock sync | RTC option, multi-trial |
| BLE provisioning | No (pre-provisioned) | Yes | Bulk/contract-manufacturing provisioning |
| OTA | No | Manual/assisted | Signed staged OTA + rollback |
| Live fish | No | No | Only after §14.1 checklist |

---

## 16. Risks and open decisions

| Risk / open item | Impact | Mitigation / decision owner |
|---|---|---|
| Relay board is active-low or not 3.3 V compatible | Inverted/stuck outputs; possible pump running at boot | Verify board at bench; config flag; HITL TP-04; do not connect loads until verified. Owner/hardware. |
| Mist maker is not 12 V | E-stop blueprint incomplete for mist | Read nameplate; use extra NC contact/contactor and separate fused supply; do not power until resolved. Owner. |
| MCP23017 module missing pull-ups/address solder pads | I²C failures | Verify module; fit external 4.7 kΩ pull-ups and tie A0–A2 low; HITL I²C scan. Firmware agent/hardware. |
| Buck converter undersized | Brownouts/reboots when relays energise | Measure 5 V rail under all relays on; require ≥5 A; add bulk caps; HITL. Owner. |
| No physical rig in 24 h | Firmware/HITL unverified | Simulator-first H0; mark HITL pending; never present as physically verified. Integrator. |
| GPIO 36/39 are input-only with no internal pull-ups | Floating inputs if external pull-up omitted | External 10 kΩ pull-ups + 100 nF mandatory; HITL test open-wire → alarm. Hardware. |
| Classic ESP32 TLS + MQTT memory pressure | Reconnects/crashes | Use minimal MQTT client, CA cert only, no debug in production; test on hardware HITL; H1 tuning. Firmware. |
| 1-Wire + long probe cable noise | Invalid tank temperatures | Shielded cable, 4.7 kΩ, 100 nF, CRC check, plausibility; recalibrate. |
| Soil probes resistive (if supplied) | Corrosion, drift | Use capacitive for pilot; label H0 demo readings as short-term. Owner. |
| No RTC | Schedule gaps after power loss without internet | H1 schedules require clock sync; flag gaps; optional DS3231. Product. |
| Return-profile relay wear from daily counters/NVS writes | Flash wear (ESP32 NVS has limited erase cycles) | Limit counter writes to every 60 s max and on stops; H1 consider RTC/FRAM if needed. Firmware. |
| E-stop cuts return pump during live mode | Fish life-support hazard | Live mode requires redesign of E-stop strategy per §14.1; not allowed on Rev B live. Product/safety. |
