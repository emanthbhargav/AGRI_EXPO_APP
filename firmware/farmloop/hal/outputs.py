"""Relay output mapping K1-K8 (MicroPython / ESP32 + MCP23017).

K1-K4 irrigation on GPIO16-19, K5 mist on GPIO23, K6 return on MCP GPA0,
K7 aerator on MCP GPA1 (NC fail-safe), K8 spare on MCP GPA2.
"""

from machine import Pin

from ..domain.constants import (
    MCP_OUTPUT_BITS,
    MIST_PIN,
    PUMP_PINS,
)
from ..domain.safety import relay_energised_map, relay_logic_levels


class OutputBank:
    """Translates logical relay states into GPIO + MCP23017 levels.

    ``active_high`` comes from config ``driver.active_high`` (H0 baseline true).
    The board is expected to have 10 kOhm pulldowns on IN1-IN8 so that reset
    leaves every relay de-energised (K7 NC -> aerator powered).
    """

    def __init__(self, mcp, active_high=True):
        self.mcp = mcp
        self.active_high = active_high
        self._apply_driver_polarity()

    def _inactive_level(self):
        return 0 if self.active_high else 1

    def _apply_driver_polarity(self):
        inactive = self._inactive_level()
        self.gpio_pins = {}
        # GPIO16-19 -> K1-K4, GPIO23 -> K5.
        for index, pin_no in enumerate(PUMP_PINS):
            channel = "K%d" % (index + 1)
            self.gpio_pins[channel] = Pin(pin_no, Pin.OUT, value=inactive)
        self.gpio_pins["K5"] = Pin(MIST_PIN, Pin.OUT, value=inactive)

    def set_active_high(self, active_high):
        if bool(active_high) != self.active_high:
            self.active_high = bool(active_high)
            self.safe_boot()

    def safe_boot(self):
        """De-energise all relays: K1-K6/K8 off, K7 NC closed -> aerator ON."""
        energised = relay_energised_map()
        self.apply_energised(energised)

    def apply_energised(self, energised):
        levels = relay_logic_levels(energised, active_high=self.active_high)
        for channel in ("K1", "K2", "K3", "K4", "K5"):
            self.gpio_pins[channel].value(1 if levels[channel] else 0)
        gpa = 0
        for load, bit in MCP_OUTPUT_BITS.items():
            channel = {0: "K6", 1: "K7", 2: "K8"}[bit]
            if levels.get(channel):
                gpa |= (1 << bit)
        try:
            self.mcp.set_gpa_outputs(gpa)
        except OSError:
            # Force direct channels low immediately if the expander failed.
            for channel in ("K1", "K2", "K3", "K4", "K5"):
                self.gpio_pins[channel].value(self._inactive_level())

    def apply_logical(self, irrigation_on, mist_on, return_on, aerator_paused, spare_on=False):
        energised = relay_energised_map(
            irrigation_on=irrigation_on,
            mist_on=mist_on,
            return_on=return_on,
            aerator_paused=aerator_paused,
            spare_on=spare_on,
        )
        self.apply_energised(energised)
