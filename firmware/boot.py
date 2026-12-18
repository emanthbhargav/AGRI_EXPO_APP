"""Farm Loop Control Unit Rev B - MicroPython boot.py.

Runs before ``main.py``.  Keep this file tiny and deterministic: the only job
is to put the direct relay driver inputs (K1-K5: GPIO16-19, GPIO23) into their
inactive state as early as possible.  The board's 10 kOhm pulldowns and the
K7 normally-closed contact keep the aerator powered during reset, and
``main.py`` repeats the safe-boot sequence including the MCP23017 before
enabling any control logic.

This baseline assumes the active-high driver board from docs/03 section 6.2.
If config ``driver.active_high`` is false, ``main.py`` re-applies the opposite
inactive level as soon as the validated config is loaded.
"""

from machine import Pin

from farmloop.domain.constants import MIST_PIN, PUMP_PINS


def _safe_direct_outputs():
    # Active-high baseline: LOW is inactive.  never touch GPIO14 or strapping
    # pins.  K1-K4 (GPIO16-19) and K5 (GPIO23) only.
    for pin_no in PUMP_PINS + (MIST_PIN,):
        Pin(pin_no, Pin.OUT, value=0)


_safe_direct_outputs()
