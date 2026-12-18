# 04 — Robotics Blueprints

**System:** Farm Loop Control Unit Rev B
**Drawing set:** BP-01 to BP-09
**Companion SVG sheets:** [`blueprints/01-system-and-data-flow.svg`](../blueprints/01-system-and-data-flow.svg), [`02-power-and-io-wiring.svg`](../blueprints/02-power-and-io-wiring.svg), [`03-enclosure-layout.svg`](../blueprints/03-enclosure-layout.svg), [`04-field-model-layout.svg`](../blueprints/04-field-model-layout.svg)
**Status:** design drawings for build and review. All dimensions are nominal. Verify relay logic polarity, load nameplates, and PSU sizing before connecting loads. `HITL` = human-in-the-loop physical verification.

---

## 0. Drawing conventions

| Convention | Rule |
|---|---|
| Voltage domains | **12 V** = red (load +); **5 V** = orange; **3.3 V** = yellow; **GND** = black; **I²C/1-Wire/analog signals** = blue/green/white per harness table |
| Wire gauge (model) | 12 V load branches: 18–20 AWG; 5 V relay/logic: 20–22 AWG; 3.3 V sensor: 22–24 AWG; mains: never inside enclosure (certified 12 V SELV adapter only) |
| Relay states | De-energised = input LOW = coil off. K1–K6, K8 use **NO** contacts (load OFF at reset). K7 uses **NC** contact (aerator ON at reset/power loss) |
| Fail-safe orientation | Rain float and sump float read HIGH when open/broken = LOW/FAULT. E-stop feedback reads HIGH when pressed/open. Aerator relay de-energised = ON |
| Logic polarity | Active-high driver board: output HIGH → relay energised. Config flag `OUTPUT_ACTIVE_HIGH=true` must match hardware; bench-test TP-04 first |
| Safety symbols | ⚡ mains hazard (adapter only); ⚠ safety-critical; 🔒 fail-safe wiring; HITL = verify physically |
| Scale | Schematics NTS (not to scale). Enclosure layout 1:2 at print; dimensions in mm |

**Global safety notes**

1. Never connect a pump, mist maker, aerator, or relay coil directly to an ESP32 GPIO or MCP23017 pin. Only driver/relay inputs.
2. Keep mains-voltage adapter and cabling outside the splash box; use a certified 12 V SELV adapter.
3. Fit 10 kΩ pulldowns on IN1–IN8. Verify all relay inputs LOW with the ESP32 held in reset before connecting any load.
4. The E-stop cuts K1–K6 loads (irrigation, mist, return pump) but **must not** cut K7 aerator power. If mist is not a 12 V load, add a contactor/extra NC contact so the E-stop still cuts it.
5. No automatic or manual path connects the rain cistern to the fish tank. Rainwater is not fish-ready.
6. Every field cable enters through a gland with a drip loop. Electronics box sits above and away from splashes.

---

## BP-01 — System and loop architecture

```mermaid
flowchart LR
    subgraph L1["1. Water loop"]
        A[Roof/funnel rain collector] --> B[Leaf screen] --> C[First-flush diverter] --> D2[Covered rain cistern<br/>float S-RAIN]
        D2 -->|K1-K4 irrigation pumps| E[Soil beds 1-4<br/>soil probes S-SOIL-1..4]
    end

    subgraph L2["2. Fish-to-crop loop (model fish)"]
        F[Fish tank<br/>DS18B20 S-TANK] --> G[Solids filter/settling cup] --> H[Biofilter media] --> I[Aquaponic grow bed] --> J[Sump<br/>float S-SUMP]
        J -->|K6 return pump via MCP GPA0| F
        AIR[Aerator K7 NC fail-safe] --> F
    end

    subgraph L3["3. Waste-to-soil loop"]
        I -->|plant trimmings| K[Compost / worm bin]
        G -->|settled solids, composted safely| K
        K -->|finished compost| E
    end

    subgraph CTRL["Control unit Rev B"]
        ESP[ESP32-WROOM-32 + MCP23017]
        DRV[8-ch driver K1-K8]
        ESP --> DRV
        ESTOP[E-stop 2NC<br/>cuts pump/mist/return bus] -.-> DRV
    end

    S1[S-RAIN, S-SOIL x4, S-DHT, S-IR x4, S-TANK] --> ESP
    S2[S-SUMP, S-ESTOP] --> ESP
    DRV --> E
    DRV --> J
    DRV --> AIR
    DRV --> MIST[Mist maker K5]
```

| Interface | From | To | Contract |
|---|---|---|---|
| Sensor acquisition | S-RAIN, S-SOIL-1..4, S-DHT, S-IR-1..4, S-TANK, S-SUMP, S-ESTOP | ESP32 / MCP23017 | doc 03 §5 |
| Actuation | ESP32 / MCP23017 → driver inputs IN1–IN8 → relay contacts K1–K8 | Pumps, mist, return, aerator, spare | doc 03 §6 |
| Telemetry | ESP32 | MQTT `state`, `events`, `status` | doc 05 §4–§5 |
| Commands | MQTT `cmd` | ESP32 | doc 05 §7 |
| Config | MQTT `config` | ESP32 | doc 05 §6 |
| Human safety | E-stop switch | Pump/mist/return bus + GPB1 sense | BP-02/BP-04 |

**Material notes:** soil-bed runoff stays separate from the fish circuit unless designed and filtered for safe return. Raw manure or untreated solids never go directly into the fish tank. Peltier is not part of the baseline.

