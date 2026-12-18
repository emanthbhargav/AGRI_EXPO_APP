"""Farm Loop Rev B - autonomous power-on motor run (no laptop required).

When the ESP32 is powered up, this file runs automatically:

  1. Force every relay output to its safe/de-energised state.
  2. Initialise the MCP23017 and the optional 16x2 I2C LCD.
  3. Check the rain float and E-stop input.
  4. Run the D19 / K4 / zone-4 motor ON for ON_SECONDS (5 s).
  5. Turn it OFF and wait OFF_SECONDS (5 s) for the requested demo cycle.
  6. Stay safe and idle (watchdog fed, motor off) until the next power cycle.

No Wi-Fi, MQTT, app, simulator or serial command is needed.  Serial output is
only for observation; the sequence does not wait for any input.

Relay board polarity: ACTIVE-LOW
    D19 = LOW  -> K4 relay energised -> motor ON
    D19 = HIGH -> K4 relay released  -> motor OFF
"""

import time

from machine import I2C, Pin, WDT

# ---------------------------------------------------------------------------
# Demo settings - edit these, then copy the file to the ESP32 as :main.py
# ---------------------------------------------------------------------------
ON_SECONDS = 5
OFF_SECONDS = 5
REPEAT_FOREVER = False          # True = keep cycling ON/OFF until power off

ACTIVE_LOW = True               # relay board is active-LOW
MOTOR_PIN = 19                  # D19 = K4 = irrigation zone 4
DIRECT_PINS = (16, 17, 18, 19, 23)  # K1-K5

I2C_SDA = 21
I2C_SCL = 22
MCP_ADDRESS = 0x20
LCD_ADDRESSES = (0x27, 0x3F)
RAIN_FLOAT_PIN = 36             # HIGH = low water / open wire (fail-safe)

# Safety gates.  Keep these True on the full rig: a low rain tank or a pressed
# E-stop must prevent irrigation.  REQUIRE_MCP_OK=False lets the direct D19
# motor run even when the MCP23017 (K6-K8 + E-stop sense) is not connected;
# the hardware E-stop contact still cuts the pump bus on a correctly wired rig.
REQUIRE_RAIN_OK = True
REQUIRE_ESTOP_OK = True
REQUIRE_MCP_OK = False

ON_LEVEL = 0 if ACTIVE_LOW else 1
OFF_LEVEL = 1 if ACTIVE_LOW else 0

# MCP23017 registers.
IODIRA = 0x00
IODIRB = 0x01
GPPUB = 0x0D
GPIOB = 0x13
OLATA = 0x14


# ---------------------------------------------------------------------------
# Minimal 16x2 LCD driver (PCF8574 backpack, 4-bit mode)
# ---------------------------------------------------------------------------
RS = 0x01
EN = 0x04
BL = 0x08


def _sleep_us(us):
    try:
        time.sleep_us(us)
    except AttributeError:
        time.sleep(us / 1000000.0)


def _sleep_ms(ms):
    try:
        time.sleep_ms(ms)
    except AttributeError:
        time.sleep(ms / 1000.0)


