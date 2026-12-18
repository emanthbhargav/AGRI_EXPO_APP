"""16x2 HD44780 LCD on a PCF8574 I2C backpack (4-bit mode).

Backpack bit map (standard):
  P0 = RS, P1 = RW (tied low), P2 = E, P3 = backlight, P4..P7 = D4..D7

Shares the ESP32 I2C bus with the MCP23017 (SDA GPIO21 / SCL GPIO22).
Typical backpack addresses are 0x27 (PCF8574) and 0x3F (PCF8574A).
Address 0x20 is reserved for the MCP23017 and is never auto-selected.

Power note (verified on the AGRI_SYNC bench): many 16x2 LCD glasses are
blank at 3.3 V VCC even though the PCF8574 still ACKs and accepts commands.
Run the backpack VCC from 5 V for visible contrast, keeping any I2C pull-ups
referenced to 3.3 V (never pull ESP32 SDA/SCL above 3.3 V).

The module has no ``machine`` dependency and uses time.sleep_us/sleep_ms on
MicroPython (with CPython fallbacks), so it can be unit-tested with a fake
I2C object.
"""
import time

try:
    _sleep_ms = time.sleep_ms
    _sleep_us = time.sleep_us
except AttributeError:
    def _sleep_ms(ms):
        time.sleep(ms / 1000.0)

    def _sleep_us(us):
        time.sleep(us / 1000000.0)

RS = 0x01
RW = 0x02
EN = 0x04
BL = 0x08

LCD_ADDRESSES = (0x27, 0x3F)
MCP23017_ADDRESS = 0x20


def _address_usable(addr):
    if addr is None:
        return False
    try:
        addr = int(addr)
    except (TypeError, ValueError):
        return False
    if addr == MCP23017_ADDRESS:
        return False
    return (0x21 <= addr <= 0x27) or (0x38 <= addr <= 0x3F)


def find_lcd_address(i2c, preferred=None):
    """Return the LCD backpack address on ``i2c`` or ``None``.

    ``preferred`` (for example ``LCD_I2C_ADDR`` from secrets.py) wins when it
    responds.  Otherwise 0x27/0x3F are tried first, then any other address in
    the PCF8574/PCF8574A ranges.  The MCP23017 at 0x20 is always skipped.
    """
    try:
        found = list(i2c.scan())
    except Exception:
        found = []
    try:
        preferred = int(preferred) if preferred is not None else None
    except (TypeError, ValueError):
        preferred = None
    if preferred is not None and preferred in found and _address_usable(preferred):
        return preferred
    for addr in LCD_ADDRESSES:
        if addr in found:
            return addr
    for addr in found:
        if _address_usable(addr):
            return addr
    return None


class PCF8574LCD:
    def __init__(self, i2c, addr=0x27, cols=16, rows=2):
        self.i2c = i2c
        self.addr = addr
        self.cols = cols
        self.rows = rows
        self._bl = BL
        self._last_lines = [None] * rows
        self.init()

    # -- low-level PCF8574 writes ------------------------------------------

    def _raw(self, value):
        self.i2c.writeto(self.addr, bytes([value & 0xFF]))

    def _pulse(self, value):
        self._raw(value | EN)
        _sleep_us(2)
        self._raw(value & ~EN)
        _sleep_us(60)

    def _nibble(self, high_nibble, rs):
        base = (high_nibble & 0xF0) | rs | self._bl
        self._pulse(base)

    def _send(self, value, rs):
        self._nibble(value & 0xF0, rs)
        self._nibble((value << 4) & 0xF0, rs)

    def _command(self, cmd):
        self._send(cmd, 0)

    def _write_data(self, val):
        self._send(val, RS)

    # -- public API ---------------------------------------------------------

    def init(self):
        """HD44780 8-bit -> 4-bit reset sequence, then 2-line display setup."""
        self._raw(self._bl)      # all control/data lines low, backlight on
        _sleep_ms(50)
        self._nibble(0x30, 0)
        _sleep_ms(5)
        self._nibble(0x30, 0)
        _sleep_us(150)
        self._nibble(0x30, 0)
        _sleep_us(150)
        self._nibble(0x20, 0)    # switch to 4-bit interface
        _sleep_ms(1)
        self._command(0x28)      # 4-bit, 2 lines, 5x8 dots
        self._command(0x0C)      # display ON, cursor OFF, blink OFF
        self._command(0x06)      # entry mode: increment, no display shift
        self._command(0x01)      # clear display
        _sleep_ms(3)
        self._last_lines = [None] * self.rows

    def clear(self):
        self._command(0x01)
        _sleep_ms(2)
        self._last_lines = [None] * self.rows

    def set_cursor(self, row, col):
        offsets = (0x00, 0x40)
        if row < 0:
            row = 0
        elif row >= self.rows:
            row = self.rows - 1
        if col < 0:
            col = 0
        elif col >= self.cols:
            col = self.cols - 1
        self._command(0x80 | (col + offsets[row]))

    def _row_text(self, text):
        out = []
        for ch in (text or "")[:self.cols]:
            code = ord(ch)
            out.append(ch if 32 <= code <= 126 else "?")
        value = "".join(out)
        if len(value) < self.cols:
            value += " " * (self.cols - len(value))
        return value

    def _put_row(self, row, text):
        self.set_cursor(row, 0)
        for ch in self._row_text(text):
            self._write_data(ord(ch))

    def write_codes(self, row, col, codes):
        """Write raw character codes (custom glyph slots 0..7 or ASCII) at (row, col)."""
        if row < 0 or row >= self.rows:
            return
        if col < 0:
            col = 0
        if col >= self.cols:
            return
        codes = codes[:self.cols - col]
        if not codes:
            return
        self.set_cursor(row, col)
        for code in codes:
            self._write_data(int(code) & 0xFF)
        self._last_lines[row] = None

    def load_chars(self, glyph_bytes):
        """Load up to 8 custom 5x8 glyphs (flat 8 bytes each) into CGRAM 0..7."""
        count = len(glyph_bytes) // 8
        if count > 8:
            count = 8
        for slot in range(count):
            self._command(0x40 | (slot << 3))
            base = slot * 8
            for i in range(8):
                self._write_data(glyph_bytes[base + i] & 0x1F)
        self._last_lines = [None] * self.rows

    def write_at(self, row, col, text):
        """Write a short ASCII slice at (row, col) without padding the row."""
        if row < 0 or row >= self.rows:
            return
        if col < 0:
            col = 0
        if col >= self.cols:
            return
        text = (text or "")[:self.cols - col]
        if not text:
            return
        self.set_cursor(row, col)
        for ch in text:
            code = ord(ch)
            self._write_data(code if 32 <= code <= 126 else 0x3F)
        self._last_lines[row] = None

    def show_lines(self, line1, line2=""):
        """Write two padded 16-char lines; unchanged rows are skipped."""
        lines = [line1 or "", line2 or ""]
        for r in range(self.rows):
            if r >= len(lines):
                break
            text = self._row_text(lines[r])
            if text != self._last_lines[r]:
                self._put_row(r, text)
                self._last_lines[r] = text

    def backlight(self, on):
        self._bl = BL if on else 0
        self._raw(self._bl)