---

## BP-02 — Power distribution single-line

```mermaid
flowchart TB
    AC["⚠ Mains 230 V AC<br/>outside enclosure"] --> PSU["Certified 12 V SELV adapter<br/>8 A / 96 W min, example"]
    PSU --> F0["F0 8 A slow-blow"]
    F0 --> N1((+12 V node))

    N1 --> ES1["E-stop NC contact 1<br/>PUMP/MIST/RETURN STOP"]
    ES1 --> F2["F2 5 A"] --> BUS["+12 V SWITCHED LOAD BUS"]

    BUS --> F3["F3 1 A"] --> K1["K1 COM-NO<br/>Irrigation Z1"]
    BUS --> F4["F4 1 A"] --> K2["K2 COM-NO<br/>Irrigation Z2"]
    BUS --> F5["F5 1 A"] --> K3["K3 COM-NO<br/>Irrigation Z3"]
    BUS --> F6["F6 1 A"] --> K4["K4 COM-NO<br/>Irrigation Z4"]
    BUS --> F9["F9 1.5 A"] --> K5["K5 COM-NO<br/>Mist maker (if 12 V)"]
    BUS --> F7["F7 1 A"] --> K6["K6 COM-NO<br/>Return pump"]

    N1 --> F8["F8 2 A always-hot"] --> K7["K7 COM-NC<br/>Aerator — ON when de-energised"]

    N1 --> F1["F1 2 A"] --> BUCK["12 V → 5 V buck<br/>5 A min"] --> R5["+5 V logic/coil rail"]
    R5 --> RLY["Relay board VCC / coils"]
    R5 --> JP1["JP1 service jumper"] --> ESP5["ESP32 5V pin"]
    ESP5 --> ESP3["ESP32 3V3 regulator"] --> R3["+3.3 V sensors/MCP/pull-ups"]
```

### BP-02.1 Fuse and load schedule

| Ref | Protects | Rating (example) | Notes |
|---|---|---|---|
| F0 | Whole 12 V input | 8 A slow-blow | Size to PSU and wiring; never exceed PSU rating |
| F1 | 5 V buck input branch | 2 A | Buck output separately current-limited |
| F2 | Pump/mist/return bus after E-stop | 5 A | Sum of branch fuses plus margin |
| F3–F6 | Irrigation pumps Z1–Z4 | 1 A each | Measure pump stall/start current |
| F7 | Return pump | 1 A | Match pump nameplate |
| F8 | Aerator always-hot branch | 2 A | **Not** switched by E-stop |
| F9 | Mist maker branch | 1.5 A | Only if mist is on 12 V bus; else fuse its own supply |

### BP-02.2 Load budget (example; replace with measured nameplate values)

| Load | Qty | Voltage | Current each | Worst-case simultaneous | Power | Notes |
|---|---|---|---|---|---|---|
| Irrigation pumps | 4 | 12 V | 0.40 A | 1.60 A | 19.2 W | All four could run on manual/auto overlap |
| Return pump | 1 | 12 V | 0.60 A | 0.60 A | 7.2 W | Continuous |
| Aerator | 1 | 12 V | 0.50 A | 0.50 A | 6.0 W | Continuous, fail-safe branch; **verify actual voltage** |
| Mist maker | 1 | 12 V | 1.00 A | 1.00 A | 12.0 W | If 5 V/24 V, use its rated supply and E-stop contact |
| **Wet loads subtotal** | | | | **3.70 A** | **44.4 W** | |
| 5 V logic/coils | 1 | 5 V | ≤1.20 A | 1.20 A | 6.0 W | Relay coils ~70 mA each + ESP32 + margin; buck efficiency assumed 0.90 → 6.7 W input |
| **Total** | | | | | **≈51 W** | |
| **Recommended PSU** | | **12 V 8 A (96 W)** | | | **96 W** | ≈47% headroom for inrush/mist variation. If actual total > 65 W, use 12 V 10 A PSU and re-fuse. |

### BP-02.3 5 V and 3.3 V rails

| Rail | Source | Consumers | Budget / checks |
|---|---|---|---|
| +12 V | Certified 12 V 8 A SELV adapter | Wet loads; buck input | Measure under all-pumps-on + mist on; must stay within adapter rating and voltage tolerance |
| +5 V | 12 V→5 V buck ≥5 A | Relay board coils/logic; ESP32 5V pin via JP1; 12 V-compatible logic | ≥5 A rating; 470 µF bulk at buck output; 100 µF at relay board; measure 4.75–5.25 V with all relays energised |
| +3.3 V | ESP32 DevKit regulator | Soil ×4, IR ×4, DHT11, DS18B20, MCP23017, pull-ups | Total ≈110 mA + ESP32 Wi-Fi peaks; board regulator must support ≥500 mA. If brownouts occur, use a dedicated 3.3 V 1 A buck with common ground |

**USB flashing rule:** open JP1 before plugging USB into the ESP32 so the buck and USB 5 V do not fight. Relay board remains powered from the buck; pulldowns keep relay inputs LOW. If JP1 is closed while USB is connected, back-feeding may damage the buck or PC. Label JP1 “OPEN FOR USB”.

### BP-02.4 Grounding

- PSU negative is the star point. Run separate returns from pump/load terminals, relay board GND, buck GND, ESP32 GND, and sensor GND to the star (terminal block). Do not daisy-chain high-current pump returns through sensor ground wires.
- Relay contacts isolate the switched 12 V load from logic. Coil flyback diodes must be present on the relay board; if a bare relay is used, add 1N4007/1N5819 across the coil.
- Add a 0.1 µF ceramic across small DC pump terminals if relay switching causes sensor noise; keep leads short.

