"""Board-level ESP32 helpers: safe boot, I2C bus, reset cause, WDT."""

import machine

from ..domain.constants import (
    I2C_SCL_PIN,
    I2C_SDA_PIN,
    MCP23017_ADDRESS,
    MIST_PIN,
    PUMP_PINS,
)
from .mcp23017 import MCP23017


def reset_cause_name():
    try:
        cause = machine.reset_cause()
    except Exception:
        return "UNKNOWN"
    mapping = {
        getattr(machine, "PWRON_RESET", 1): "PWRON_RESET",
        getattr(machine, "HARD_RESET", 2): "HARD_RESET",
        getattr(machine, "WDT_RESET", 3): "WDT_RESET",
        getattr(machine, "DEEPSLEEP_RESET", 4): "DEEPSLEEP_RESET",
        getattr(machine, "SOFT_RESET", 5): "SOFT_RESET",
        getattr(machine, "BROWNOUT_RESET", 6): "BROWNOUT_RESET",
    }
    return mapping.get(cause, "UNKNOWN")


def init_direct_outputs(active_high=True):
    """Assert K1-K5 driver inputs inactive as early as possible."""
    inactive = 0 if active_high else 1
    pins = {}
    for pin_no in PUMP_PINS + (MIST_PIN,):
        pins[pin_no] = machine.Pin(pin_no, machine.Pin.OUT, value=inactive)
    return pins


def init_i2c(freq=100000):
    return machine.I2C(
        scl=machine.Pin(I2C_SCL_PIN),
        sda=machine.Pin(I2C_SDA_PIN),
        freq=freq,
    )


def init_expander(i2c=None):
    """Create and initialise the MCP23017; raises OSError on fault."""
    if i2c is None:
        i2c = init_i2c()
    mcp = MCP23017(i2c, MCP23017_ADDRESS)
    mcp.init()
    return mcp, i2c


def start_watchdog(timeout_ms=30000):
    return machine.WDT(timeout=timeout_ms)


def hard_reset():
    machine.reset()
