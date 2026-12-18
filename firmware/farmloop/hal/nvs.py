"""ESP32 NVS persistence with CRC and JSON helpers (MicroPython).

Secrets (Wi-Fi/MQTT credentials) live in NVS under the ``farmloop`` namespace
and are never logged.  Config, mode, counters and boot count use JSON blobs.
"""

import binascii

try:
    import ujson as json
except ImportError:
    import json

try:
    import esp32
except ImportError:  # allows static tooling on CPython; not executed there
    esp32 = None


MAX_BLOB = 4096


class NvsStore:
    def __init__(self, namespace="farmloop"):
        if esp32 is None:
            raise RuntimeError("esp32.NVS unavailable on this interpreter")
        self.nvs = esp32.NVS(namespace)

    # -- blob + CRC -----------------------------------------------------
    def set_bytes(self, key, data):
        if len(key) > 15:
            raise ValueError("NVS key too long: %s" % key)
        crc = binascii.crc32(data) & 0xFFFFFFFF
        header = bytes([
            (crc >> 24) & 0xFF,
            (crc >> 16) & 0xFF,
            (crc >> 8) & 0xFF,
            crc & 0xFF,
        ])
        self.nvs.set_blob(key, header + data)
        self.nvs.commit()

    def get_bytes(self, key):
        buf = bytearray(MAX_BLOB)
        try:
            length = self.nvs.get_blob(key, buf)
        except Exception:
            return None
        if length is None or length < 4:
            return None
        blob = bytes(buf[:length])
        expected = (
            (blob[0] << 24) | (blob[1] << 16) | (blob[2] << 8) | blob[3]
        )
        payload = blob[4:]
        if (binascii.crc32(payload) & 0xFFFFFFFF) != expected:
            return None
        return payload

    def set_json(self, key, value):
        self.set_bytes(key, json.dumps(value).encode("utf-8"))

    def get_json(self, key):
        payload = self.get_bytes(key)
        if payload is None:
            return None
        try:
            return json.loads(payload.decode("utf-8"))
        except Exception:
            return None

    def set_secret(self, key, text):
        self.set_bytes(key, text.encode("utf-8"))

    def get_secret(self, key):
        payload = self.get_bytes(key)
        if payload is None:
            return None
        try:
            return payload.decode("utf-8")
        except Exception:
            return None

    def erase(self, key):
        try:
            self.nvs.erase_key(key)
            self.nvs.commit()
        except Exception:
            pass

    # -- typed counters / mode -----------------------------------------
    def set_int(self, key, value):
        self.nvs.set_i32(key, int(value))
        self.nvs.commit()

    def get_int(self, key, default=0):
        try:
            return self.nvs.get_i32(key)
        except Exception:
            return default