---

## BP-03 — Controller pinout and signal wiring

```text
                         ┌───────────────────────────────┐
  3V3 ──────────────────┤ 3V3                       GND ├────── GND
  GND ──────────────────┤ GND                       TX0 ├── USB serial (service only)
  S-DHT DATA ───────────┤ GPIO4                     RX0 ├── USB serial (service only)
  S-TANK DQ ────────────┤ GPIO5                     GPIO2 ── NC (strapping/LED; do not use)
  K1 IN1 ───────────────┤ GPIO16                    GPIO15 ── NC (strapping; do not use)
  K2 IN2 ───────────────┤ GPIO17                    GPIO14 ── NC (legacy IR4; do not use)
  K3 IN3 ───────────────┤ GPIO18                    GPIO12 ── NC (strapping; do not use)
  K4 IN4 ───────────────┤ GPIO19                    GPIO13 ── NC (spare/future; not baseline)
  I2C SDA ──────────────┤ GPIO21                    GPIO0  ── NC (boot)
  I2C SCL ──────────────┤ GPIO22                    GPIO34 ── S-SOIL-3 AOUT
  K5 IN5 ───────────────┤ GPIO23                    GPIO35 ── S-SOIL-4 AOUT
  S-IR-1 OUT ───────────┤ GPIO25                    GPIO32 ── S-SOIL-1 AOUT
  S-IR-2 OUT ───────────┤ GPIO26                    GPIO33 ── S-SOIL-2 AOUT
  S-IR-3 OUT ───────────┤ GPIO27                    GPIO36 ── S-RAIN (input-only)
  NC ───────────────────┤ GPIO1                     GPIO39 ── S-IR-4 OUT (input-only)
                         └───────────────────────────────┘
                                  ESP32-WROOM-32 DevKit
```

### BP-03.1 Pin connection schedule

| ESP32 pin | Net label | Connects to | Series / pull components | Notes |
|---|---|---|---|---|
| 3V3 | `3V3` | Sensor/MCP rail | — | From DevKit regulator |
| GND | `GND` | Star ground terminal | — | Common logic ground |
| GPIO4 | `S-DHT` | DHT11 DATA | 10 kΩ DHT DATA–3V3 (if module lacks one) | 3-pin module: VCC 3V3, GND, DATA |
| GPIO5 | `S-TANK-DQ` | DS18B20 DQ | 4.7 kΩ DQ–3V3 | 3-wire mode; VDD 3V3, GND |
| GPIO16 | `K1-IN1` | Relay board IN1 | 10 kΩ IN1–GND (on board or fitted) | K1 irrigation Z1 |
| GPIO17 | `K2-IN2` | Relay board IN2 | 10 kΩ IN2–GND | K2 irrigation Z2 |
| GPIO18 | `K3-IN3` | Relay board IN3 | 10 kΩ IN3–GND | K3 irrigation Z3 |
| GPIO19 | `K4-IN4` | Relay board IN4 | 10 kΩ IN4–GND | K4 irrigation Z4. WROOM only |
| GPIO21 | `I2C-SDA` | MCP23017 SDA | 4.7 kΩ SDA–3V3 | Also to 4-pin expansion header |
| GPIO22 | `I2C-SCL` | MCP23017 SCL | 4.7 kΩ SCL–3V3 | Also to 4-pin expansion header |
| GPIO23 | `K5-IN5` | Relay board IN5 | 10 kΩ IN5–GND | K5 mist |
| GPIO25 | `S-IR1` | IR zone 1 OUT | Internal pull-up enabled | Active-low |
| GPIO26 | `S-IR2` | IR zone 2 OUT | Internal pull-up enabled | Active-low |
| GPIO27 | `S-IR3` | IR zone 3 OUT | Internal pull-up enabled | Active-low |
| GPIO32 | `S-SOIL-1` | Soil probe Z1 AOUT | 10 kΩ series + 100 nF to GND | ADC1 |
| GPIO33 | `S-SOIL-2` | Soil probe Z2 AOUT | 10 kΩ series + 100 nF to GND | ADC1 |
| GPIO34 | `S-SOIL-3` | Soil probe Z3 AOUT | 10 kΩ series + 100 nF to GND | ADC1, input-only |
| GPIO35 | `S-SOIL-4` | Soil probe Z4 AOUT | 10 kΩ series + 100 nF to GND | ADC1, input-only |
| GPIO36 | `S-RAIN` | Rain float switch node | 10 kΩ to 3V3 + 100 nF to GND; switch to GND when OK | Input-only; no internal pull-up. HIGH = LOW_WATER/open |
| GPIO39 | `S-IR4` | IR zone 4 OUT | 10 kΩ to 3V3 + 100 nF to GND | Input-only; active-low; moved from GPIO14 |
| GPIO2, 0, 12, 15, 14, 13, 1, 3 | — | Not connected | — | Avoid strapping/boot/USB-serial conflicts |
| GPIO6–11 | — | Internal SPI flash | — | Never connect |

### BP-03.2 Signal conditioning detail

