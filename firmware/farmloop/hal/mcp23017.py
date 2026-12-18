"""Register-level MCP23017 driver (MicroPython, ESP32 I2C).

Wiring: SDA GPIO21, SCL GPIO22, address 0x20 (A0=A1=A2=GND).
GPA0 -> K6 return pump, GPA1 -> K7 aerator (NC), GPA2 -> K8 spare.
GPB0 <- sump float, GPB1 <- E-stop sense (both fail-safe HIGH = fault).
"""

IODIRA = 0x00
IODIRB = 0x01
IOCON = 0x0A
GPPUA = 0x0C
GPPUB = 0x0D
GPIOA = 0x12
GPIOB = 0x13
OLATA = 0x14
OLATB = 0x15

# GPA0-GPA3 outputs, GPA4-GPA7 inputs; all GPB inputs.
IODIRA_OUTPUT_MASK = 0xF0
IODIRB_ALL_INPUTS = 0xFF
GPB_PULLUP_MASK = 0x03  # weak pull-ups on GPB0/GPB1


class MCP23017:
    def __init__(self, i2c, address=0x20):
        self.i2c = i2c
        self.address = address
        self._olata = 0x00
        self.initialised = False

    # -- raw register access -------------------------------------------
    def _write(self, register, value):
        self.i2c.writeto_mem(self.address, register, bytes([value & 0xFF]))

    def _read(self, register):
        return self.i2c.readfrom_mem(self.address, register, 1)[0]

    # -- init sequence (docs/04 BP-04.2) --------------------------------
    def init(self):
        # 1. Sequential register mode, no mirroring, outputs active-high.
        self._write(IOCON, 0x00)
        # 2. Output latches LOW *before* enabling outputs.
        self._write(OLATA, 0x00)
        self._write(OLATB, 0x00)
        self._olata = 0x00
        # 3. GPA0-GPA3 outputs, everything else input.
        self._write(IODIRA, IODIRA_OUTPUT_MASK)
        self._write(IODIRB, IODIRB_ALL_INPUTS)
        # 4. Internal weak pull-ups on GPB0/GPB1 (external 10k is primary).
        self._write(GPPUA, 0x00)
        self._write(GPPUB, GPB_PULLUP_MASK)
        # 5. Read back the critical configuration.
        if self._read(IOCON) != 0x00:
            raise OSError("MCP23017 IOCON verification failed")
        if self._read(IODIRA) != IODIRA_OUTPUT_MASK:
            raise OSError("MCP23017 IODIRA verification failed")
        if self._read(OLATA) != 0x00:
            raise OSError("MCP23017 OLATA verification failed")
        self.initialised = True
        return True

    def health_check(self):
        """Return True only if I2C responds and critical registers match."""
        if not self.initialised:
            return False
        try:
            return (
                self._read(IOCON) == 0x00
                and self._read(IODIRA) == IODIRA_OUTPUT_MASK
                and self._read(IODIRB) == IODIRB_ALL_INPUTS
                and self._read(OLATA) == self._olata
            )
        except OSError:
            return False

    def set_gpa_outputs(self, mask):
        """Write GPA output latch (bits 0-3 used; bits 4-7 stay 0)."""
        value = mask & 0x0F
        try:
            self._write(OLATA, value)
        except OSError:
            self.initialised = False
            raise
        self._olata = value

    def get_gpa_outputs(self):
        return self._olata

    def read_gpb(self):
        """Read GPB input register. Bit0=sump fault, bit1=E-stop fault."""
        try:
            return self._read(GPIOB)
        except OSError:
            self.initialised = False
            raise

    def read_inputs(self):
        value = self.read_gpb()
        return {
            "sump_low": bool(value & 0x01),
            "estop": bool(value & 0x02),
            "raw": value,
        }

    def safe_deenergise(self):
        """Best-effort all-off: latches low; if I2C is dead pulldowns hold."""
        try:
            self.set_gpa_outputs(0x00)
        except OSError:
            pass
