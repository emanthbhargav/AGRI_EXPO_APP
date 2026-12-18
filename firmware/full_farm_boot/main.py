"""AGRI_SYNC (Farm Loop Rev B) — ESP32 MicroPython firmware entry point.

Boot sequence (SAFE-14):
  1. Direct relay driver inputs K1-K5 LOW immediately (safe outputs).
  2. Load and validate config/defaults.json; apply NVS calibration overrides.
  3. Boot mode is always MANUAL (a stored MAINTENANCE/AUTO is never restored).
  4. Init I2C/MCP23017 (latches LOW before outputs -> K7 de-energised = aerator ON),
     sensors, optional Wi-Fi/SNTP, control loop at 100 ms, USB serial CLI.
  5. Watchdog (30 s) is fed only by the control loop after a full cycle.

USB serial (115200): telemetry prints every state_publish_s seconds; type
'help' + Enter for the local service CLI.
"""
import gc
import sys

from agrisync.hal.board import safe_boot_direct_pins

# SAFE-06: assert direct driver inputs LOW as early as possible at boot.
safe_boot_direct_pins()

import asyncio

from agrisync import DEVICE_ID, FW_VERSION
from agrisync.clock import Clock
from agrisync.config import (
    apply_calibration_overrides, load_json_file, validate_config,
)
from agrisync.domain import counters
from agrisync.domain.alarms import AlarmManager
from agrisync.domain.model import new_state
from agrisync.hal.hardware import HardwareHAL
from agrisync.services.control import ControlLoop
from agrisync.services.display import DisplayService
from agrisync.services.net import Network
from agrisync.services.sensors import SensorHub
from agrisync.services.serial_cli import SerialCLI
from agrisync.store.nvs import Store

CONFIG_PATH = "/config/defaults.json"

# Power-on demo: one timed zone-4 (D19 / K4) run, 5 s, via the normal
# safety-checked manual path.
DEMO_TARGET = "z4"
DEMO_SECONDS = 5


def _new_boot_id():
    try:
        import uos
        raw = uos.urandom(4)
        return "".join("%02x" % b for b in raw)
    except Exception:
        return "00000001"


def _reset_cause():
    try:
        import machine
        return str(machine.reset_cause())
    except Exception:
        return "unknown"


def boot():
    print("")
    print("AGRI_SYNC (Farm Loop Rev B) firmware %s  device=%s" % (FW_VERSION, DEVICE_ID))
    try:
        cfg = load_json_file(CONFIG_PATH)
    except Exception as exc:
        print("BOOT ERROR: cannot load %s: %s" % (CONFIG_PATH, exc))
        raise
    ok, reason = validate_config(cfg)
    if not ok:
        print("BOOT ERROR: %s invalid: %s" % (CONFIG_PATH, reason))
        raise ValueError("invalid config: %s" % reason)

    store = Store()
    overrides = store.get_json("cal")
    if overrides and apply_calibration_overrides(cfg, overrides):
        print("config: per-zone soil calibration loaded from NVS")

    state = new_state()   # mode MANUAL on every boot (SAFE-14)
    saved_counters = store.get_json("counters")
    if saved_counters:
        counters.counters_from_store(state, saved_counters)

    hal = HardwareHAL(enable_watchdog=True)
    clock = Clock(hal.clock.now_s)
    alarms = AlarmManager()
    hub = SensorHub(hal, state, cfg, alarms, hal.clock.now_ms())

    net = Network()
    net.attach_clock(clock)
    if net.enabled:
        net.start()
        print("wifi: station connect requested (SSID configured in secrets.py)")

    loop = ControlLoop(
        cfg, state, hal, hub, clock, alarms, store=store,
        device_id=DEVICE_ID, fw=FW_VERSION, boot_id=_new_boot_id(),
        network=net)
    display = DisplayService(hal.lcd, state, hal.clock.now_ms())
    cli = SerialCLI(loop, state, cfg, clock, store=store, display=display)
    print("boot: reset_cause=%s mode=%s store=%s expander=%s lcd=%s" % (
        _reset_cause(), state["mode"],
        "nvs" if store.available else "ram-only",
        "ok" if not hal.expander.fault else "not-ready/fault",
        ("0x%02X" % hal.lcd_addr) if hal.lcd is not None else "none"))
    print("Telemetry every %ds. Type 'help' + Enter for serial CLI." % (
        cfg["sampling"]["state_publish_s"]))
    return hal, loop, cli, display


