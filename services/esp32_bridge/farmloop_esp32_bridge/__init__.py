"""ESP32 USB-serial to MQTT bridge for Farm Loop H0 (AGRI_SYNC firmware).

The Rev B firmware on the connected ESP32 exposes a schema-1 state snapshot via
its USB serial CLI (`json`), plus a local service CLI for bench commands. This
bridge publishes those real sensor/actuator states to the Farm Loop MQTT
contract, receives worker commands and forwards supported commands to the
firmware's serial CLI, returning contract `ack` messages. The app still never
talks to the device or MQTT directly.
"""

from .bridge import DeviceBridge, build_online_status, build_offline_status

__all__ = ["DeviceBridge", "build_online_status", "build_offline_status"]
