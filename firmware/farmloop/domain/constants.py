"""Frozen constants for the Farm Loop Control Unit Rev B (H0).

Pure Python: no ``machine``, ``network``, or hardware imports.  These values
mirror docs/03, docs/04 and docs/05 schema 1.  If a value here disagrees with
the frozen contract, the contract wins and this file is the bug.
"""

SCHEMA_VERSION = 1
HARDWARE_REV = "B"
FW_VERSION = "h0-0.1.0"

# ---------------------------------------------------------------------------
# Modes and actuator identifiers
# ---------------------------------------------------------------------------
MODE_AUTO = "AUTO"
MODE_MANUAL = "MANUAL"
MODE_MAINTENANCE = "MAINTENANCE"
MODES = (MODE_AUTO, MODE_MANUAL, MODE_MAINTENANCE)

LIVESTOCK_MODEL = "model"
LIVESTOCK_LIVE = "live"
LIVESTOCK_MODES = (LIVESTOCK_MODEL, LIVESTOCK_LIVE)

IRRIGATION_TARGETS = (
    "irrigation.zone.1",
    "irrigation.zone.2",
    "irrigation.zone.3",
    "irrigation.zone.4",
)
MIST_TARGET = "mist"
RETURN_PUMP_TARGET = "return_pump"
AERATOR_TARGET = "aerator"
SPARE_TARGET = "spare"

RUN_TARGETS = IRRIGATION_TARGETS + (MIST_TARGET,)
ALL_ACTUATOR_TARGETS = IRRIGATION_TARGETS + (
    MIST_TARGET,
    RETURN_PUMP_TARGET,
    AERATOR_TARGET,
    SPARE_TARGET,
)

COMMAND_TYPES = (
    "set_mode",
    "run_actuator",
    "stop_actuator",
    "stop_irrigation",
    "enter_maintenance",
    "exit_maintenance",
    "pause_aerator",
    "pause_return_pump",
)

# ---------------------------------------------------------------------------
# Rev B pin map (docs/03 section 4.3, docs/04 BP-03)
# ---------------------------------------------------------------------------
SOIL_PINS = (32, 33, 34, 35)
PUMP_PINS = (16, 17, 18, 19)
IR_PINS = (25, 26, 27, 39)
DHT_PIN = 4
DS18B20_PIN = 5
RAIN_FLOAT_PIN = 36
MIST_PIN = 23
I2C_SDA_PIN = 21
I2C_SCL_PIN = 22
MCP23017_ADDRESS = 0x20

# Pins that must never be used for a new Rev B function: strapping pins,
# SPI flash, UART0, and the legacy IR4 pin (GPIO14).
FORBIDDEN_NEW_FUNCTION_PINS = frozenset(
    (0, 1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)
)

# Relay channel contract.  K1-K5 are driven directly by ESP32 GPIOs, K6-K8
# by the MCP23017 GPA0-GPA2.  K7 uses a normally-closed contact so the
# de-energised state powers the aerator.
RELAY_CHANNELS = {
    "K1": {
        "input": "IN1", "driver": "gpio", "pin": 16,
        "load": "irrigation.zone.1", "contact": "NO", "safe_energised": False,
    },
    "K2": {
        "input": "IN2", "driver": "gpio", "pin": 17,
        "load": "irrigation.zone.2", "contact": "NO", "safe_energised": False,
    },
    "K3": {
        "input": "IN3", "driver": "gpio", "pin": 18,
        "load": "irrigation.zone.3", "contact": "NO", "safe_energised": False,
    },
    "K4": {
        "input": "IN4", "driver": "gpio", "pin": 19,
        "load": "irrigation.zone.4", "contact": "NO", "safe_energised": False,
    },
    "K5": {
        "input": "IN5", "driver": "gpio", "pin": 23,
        "load": "mist", "contact": "NO", "safe_energised": False,
    },
    "K6": {
        "input": "IN6", "driver": "mcp", "pin": "GPA0",
        "load": "return_pump", "contact": "NO", "safe_energised": False,
    },
    "K7": {
        "input": "IN7", "driver": "mcp", "pin": "GPA1",
        "load": "aerator", "contact": "NC", "safe_energised": False,
    },
    "K8": {
        "input": "IN8", "driver": "mcp", "pin": "GPA2",
        "load": "spare", "contact": "NO", "safe_energised": False,
    },
}

