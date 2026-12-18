"""Farm Loop H0 reference device simulator core (pure logic + MQTT adapter)."""
from .config import (
    DEFAULT_CONFIG,
    DEFAULT_CONFIG_HASH,
    DEFAULT_CONFIG_VERSION,
    canonical_config_hash,
    default_config,
    validate_config,
)
from .engine import (
    DEFAULT_DEVICE_ID,
    DEFAULT_SITE_ID,
    FIRMWARE,
    HARDWARE_REV,
    IST,
    SimulatorEngine,
    iso_z,
    local_day,
    parse_ts,
)
from .state import (
    ALARM_SEVERITY,
    BLOCK_PRIORITY,
    SCHEMA_VERSION,
    assert_state_invariants,
    is_valid_state,
    validate_state_structure,
)

__all__ = [
    "ALARM_SEVERITY",
    "BLOCK_PRIORITY",
    "DEFAULT_CONFIG",
    "DEFAULT_CONFIG_HASH",
    "DEFAULT_CONFIG_VERSION",
    "DEFAULT_DEVICE_ID",
    "DEFAULT_SITE_ID",
    "FIRMWARE",
    "HARDWARE_REV",
    "IST",
    "SCHEMA_VERSION",
    "SimulatorEngine",
    "assert_state_invariants",
    "canonical_config_hash",
    "default_config",
    "is_valid_state",
    "iso_z",
    "local_day",
    "parse_ts",
    "validate_config",
    "validate_state_structure",
]
