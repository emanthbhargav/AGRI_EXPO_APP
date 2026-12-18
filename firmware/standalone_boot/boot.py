"""Farm Loop Rev B - safe power-on boot for an ACTIVE-LOW relay board.

Runs before main.py on every reset/power-up.  It drives every relay driver
input to its DE-ENERGISED level as early as possible:

    direct GPIO K1-K5 : HIGH  (relay off)
    MCP23017 K6-K8    : HIGH  (K6/K8 off, K7 NC -> aerator ON)

Nothing here needs Wi-Fi, a laptop or the serial port.
"""
from machine import Pin

# Keep this list in sync with docs/03 and docs/04:
# K1 Z1 GPIO16, K2 Z2 GPIO17, K3 Z3 GPIO18, K4 Z4 GPIO19, K5 mist GPIO23.
for _pin_no in (16, 17, 18, 19, 23):
    try:
        Pin(_pin_no, Pin.OUT, value=1)
    except Exception:
        pass

# Put the MCP23017 outputs in the safe state before main.py starts.
try:
    from machine import I2C

    _i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)
    # Latch the de-energised level BEFORE making GPA0-GPA3 outputs.
    _i2c.writeto_mem(0x20, 0x14, b"\x0f")  # OLATA: K6/K7/K8 high = off (K7 aerator ON)
    _i2c.writeto_mem(0x20, 0x00, b"\xf0")  # IODIRA: GPA0-GPA3 outputs
    _i2c.writeto_mem(0x20, 0x01, b"\xff")  # IODIRB: all inputs
    _i2c.writeto_mem(0x20, 0x0D, b"\x03")  # GPPUB: pull-ups on sump/E-stop
except Exception:
    pass