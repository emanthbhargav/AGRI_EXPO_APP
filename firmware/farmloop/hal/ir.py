"""IR proximity sensor bank (GPIO25/26/27/39, active-low, informational)."""

from machine import Pin


class IrSensorBank:
    def __init__(self, pins=(25, 26, 27, 39)):
        self.pins = []
        for index, pin_no in enumerate(pins):
            if pin_no in (25, 26, 27):
                # Internal pull-up works on GPIO25-27.
                self.pins.append(Pin(pin_no, Pin.IN, Pin.PULL_UP))
            else:
                # GPIO39 is input-only; the board has an external 10k pull-up.
                self.pins.append(Pin(pin_no, Pin.IN))

    def read_all(self):
        result = []
        for index, pin in enumerate(self.pins):
            try:
                detected = pin.value() == 0
                result.append({
                    "zone": index + 1,
                    "detected": detected,
                    "valid": True,
                })
            except Exception:
                result.append({
                    "zone": index + 1,
                    "detected": False,
                    "valid": False,
                })
        return result
