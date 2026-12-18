"""Minimal bench CLI for a single 12V motor on ESP32 D19 (GPIO19 / K4 / zone 4).

Relay board is ACTIVE-LOW:
  D19 = LOW  -> relay energised -> motor ON
  D19 = HIGH -> relay released  -> motor OFF

Safety behaviour:
  - Motor is OFF at boot and stays OFF until a serial command arrives.
  - Timed runs auto-stop after the requested duration (max 60 s).
  - Any exception / Ctrl-C forces D19 back to OFF.
  - Watchdog is fed only while this command loop is alive.

USB serial CLI (115200 baud, send with CR/LF):
  help | ?        show commands
  status          show D19 level and remaining run time
  run <sec>       turn motor ON for <sec> (1-60), then OFF automatically
  on <sec>        same as run
  z4 <sec>        same as run (zone-4 naming)
  off | stop      turn motor OFF immediately
"""
import select
import sys
import time

from machine import Pin, WDT

PIN_NO = 19
ACTIVE_LOW = True
ON_LEVEL = 0 if ACTIVE_LOW else 1
OFF_LEVEL = 1 if ACTIVE_LOW else 0
MAX_ON_S = 60

pin = Pin(PIN_NO, Pin.OUT, value=OFF_LEVEL)

try:
    wdt = WDT(timeout=30000)
except Exception:
    wdt = None

HELP = """Motor bench CLI (D19 / GPIO19, active-LOW relay)
  help | ?        this text
  status          D19 level and remaining time
  run <sec>       ON for 1-60 s, then OFF automatically
  on <sec>        same as run
  z4 <sec>        same as run
  off | stop      OFF immediately
"""


def _to_int(tok):
    try:
        return int(tok)
    except Exception:
        return None


def _off():
    pin.value(OFF_LEVEL)


def _state_line(remaining_s):
    level = pin.value()
    motor = "ON" if level == ON_LEVEL else "OFF"
    if remaining_s is None:
        return "D19=%s motor=%s (OFF by default)" % (
            "LOW" if level == 0 else "HIGH", motor)
    return "D19=%s motor=%s remaining=%ds" % (
        "LOW" if level == 0 else "HIGH", motor, remaining_s)


def _handle(line, now_ms, on_until_ms):
    """Return new on_until_ms (or None if OFF)."""
    parts = (line or "").strip().split()
    if not parts:
        return on_until_ms
    cmd = parts[0].lower()

    if cmd in ("help", "?"):
        print(HELP.rstrip())
        return on_until_ms

    if cmd == "status":
        if on_until_ms is None:
            print("OK " + _state_line(None))
        else:
            rem_ms = time.ticks_diff(on_until_ms, now_ms)
            rem_s = max(0, (rem_ms + 999) // 1000)
            print("OK " + _state_line(rem_s))
        return on_until_ms

    if cmd in ("off", "stop"):
        _off()
        print("OK motor OFF (D19=HIGH)")
        return None

    if cmd in ("run", "on", "z4"):
        if len(parts) != 2:
            print("ERR usage: %s <sec> (1-%d)" % (cmd, MAX_ON_S))
            return on_until_ms
        dur = _to_int(parts[1])
        if dur is None or dur < 1:
            print("ERR duration must be 1-%d seconds" % MAX_ON_S)
            return on_until_ms
        if dur > MAX_ON_S:
            print("ERR duration too long (max %ds)" % MAX_ON_S)
            return on_until_ms
        if on_until_ms is not None:
            rem_s = max(1, (time.ticks_diff(on_until_ms, now_ms) + 999) // 1000)
            print("ERR busy: motor already ON (%ds left); send 'off' first" % rem_s)
            return on_until_ms
        pin.value(ON_LEVEL)
        on_until_ms = time.ticks_add(now_ms, dur * 1000)
        print("OK motor ON for %ds (D19=LOW)" % dur)
        return on_until_ms

    print("ERR unknown command '%s' (type help)" % cmd)
    return on_until_ms


def _run():
    _off()
    print("")
    print("D19 motor bench CLI ready. Motor is OFF. Type 'help' + Enter.")
    try:
        poller = select.poll()
        poller.register(sys.stdin, select.POLLIN)
    except Exception:
        poller = None
    buf = ""
    on_until_ms = None
    while True:
        if wdt is not None:
            try:
                wdt.feed()
            except Exception:
                pass
        now_ms = time.ticks_ms()
        if on_until_ms is not None and time.ticks_diff(now_ms, on_until_ms) >= 0:
            _off()
            on_until_ms = None
            print("OK motor OFF (run duration elapsed, D19=HIGH)")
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
                            on_until_ms = _handle(line, time.ticks_ms(), on_until_ms)
                    else:
                        buf += ch
            except Exception:
                pass
        time.sleep_ms(10)


def main():
    try:
        _run()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        print("ERR %s" % exc)
    finally:
        _off()
        print("Motor forced OFF (D19=HIGH).")


main()