```text
Soil probe AOUT ──[ 10 kΩ ]──┬── ESP32 ADC pin (32/33/34/35)
                             │
                          [100 nF]
                             │
                            GND

Rain float (GPIO36):
3V3 ──[10 kΩ]──┬── GPIO36
               ├──[100 nF]── GND
               └── float COM
                   float NO (closed when water OK) ── GND

IR zone 4 (GPIO39):
3V3 ──[10 kΩ]──┬── GPIO39
               ├──[100 nF]── GND
               └── IR4 OUT (module open-collector/active-low; 3.3 V powered)

DS18B20 (GPIO5):
3V3 ──[4.7 kΩ]──┬── GPIO5 ── DQ
                └──────────  DS18B20 (VDD 3V3, GND)
```

**Never** apply 5 V to any ESP32 GPIO. Verify every sensor module’s output voltage with a multimeter before connecting to the ESP32, especially soil modules and IR sensors sold as “5 V”.

---

## BP-04 — MCP23017 expander and relay board wiring

```text
ESP32 GPIO21 (SDA) ──────────────► MCP23017 pin 13 SDA      ┌─────────────────────────┐
ESP32 GPIO22 (SCL) ──────────────► MCP23017 pin 12 SCL      │  MCP23017 breakout 0x20 │
3V3 ──[4.7 kΩ]── SDA                                        │  VDD=3V3  VSS=GND       │
3V3 ──[4.7 kΩ]── SCL                                        │  A0=A1=A2=GND           │
3V3 ──[10 kΩ]── RESET (pin 18)                              │  RESET ─10k─3V3         │
100 nF RESET–GND; 100 nF + 10 µF VDD–GND                    │        └─100nF─GND      │
                                                            │                         │
GPA0 (pin 21) ───────────────────► Relay board IN6 (K6 return pump)  10 kΩ IN6–GND  │
GPA1 (pin 22) ───────────────────► Relay board IN7 (K7 aerator NC)   10 kΩ IN7–GND  │
GPA2 (pin 23) ───────────────────► Relay board IN8 (K8 spare)        10 kΩ IN8–GND  │
GPA3..GPA7 ──────────────────────► spare/future (unconnected in Rev B)              │
GPB0 (pin 1) ◄── S-SUMP node: 3V3─10k─GPB0; 100 nF GPB0–GND; float COM; float NO(OK)─GND │
GPB1 (pin 2) ◄── S-ESTOP node: 3V3─10k─GPB1; 100 nF GPB1–GND; E-stop NC2; other side─GND │
GPB2..GPB7 ──────────────────────► spare/future                                       │
                            └─────────────────────────┘
```

### BP-04.1 Relay channel and contact wiring

| Relay | Board input | Logic source | Contact used | COM connected to | NO/NC connected to | Load − returns to | Boot state |
|---|---|---|---|---|---|---|---|
| K1 | IN1 | ESP32 GPIO16 | NO | F3 → +12 V switched bus | Pump Z1 + | Star GND | OFF |
| K2 | IN2 | ESP32 GPIO17 | NO | F4 → +12 V switched bus | Pump Z2 + | Star GND | OFF |
| K3 | IN3 | ESP32 GPIO18 | NO | F5 → +12 V switched bus | Pump Z3 + | Star GND | OFF |
| K4 | IN4 | ESP32 GPIO19 | NO | F6 → +12 V switched bus | Pump Z4 + | Star GND | OFF |
| K5 | IN5 | ESP32 GPIO23 | NO | F9 → +12 V switched bus (if mist 12 V) | Mist module + | Star GND | OFF |
| K6 | IN6 | MCP GPA0 | NO | F7 → +12 V switched bus | Return pump + | Star GND | OFF |
| K7 | IN7 | MCP GPA1 | **NC** | F8 → +12 V always-hot | NC → Aerator + | Star GND | **ON** |
| K8 | IN8 | MCP GPA2 | NO | Spare fuse (not fitted) | Spare + | — | OFF |

**K7 logic truth table (fail-safe):**

| GPA1 / IN7 | K7 coil | NC contact | Aerator | Firmware `aerator.on` | When allowed |
|---|---|---|---|---|---|
| LOW | De-energised | Closed | **Runs** | `true` | Normal, reset, power loss, expander fault, pause expiry |
| HIGH | Energised | Open | Stops | `false` (`paused=true`) | Only MAINTENANCE + model + 60–600 s pause |

### BP-04.2 MCP23017 configuration and init sequence

1. Power-up default: all pins inputs (safe). 10 kΩ pulldowns on IN6–IN8 keep K6, K7, K8 inputs LOW. K7 de-energised → aerator ON.
2. `IOCON` (`0x05`): `BANK=0` (sequential register pairs), `SEQOP=0` (address pointer increments), `MIRROR=0`, `ODR=0`.
3. Write `OLATB`/`OLATA` = `0x00` so output latches are LOW before enabling outputs.
4. Set `IODIRA` (`0x00`) bits GPA0–GPA3 as outputs (0), rest inputs; leave `IODIRB` (`0x01`) all inputs (0xFF).
5. Enable internal weak pull-ups on GPB0/GPB1 via `GPPUB` (`0x0D`) bits 0/1 = 1 in addition to the external 10 kΩ (optional but harmless).
6. Read `GPIOB` (`0x13`): bit 0 = sump state (1 = LOW/FAULT), bit 1 = E-stop state (1 = ENGAGED/FAULT).
7. On every loop, if I²C read/write fails or MCP register readback mismatches → declare `IO_EXPANDER_FAULT`; force direct outputs K1–K5 LOW; MCP resets to inputs so K6/K7/K8 de-energise; K7 → aerator ON; all actuation blocked.
8. Spare outputs GPA2/GPA3 remain LOW and disabled in config until assigned.

