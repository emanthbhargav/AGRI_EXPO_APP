"""16x2 LCD driver, page formatting and rotating-display tests (no hardware)."""

from farmloop.domain import lcd_format
from farmloop.hal.lcd1602 import PCF8574LCD, find_lcd_address
from farmloop.services.display import DisplayService
from helpers import make_engine


class FakeI2C:
    def __init__(self, addresses=(0x27,)):
        self.addresses = list(addresses)
        self.writes = []

    def scan(self):
        return list(self.addresses)

    def writeto(self, addr, data):
        self.writes.append((addr, bytes(data)))


class FakeLCD:
    def __init__(self, fail=False):
        self.lines = None
        self.fail = fail
        self.init_count = 0
        self.show_count = 0

    def init(self):
        self.init_count += 1
        if self.fail:
            raise OSError("lcd gone")

    def show_lines(self, line1, line2=""):
        if self.fail:
            raise OSError("lcd gone")
        self.show_count += 1
        self.lines = (line1, line2)

    def write_codes(self, row, col, codes):
        if self.fail:
            raise OSError("lcd gone")

    def load_chars(self, glyphs):
        if self.fail:
            raise OSError("lcd gone")


def test_lcd_address_detection_prefers_configured_then_standard():
    assert find_lcd_address(FakeI2C([0x20, 0x27])) == 0x27
    assert find_lcd_address(FakeI2C([0x20, 0x3F])) == 0x3F
    assert find_lcd_address(FakeI2C([0x20, 0x21])) == 0x21
    assert find_lcd_address(FakeI2C([0x20, 0x3F]), preferred=0x27) == 0x3F
    assert find_lcd_address(FakeI2C([0x20, 0x27]), preferred=0x27) == 0x27
    # 0x20 belongs to the MCP23017 and must never be used for the LCD.
    assert find_lcd_address(FakeI2C([0x20]), preferred=0x20) is None
    assert find_lcd_address(FakeI2C([])) is None


def test_lcd_driver_writes_padded_lines_and_skips_unchanged_rows():
    i2c = FakeI2C()
    lcd = PCF8574LCD(i2c, 0x27)
    assert i2c.writes
    assert lcd._last_lines == [None, None]

    lcd.show_lines("HELLO", "WORLD")
    assert lcd._last_lines[0] == "HELLO" + " " * 11
    assert lcd._last_lines[1] == "WORLD" + " " * 11
    writes_after_first = len(i2c.writes)

    # Same lines: no new I2C traffic.
    lcd.show_lines("HELLO", "WORLD")
    assert len(i2c.writes) == writes_after_first

    # Longer/unsupported text is clipped and sanitised by _put_row.
    lcd.show_lines("0123456789ABCDEFGHI", "\x01")
    assert lcd._last_lines[0] == "0123456789ABCDEF"
    assert lcd._last_lines[1] == "?" + " " * 15


def test_lcd_pages_are_exactly_two_sixteen_character_lines():
    engine = make_engine()
    state = engine.snapshot(advance_seq=False)
    expected = [
        ("FARM LOOP MANUAL", "ALM: none       "),
        ("Z1: 50% Z2: 50% ", "Z3: 50% Z4: 50% "),
        ("AIR 28.0C  60%  ", "T:25.0 R:OK S:OK"),
        ("Z1:OFF Z2:OFF   ", "Z3:OFF Z4:OFF   "),
        ("MIST:OFF RET:ON ", "AER:ON          "),
    ]
    for page in range(lcd_format.PAGE_COUNT):
        line1, line2 = lcd_format.render_page(state, page)
        assert (line1, line2) == expected[page]
        assert len(line1) == 16 and len(line2) == 16


