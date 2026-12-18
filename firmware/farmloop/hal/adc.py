"""ESP32 ADC1 soil-probe sampling: discard-first, median of 7."""

import time

from machine import ADC, Pin


class SoilAdc:
    def __init__(self, pin_no):
        self.pin_no = pin_no
        self.adc = ADC(Pin(pin_no))
        try:
            self.adc.atten(ADC.ATTN_11DB)
        except (AttributeError, ValueError):
            pass
        try:
            self.adc.width(ADC.WIDTH_12BIT)
        except (AttributeError, ValueError):
            pass

    def _read_once(self):
        if hasattr(self.adc, "read"):
            return int(self.adc.read())
        # Newer ESP32 MicroPython builds expose read_u16 (0-65535).
        return int(self.adc.read_u16() >> 4)

    def read_median(self, samples=7):
        """Discard the first conversion, then return the median of 7 values."""
        self._read_once()
        values = []
        for index in range(samples):
            values.append(self._read_once())
            if index + 1 < samples:
                time.sleep_us(4000)
        values.sort()
        return values[len(values) // 2]