**Note:** GPIO16/17 on WROVER modules are reserved for PSRAM. If using WROVER, move IN1–IN4 to MCP outputs GPA3–GPA6 and free GPIO16/17; update firmware and doc 05 config accordingly. Rev B baseline assumes WROOM-32.

---

## BP-05 — Sensor field wiring and placement

```text
                         FIELD SENSORS (3.3 V ONLY)
  S-SOIL-1..4: VCC 3V3, GND, AOUT ──10k──┬── GPIO32/33/34/35; 100nF to GND
  S-IR-1..3:   VCC 3V3, GND, OUT ─────────── GPIO25/26/27 (internal pull-up, active-low)
  S-IR-4:      VCC 3V3, GND, OUT ──10k──┬── GPIO39; 100nF to GND (external pull-up required)
  S-DHT:       VCC 3V3, GND, DATA ──10k──┬── GPIO4; 100nF optional
  S-TANK:      VDD 3V3, GND, DQ ──4.7k──┬── GPIO5; shield drain to GND at controller only
  S-RAIN:      3V3 ──10k──┬── GPIO36; 100nF to GND; float COM/NO to GND (closed = water OK)
  S-SUMP:      3V3 ──10k──┬── MCP GPB0; 100nF to GND; float COM/NO to GND (closed = sump OK)
  S-ESTOP:     3V3 ──10k──┬── MCP GPB1; 100nF to GND; E-stop NC2 to GND (closed = released)
```

### BP-05.1 Sensor mounting schedule

| Tag | Sensor | Location | Depth / height | Orientation | Cable route | HITL check |
|---|---|---|---|---|---|---|
| S-SOIL-1..4 | Capacitive soil probe | Root zone of soil beds 1–4, midway between stem and drip outlet | 50–70 mm in model bed | Sensing face fully in media, not against wall | Along bed edge, drip loop before box | Dry/wet percentages; verify insertion not beside emitter |
| S-DHT | DHT11 module | Shaded, ventilated crop-canopy height | ~150 mm above canopy in model | Sensing grid exposed to air, not in mist stream | Separate from pump/mist cables | Reading reacts to breath/fan, not to relay heat |
| S-IR-1..4 | IR proximity modules | Entrance / crop-row boundaries; one per zone boundary | 30–60 mm above path, facing walkway | Away from direct sun and reflective surfaces | Along frame, not parallel to pump cables | Hand pass produces event; no pump action |
| S-TANK | DS18B20 probe | Fish tank, away from wall/outlet/aerator | ≥50 mm below lowest water level | Cable strain-relieved at rim | Through gland, drip loop | Compare with thermometer |
| S-RAIN | Float switch | Rain cistern at low-water mark above pump inlet | On fixed rod/wall bracket | Moves freely; closed when up | Through gland, drip loop | Lift float + disconnect wire → LOW_WATER |
| S-SUMP | Float switch | Sump at minimum safe level above return inlet | On fixed rod/bracket | Moves freely; closed when up | Through gland, drip loop | Lift float + disconnect wire → SUMP_LOW |
| S-ESTOP | E-stop NC2 | Inside E-stop switch body on lid/remote box | — | Latching mushroom, twist/ pull release | 2-core to GPB1 | Press → E_STOP alert; release → clears |

### BP-05.2 Soil ADC channel mapping

| Zone | ESP32 pin | ADC channel | Config calibration keys | Pump relay |
|---|---|---|---|---|
| 1 | GPIO32 | ADC1_CH4 | `soil_cal.zone1.dry_raw/wet_raw` | K1 |
| 2 | GPIO33 | ADC1_CH5 | `soil_cal.zone2...` | K2 |
| 3 | GPIO34 | ADC1_CH6 | `soil_cal.zone3...` | K3 |
| 4 | GPIO35 | ADC1_CH7 | `soil_cal.zone4...` | K4 |

ADC2 pins are not used for soil because Wi-Fi shares ADC2 on classic ESP32.

---

## BP-06 — Enclosure panel layout

**Enclosure:** IP65 ABS, nominal internal mounting area **360 × 260 mm**, depth ≥ 140 mm, clear polycarbonate or screwed lid. Drawing not to scale; 1 grid ≈ 20 mm.

```text
┌──────────────────────────────────────────────────────────────────────┐  360 mm
│  [AC IN? NO — 12 V DC IN only]        [F0 8A] [E-STOP TERMINAL]      │
│   ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐    │
│   │ 12 V INLET   │    │ F1 2A  F2 5A │    │ 12 V LOAD TERMINAL   │    │
│   │ Gland + fuse │    │ F3-F9 block  │    │ +12V BUS / E-STOP    │    │
│   └──────────────┘    └──────────────┘    └──────────────────────┘    │
│                                                                      │
│   ┌────────────────────┐   ┌──────────────┐   ┌───────────────────┐  │
│   │ 5 V BUCK ≥5 A      │   │ ESP32-WROOM  │   │ 8-CH RELAY BOARD  │  │
│   │ 12V→5V, 470µF out  │   │ USB edge left│   │ K1..K8 screw      │  │
│   │ heatsink up        │   │ antenna RIGHT│   │ terminals bottom  │  │
│   └────────────────────┘   └──────┬───────┘   └───────────────────┘  │
│                                   │ I2C 4-wire                      │
│                            ┌──────┴───────┐                          │
│                            │ MCP23017     │  ← near ESP32, away from │
│                            │ 0x20 breakout│    relay coils           │
│                            └──────────────┘                          │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │ 12-WAY TERMINAL BLOCK: 3V3 | GND(star) | 5V | I2C | S-RAIN    │   │
│   │ S-SUMP | S-ESTOP | SOIL1-4 | IR1-4 | DHT | TANK | IN1-8        │   │
│   └──────────────────────────────────────────────────────────────┘   │
│   ▲ SENSOR GLANDS (6×)                 ▲ LOAD GLANDS (4×)            │
│   S-SOIL1-4, S-IR1-4, S-DHT,           K1-K4 pumps, K5 mist,         │
│   S-TANK (grouped), S-RAIN, S-SUMP     K6 return, K7 aerator        │
└──────────────────────────────────────────────────────────────────────┘  260 mm
        ▲ 12 V DC INLET GLAND (bottom-left, separate from logic)
```