class Lcd:
    def __init__(self, i2c, addr):
        self.i2c = i2c
        self.addr = addr
        self.lines = [None, None]
        self._init()

    def _raw(self, value):
        self.i2c.writeto(self.addr, bytes([value & 0xFF]))

    def _pulse(self, value):
        self._raw(value | EN)
        _sleep_us(2)
        self._raw(value & ~EN)
        _sleep_us(60)

    def _nibble(self, nibble, rs):
        self._pulse((nibble & 0xF0) | rs | BL)

    def _send(self, value, rs):
        self._nibble(value & 0xF0, rs)
        self._nibble((value << 4) & 0xF0, rs)

    def _command(self, value):
        self._send(value, 0)

    def _data(self, value):
        self._send(value, RS)

    def _init(self):
        self._raw(BL)
        _sleep_ms(50)
        self._nibble(0x30, 0)
        _sleep_ms(5)
        self._nibble(0x30, 0)
        _sleep_us(150)
        self._nibble(0x30, 0)
        _sleep_us(150)
        self._nibble(0x20, 0)
        _sleep_ms(1)
        self._command(0x28)  # 4-bit, 2 lines, 5x8 font
        self._command(0x0C)  # display on, cursor off
        self._command(0x06)  # increment, no shift
        self._command(0x01)  # clear
        _sleep_ms(3)

    def _put(self, row, text):
        self._command(0x80 | (0x40 if row else 0x00))
        text = (text or "")[:16]
        text += " " * (16 - len(text))
        for ch in text:
            code = ord(ch)
            self._data(code if 32 <= code <= 126 else 0x3F)

    def show(self, line1, line2=""):
        rows = (line1 or "", line2 or "")
        for row in range(2):
            text = rows[row][:16]
            text += " " * (16 - len(text))
            if text != self.lines[row]:
                self._put(row, text)
                self.lines[row] = text


def _lcd_show(lcd, line1, line2=""):
    if lcd is None:
        return
    try:
        lcd.show(line1, line2)
    except Exception as error:
        print("LCD error:", repr(error))


def _find_lcd(i2c):
    try:
        found = i2c.scan()
    except Exception:
        return None
    for addr in LCD_ADDRESSES:
        if addr in found:
            return addr
    return None


# ---------------------------------------------------------------------------
# Hardware safe state
# ---------------------------------------------------------------------------
def _set_direct_off():
    for pin_no in DIRECT_PINS:
        Pin(pin_no, Pin.OUT, value=OFF_LEVEL)


def _mcp_init(i2c):
    """Initialise MCP23017 with all relay outputs DE-ENERGISED."""
    safe = 0x0F if ACTIVE_LOW else 0x00
    i2c.writeto_mem(MCP_ADDRESS, 0x0A, b"\x00")      # IOCON: sequential mode
    i2c.writeto_mem(MCP_ADDRESS, OLATA, bytes([safe]))  # latch safe level first
    i2c.writeto_mem(MCP_ADDRESS, IODIRA, b"\xf0")    # GPA0-GPA3 outputs
    i2c.writeto_mem(MCP_ADDRESS, IODIRB, b"\xff")    # GPB all inputs
    i2c.writeto_mem(MCP_ADDRESS, 0x0C, b"\x00")      # GPPUA
    i2c.writeto_mem(MCP_ADDRESS, GPPUB, b"\x03")     # pull-ups: sump, E-stop
    if i2c.readfrom_mem(MCP_ADDRESS, IODIRA, 1)[0] != 0xF0:
        raise OSError("MCP23017 IODIRA verify failed")
    if i2c.readfrom_mem(MCP_ADDRESS, OLATA, 1)[0] != safe:
        raise OSError("MCP23017 OLATA verify failed")
    return True


def _read_inputs(i2c, mcp_ok):
    rain_low = True
    estop = None
    sump_low = None
    try:
        rain_low = Pin(RAIN_FLOAT_PIN, Pin.IN).value() == 1
    except Exception:
        pass
    if mcp_ok:
        try:
            gpb = i2c.readfrom_mem(MCP_ADDRESS, GPIOB, 1)[0]
            sump_low = bool(gpb & 0x01)
            estop = bool(gpb & 0x02)
        except Exception:
            estop = None
            sump_low = None
    return {
        "rain_low": rain_low,
        "sump_low": sump_low,
        "estop": estop,
    }


def _wait_ms(ms, watchdog):
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < ms:
        if watchdog is not None:
            try:
                watchdog.feed()
            except Exception:
                pass
        _sleep_ms(50)


