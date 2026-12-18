"""Scheduled sampling around the HAL adapters (MicroPython).

Cadences follow docs/03 section 7.2:
- soil / DHT / IR every ``sampling.sensor_ms`` (default 2 s)
- DS18B20 conversion every ``sampling.temp_ms`` (default 5 s), 750 ms async
- rain float and E-stop sense every 100 ms
- sump float every 200 ms (read alongside GPB every 100 ms)
"""

import time

from ..domain.rules import soil_reading


class SensorService:
    def __init__(self, soil_adcs, dht, ds18b20, rain_float, ir_bank, mcp):
        self.soil_adcs = soil_adcs
        self.dht = dht
        self.ds18b20 = ds18b20
        self.rain_float = rain_float
        self.ir_bank = ir_bank
        self.mcp = mcp
        self._last_slow_ms = None
        self._last_rain_ms = None
        self._last_expander_ms = None
        self._last_sump_ms = None
        self._last_temp_done_ms = None
        self._conversion_started_ms = None
        self._cached_sump = {"low": True, "valid": False}

    def _due(self, now_ms, last_ms, interval_ms):
        if last_ms is None:
            return True
        return time.ticks_diff(now_ms, last_ms) >= interval_ms

    def poll(self, engine, now_ms):
        config = engine.config

        sensor_ms = int(config["sampling"]["sensor_ms"])
        if self._due(now_ms, self._last_slow_ms, sensor_ms):
            zones = config["irrigation"]["zones"]
            soil = []
            for index, adc in enumerate(self.soil_adcs):
                calibration = zones[index]["calibration"]
                raw = adc.read_median()
                reading = soil_reading(
                    raw, calibration["dry_raw"], calibration["wet_raw"]
                )
                reading["zone"] = index + 1
                soil.append(reading)
            engine.update_soil(soil, now_ms)
            engine.update_air(self.dht.read(), now_ms)
            engine.update_ir(self.ir_bank.read_all())
            self._last_slow_ms = now_ms

        temp_ms = int(config["sampling"]["temp_ms"])
        if self._conversion_started_ms is None:
            if self._due(now_ms, self._last_temp_done_ms, temp_ms):
                if self.ds18b20.start_conversion():
                    self._conversion_started_ms = now_ms
                else:
                    engine.update_tank({"temp_c": None, "valid": False}, now_ms)
                    self._last_temp_done_ms = now_ms
        elif time.ticks_diff(now_ms, self._conversion_started_ms) >= 750:
            reading = self.ds18b20.read_temperature()
            engine.update_tank(reading, now_ms)
            self._conversion_started_ms = None
            self._last_temp_done_ms = now_ms

        if self._due(now_ms, self._last_rain_ms, 100):
            rain = self.rain_float.read()
            engine.update_fast_inputs(rain_tank=rain, now_ms=now_ms)
            self._last_rain_ms = now_ms

        if self._due(now_ms, self._last_expander_ms, 100):
            healthy = False
            inputs = None
            try:
                if not self.mcp.initialised:
                    # Recovery path (SAFE-07): re-run the documented init
                    # sequence; three consecutive OK reads are needed before
                    # the engine leaves IO_EXPANDER_FAULT.
                    self.mcp.init()
                inputs = self.mcp.read_inputs()
                healthy = self.mcp.health_check()
            except Exception:
                healthy = False
                inputs = None
            if healthy and inputs is not None:
                estop = {"engaged": inputs["estop"], "valid": True}
                if self._due(now_ms, self._last_sump_ms, 200):
                    self._cached_sump = {"low": inputs["sump_low"], "valid": True}
                    self._last_sump_ms = now_ms
                engine.update_fast_inputs(
                    estop=estop,
                    sump=self._cached_sump,
                    now_ms=now_ms,
                    expander=True,
                )
            else:
                engine.update_fast_inputs(
                    sump={"low": False, "valid": False},
                    estop={"engaged": False, "valid": False},
                    now_ms=now_ms,
                    expander=False,
                )
            self._last_expander_ms = now_ms
