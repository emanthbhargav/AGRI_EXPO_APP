"""Daily runtime counters with local-midnight rollover (Asia/Kolkata)."""

from .constants import (
    AERATOR_TARGET,
    IRRIGATION_TARGETS,
    MIST_TARGET,
    RETURN_PUMP_TARGET,
)
from .timeutil import local_day

COUNTER_ACTUATORS = IRRIGATION_TARGETS + (
    MIST_TARGET,
    RETURN_PUMP_TARGET,
    AERATOR_TARGET,
)


class RuntimeCounters:
    def __init__(self, day=None, runtime_s=None):
        self.day = day
        self._runtime_ms = {name: 0 for name in COUNTER_ACTUATORS}
        self.last_ms = None
        if runtime_s:
            for name in COUNTER_ACTUATORS:
                if name in runtime_s:
                    self._runtime_ms[name] = int(runtime_s[name]) * 1000

    def tick(self, now_ms, utc_epoch_s, active):
        """Accumulate runtime for active actuators and roll the local day."""
        if self.last_ms is not None and now_ms > self.last_ms:
            delta = now_ms - self.last_ms
            for name in COUNTER_ACTUATORS:
                if active.get(name):
                    self._runtime_ms[name] += delta
        self.last_ms = now_ms

        if utc_epoch_s is not None:
            new_day = local_day(utc_epoch_s)
            if self.day is None:
                self.day = new_day
            elif new_day != self.day:
                # Local midnight rollover: reset all counters for the new day.
                self._runtime_ms = {name: 0 for name in COUNTER_ACTUATORS}
                self.day = new_day

    def today_runtime_s(self, actuator):
        return int(self._runtime_ms.get(actuator, 0) // 1000)

    def today_runtime_ms(self, actuator):
        return int(self._runtime_ms.get(actuator, 0))

    def snapshot(self):
        return {name: self.today_runtime_s(name) for name in COUNTER_ACTUATORS}

    def to_dict(self):
        return {
            "day": self.day,
            "runtime_s": self.snapshot(),
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            return cls()
        day = data.get("day")
        if not isinstance(day, str) or len(day) != 10 or day[4] != "-" or day[7] != "-":
            day = None
        runtime = data.get("runtime_s")
        if not isinstance(runtime, dict):
            runtime = None
        else:
            clean = {}
            for name in COUNTER_ACTUATORS:
                value = runtime.get(name)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                    clean[name] = value
            runtime = clean
        return cls(day=day, runtime_s=runtime)
