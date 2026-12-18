"""Farm Loop Control Unit Rev B - MicroPython main entry point.

Boot order (docs/03 sections 7.2, 8.1, 9.1):
  1. outputs inactive (direct GPIO already forced in boot.py; MCP23017
     OLAT=0x00 before IODIR outputs)
  2. load config/mode/counters from NVS (CRC checked); invalid -> compiled
     safe defaults at config_version=0 and MANUAL
  3. restore stored AUTO/MANUAL if valid; stored MAINTENANCE always boots to
     MANUAL and emits maintenance.aborted_on_boot
  4. start the cooperative control loop, then Wi-Fi/SNTP/MQTT
"""

try:
    import ujson as json
except ImportError:
    import json

import os
import time

try:
    import uasyncio as asyncio
except ImportError:
    import asyncio

import machine

from farmloop.domain.config import default_config, validate_config
from farmloop.domain.constants import MCP23017_ADDRESS, MIST_PIN, PUMP_PINS
from farmloop.domain.engine import FarmEngine
from farmloop.hal.adc import SoilAdc
from farmloop.hal.board import init_direct_outputs, init_i2c, reset_cause_name
from farmloop.hal.dht11 import Dht11Sensor
from farmloop.hal.ds18b20 import Ds18b20Sensor
from farmloop.hal.float_switch import FloatSwitch
from farmloop.hal.ir import IrSensorBank
from farmloop.hal.lcd1602 import PCF8574LCD, find_lcd_address
from farmloop.hal.mcp23017 import MCP23017
from farmloop.hal.nvs import NvsStore
from farmloop.hal.outputs import OutputBank
from farmloop.hal.watchdog import Watchdog
from farmloop.services.clock_service import ClockService
from farmloop.services.command_service import CommandService
from farmloop.services.config_service import ConfigService
from farmloop.services.control import ControlService
from farmloop.services.display import DisplayService
from farmloop.services.mqtt_service import MqttService
from farmloop.services.provisioning import ProvisioningService
from farmloop.services.sensors import SensorService
from farmloop.services.telemetry_service import TelemetryService
from farmloop.services.wifi_service import WifiService


SECRET_MODULE_ATTRS = (
    ("wifi_ssid", "WIFI_SSID"),
    ("wifi_pass", "WIFI_PASS"),
    ("mqtt_host", "MQTT_HOST"),
    ("mqtt_port", "MQTT_PORT"),
    ("mqtt_user", "MQTT_USER"),
    ("mqtt_pass", "MQTT_PASS"),
    ("mqtt_ca", "MQTT_CA_CERT"),
    ("device_id", "DEVICE_ID"),
    ("site_id", "SITE_ID"),
)

_LCD = None


def _boot_id():
    raw = os.urandom(4)
    return "%02x%02x%02x%02x" % (raw[0], raw[1], raw[2], raw[3])


def _lcd_show(lcd, line1, line2=""):
    """Best-effort fixed LCD message; never let a missing LCD stop boot."""
    if lcd is None:
        return
    try:
        lcd.show_lines(line1, line2)
    except Exception:
        pass


def _short_error(error):
    text = str(error).strip() or "SEE SERIAL LOG"
    return text[:16]


def _lcd_address_override(nvs):
    """Optional LCD_I2C_ADDR from NVS (lcd_addr) or secrets.py."""
    raw = None
    try:
        raw = nvs.get_secret("lcd_addr")
    except Exception:
        raw = None
    if not raw:
        module = _load_secrets_module()
        if module is not None:
            raw = getattr(module, "LCD_I2C_ADDR", None)
    if raw is None:
        return None
    try:
        if isinstance(raw, str):
            return int(raw, 0)
        return int(raw)
    except (TypeError, ValueError):
        return None


def _load_secrets_module():
    try:
        import secrets as module
        return module
    except ImportError:
        pass
    try:
        import config.secrets as module
        return module
    except ImportError:
        return None


def _settings_from_nvs_or_module(nvs):
    settings = {}
    provisioner = ProvisioningService(nvs)
    stored = provisioner.load_settings()
    module = _load_secrets_module()
    for key, attr in SECRET_MODULE_ATTRS:
        value = stored.get(key)
        if not value and module is not None:
            fallback = getattr(module, attr, None)
            if fallback is not None:
                value = str(fallback)
        settings[key] = value
    return settings


def _load_config_payload(nvs):
    stored = nvs.get_json("config")
    if isinstance(stored, dict):
        candidate = stored.get("config")
        version = stored.get("version")
        if isinstance(candidate, dict) and isinstance(version, int) and version >= 1:
            ok, _reason = validate_config(candidate)
            if ok:
                return candidate, version
    return default_config(), 0