### BP-06.1 Placement rules

- **ESP32 antenna keep-out:** ≥ 15 mm clearance at the antenna end (right side); no copper, terminal blocks, relay board, or cable bundles under/near the antenna. Mount the board with USB edge accessible from the left/top for service; keep JP1 reachable.
- **Relay board** to the right of ESP32, separated by ≥ 20 mm; load wires exit downward to load glands, away from sensor wiring entering bottom-left.
- **MCP23017** within 100 mm of ESP32 with short SDA/SCL wires; keep away from relay contacts and pump leads.
- **5 V buck** top-left with heatsink up and 10–15 mm air gap around it; do not bury under wires.
- **Terminal block** bottom rail with wire ferrules and labels; 3.3 V/sensor terminals on the left half, 5 V/logic in the middle, 12 V load terminals on the right half.
- **Glands:** bottom edge, drip loops outside; 12 V inlet gland physically separate from sensor glands. Unused glands fitted with blind plugs.
- **E-stop:** mounted on lid or remote box; ensure lid can open with switch wiring service loop. Label “PUMP/MIST STOP — AERATOR STAYS ON” in English, Hindi, Telugu.
- **Future I²C header:** 4-pin 3V3/GND/SDA/SCL near lid edge, labelled; do not connect display/RTC in Rev B.
- **Desiccant:** velcro pouch inside lid, not touching PCB; replace at maintenance.

### BP-06.2 Panel front/lid labels

| Label | Text | Colour |
|---|---|---|
| L1 | `FARM LOOP CONTROL UNIT — REV B` | White on green |
| L2 | `12 V DC ONLY — DO NOT CONNECT MAINS INSIDE` | Black on yellow |
| L3 | `PUMP / MIST / RETURN STOP — AERATOR STAYS ON` (near E-stop) | White on red/yellow |
| L4 | `AERATOR FAIL-SAFE: RUNS WHEN DE-ENERGISED` (near K7/load gland) | Black on yellow |
| L5 | `RAIN TANK` / `SUMP` low-level floats | White on blue |
| L6 | `JP1 — OPEN FOR USB PROGRAMMING` | Black on yellow |
| L7 | `WATER SENSORS — 3.3 V ONLY` | White on green |

---

## BP-07 — Model field layout, plumbing, and sensor map

```text
                         FARM LOOP MODEL — PLAN VIEW (not to scale)
  ┌──────────────────────────────────────────────────────────────────────────────┐
  │  [RAIN COLLECTOR roof/funnel]                                                │
  │        │                                                                     │
  │        ▼                                                                     │
  │  [Leaf screen] → [First-flush cup] → [COVERED RAIN CISTERN]                 │
  │                                           │  S-RAIN float at low mark       │
  │                                           ▼ (K1–K4 pumps)                    │
  │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐             │
  │  │ SOIL BED 1 │  │ SOIL BED 2 │  │ SOIL BED 3 │  │ SOIL BED 4 │             │
  │  │ S-SOIL-1   │  │ S-SOIL-2   │  │ S-SOIL-3   │  │ S-SOIL-4   │             │
  │  │ drip line  │  │ drip line  │  │ drip line  │  │ drip line  │             │
  │  └────────────┘  └────────────┘  └────────────┘  └────────────┘             │
  │        ▲ finished compost (manual, from compost bin)                         │
  │  ┌──────────────────────┐        ┌───────────────────────────────────────┐   │
  │  │ COMPOST / WORM BIN   │◄───────│ AQUAPONICS TRAIN (right side)         │   │
  │  │ trimmings + settled  │        │ FISH TANK (model fish) ─ S-TANK       │   │
  │  │ solids only          │        │    ▲ aeration (K7)   │               │   │
  │  └──────────────────────┘        │    │                 ▼               │   │
  │                                  │  SOLIDS FILTER → BIOFILTER → GROW BED│   │
  │                                  │                         │             │   │
  │                                  │                         ▼             │   │
  │                                  │  SUMP (S-SUMP float) ──┘               │   │
  │                                  │    │ K6 return pump                   │   │
  │                                  │    └──► FISH TANK                       │   │
  │                                  └───────────────────────────────────────┘   │
  │                                                                              │
  │  ┌──────────────────────────────┐    ┌───────────────────────────────────┐  │
  │  │ S-DHT shaded at canopy height│    │ CONTROL BOX (raised, high, dry)   │  │
  │  │ away from mist/electronics   │    │ ESP32 + MCP + relays + PSU buck   │  │
  │  └──────────────────────────────┘    │ E-STOP on lid   S-IR at entrance  │  │
  │                                      └───────────────────────────────────┘  │
  └──────────────────────────────────────────────────────────────────────────────┘
        Clear tubing + arrows: blue = water, green = fish-to-crop, amber = compost
        Soil-bed runoff stays separate from the fish circuit.
```