# ---------------------------------------------------------------------------
# Power-on sequence
# ---------------------------------------------------------------------------
def run_demo(lcd, watchdog):
    motor = Pin(MOTOR_PIN, Pin.OUT, value=OFF_LEVEL)
    motor.value(OFF_LEVEL)
    _lcd_show(lcd, "FARM LOOP", "MOTOR OFF")
    print("SAFE: motor OFF (D19=%s)" % ("HIGH" if OFF_LEVEL else "LOW"))

    print("DEMO: motor ON for %ds" % ON_SECONDS)
    _lcd_show(lcd, "MOTOR ON", "%ds" % ON_SECONDS)
    motor.value(ON_LEVEL)
    _wait_ms(ON_SECONDS * 1000, watchdog)

    motor.value(OFF_LEVEL)
    print("DEMO: motor OFF for %ds" % OFF_SECONDS)
    _lcd_show(lcd, "MOTOR OFF", "WAIT %ds" % OFF_SECONDS)
    _wait_ms(OFF_SECONDS * 1000, watchdog)
    print("DEMO: run complete; motor stays OFF")


def main():
    _set_direct_off()

    i2c = None
    mcp_ok = False
    lcd = None
    try:
        i2c = I2C(0, scl=Pin(I2C_SCL), sda=Pin(I2C_SDA), freq=100000)
        try:
            print("I2C scan:", [hex(a) for a in i2c.scan()])
        except Exception as error:
            print("I2C scan failed:", repr(error))
        try:
            mcp_ok = _mcp_init(i2c)
        except Exception as error:
            print("MCP23017 not available:", repr(error))
        addr = _find_lcd(i2c)
        if addr is not None:
            lcd = Lcd(i2c, addr)
            print("LCD found at 0x%02X" % addr)
        else:
            print("LCD not found (0x27/0x3F); continuing without it")
    except Exception as error:
        print("I2C/LCD init error:", repr(error))

    _lcd_show(lcd, "FARM LOOP", "SAFE CHECK")

    inputs = _read_inputs(i2c, mcp_ok)
    print("INPUTS: rain_low=%s sump_low=%s estop=%s mcp_ok=%s" % (
        inputs["rain_low"], inputs["sump_low"], inputs["estop"], mcp_ok))
    if not mcp_ok:
        print("WARNING: MCP23017 missing - E-stop sense and K6-K8 are not "
              "under firmware control; hardware E-stop must still cut the bus")

    watchdog = None
    try:
        watchdog = WDT(timeout=30000)
    except Exception:
        pass

    blocked = None
    if REQUIRE_MCP_OK and not mcp_ok:
        blocked = "MCP FAULT"
    elif REQUIRE_ESTOP_OK and inputs["estop"]:
        blocked = "E-STOP"
    elif REQUIRE_RAIN_OK and inputs["rain_low"]:
        blocked = "RAIN LOW"

    if blocked is not None:
        print("BLOCKED: %s - motor will not run" % blocked)
        _lcd_show(lcd, "BLOCKED", blocked)
        while True:
            if watchdog is not None:
                try:
                    watchdog.feed()
                except Exception:
                    pass
            _sleep_ms(1000)

    try:
        first = True
        while True:
            if first:
                _lcd_show(lcd, "FARM LOOP", "BOOT RUN")
                first = False
            run_demo(lcd, watchdog)
            if not REPEAT_FOREVER:
                break
            _lcd_show(lcd, "FARM LOOP", "NEXT CYCLE")

        _lcd_show(lcd, "RUN COMPLETE", "MOTOR OFF")
        print("IDLE: sequence finished; motor OFF until power cycle")
        while True:
            if watchdog is not None:
                try:
                    watchdog.feed()
                except Exception:
                    pass
            _sleep_ms(1000)
    except KeyboardInterrupt:
        print("Stopped from serial; forcing motor OFF")
    finally:
        try:
            Pin(MOTOR_PIN, Pin.OUT, value=OFF_LEVEL)
        except Exception:
            pass
        _set_direct_off()
        _lcd_show(lcd, "STOPPED", "MOTOR OFF")


main()