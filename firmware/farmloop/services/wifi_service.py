"""Wi-Fi station connection helper (ESP32 2.4 GHz only).

Credentials come from NVS or the untracked ``secrets.py``; they are never
logged or published.
"""

import time

try:
    import network
except ImportError:  # CPython static tooling; never executed there
    network = None


class WifiService:
    def __init__(self, ssid, password, connect_timeout_ms=15000):
        self.ssid = ssid
        self.password = password
        self.connect_timeout_ms = connect_timeout_ms
        self.wlan = None
        self._last_attempt_ms = None
        self._backoff_ms = 2000

    def _ensure(self):
        if self.wlan is None:
            self.wlan = network.WLAN(network.STA_IF)
        if not self.wlan.active():
            self.wlan.active(True)
        return self.wlan

    def is_connected(self):
        try:
            return bool(self._ensure().isconnected())
        except Exception:
            return False

    def connect_once(self):
        """Attempt association; returns True when connected."""
        try:
            wlan = self._ensure()
            if wlan.isconnected():
                return True
            wlan.disconnect()
            wlan.connect(self.ssid, self.password)
            start = time.ticks_ms()
            while not wlan.isconnected():
                if time.ticks_diff(time.ticks_ms(), start) >= self.connect_timeout_ms:
                    return False
                time.sleep_ms(200)
            self._backoff_ms = 2000
            return True
        except Exception:
            return False

    def start_connect(self):
        """Kick off association without waiting; poll with is_connected()."""
        try:
            wlan = self._ensure()
            if wlan.isconnected():
                return True
            wlan.disconnect()
            wlan.connect(self.ssid, self.password)
            return self.is_connected()
        except Exception:
            return False

    def ensure_connected(self, now_ms):
        """Non-blocking reconnect with exponential backoff (2..30 s).

        This method returns promptly; it never waits for association, so the
        control loop is not stalled while Wi-Fi reconnects.
        """
        if self.is_connected():
            self._backoff_ms = 2000
            return True
        if self._last_attempt_ms is not None:
            if time.ticks_diff(now_ms, self._last_attempt_ms) < self._backoff_ms:
                return False
        self._last_attempt_ms = now_ms
        connected = self.start_connect()
        if connected:
            self._backoff_ms = 2000
        else:
            self._backoff_ms = min(30000, self._backoff_ms * 2)
        return connected

    def rssi_dbm(self):
        try:
            if not self.is_connected():
                return None
            return int(self.wlan.status("rssi"))
        except Exception:
            return None
