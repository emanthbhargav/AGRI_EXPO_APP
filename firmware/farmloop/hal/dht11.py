"""DHT11 air temperature / humidity adapter (GPIO4)."""

import dht
from machine import Pin


class Dht11Sensor:
    def __init__(self, pin_no=4):
        self.sensor = dht.DHT11(Pin(pin_no))

    def read(self):
        """Return ``{'temp_c', 'rh_pct', 'valid'}``; never raises."""
        try:
            self.sensor.measure()
            temp_c = self.sensor.temperature()
            rh_pct = self.sensor.humidity()
            valid = (
                temp_c is not None
                and rh_pct is not None
                and -10 <= temp_c <= 60
                and 5 <= rh_pct <= 95
            )
            if not valid:
                return {"temp_c": None, "rh_pct": None, "valid": False}
            return {
                "temp_c": round(float(temp_c), 1),
                "rh_pct": round(float(rh_pct), 1),
                "valid": True,
            }
        except Exception:
            return {"temp_c": None, "rh_pct": None, "valid": False}
