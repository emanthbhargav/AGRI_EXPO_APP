"""SNTP clock service.  Time is trusted only when plausible (year >= 2025)."""

import time

try:
    import ntptime
except ImportError:  # CPython static tooling; never executed there
    ntptime = None

MIN_PLAUSIBLE_YEAR = 2025
RESYNC_INTERVAL_MS = 3600000


class ClockService:
    def __init__(self, host=None):
        self.host = host
        self.synced = False
        self.last_sync_ms = None
        self.last_attempt_ms = None

    def _due_attempt(self, now_ms, interval_ms):
        if self.last_attempt_ms is None:
            return True
        if now_ms is None:
            return False
        try:
            return time.ticks_diff(now_ms, self.last_attempt_ms) >= interval_ms
        except AttributeError:
            return (now_ms - self.last_attempt_ms) >= interval_ms

    def _plausible(self, epoch_s):
        try:
            # MicroPython localtime(epoch) returns (year, month, day, ...)
            year = time.localtime(int(epoch_s))[0]
            return year >= MIN_PLAUSIBLE_YEAR
        except Exception:
            return False

    def sync(self, now_ms=None):
        if ntptime is None:
            return False
        try:
            if self.host:
                ntptime.host = self.host
            ntptime.settime()
            epoch = int(time.time())
            if not self._plausible(epoch):
                return False
            self.synced = True
            self.last_sync_ms = now_ms
            return True
        except Exception:
            return False

    def now_epoch(self):
        if not self.synced:
            return None
        try:
            epoch = int(time.time())
            if not self._plausible(epoch):
                self.synced = False
                return None
            return epoch
        except Exception:
            self.synced = False
            return None

    def maybe_resync(self, now_ms):
        if not self.synced:
            if not self._due_attempt(now_ms, 5000):
                return False
            self.last_attempt_ms = now_ms
            return self.sync(now_ms)
        if self.last_sync_ms is None:
            self.last_attempt_ms = now_ms
            return self.sync(now_ms)
        if time.ticks_diff(now_ms, self.last_sync_ms) >= RESYNC_INTERVAL_MS:
            self.last_attempt_ms = now_ms
            return self.sync(now_ms)
        return True
