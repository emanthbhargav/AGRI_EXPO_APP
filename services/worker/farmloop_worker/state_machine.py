"""Pure command acknowledgement state machine (docs/05 §5.3, §10.2)."""

from __future__ import annotations

from .constants import NON_TERMINAL_COMMAND_STATUSES

VALID_ACK_STATUSES = frozenset({"accepted", "completed", "rejected", "failed"})


def ack_transition(current_status: str, ack_status: str) -> str | None:
    """Return the next command status, or ``None`` when the ack is a no-op.

    * Terminal commands (completed/rejected/failed/expired) never regress.
    * A duplicate of the current status is an idempotent no-op.
    * From pending/sent any ack applies; from accepted only terminal acks apply.
    """
    if ack_status not in VALID_ACK_STATUSES:
        raise ValueError(f"unsupported ack status: {ack_status!r}")
    if current_status not in NON_TERMINAL_COMMAND_STATUSES:
        return None
    if current_status == ack_status:
        return None
    return ack_status
