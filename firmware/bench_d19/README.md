# D19 single-motor bench CLI (active-LOW relay)

Temporary bench firmware for the ESP32 when only the 12V motor on D19
(GPIO19 / K4 / irrigation zone 4) is wired, without the MCP23017/sensors.

- Relay logic is **active-LOW**: `LOW` = relay energised (motor ON),
  `HIGH` = relay released (motor OFF).
- Boot drives D19 `HIGH` immediately; the motor stays OFF until a serial
  command arrives.
- Commands over USB serial at **115200 baud** (CR/LF):
  - `help`
  - `status`
  - `run 5` / `on 5` / `z4 5` (1-60 s, auto-off)
  - `off` / `stop`

## Files

- `boot.py` — drives D19 HIGH as early as possible on every reset (motor OFF).
- `main.py` — serial command loop; auto-off after timed run; forces OFF on
  any exception/Ctrl-C; feeds the 30 s watchdog while alive.
- `backup_main_agrisync.py` / `backup_boot_agrisync.py` — copies of the
  original AgriSync firmware files from the device before replacement.

## Install on the device (already done)

```powershell
mpremote connect COM3 cp firmware/bench_d19/boot.py :boot.py
mpremote connect COM3 cp firmware/bench_d19/main.py :main.py
mpremote connect COM3 reset
```

## Send commands

Use any USB serial terminal at 115200 baud, e.g.:

```powershell
python -m serial.tools.miniterm COM3 115200
```

Do not use `mpremote repl` for normal control: connecting with `mpremote`
sends Ctrl-C, which stops the bench CLI (it forces the motor OFF first).

## Restore the full AgriSync firmware

```powershell
mpremote connect COM3 cp firmware/bench_d19/backup_boot_agrisync.py :boot.py
mpremote connect COM3 cp firmware/bench_d19/backup_main_agrisync.py :main.py
mpremote connect COM3 reset
```

Warning: the full AgriSync firmware assumes an active-HIGH relay board
(`driver.active_high: true`) and requires the MCP23017 expander at I2C
address `0x20` (SDA=21, SCL=22). With this active-LOW relay, restoring it
will turn the motor ON whenever D19 is driven LOW (boot and
`IO_EXPANDER_FAULT` fallback), so fix polarity/hardware before restoring.