### BP-07.1 Material-flow connection check

| From | To | Method | App/automation involvement | Note |
|---|---|---|---|---|
| Roof/funnel | Leaf screen → first-flush cup | Gravity | None | First flush discards dirtiest initial water |
| First-flush overflow | Covered rain cistern | Gravity | None | Cistern covered to keep out leaves/light |
| Rain cistern | Soil beds 1–4 | K1–K4 pumps → drip tubing | Auto/manual irrigation, blocked by S-RAIN | Separate pump per zone as current code |
| Fish tank | Solids filter → biofilter → grow bed → sump | Gravity/overflow (or small lift pump if designed) | None in baseline | Keep flow path visible; no rain-to-fish connection |
| Sump | Fish tank | K6 return pump | Default ON; blocked by S-SUMP / E-stop / expander fault | Model fish; not live-life-support certified |
| Aerator | Fish tank air stone | K7 NC relay → air pump → tubing + check valve | Normally ON; pause only bounded maintenance in model mode | Check valve prevents back-siphon |
| Grow bed trimmings | Compost/worm bin | Manual | None | Labels/arrows |
| Solids filter settlings | Compost/worm bin | Manual, safely composted | None | Never raw solids directly into fish tank or soil bed |
| Compost bin | Soil beds | Manual finished compost | None | App records notes only (H1) |
| Rain cistern | Fish tank | **No connection** | **None** | Rainwater must be tested before any fish use; manual only |

### BP-07.2 Sensor/actuator labels at the model

| Label | Attach to | Text (English; add Hindi/Telugu for exhibit) |
|---|---|---|
| Z1–Z4 | Soil beds | `SOIL 1 — moisture + pump` etc. |
| DHT | At canopy | `AIR — temp & humidity (shade, ventilated)` |
| IR | Entrance/rows | `MOTION — informational only` |
| RAIN | Cistern | `RAIN TANK LOW switch — blocks irrigation` |
| TANK | Fish tank probe cable | `FISH TANK TEMP` |
| SUMP | Sump float | `SUMP LOW — blocks return pump` |
| ESTOP | E-stop | `EMERGENCY STOP — pumps/mist/return off; aerator stays on` |
| ARROWS | Tubing | Blue arrows water; green fish-to-crop; amber compost |

---

## BP-08 — Harness and cable schedule

| Harness ID | From | To | Cable / cores | Net labels | Length (model) | Notes |
|---|---|---|---|---|---|---|
| H-01 | 12 V adapter | Enclosure inlet terminal | 2-core 18 AWG | `+12V-IN`, `GND` | 1–2 m | Gland, strain relief, outside mains adapter |
| H-02 | 12 V terminal | E-stop → switched bus | 2-core 18 AWG | `+12V-SW`, `GND` | 0.5 m | Through E-stop NC1; label high current |
| H-03 | 12 V bus terminal | Relay COM K1–K6, K8 | 18 AWG red | `+12V-SW` | 0.3 m | Branch fuses at bus terminal |
| H-04 | Always-hot fuse F8 | Relay COM K7 | 18 AWG red | `+12V-AUX` | 0.2 m | **Not** through E-stop; label `AERATOR ALWAYS HOT` |
| H-05 | Relay K1–K4 NO | Pumps Z1–Z4 | 2-core 20 AWG | `P1+..P4+`, `GND` | 0.5–1.5 m | Load glands, drip loops, ferrules |
| H-06 | Relay K5 NO | Mist module | 2-core 20 AWG (if 12 V) | `MIST+`, `GND` | 0.5–1 m | Or separate rated supply through E-stop; label voltage |
| H-07 | Relay K6 NO | Return pump | 2-core 20 AWG | `RET+`, `GND` | 0.5–1.5 m | Submersible pump cable; keep out of water entry |
| H-08 | Relay K7 NC | Aerator | 2-core 20 AWG | `AIR+`, `GND` | 0.5–1.5 m | If aerator is 5 V, use 5 V fused feed instead; NC contact still fail-safe |
| H-09 | ESP32 GPIO16–19, 23 | Relay IN1–IN5 | 5× 22 AWG (ribbon/loom) | `K1-IN1..K5-IN5` | 0.3 m | Keep away from load cables; ferrules |
| H-10 | MCP GPA0–GPA2 | Relay IN6–IN8 | 3× 22 AWG | `K6-IN6..K8-IN8` | 0.15 m | Short; twisted with GND if long |
| H-11 | ESP32 GPIO21/22 | MCP SDA/SCL + header | 4× 22 AWG | `SDA`, `SCL`, `3V3`, `GND` | 0.1 m | 4.7 kΩ pull-ups at ESP32 end |
| H-12 | E-stop NC2 | MCP GPB1 node | 2-core 22 AWG | `S-ESTOP`, `GND` | 0.3 m | Shield if >1 m; fail-safe open = E_STOP |
| H-13 | Sump float | MCP GPB0 node | 2-core 22 AWG | `S-SUMP`, `GND` | 0.5–1.5 m | Gland; fail-safe open = SUMP_LOW |
| H-14 | Rain float | ESP32 GPIO36 node | 2-core 22 AWG | `S-RAIN`, `GND` | 0.5–1.5 m | Gland; fail-safe open = LOW_WATER |
| H-15 | Soil probes ×4 | ESP32 ADC 32/33/34/35 | 3-core shielded 24 AWG | `S-SOIL-1..4`, `3V3`, `GND` | 0.5–1.5 m | 10 kΩ + 100 nF at ESP32 end; drip loops |
| H-16 | IR sensors ×4 | ESP32 25/26/27/39 | 3-core 24 AWG | `S-IR1..4`, `3V3`, `GND` | 0.5–1.5 m | 10 kΩ ext pull-up + 100 nF on IR4 |
| H-17 | DHT11 | ESP32 GPIO4 | 3-core 24 AWG | `S-DHT`, `3V3`, `GND` | 0.5–1 m | Pull-up at module/ESP32; shaded |
| H-18 | DS18B20 | ESP32 GPIO5 | 3-core shielded 24 AWG | `S-TANK-DQ`, `3V3`, `GND` | 1–2 m | 4.7 kΩ at ESP32; shield to GND at controller only |
| H-19 | Buck 5 V output | Relay VCC, JP1 → ESP32 5V, GND | 2× 18 AWG + logic taps | `+5V`, `GND` | 0.3 m | 470 µF at buck; 100 µF at relay board |
| H-20 | ESP32 3V3 | Sensor rail terminal | 22 AWG | `3V3` | 0.2 m | Do not power loads from 3V3 |