MCP_OUTPUT_BITS = {
    "return_pump": 0,  # GPA0 / K6
    "aerator": 1,      # GPA1 / K7 (energise to pause)
    "spare": 2,        # GPA2 / K8
}
MCP_INPUT_BITS = {
    "sump_low": 0,     # GPB0: 1 = low/fault
    "estop": 1,        # GPB1: 1 = engaged/fault
}

# ---------------------------------------------------------------------------
# Block codes and priority (docs/05 section 4.3)
# ---------------------------------------------------------------------------
BLOCK_IO_EXPANDER_FAULT = "IO_EXPANDER_FAULT"
BLOCK_E_STOP_ENGAGED = "E_STOP_ENGAGED"
BLOCK_LOW_RAIN_WATER = "LOW_RAIN_WATER"
BLOCK_SUMP_LOW = "SUMP_LOW"
BLOCK_SENSOR_INVALID = "SENSOR_INVALID"
BLOCK_DHT_INVALID = "DHT_INVALID"
BLOCK_DAILY_LIMIT = "DAILY_LIMIT"
BLOCK_COOLDOWN = "COOLDOWN"

BLOCK_PRIORITY = (
    BLOCK_IO_EXPANDER_FAULT,
    BLOCK_E_STOP_ENGAGED,
    BLOCK_LOW_RAIN_WATER,
    BLOCK_SUMP_LOW,
    BLOCK_SENSOR_INVALID,
    BLOCK_DHT_INVALID,
    BLOCK_DAILY_LIMIT,
    BLOCK_COOLDOWN,
)

# ---------------------------------------------------------------------------
# Alert catalog (docs/05 section 11)
# ---------------------------------------------------------------------------
ALARM_SEVERITY = {
    "LOW_RAIN_WATER": "critical",
    "SUMP_LOW": "critical",
    "E_STOP_ENGAGED": "critical",
    "IO_EXPANDER_FAULT": "critical",
    "DHT_FAULT": "warning",
    "SOIL_SENSOR_FAULT": "warning",
    "TANK_TEMP_HIGH": "warning",
    "TANK_TEMP_LOW": "warning",
    "TANK_TEMP_SENSOR_FAULT": "warning",
    "CLOCK_UNSYNCED": "warning",
}

ALARM_CODES = tuple(ALARM_SEVERITY.keys())

# Debounce / hysteresis timings from docs/03 and docs/05.
RAIN_OPEN_MS = 3000
RAIN_CLEAR_MS = 5000
SUMP_OPEN_MS = 3000
SUMP_CLEAR_MS = 5000
ESTOP_OPEN_MS = 200
ESTOP_CLEAR_MS = 200
DHT_FAIL_COUNT = 3
DHT_VALID_COUNT = 3
SOIL_FAULT_OPEN_MS = 30000
SOIL_FAULT_CLEAR_MS = 10000
TANK_TEMP_OPEN_MS = 10000
TANK_TEMP_CLEAR_MS = 10000
TANK_TEMP_HYSTERESIS_C = 0.5
TANK_SENSOR_FAIL_COUNT = 2
TANK_SENSOR_INVALID_MS = 15000
TANK_SENSOR_VALID_COUNT = 3
CLOCK_UNSYNCED_MS = 30000
EXPANDER_RECOVERY_OK_COUNT = 3

# ---------------------------------------------------------------------------
# Command / timing limits
# ---------------------------------------------------------------------------
COMMAND_TTL_S = 30
MANUAL_MAX_S = 60
IRRIGATION_RUN_MIN_S = 5
IRRIGATION_RUN_MAX_S = 60
MIST_RUN_MIN_S = 5
MIST_RUN_MAX_S = 30
PAUSE_MIN_S = 60
PAUSE_MAX_S = 600
DEDUPE_CACHE_SIZE = 32
DEDUPE_TTL_MS = 600000

# Local counter day (Asia/Kolkata, UTC+05:30; no DST).
TZ_OFFSET_SECONDS = 19800
DEFAULT_TIMEZONE = "Asia/Kolkata"