def _run():
    global _LCD

    # 1. Outputs safe as early as possible.
    init_direct_outputs(True)

    nvs = NvsStore()

    # 2. Bring the local LCD up before config, Wi-Fi or provisioning checks.
    #    It shows a boot message even if the rest of the boot fails.
    i2c = init_i2c()
    lcd = None
    try:
        lcd_addr = find_lcd_address(i2c, _lcd_address_override(nvs))
        if lcd_addr is not None:
            lcd = PCF8574LCD(i2c, lcd_addr)
            _LCD = lcd
            _lcd_show(lcd, "FARM LOOP", "BOOTING...")
            print("lcd: 0x%02X" % lcd_addr)
        else:
            print("lcd: none found (0x27/0x3F); continuing without display")
    except Exception as error:
        print("lcd: init failed:", repr(error))
        lcd = None

    config, config_version = _load_config_payload(nvs)
    active_high = bool(config["driver"]["active_high"])
    # Re-assert direct outputs using the configured active-high/active-low
    # polarity before touching the expander or enabling control logic.
    init_direct_outputs(active_high)

    mcp = MCP23017(i2c, MCP23017_ADDRESS)
    expander_ok = True
    try:
        mcp.init()
    except Exception:
        expander_ok = False
    output_bank = OutputBank(mcp, active_high=active_high)
    output_bank.safe_boot()
    if lcd is not None:
        _lcd_show(lcd, "FARM LOOP", "MCP OK" if expander_ok else "EXP FAULT")

    settings = _settings_from_nvs_or_module(nvs)
    device_id = settings.get("device_id") or "fl-esp32-001"
    site_id = settings.get("site_id")
    required = ("wifi_ssid", "mqtt_host", "mqtt_user", "mqtt_pass", "site_id")
    if not site_id or any(not settings.get(key) for key in required):
        output_bank.safe_boot()
        _lcd_show(lcd, "NOT PROVISIONED", "CHECK SECRETS")
        raise RuntimeError(
            "Device is not provisioned: populate NVS secrets or /secrets.py "
            "from secrets.example.py (see firmware/README.md)"
        )

    mode_data = nvs.get_json("mode")
    stored_mode = mode_data.get("mode") if isinstance(mode_data, dict) else None
    stored_counters = nvs.get_json("counters")
    boot_count = nvs.get_int("boot_count", 0) + 1
    nvs.set_int("boot_count", boot_count)

    def persist_config(new_config, version, hash_value):
        nvs.set_json("config", {"config": new_config, "version": version})

    engine = FarmEngine(
        device_id=device_id,
        boot_id=_boot_id(),
        stored_mode=stored_mode,
        config=config,
        config_version=config_version,
        persist_config=persist_config,
        stored_counters=stored_counters,
    )
    engine.set_expander(expander_ok, 0)
    engine.record_boot(reset_cause_name(), stored_mode)
    # A stored MAINTENANCE is never restored; persist the safe MANUAL mode.
    if stored_mode is not None and stored_mode != engine.mode:
        nvs.set_json("mode", {"mode": engine.mode})

    # 2. HAL sensors.
    soil_adcs = [SoilAdc(pin_no) for pin_no in (32, 33, 34, 35)]
    dht = Dht11Sensor(4)
    ds18b20 = Ds18b20Sensor(5)
    rain_float = FloatSwitch(36)
    ir_bank = IrSensorBank((25, 26, 27, 39))
    sensor_service = SensorService(
        soil_adcs, dht, ds18b20, rain_float, ir_bank, mcp
    )

    # 3. Services.
    watchdog = Watchdog(30000)
    mqtt_port = int(settings.get("mqtt_port") or 8883)
    mqtt_service = MqttService(
        host=settings["mqtt_host"],
        port=mqtt_port,
        device_id=device_id,
        site_id=site_id,
        username=settings["mqtt_user"],
        password=settings["mqtt_pass"],
        ca_cert=settings.get("mqtt_ca"),
    )
    telemetry_service = TelemetryService(engine, mqtt_service, device_id)
    command_service = CommandService(engine, mqtt_service, telemetry_service)
    config_service = ConfigService(engine, mqtt_service, telemetry_service)
    mqtt_service.on_command = command_service.on_message
    mqtt_service.on_config = config_service.on_message

    wifi_service = WifiService(settings["wifi_ssid"], settings["wifi_pass"])
    clock_service = ClockService()
    control_service = ControlService(
        engine=engine,
        sensor_service=sensor_service,
        output_bank=output_bank,
        watchdog=watchdog,
        telemetry_service=telemetry_service,
        clock_service=clock_service,
        wifi_service=wifi_service,
        mqtt_service=mqtt_service,
        nvs=nvs,
    )
    display = DisplayService(lcd, engine, time.ticks_ms())
    return control_service, display


async def _sleep_ms(ms):
    try:
        await asyncio.sleep_ms(ms)
    except AttributeError:
        await asyncio.sleep(ms / 1000.0)


async def _display_loop(display):
    """Refresh the LCD independently of the control loop."""
    while True:
        try:
            display.poll(time.ticks_ms())
        except Exception as error:
            # A display fault must never stop safety/control processing.
            print("DISPLAY ERROR:", repr(error))
        await _sleep_ms(50)


def main():
    output_bank = None
    try:
        control_service, display = _run()
        output_bank = control_service.outputs
        loop = asyncio.get_event_loop()
        if display is not None and display.lcd is not None:
            try:
                loop.create_task(_display_loop(display))
            except Exception as error:
                print("DISPLAY TASK ERROR:", repr(error))
        loop.run_until_complete(control_service.run())
    except Exception as error:
        # Last-ditch fail-safe: de-energise direct channels.  The hardware
        # pulldowns + K7 NC keep the aerator powered through reset.
        try:
            from machine import Pin
            for pin_no in PUMP_PINS + (MIST_PIN,):
                Pin(pin_no, Pin.OUT, value=0)
            if output_bank is not None:
                output_bank.safe_boot()
        except Exception:
            pass
        print("FATAL BOOT/CONTROL ERROR:", repr(error))
        if "not provisioned" in str(error):
            # Stay safely idle at the REPL for provisioning instead of
            # reset-looping; the watchdog has not been started yet.
            while True:
                time.sleep(5)
        _lcd_show(_LCD, "BOOT ERROR", _short_error(error))
        time.sleep(4)
        machine.reset()


main()