**Wire labelling:** print heat-shrink or flag labels at both ends with the harness ID and net. Use ferrules on all terminal-block stranded wires. No twisted bare wires in screw terminals.

---

## BP-09 — Test points and bring-up checklist

| TP | Test | Instrument / method | Expected | Pass? |
|---|---|---|---|---|
| TP-01 | 12 V input under load | DMM at PSU terminals with all loads connected; command pumps/mist on | 12 V ±5% (or adapter tolerance); no sag below load minimum | ☐ |
| TP-02 | 5 V rail | DMM at buck output with all 8 relays energised | 4.75–5.25 V; buck not overheating | ☐ |
| TP-03 | 3.3 V rail | DMM at sensor rail with ESP32 Wi-Fi connected | 3.20–3.50 V; no brownout resets in logs | ☐ |
| TP-04 | Boot output state | Hold ESP32 in reset; measure IN1–IN8 and relay contact continuity | IN1–IN8 all LOW; K1–K6, K8 open; K7 NC closed (aerator on) | ☐ |
| TP-05 | Active-high polarity | Service CLI MANUAL, toggle each channel one at a time | Only the commanded relay energises; K7 energised = aerator off (maintenance test only) | ☐ |
| TP-06 | Float fail-safe | Lift rain float; disconnect one float wire; repeat for sump float | State goes LOW within 5 s; irrigation or return pump stops; alert appears; clear after refill + 5 s | ☐ |
| TP-07 | E-stop | With irrigation pump running, press E-stop; observe ESP32 state; release | Pump/return/mist stop immediately; aerator still running; app/device shows `E_STOP_ENGAGED`; clears on release | ☐ |
| TP-08 | Aerator pause/resume | MAINTENANCE + model; `pause_aerator` 60 s; also test reboot and mode exit | Relay energises, aerator stops, auto-resumes on expiry/mode exit/reboot; rejected in AUTO/MANUAL or live mode | ☐ |
| TP-09 | Expander fault | Disconnect SDA or SCL briefly while pumps running | Irrigation/mist/return stop; aerator continues; `IO_EXPANDER_FAULT`; commands blocked; reconnects safely | ☐ |
| TP-10 | DS18B20 accuracy | Compare with reference thermometer in tank after 5 min | Error ≤0.5 °C after offset; invalid flag on probe disconnect | ☐ |
| TP-11 | MQTT/telemetry | Connect broker; publish state; drop Wi-Fi; restore | TLS MQTT connects; state retained; LWT offline within broker timeout; reconnect + fresh state within 60 s | ☐ |
| TP-12 | Command TTL + low-water block | Send expired command; send run command while rain float lifted; send duplicate cmd_id | Expired rejected `COMMAND_EXPIRED`; low water rejected `LOW_RAIN_WATER`; duplicate executed once | ☐ |
| TP-13 | 24-hour soak | Run 24 h with Wi-Fi/broker/power interruptions | No stuck outputs; safe recovery; counters persisted within 60 s; no watchdog loop | ☐ |

### BP-09.1 Safe power-on mantra

**Inspect → Logic only → Flash & verify boot states → Inputs → Indicators → Water loads → Network → Soak.**

Do not connect pumps or the mist maker until TP-04 and TP-05 pass. Do not add live fish. Do not leave the rig powered unattended during commissioning.

---

## Blueprint SVG index

| SVG | Sheet | Contents |
|---|---|---|
| [`01-system-and-data-flow.svg`](../blueprints/01-system-and-data-flow.svg) | A1 | Three loops, controller, cloud, app, authority boundaries |
| [`02-power-and-io-wiring.svg`](../blueprints/02-power-and-io-wiring.svg) | A3 | Power tree, E-stop, ESP32 + MCP23017, K1–K8, loads |
| [`03-enclosure-layout.svg`](../blueprints/03-enclosure-layout.svg) | A3 | Panel mounting positions, glands, antenna keep-out, labels |
| [`04-field-model-layout.svg`](../blueprints/04-field-model-layout.svg) | A3 | Physical model plan, plumbing routes, sensor/actuator tags |