async def _sleep_ms(ms):
    try:
        await asyncio.sleep_ms(ms)
    except AttributeError:
        await asyncio.sleep(ms / 1000.0)


async def control_task(loop, hal):
    while True:
        t0 = hal.clock.now_ms()
        try:
            loop.step(t0)
        except Exception as exc:
            # Never let a logic bug starve the watchdog/CLI; print and go safe.
            try:
                hal.outputs.direct_low()
            except Exception:
                pass
            print("LOOP ERROR: %s" % exc)
        await _sleep_ms(100)


async def cli_task(cli, hal):
    poller = None
    try:
        import select
        poller = select.poll()
        poller.register(sys.stdin, select.POLLIN)
    except Exception:
        poller = None
    buf = ""
    while True:
        if poller is not None:
            try:
                while poller.poll(0):
                    ch = sys.stdin.read(1)
                    if not ch:
                        break
                    if ch in ("\r", "\n"):
                        line = buf
                        buf = ""
                        if line.strip():
                            try:
                                out = cli.handle_line(line, hal.clock.now_ms())
                            except Exception as exc:
                                out = "ERR %s" % exc
                            if out:
                                print(out)
                    else:
                        buf += ch
            except Exception:
                pass
        await _sleep_ms(50)


async def display_task(display, hal):
    if display.lcd is None:
        return
    while True:
        try:
            display.poll(hal.clock.now_ms())
        except Exception:
            pass
        await _sleep_ms(250)


async def demo_task(loop, hal, cli):
    """One automatic zone-4 / D19 run at power-up (no laptop needed).

    It goes through the same serial-CLI/domain path as a manual command, so
    safety blocks still apply.  With the MCP23017 missing the run is rejected
    with IO_EXPANDER_FAULT and the LCD/serial show the reason.
    """
    await _sleep_ms(2500)
    try:
        out = cli.handle_line("run %s %d" % (DEMO_TARGET, DEMO_SECONDS), hal.clock.now_ms())
    except Exception as exc:
        out = "ERR %s" % exc
    print("BOOT DEMO: %s" % out)


async def _runner(loop, hal, cli, display):
    asyncio.create_task(control_task(loop, hal))
    asyncio.create_task(cli_task(cli, hal))
    asyncio.create_task(display_task(display, hal))
    asyncio.create_task(demo_task(loop, hal, cli))
    while True:
        await _sleep_ms(1000)


def main():
    hal = None
    try:
        gc.collect()
        hal, loop, cli, display = boot()
        asyncio.run(_runner(loop, hal, cli, display))
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        print("FATAL: %s" % exc)
        try:
            import time
            time.sleep(3)
            import machine
            machine.reset()
        except Exception:
            pass
    finally:
        # Interrupted from REPL (Ctrl-C): force outputs safe before returning.
        if hal is not None:
            try:
                hal.outputs.direct_low()
                if hal.expander is not None and hal.expander.mcp is not None:
                    # Active-LOW relay board: 0x0F = all GPA outputs HIGH =
                    # K6/K8 off, K7 de-energised -> aerator ON.
                    hal.expander.mcp.write_outputs(0x0F)
            except Exception:
                pass
            print("AGRI_SYNC stopped; outputs forced safe (pumps/mist/return off, aerator on).")


if __name__ == "__main__":
    main()
