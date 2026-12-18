"""Rotating 16x2 LCD status display service (portable, no hardware imports).

At boot (on a real PCF8574LCD driver) it plays a ~2.1 s pixel-garden logo:
pots/sprouts appear, two pixel plants grow in, then tiny leaf and star
sparkles twinkle around them in six frames. Page changes run an ordered
pixel-fade transition using 8 custom dither-density glyphs: cells dissolve
from the old page through sparse-to-solid dots, then fade back into the new
page. Four dissolve orders cycle automatically (diagonal left-to-right,
centre-out, scattered dither, diagonal right-to-left). The fade runs on
every content change, including live sensor/alarm updates on the current
page. While idle, content refreshes at most once per REFRESH_MS.

``show_message()`` pins a fixed two-line boot/error message on the screen
and suppresses rotation until ``clear_message()`` is called.

I2C errors are swallowed; after MAX_FAILS consecutive failures the display
is marked absent and retried every RETRY_MS.  The control loop never depends
on the LCD being present.
"""
import time

from ..domain import lcd_anim, lcd_format

try:
    _ticks_diff = time.ticks_diff
except AttributeError:
    def _ticks_diff(new, old):
        return new - old

PAGE_PERIOD_MS = 3000
REFRESH_MS = 1000
RETRY_MS = 10000
MAX_FAILS = 3
FADE_FRAME_MS = 52
FADE_OUT_FRAMES = 9
FADE_IN_FRAMES = 11
FADE_SPREAD = 0.65
FADE_STYLE_COUNT = 4


