"""Fail-safe float switch GPIO adapter (rain tank on GPIO36)."""

from machine import Pin


class FloatSwitch:
    """GPIO float input: HIGH = low-water / open wire (fail-safe)."""

    def __init__(self, pin_no):
        # GPIO36 is input-only with no internal pull-up; external 10k -> 3V3.
        self.pin = Pin(pin_no, Pin.IN)

    def read(self):
        try:
            raw = self.pin.value()
            return {"low": raw == 1, "valid": True}
        except Exception:
            return {"low": True, "valid": False}


def decode_expander_bit(value, bit):
    """Interpret an MCP23017 GPB bit: 1 = low/fault, 0 = OK."""
    return {"low": bool((value >> bit) & 0x01), "valid": True}
