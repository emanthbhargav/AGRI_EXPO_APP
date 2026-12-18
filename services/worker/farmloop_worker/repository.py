"""Repository protocol and row types for worker persistence.

``PostgresRepository`` (direct psycopg + ``DATABASE_URL``) is the production
implementation. Unit tests use an in-memory fake implementing the same
protocol. All methods are synchronous, take an explicit UTC ``now`` where they
write timestamps, and must be safe to call from multiple worker threads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal, Protocol, runtime_checkable


@dataclass(frozen=True)
class DeviceRow:
    id: str
    site_id: str
    online: bool = False
    last_seen_at: datetime | None = None
    firmware_version: str | None = None
    config_applied_version: int | None = None
    config_applied_hash: str | None = None
    source: str = "simulator"


@dataclass(frozen=True)
class SiteRow:
    id: str
    livestock_mode: str = "model"


@dataclass(frozen=True)
class DesiredConfigRow:
    device_id: str
    site_id: str
    config_version: int
    config_hash: str
    config: dict[str, Any]


@dataclass(frozen=True)
class CommandRow:
    id: str
    site_id: str
    device_id: str
    type: str
    target: str | None
    params: dict[str, Any]
    status: str
    reason_code: str | None
    issued_by: str
    issued_at: datetime
    expires_at: datetime
    sent_at: datetime | None = None
    acked_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass(frozen=True)
class AlertSpec:
    site_id: str
    device_id: str | None
    code: str
    severity: str
    source: str
    dedupe_key: str
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AlertRow:
    id: str
    site_id: str
    device_id: str | None
    code: str
    severity: str
    status: str
    source: str
    dedupe_key: str
    opened_at: datetime
    last_seen_at: datetime
    resolved_at: datetime | None = None
    resolution_note: str | None = None
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ActuatorDailyRow:
    day: date
    actuator: str
    runtime_s: int


@dataclass(frozen=True)
class StateIngest:
    device_id: str
    site_id: str
    boot_id: str
    seq: int
    device_ts: datetime | None
    received_at: datetime
    source: str
    state: dict[str, Any]
    firmware_version: str
    config_applied_version: int
    config_applied_hash: str
    alarms: tuple[AlertSpec, ...]
    active_alarm_codes: tuple[str, ...]
    daily_day: date | None
    daily_rows: tuple[ActuatorDailyRow, ...]


@dataclass(frozen=True)
class StateIngestResult:
    device: DeviceRow
    opened_codes: tuple[str, ...]
    resolved_codes: tuple[str, ...]
    alerts_touched: int


@dataclass(frozen=True)
class ActuatorEventRow:
    event_id: str
    site_id: str
    device_id: str
    ts: datetime
    actuator: str
    action: Literal["started", "stopped", "completed"]
    reason_code: str | None
    source: str | None
    cmd_id: str | None
    runtime_s: int | None
    data: dict[str, Any]


@dataclass(frozen=True)
class AckResult:
    outcome: Literal["applied", "not_found", "device_mismatch", "noop"]
    previous_status: str | None = None
    new_status: str | None = None
    command: CommandRow | None = None


@dataclass(frozen=True)
class OfflineTransition:
    device_id: str
    site_id: str
    last_seen_at: datetime | None
    severity: str


@dataclass(frozen=True)
class OutOfSyncDevice:
    device_id: str
    site_id: str
    desired: DesiredConfigRow


@dataclass(frozen=True)
class ExpiredCommand:
    id: str
    site_id: str
    device_id: str


@dataclass(frozen=True)
class TimedOutCommand:
    id: str
    site_id: str
    device_id: str


class RepositoryError(RuntimeError):
    """Raised for unexpected repository failures (never carries payload data)."""


@runtime_checkable
class Repository(Protocol):
    # -- lookups -----------------------------------------------------------
    def get_device(self, device_id: str) -> DeviceRow | None: ...

    def get_site(self, site_id: str) -> SiteRow | None: ...

    def get_desired_config(self, device_id: str) -> DesiredConfigRow | None: ...

    def get_command(self, cmd_id: str) -> CommandRow | None: ...

    # -- ingest writes -----------------------------------------------------
    def ingest_state(self, ingest: StateIngest) -> StateIngestResult: ...

    def establish_device_online(
        self,
        device_id: str,
        *,
        source: str | None,
        firmware_version: str | None,
        now: datetime,
    ) -> DeviceRow: ...

    def establish_device_offline(
        self, device_id: str, *, alert: AlertSpec, now: datetime
    ) -> DeviceRow: ...

    def upsert_alert(self, alert: AlertSpec, now: datetime) -> AlertRow: ...

    def resolve_alert(
        self,
        site_id: str,
        dedupe_key: str,
        *,
        note: str,
        now: datetime,
        context_merge: dict[str, Any] | None = None,
    ) -> bool: ...

    def reject_command_from_event(
        self, cmd_id: str, device_id: str, reason_code: str | None, now: datetime
    ) -> bool: ...

    def insert_actuator_event(self, event: ActuatorEventRow) -> bool: ...

    def apply_command_ack(
        self,
        cmd_id: str,
        device_id: str,
        ack_status: str,
        reason_code: str | None,
        now: datetime,
    ) -> AckResult: ...

    def update_config_applied(
        self, device_id: str, version: int, config_hash: str, now: datetime
    ) -> DeviceRow: ...

    # -- command dispatch / sweepers --------------------------------------
    def fetch_dispatchable_commands(
        self, now: datetime, *, site_id: str | None = None, limit: int = 10
    ) -> list[CommandRow]: ...

    def mark_command_sent(self, cmd_id: str, now: datetime) -> bool: ...

    def expire_commands(self, now: datetime) -> list[ExpiredCommand]: ...

    def fail_timed_out_commands(self, now: datetime) -> list[TimedOutCommand]: ...

    def sweep_offline_devices(
        self, now: datetime, *, site_id: str | None = None, stale_after_s: int = 90
    ) -> list[OfflineTransition]: ...

    def list_out_of_sync_online_devices(
        self, *, site_id: str | None = None
    ) -> list[OutOfSyncDevice]: ...

    def close(self) -> None: ...
