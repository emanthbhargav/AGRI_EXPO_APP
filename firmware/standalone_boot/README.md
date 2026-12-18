# Standalone power-on motor run (no laptop)

Self-contained MicroPython firmware for the Rev B rig with an **active-LOW**
relay board. Uploading these two files is all the ESP32 needs; nothing else
(no Wi-Fi, MQTT, app, simulator or serial terminal) is required.

## What it does when power is applied

1. `boot.py` drives K1-K5 (GPIO16-19, 23) to HIGH (relay off) and puts the
   MCP23017 outputs K6/K7/K8 in their de-energised state (K7 NC keeps the
   aerator ON).
2. `main.py` initialises I2C, the MCP23017 and the optional 16x2 LCD.
3. It checks the rain float (GPIO36) and, when the MCP23017 responds, the
   E-stop input (MCP GPB1). If a required safety input says stop, the motor is
   blocked and the LCD / serial shows the reason. If the MCP23017 is absent,
   the code prints a warning, relies on the hardware E-stop contact, and still
   runs the direct D19 motor (set `REQUIRE_MCP_OK = True` to block instead).
4. It runs the **D19 / K4 / zone-4 motor ON for 5 seconds**.
5. It turns the motor **OFF and waits 5 seconds** (the requested 5 s on /
   5 s off cycle).
6. It stays idle with the motor OFF, feeding the 30 s watchdog, until the
   board is power-cycled or reset.

`REPEAT_FOREVER = True` in `main.py` changes this to an endless 5 s on / 5 s
off loop. `ON_SECONDS`, `OFF_SECONDS`, the safety gates and relay polarity are
all constants at the top of `main.py`.

## Install

From the repository root in CMD (COM port may differ):

```cmd
D:\python_file\python.exe -m mpremote connect COM3 cp firmware\standalone_boot\boot.py :boot.py
D:\python_file\python.exe -m mpremote connect COM3 cp firmware\standalone_boot\main.py :main.py
D:\python_file\python.exe -m mpremote connect COM3 reset
```

The board runs the sequence automatically on every reset/power-up. Serial
diagnostics are printed at 115200 baud (`BOOT`, `INPUTS`, `DEMO`, `IDLE`).

## Safety notes

- The code assumes an **active-LOW** relay board (`LOW` = energised). If your
  board is active-HIGH, set `ACTIVE_LOW = False` and adjust the boot script.
- `REQUIRE_RAIN_OK` and `REQUIRE_ESTOP_OK` default to `True`.
  `REQUIRE_MCP_OK` defaults to `False` so the direct D19 motor can still be
  demonstrated when the MCP23017 is not wired; set it to `True` on the full
  rig to block the motor on an expander fault.
- **Active-LOW power-loss warning:** if the relay board's IN pin is pulled low
  (or floats low) while the ESP32 is off, the relay can stay energised. Use a
  10 kOhm pull-up to 3.3 V on the relay inputs, or power the ESP32 and relay
  board from the same supply, so a lost controller cannot leave the motor ON.
- This is a one-shot demo run, not the full Farm Loop MQTT/automation firmware.
  The existing `agrisync` package and backups remain on the device.
