"""Hardware watchdog wrapper (30 s)."""

import machine


class Watchdog:
    def __init__(self, timeout_ms=30000):
        self.timeout_ms = timeout_ms
        self._wdt = machine.WDT(timeout=timeout_ms)

    def feed(self):
        self._wdt.feed()
