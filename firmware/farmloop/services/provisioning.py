"""H0 NVS provisioning helpers (BLE/SoftAP provisioning is H1, not H0).

Run over the USB REPL (see firmware/README.md) to write Wi-Fi/MQTT secrets
into the ``farmloop`` NVS namespace.  Values are never printed.
"""

from ..hal.nvs import NvsStore

SECRET_KEYS = (
    "wifi_ssid",
    "wifi_pass",
    "mqtt_host",
    "mqtt_port",
    "mqtt_user",
    "mqtt_pass",
    "device_id",
    "site_id",
    "mqtt_ca",
    "lcd_addr",
)


class ProvisioningService:
    def __init__(self, nvs=None):
        self.nvs = nvs if nvs is not None else NvsStore()

    def write_secret(self, key, value):
        if key not in SECRET_KEYS:
            raise ValueError("unknown provisioning key")
        self.nvs.set_secret(key, str(value))

    def read_secret(self, key):
        if key not in SECRET_KEYS:
            raise ValueError("unknown provisioning key")
        return self.nvs.get_secret(key)

    def erase_all(self):
        for key in SECRET_KEYS:
            self.nvs.erase(key)

    def load_settings(self):
        settings = {}
        for key in SECRET_KEYS:
            settings[key] = self.nvs.get_secret(key)
        return settings

    def is_provisioned(self):
        settings = self.load_settings()
        required = ("wifi_ssid", "mqtt_host", "mqtt_user", "mqtt_pass", "device_id", "site_id")
        return all(settings.get(key) for key in required)
