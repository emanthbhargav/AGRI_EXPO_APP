"""Placeholder secrets for Farm Loop Rev B (H0).

Copy this file to ``secrets.py`` on the device (or enter the same values with
the NVS provisioning helper) and replace every CHANGE_ME value.  Never commit
the populated file.  Wi-Fi and MQTT credentials are stored in NVS on the
device; see firmware/README.md.
"""

WIFI_SSID = "CHANGE_ME_WIFI_SSID"
WIFI_PASS = "CHANGE_ME_WIFI_PASSWORD"

MQTT_HOST = "CHANGE_ME_MQTT_HOST"
MQTT_PORT = 8883
MQTT_USER = "dev-CHANGE_ME_DEVICE_ID"
MQTT_PASS = "CHANGE_ME_MQTT_PASSWORD"

# Full PEM text of the broker CA certificate.  Leave as None only when the
# MicroPython build has a system CA store; TLS chain verification is always on.
MQTT_CA_CERT = None

DEVICE_ID = "fl-esp32-001"
SITE_ID = "CHANGE_ME_SITE_ID"

# Optional 16x2 I2C LCD backpack address.  Leave as None to auto-detect
# 0x27/0x3F on the shared SDA21/SCL22 bus (0x20 is the MCP23017).
LCD_I2C_ADDR = None