class DisplayService:
    def __init__(self, lcd, engine=None, now_ms=0, enable_animation=True):
        self.lcd = lcd
        self.engine = engine
        self.present = lcd is not None
        self.animation = bool(enable_animation)
        self.page = 0
        self.manual_page = None
        self.test_mode = False
        self._message = None
        self._last_rotate_ms = now_ms
        self._last_render_ms = None
        self._last_lines = None
        self._desired_lines = None
        self._last_page_key = None
        self._anim = None
        self._anim_frame = 0
        self._anim_next_ms = 0
        self._anim_style = 0
        self._fade_style = FADE_STYLE_COUNT - 1
        self._fade_loaded = False
        self._startup_pending = bool(
            lcd is not None
            and enable_animation
            and engine is not None
            and hasattr(lcd, "load_chars")
            and hasattr(lcd, "write_codes")
        )
        self._startup_started = False
        self._startup_i = 0
        self._startup_next_ms = 0
        self._fail_count = 0
        self._retry_ms = None

    # -- fixed messages (boot / fault screens) ------------------------------

    def show_message(self, line1, line2=""):
        """Pin a fixed two-line message on the LCD until clear_message()."""
        self._message = lcd_format.render_message(line1, line2)
        self.manual_page = None
        self.test_mode = False
        self._last_render_ms = None
        self._last_lines = None
        self._desired_lines = None
        self._last_page_key = None
        self._anim = None
        self._startup_pending = False
        self._startup_started = False

    def clear_message(self):
        self._message = None
        self._last_rotate_ms = None
        self._last_render_ms = None
        self._desired_lines = None
        self._anim = None

    def set_message_lines(self, line1, line2=""):
        """Replace the pinned message in place (next poll writes it)."""
        self._message = lcd_format.render_message(line1, line2)
        self._last_render_ms = None

    # -- CLI helpers --------------------------------------------------------

    def set_manual_page(self, page):
        self._message = None
        self.test_mode = False
        self.manual_page = int(page) % lcd_format.PAGE_COUNT
        self.page = self.manual_page
        self._last_render_ms = None
        self._anim = None

    def set_test(self):
        """Hold a fixed two-line hardware test screen on the LCD."""
        self._message = None
        self.manual_page = None
        self.test_mode = True
        self._last_render_ms = None
        self._last_lines = None
        self._desired_lines = None
        self._last_page_key = None
        self._anim = None

    def set_auto(self):
        self._message = None
        self.test_mode = False
        self.manual_page = None
        self._last_rotate_ms = None
        self._last_render_ms = None
        self._anim = None

    # -- periodic work ------------------------------------------------------

    def _render_state(self, now_ms):
        if self.engine is None:
            return lcd_format.render_message("FARM LOOP", "STARTING...")
        try:
            state = self.engine.snapshot(now_ms=now_ms, advance_seq=False)
        except Exception:
            if self._desired_lines is not None:
                return self._desired_lines
            return lcd_format.render_message("FARM LOOP", "NO STATE")
        return state

    def _render_page(self, page, state):
        return lcd_format.render_page(state, page)

    def poll(self, now_ms):
        if self.lcd is None:
            return
        if not self.present:
            if (self._retry_ms is not None
                    and _ticks_diff(now_ms, self._retry_ms) >= RETRY_MS):
                self._try_recover(now_ms)
            return

        if self._message is not None:
            if self._message != self._last_lines:
                self._write_lines(self._message, "msg", now_ms)
            return

        if self._startup_pending:
            self._run_startup(now_ms)
            return

        if self._anim is not None:
            if _ticks_diff(now_ms, self._anim_next_ms) >= 0:
                self._step_fade(now_ms)
            return

        if self.test_mode:
            page_key = "test"
            desired = ("LCD 16x2 TEST", "FARM LOOP OK")
        else:
            page_changed = False
            if self.manual_page is not None:
                page = self.manual_page
            else:
                if self._last_rotate_ms is None:
                    self._last_rotate_ms = now_ms
                elapsed = _ticks_diff(now_ms, self._last_rotate_ms)
                if elapsed >= PAGE_PERIOD_MS:
                    steps = elapsed // PAGE_PERIOD_MS
                    self._last_rotate_ms += steps * PAGE_PERIOD_MS
                    self.page = (self.page + steps) % lcd_format.PAGE_COUNT
                    page_changed = True
                page = self.page
            page_key = page
            if (not page_changed
                    and self._last_render_ms is not None
                    and _ticks_diff(now_ms, self._last_render_ms) < REFRESH_MS):
                desired = self._desired_lines
            else:
                self._last_render_ms = now_ms
                try:
                    state = self._render_state(now_ms)
                    desired = self._render_page(page, state)
                except Exception:
                    desired = self._desired_lines

        if desired is None:
            return
        self._desired_lines = desired
        if desired == self._last_lines:
            self._last_page_key = page_key
            return

        if (self.animation and hasattr(self.lcd, "write_codes")
                and hasattr(self.lcd, "load_chars")):
            self._start_fade(desired, page_key, now_ms)
        else:
            self._write_lines(desired, page_key, now_ms)

    # -- startup animation --------------------------------------------------

    def _run_startup(self, now_ms):
        if not self._startup_started:
            self._startup_started = True
            self._startup_i = 0
            self._startup_next_ms = now_ms
            try:
                self.lcd.load_chars(lcd_anim.STARTUP_GLYPHS)
            except Exception:
                self._startup_pending = False
                self._startup_started = False
                self._note_failure(now_ms)
                return
        if _ticks_diff(now_ms, self._startup_next_ms) < 0:
            return
        frames = lcd_anim.STARTUP_FRAMES
        if self._startup_i >= len(frames):
            # Startup done: clear custom-glyph cells, then load fade tiles.
            self._startup_pending = False
            self._startup_started = False
            try:
                blank = bytearray(16)
                for i in range(16):
                    blank[i] = 32
                self.lcd.write_codes(0, 0, blank)
                self.lcd.write_codes(1, 0, blank)
                self.lcd.load_chars(lcd_anim.FADE_GLYPHS)
                self._fade_loaded = True
            except Exception:
                self._note_failure(now_ms)
                return
            self._last_lines = None
            self._desired_lines = None
            self._last_page_key = None
            self._last_render_ms = None
            self._last_rotate_ms = now_ms
            self.page = 0
            return
        dur, top, bot = frames[self._startup_i]
        try:
            self.lcd.write_codes(0, 0, top)
            self.lcd.write_codes(1, 0, bot)
        except Exception:
            self._startup_pending = False
            self._startup_started = False
            self._note_failure(now_ms)
            return
        self._startup_i += 1
        self._startup_next_ms = now_ms + dur

    # -- dither fade transition ---------------------------------------------

    def _cell_threshold(self, style, row, col):
        if style == 0:
            return (col + row * 2.0) / 17.0
        if style == 1:
            d = abs(col - 7.5) + row * 0.5
            return d / 8.5
        if style == 2:
            idx = col * 2 + row
            return ((idx * 13) % 32) / 31.0
        return ((15 - col) + row * 2.0) / 17.0

    def _start_fade(self, lines, page_key, now_ms):
        if not self._fade_loaded:
            try:
                self.lcd.load_chars(lcd_anim.FADE_GLYPHS)
                self._fade_loaded = True
            except Exception:
                self._note_failure(now_ms)
                return
        self._fade_style = (self._fade_style + 1) % FADE_STYLE_COUNT
        self._anim = (lines, page_key)
        self._anim_frame = 0
        self._anim_style = self._fade_style
        self._anim_next_ms = now_ms
        self._step_fade(now_ms)

    def _step_fade(self, now_ms):
        lines, page_key = self._anim
        i = self._anim_frame
        total = FADE_OUT_FRAMES + FADE_IN_FRAMES
        if i >= total:
            self._last_lines = lines
            self._last_page_key = page_key
            self._anim = None
            self._fail_count = 0
            return
        style = self._anim_style
        fading_out = i < FADE_OUT_FRAMES
        if fading_out:
            q = (i + 1) / float(FADE_OUT_FRAMES)
        else:
            q = (i - FADE_OUT_FRAMES + 1) / float(FADE_IN_FRAMES)
        top = bytearray(16)
        bot = bytearray(16)
        for row in (0, 1):
            line = lines[row]
            arr = top if row == 0 else bot
            for c in range(16):
                t = self._cell_threshold(style, row, c)
                x = q * (1.0 + FADE_SPREAD) - t * FADE_SPREAD
                local = x if fading_out else 1.0 - x
                if local <= 0.0:
                    arr[c] = ord(line[c])
                elif local >= 1.0:
                    arr[c] = 7
                else:
                    lvl = int(local * 8.0)
                    if lvl > 7:
                        lvl = 7
                    arr[c] = lvl
        try:
            self.lcd.write_codes(0, 0, top)
            self.lcd.write_codes(1, 0, bot)
        except Exception:
            self._anim = None
            self._note_failure(now_ms)
            return
        self._anim_frame = i + 1
        if self._anim_frame >= total:
            self._last_lines = lines
            self._last_page_key = page_key
            self._anim = None
            self._fail_count = 0
        else:
            self._anim_next_ms = now_ms + FADE_FRAME_MS

    def _write_lines(self, lines, page_key, now_ms):
        try:
            self.lcd.show_lines(lines[0], lines[1])
            self._last_lines = lines
            self._last_page_key = page_key
            self._fail_count = 0
        except Exception:
            self._note_failure(now_ms)

    def _note_failure(self, now_ms):
        self._fail_count += 1
        if self._fail_count >= MAX_FAILS:
            self.present = False
            self._retry_ms = now_ms

    def _try_recover(self, now_ms):
        try:
            self.lcd.init()
            self.present = True
            self._fail_count = 0
            self._last_lines = None
            self._desired_lines = None
            self._last_page_key = None
            self._anim = None
            self._startup_pending = bool(
                self.animation and self.engine is not None
                and hasattr(self.lcd, "load_chars")
                and hasattr(self.lcd, "write_codes")
            )
            self._startup_started = False
            self._fade_loaded = False
            self._last_render_ms = None
            self._retry_ms = None
        except Exception:
            self._retry_ms = now_ms
