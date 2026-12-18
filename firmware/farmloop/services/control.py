"""Cooperative asyncio control loop (100 ms).

Safety blocks are computed inside ``engine.tick`` before rules and before the
relay outputs are driven.  The watchdog is fed only here, after sampling,
control, relay drive and telemetry have all run.
"""

import time

try:
    import uasyncio as asyncio
except ImportError:
    import asyncio


COUNTER_PERSIST_MS = 60000


class ControlService:
    def __init__(self, engine, sensor_service, output_bank, watchdog,
                 telemetry_service, clock_service, wifi_service, mqtt_service,
                 nvs):
        self.engine = engine
        self.sensors = sensor_service
        self.outputs = output_bank
        self.watchdog = watchdog
        self.telemetry = telemetry_service
        self.clock = clock_service
        self.wifi = wifi_service
        self.mqtt = mqtt_service
        self.nvs = nvs
        self._last_counter_persist_ms = None
        self._last_counter_snapshot = None
        self._last_persisted_mode = None
        self._previous_active = None

    def _persist_counters(self, now_ms, force=False):
        snapshot = self.engine.counters.to_dict()
        if not force and snapshot == self._last_counter_snapshot:
            return
        self.nvs.set_json("counters", snapshot)
        self._last_counter_snapshot = snapshot
        self._last_counter_persist_ms = now_ms

    def _persist_mode_if_changed(self):
        if self.engine.mode != self._last_persisted_mode:
            self.nvs.set_json("mode", {"mode": self.engine.mode})
            self._last_persisted_mode = self.engine.mode

    def _apply_outputs(self):
        relay = self.engine.relay_energised()
        self.outputs.apply_logical(
            irrigation_on=relay["irrigation"],
            mist_on=relay["mist"],
            return_on=relay["return_pump"],
            aerator_paused=relay["aerator_paused"],
            spare_on=relay["spare"],
        )

    def _service_network(self, now_ms):
        if self.wifi.ensure_connected(now_ms):
            self.clock.maybe_resync(now_ms)
        self.engine.set_clock(self.clock.synced, self.clock.now_epoch())
        if self.wifi.is_connected() and not self.mqtt.connected:
            try:
                self.mqtt.connect()
                self.telemetry.publish_status_online()
                self.telemetry.publish_state_if_due(
                    now_ms, self.wifi.rssi_dbm(), force_retain=True
                )
            except Exception:
                self.mqtt.connected = False
        if self.mqtt.connected:
            self.mqtt.check_msg()

    async def run(self):
        self.outputs.safe_boot()
        while True:
            now_ms = time.ticks_ms()
            try:
                self._service_network(now_ms)
                self.sensors.poll(self.engine, now_ms)
                self.engine.tick(
                    now_ms,
                    self.clock.now_epoch() if self.clock.synced else None,
                )
                self._apply_outputs()
                self._persist_mode_if_changed()
                active = self.engine._active_map()
                stopped = False
                if self._previous_active is not None:
                    for target in active:
                        if self._previous_active.get(target) and not active[target]:
                            stopped = True
                            break
                self._previous_active = active
                if stopped:
                    self._persist_counters(now_ms, force=True)
                elif (
                    self._last_counter_persist_ms is None
                    or time.ticks_diff(now_ms, self._last_counter_persist_ms)
                    >= COUNTER_PERSIST_MS
                ):
                    self._persist_counters(now_ms)
                self.telemetry.publish_events()
                self.telemetry.publish_state_if_due(now_ms, self.wifi.rssi_dbm())
                self.watchdog.feed()
            except Exception as error:
                # Fail safe immediately, then let the watchdog reset us.
                self.outputs.safe_boot()
                print("CONTROL LOOP ERROR:", repr(error))
                raise
            await asyncio.sleep_ms(100)
