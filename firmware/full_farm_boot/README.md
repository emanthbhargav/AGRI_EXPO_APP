# Full farm-info boot firmware (LCD + sensors + auto demo)

This is the complete AGRI_SYNC Rev B firmware restored as the active
`boot.py` / `main.py`, with one addition: a power-on demo task that requests
one safety-checked 5 s run of zone 4 (D19 / K4).

## On power-up

- Direct relays K1-K5 go to their de-energised level immediately (`boot.py`).
- The full `agrisync` stack runs: MCP23017 probe, soil/AIR/tank/float sensors,
  100 ms control loop, serial telemetry and the 16x2 LCD.
- The LCD rotates five full farm-info pages every ~3.6 s:

  | Page | Content |
  |---|---|
  | 0 | system mode + active alarms |
  | 1 | soil moisture Z1..Z4 |
  | 2 | air temperature/RH, tank temperature, rain/sump floats |
  | 3 | zone ON/OFF + AUTO/MANUAL source |
  | 4 | mist, return pump, aerator |

- After ~2.5 s, `BOOT DEMO` asks for `run z4 5` through the normal serial-CLI
  domain path. Safety blocks still apply.

## Why the motor may not run at boot

The current board reports `expander=not-ready/fault` (`IO_EXPANDER_FAULT`) and
the I2C scan finds only the LCD at `0x27`, not the MCP23017 at `0x20`.
The firmware correctly rejects the zone-4 run:

```text
BOOT DEMO: REJECTED IO_EXPANDER_FAULT
```

Fix the MCP23017 power/wiring/address first. With the expander healthy and no
rain/E-stop block, the same boot sequence starts D19 for 5 s automatically and
then the control loop turns it off at the end of the timed run.

## Install / restore

```cmd
cd /d "D:\SIgma porject"
D:\python_file\python.exe -m mpremote connect COM3 cp firmware\full_farm_boot\boot.py :boot.py
D:\python_file\python.exe -m mpremote connect COM3 cp firmware\full_farm_boot\main.py :main.py
D:\python_file\python.exe -m mpremote connect COM3 reset
```

Serial diagnostics: 115200 baud. The LCD is at `0x27`; the MCP23017 must
answer at `0x20` for the expander channels, E-stop sense and the boot demo's
safety checks.