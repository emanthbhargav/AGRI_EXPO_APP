"""Pure domain logic for Farm Loop Rev B (no hardware/network imports)."""

from .engine import FarmEngine, default_sensors
from .config import ConfigStore, default_config, validate_config, config_hash
from .safety import evaluate_blocks