def test_lcd_alarm_summary_and_invalid_sensor_pages():
    engine = make_engine()
    state = engine.snapshot(advance_seq=False)
    state["alarms"] = ["LOW_RAIN_WATER", "E_STOP_ENGAGED", "DHT_FAULT"]
    assert lcd_format.alarm_line(state["alarms"]) == "ALM: E-STOP+2   "
    assert lcd_format.render_page(state, 0)[1] == "ALM: E-STOP+2   "

    state["sensors"]["soil"] = [
        {"zone": 1, "raw": 0, "pct": 0, "valid": False},
        {"zone": 2, "raw": 0, "pct": 0, "valid": False},
        {"zone": 3, "raw": 0, "pct": 0, "valid": False},
        {"zone": 4, "raw": 0, "pct": 0, "valid": False},
    ]
    assert lcd_format.render_page(state, 1) == (
        "SOIL: NO SENSOR ", "CHECK SOIL PROBE"
    )

    state["sensors"]["air"] = {"valid": False, "temp_c": None, "rh_pct": None}
    state["sensors"]["tank_water"] = {"valid": False, "temp_c": None}
    state["sensors"]["rain_tank"] = {"valid": False, "low": True}
    state["sensors"]["sump"] = {"valid": False, "low": True}
    assert lcd_format.render_page(state, 2) == (
        "AIR: NO SENSOR  ", "T:NONE R:NO S:NO"
    )


def test_display_rotates_pages_and_does_not_advance_contract_sequence():
    engine = make_engine()
    lcd = FakeLCD()
    display = DisplayService(lcd, engine, now_ms=0, enable_animation=False)
    seq_before = engine.seq

    display.poll(0)
    assert lcd.lines == ("FARM LOOP MANUAL", "ALM: none       ")
    assert engine.seq == seq_before

    display.poll(2999)
    assert lcd.lines[0].startswith("FARM LOOP")

    display.poll(3000)
    assert lcd.lines == ("Z1: 50% Z2: 50% ", "Z3: 50% Z4: 50% ")

    display.poll(6000)
    assert lcd.lines[0].startswith("AIR 28.0C")


def test_display_boot_and_error_messages_override_rotation():
    engine = make_engine()
    lcd = FakeLCD()
    display = DisplayService(lcd, engine, now_ms=0, enable_animation=False)

    display.show_message("NOT PROVISIONED", "CHECK SECRETS")
    display.poll(0)
    assert lcd.lines == ("NOT PROVISIONED ", "CHECK SECRETS   ")

    display.set_message_lines("BOOT ERROR", "SENSOR TIMEOUT")
    display.poll(10)
    assert lcd.lines == ("BOOT ERROR      ", "SENSOR TIMEOUT  ")

    display.clear_message()
    display.poll(20)
    assert lcd.lines == ("FARM LOOP MANUAL", "ALM: none       ")


def test_display_is_optional_and_marks_failed_lcd_absent():
    display = DisplayService(None, make_engine())
    display.poll(0)  # must not raise

    lcd = FakeLCD(fail=True)
    display = DisplayService(lcd, make_engine(), now_ms=0, enable_animation=False)
    display.poll(0)
    display.poll(10)
    display.poll(20)
    assert display.present is False


def test_display_startup_animation_and_fade_run_without_errors():
    class AnimLCD(FakeLCD):
        def __init__(self):
            super().__init__()
            self.glyph_loads = 0
            self.code_writes = 0

        def write_codes(self, row, col, codes):
            self.code_writes += 1

        def load_chars(self, glyphs):
            self.glyph_loads += 1

    lcd = AnimLCD()
    display = DisplayService(lcd, make_engine(), now_ms=0, enable_animation=True)
    now = 0
    for _ in range(100):
        display.poll(now)
        now += 50
    assert lcd.glyph_loads >= 2  # startup logo, then dither fade tiles
    assert lcd.code_writes > 0
    assert display.present is True


def test_display_recovery_reinitialises_lcd():
    lcd = FakeLCD(fail=True)
    display = DisplayService(lcd, make_engine(), now_ms=0, enable_animation=False)
    for tick in (0, 10, 20):
        display.poll(tick)
    assert display.present is False

    lcd.fail = False
    display.poll(20 + 10000)
    assert lcd.init_count == 1
    assert display.present is True