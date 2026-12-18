"""Contract constants shared across the worker (docs/05, schema 1)."""

from __future__ import annotations

SCHEMA_VERSION = 1
TOPIC_ROOT = "farmloop/v1"

# docs/05 §10.4: devices whose last_seen_at is older than 90 s go offline.
OFFLINE_STALE_AFTER_S = 90

# docs/05 §10.2 status handler: ignore an LWT if fresh state arrived < 5 s ago.
LWT_FRESH_STATE_WINDOW_S = 5

# docs/05 §10.3 / §10.4 loop cadences.
DISPATCH_INTERVAL_S = 1.0
EXPIRY_INTERVAL_S = 1.0
OFFLINE_INTERVAL_S = 15.0

# docs/05 §10.2 config_ack: delay before re-publishing a still-diverging config.
CONFIG_REPUBLISH_DELAY_S = 2.0

# docs/05 §7.3 / §10.
COMMAND_EXPIRED_CODE = "COMMAND_EXPIRED"
COMPLETION_TIMEOUT_CODE = "COMPLETION_TIMEOUT"
DEVICE_OFFLINE_CODE = "DEVICE_OFFLINE"
DEVICE_ONLINE_RESOLUTION_NOTE = "device_online"
CONDITION_CLEARED_NOTE = "condition_cleared"

# docs/05 §7.3: accepted commands have 30 s grace on top of run duration.
COMMAND_COMPLETION_GRACE_S = 30
AUTO_DISPATCH_BATCH_LIMIT = 10

NON_TERMINAL_COMMAND_STATUSES = frozenset({"pending", "sent", "accepted"})
TERMINAL_COMMAND_STATUSES = frozenset({"completed", "rejected", "failed", "expired"})
