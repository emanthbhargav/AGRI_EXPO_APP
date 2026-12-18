"""In-memory fakes for unit tests: FakeRepository and FakeTransport."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any

from farmloop_worker.alerts import (
    WATER_ALERT_CODES,
    offline_alert_severity,
    offline_dedupe_key,
)
from farmloop_worker.constants import (
    COMMAND_EXPIRED_CODE,
    COMPLETION_TIMEOUT_CODE,
    CONDITION_CLEARED_NOTE,
    DEVICE_OFFLINE_CODE,
    DEVICE_ONLINE_RESOLUTION_NOTE,
    TERMINAL_COMMAND_STATUSES,
)
from farmloop_worker.repository import (
    AckResult,
    ActuatorEventRow,
    AlertRow,
    AlertSpec,
    CommandRow,
    DesiredConfigRow,
    DeviceRow,
    ExpiredCommand,
    OfflineTransition,
    OutOfSyncDevice,
    RepositoryError,
    SiteRow,
    StateIngest,
    StateIngestResult,
    TimedOutCommand,
)
from farmloop_worker.serialize import json_bytes
from farmloop_worker.state_machine import ack_transition
from farmloop_worker.timeutil import ensure_utc, iso_z
from farmloop_worker.transport import TransportError

from fixtures import (
    CONFIG_HASH,
    DEVICE_ID,
    EXPIRES_AT,
    FIXED_NOW,
    ISSUED_AT,
    SITE_ID,
    USER_ID,
    config_body,
    make_uuid,
)


@dataclass
class Published:
    topic: str
    payload: bytes
    qos: int
    retain: bool

    @property
    def json(self) -> Any:
        return json.loads(self.payload.decode("utf-8"))


class FakeTransport:
    """Records published messages; can simulate publish failures."""

    def __init__(self) -> None:
        self.published: list[Published] = []
        self.fail_next: int = 0
        self.started: bool = False
        self.stopped: bool = False
        self._on_message = None
        self.connected: bool = True

    def start(self, on_message) -> None:
        self.started = True
        self._on_message = on_message

    def stop(self) -> None:
        self.stopped = True

    def is_connected(self) -> bool:
        return self.connected

    def publish(
        self, topic: str, payload: bytes, *, qos: int = 1, retain: bool = False
    ) -> None:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise TransportError("fake_publish_failure")
        self.published.append(Published(topic=topic, payload=bytes(payload), qos=qos, retain=retain))

    def deliver(self, topic: str, payload: dict[str, Any] | bytes | str) -> None:
        if self._on_message is None:
            raise AssertionError("transport not started")
        if isinstance(payload, dict):
            raw: bytes | str = json_bytes(payload)
        else:
            raw = payload
        self._on_message(topic, raw)

    def for_device(self, device_id: str = DEVICE_ID, channel: str | None = None) -> list[Published]:
        marker = f"/devices/{device_id}/"
        result = [msg for msg in self.published if marker in msg.topic]
        if channel is not None:
            result = [msg for msg in result if msg.topic.endswith(f"/{channel}")]
        return result

    def clear(self) -> None:
        self.published.clear()


class FakeRepository:
    """In-memory implementation of the Repository protocol mirroring Postgres semantics."""

    def __init__(self) -> None:
        self.sites: dict[str, SiteRow] = {}
        self.devices: dict[str, DeviceRow] = {}
        self.desired: dict[str, DesiredConfigRow] = {}
        self.states: dict[str, dict[str, Any]] = {}
        self.daily: dict[tuple[str, str, date, str], dict[str, Any]] = {}
        self.commands: dict[str, CommandRow] = {}
        self.alerts: list[AlertRow] = []
        self.actuator_events: list[ActuatorEventRow] = []
        self._next_alert_id = 0
        self.write_counts: dict[str, int] = {}
        self.closed = False

    # -- test setup helpers ------------------------------------------------
    def _count(self, key: str) -> None:
        self.write_counts[key] = self.write_counts.get(key, 0) + 1

    def add_site(self, site_id: str = SITE_ID, livestock_mode: str = "model") -> SiteRow:
        site = SiteRow(id=site_id, livestock_mode=livestock_mode)
        self.sites[site_id] = site
        return site

    def add_device(
        self,
        device_id: str = DEVICE_ID,
        site_id: str = SITE_ID,
        *,
        online: bool = False,
        last_seen_at: datetime | None = None,
        firmware_version: str | None = None,
        config_applied_version: int | None = None,
        config_applied_hash: str | None = None,
        source: str = "simulator",
    ) -> DeviceRow:
        if site_id not in self.sites:
            self.add_site(site_id)
        device = DeviceRow(
            id=device_id,
            site_id=site_id,
            online=online,
            last_seen_at=last_seen_at,
            firmware_version=firmware_version,
            config_applied_version=config_applied_version,
            config_applied_hash=config_applied_hash,
            source=source,
        )
        self.devices[device_id] = device
        return device

    def set_desired(
        self,
        device_id: str = DEVICE_ID,
        site_id: str = SITE_ID,
        *,
        config_version: int = 1,
        config_hash: str = CONFIG_HASH,
        config: dict[str, Any] | None = None,
    ) -> DesiredConfigRow:
        row = DesiredConfigRow(
            device_id=device_id,
            site_id=site_id,
            config_version=config_version,
            config_hash=config_hash,
            config=config if config is not None else config_body(),
        )
        self.desired[device_id] = row
        return row

    def add_command(
        self,
        cmd_id: str | None = None,
        *,
        site_id: str = SITE_ID,
        device_id: str = DEVICE_ID,
        type: str = "run_actuator",
        target: str | None = "irrigation.zone.1",
        params: dict[str, Any] | None = None,
        status: str = "pending",
        reason_code: str | None = None,
        issued_by: str = USER_ID,
        issued_at: datetime = ISSUED_AT,
        expires_at: datetime = EXPIRES_AT,
        sent_at: datetime | None = None,
        acked_at: datetime | None = None,
        completed_at: datetime | None = None,
    ) -> CommandRow:
        command = CommandRow(
            id=cmd_id or make_uuid(len(self.commands) + 1000),
            site_id=site_id,
            device_id=device_id,
            type=type,
            target=target,
            params=params if params is not None else {"duration_s": 30},
            status=status,
            reason_code=reason_code,
            issued_by=issued_by,
            issued_at=issued_at,
            expires_at=expires_at,
            sent_at=sent_at,
            acked_at=acked_at,
            completed_at=completed_at,
        )
        self.commands[command.id] = command
        return command

    def add_alert(
        self,
        dedupe_key: str,
        code: str,
        *,
        site_id: str = SITE_ID,
        device_id: str | None = DEVICE_ID,
        status: str = "open",
        severity: str = "warning",
        source: str = "simulator",
        context: dict[str, Any] | None = None,
        opened_at: datetime = FIXED_NOW,
        last_seen_at: datetime = FIXED_NOW,
    ) -> AlertRow:
        if status != "resolved" and any(
            alert.site_id == site_id
            and alert.dedupe_key == dedupe_key
            and alert.status != "resolved"
            for alert in self.alerts
        ):
            raise AssertionError("duplicate non-resolved alert would violate unique index")
        self._next_alert_id += 1
        row = AlertRow(
            id=f"alert-{self._next_alert_id}",
            site_id=site_id,
            device_id=device_id,
            code=code,
            severity=severity,
            status=status,
            source=source,
            dedupe_key=dedupe_key,
            opened_at=opened_at,
            last_seen_at=last_seen_at,
            context=dict(context or {}),
        )
        self.alerts.append(row)
        return row

    def active_alerts(self, device_id: str | None = None) -> list[AlertRow]:
        return [
            alert
            for alert in self.alerts
            if alert.status != "resolved" and (device_id is None or alert.device_id == device_id)
        ]

    def alert_history(self, dedupe_key: str) -> list[AlertRow]:
        return [alert for alert in self.alerts if alert.dedupe_key == dedupe_key]

    # -- helpers mirroring SQL --------------------------------------------
    def _require_device(self, device_id: str) -> DeviceRow:
        device = self.devices.get(device_id)
        if device is None:
            raise RepositoryError("device_not_found")
        return device

    def _upsert_alert(self, spec: AlertSpec, now: datetime) -> AlertRow:
        self._count("upsert_alert")
        for index, row in enumerate(self.alerts):
            if (
                row.site_id == spec.site_id
                and row.dedupe_key == spec.dedupe_key
                and row.status != "resolved"
            ):
                updated = replace(
                    row,
                    last_seen_at=now,
                    severity=spec.severity,
                    context=dict(spec.context),
                )
                self.alerts[index] = updated
                return updated
        self._next_alert_id += 1
        row = AlertRow(
            id=f"alert-{self._next_alert_id}",
            site_id=spec.site_id,
            device_id=spec.device_id,
            code=spec.code,
            severity=spec.severity,
            status="open",
            source=spec.source,
            dedupe_key=spec.dedupe_key,
            opened_at=now,
            last_seen_at=now,
            context=dict(spec.context),
        )
        self.alerts.append(row)
        return row

    def _resolve_alert(
        self,
        site_id: str,
        dedupe_key: str,
        *,
        note: str,
        now: datetime,
        context_merge: dict[str, Any] | None = None,
    ) -> bool:
        updated_any = False
        for index, row in enumerate(self.alerts):
            if row.site_id == site_id and row.dedupe_key == dedupe_key and row.status != "resolved":
                merged = dict(row.context)
                merged.update(context_merge or {})
                self.alerts[index] = replace(
                    row,
                    status="resolved",
                    resolved_at=now,
                    resolution_note=note,
                    context=merged,
                )
                updated_any = True
        return updated_any

    # -- Repository protocol ----------------------------------------------
    def get_device(self, device_id: str) -> DeviceRow | None:
        return self.devices.get(device_id)

    def get_site(self, site_id: str) -> SiteRow | None:
        return self.sites.get(site_id)

    def get_desired_config(self, device_id: str) -> DesiredConfigRow | None:
        return self.desired.get(device_id)

    def get_command(self, cmd_id: str) -> CommandRow | None:
        return self.commands.get(cmd_id)

    def ingest_state(self, ingest: StateIngest) -> StateIngestResult:
        self._count("ingest_state")
        device = self._require_device(ingest.device_id)
        self.states[ingest.device_id] = {
            "site_id": ingest.site_id,
            "boot_id": ingest.boot_id,
            "seq": ingest.seq,
            "device_ts": ingest.device_ts,
            "received_at": ingest.received_at,
            "source": ingest.source,
            "state": dict(ingest.state),
        }
        updated = replace(
            device,
            online=True,
            last_seen_at=ingest.received_at,
            firmware_version=ingest.firmware_version,
            config_applied_version=ingest.config_applied_version,
            config_applied_hash=ingest.config_applied_hash,
            source=ingest.source,
        )
        self.devices[device.id] = updated
        self._resolve_alert(
            updated.site_id,
            offline_dedupe_key(device.id),
            note=DEVICE_ONLINE_RESOLUTION_NOTE,
            now=ingest.received_at,
        )
        if ingest.daily_day is not None:
            for row in ingest.daily_rows:
                self.daily[(updated.site_id, device.id, row.day, row.actuator)] = {
                    "runtime_s": row.runtime_s,
                    "source": ingest.source,
                    "updated_at": ingest.received_at,
                }
        for spec in ingest.alarms:
            self._upsert_alert(spec, ingest.received_at)
        keep = set(ingest.active_alarm_codes)
        prefix = f"device:{device.id}:"
        resolved_codes: list[str] = []
        for index, alert in enumerate(self.alerts):
            if (
                alert.site_id == updated.site_id
                and alert.device_id == device.id
                and alert.status != "resolved"
                and alert.dedupe_key.startswith(prefix)
                and alert.code != DEVICE_OFFLINE_CODE
                and alert.code not in WATER_ALERT_CODES
                and alert.code not in keep
            ):
                self.alerts[index] = replace(
                    alert,
                    status="resolved",
                    resolved_at=ingest.received_at,
                    resolution_note=CONDITION_CLEARED_NOTE,
                )
                resolved_codes.append(alert.code)
        touched = 0
        for index, alert in enumerate(self.alerts):
            if (
                alert.site_id == updated.site_id
                and alert.device_id == device.id
                and alert.status != "resolved"
            ):
                self.alerts[index] = replace(alert, last_seen_at=ingest.received_at)
                touched += 1
        return StateIngestResult(
            device=updated,
            opened_codes=tuple(spec.code for spec in ingest.alarms),
            resolved_codes=tuple(sorted(resolved_codes)),
            alerts_touched=touched,
        )

    def establish_device_online(
        self,
        device_id: str,
        *,
        source: str | None,
        firmware_version: str | None,
        now: datetime,
    ) -> DeviceRow:
        self._count("establish_device_online")
        device = self._require_device(device_id)
        updated = replace(
            device,
            online=True,
            last_seen_at=now,
            firmware_version=firmware_version if firmware_version is not None else device.firmware_version,
            source=source if source is not None else device.source,
        )
        self.devices[device_id] = updated
        self._resolve_alert(
            updated.site_id,
            offline_dedupe_key(device_id),
            note=DEVICE_ONLINE_RESOLUTION_NOTE,
            now=now,
        )
        return updated

    def establish_device_offline(
        self, device_id: str, *, alert: AlertSpec, now: datetime
    ) -> DeviceRow:
        self._count("establish_device_offline")
        device = self._require_device(device_id)
        updated = replace(device, online=False)
        self.devices[device_id] = updated
        self._upsert_alert(alert, now)
        return updated

    def upsert_alert(self, alert: AlertSpec, now: datetime) -> AlertRow:
        return self._upsert_alert(alert, now)

    def resolve_alert(
        self,
        site_id: str,
        dedupe_key: str,
        *,
        note: str,
        now: datetime,
        context_merge: dict[str, Any] | None = None,
    ) -> bool:
        self._count("resolve_alert")
        return self._resolve_alert(
            site_id, dedupe_key, note=note, now=now, context_merge=context_merge
        )

    def reject_command_from_event(
        self, cmd_id: str, device_id: str, reason_code: str | None, now: datetime
    ) -> bool:
        command = self.commands.get(cmd_id)
        if (
            command is None
            or command.device_id != device_id
            or command.status in TERMINAL_COMMAND_STATUSES
        ):
            return False
        self.commands[cmd_id] = replace(
            command, status="rejected", reason_code=reason_code, completed_at=now
        )
        return True

    def insert_actuator_event(self, event: ActuatorEventRow) -> bool:
        if any(existing.event_id == event.event_id for existing in self.actuator_events):
            return False
        self.actuator_events.append(event)
        return True

    def apply_command_ack(
        self,
        cmd_id: str,
        device_id: str,
        ack_status: str,
        reason_code: str | None,
        now: datetime,
    ) -> AckResult:
        command = self.commands.get(cmd_id)
        if command is None:
            return AckResult(outcome="not_found")
        if command.device_id != device_id:
            return AckResult(
                outcome="device_mismatch", previous_status=command.status, command=command
            )
        new_status = ack_transition(command.status, ack_status)
        if new_status is None:
            return AckResult(
                outcome="noop",
                previous_status=command.status,
                new_status=command.status,
                command=command,
            )
        if new_status == "accepted":
            updated = replace(command, status="accepted", acked_at=now, reason_code=None)
        elif new_status == "completed":
            updated = replace(
                command,
                status="completed",
                acked_at=command.acked_at or now,
                completed_at=now,
                reason_code=None,
            )
        else:
            updated = replace(
                command,
                status=new_status,
                reason_code=reason_code,
                acked_at=command.acked_at or now,
                completed_at=now,
            )
        self.commands[cmd_id] = updated
        return AckResult(
            outcome="applied",
            previous_status=command.status,
            new_status=new_status,
            command=updated,
        )

    def update_config_applied(
        self, device_id: str, version: int, config_hash: str, now: datetime
    ) -> DeviceRow:
        device = self._require_device(device_id)
        updated = replace(
            device,
            config_applied_version=version,
            config_applied_hash=config_hash,
        )
        self.devices[device_id] = updated
        return updated

    def fetch_dispatchable_commands(
        self, now: datetime, *, site_id: str | None = None, limit: int = 10
    ) -> list[CommandRow]:
        rows = [
            command
            for command in self.commands.values()
            if command.status == "pending"
            and command.expires_at > now
            and (site_id is None or command.site_id == site_id)
        ]
        rows.sort(key=lambda command: (command.issued_at, command.id))
        return rows[:limit]

    def mark_command_sent(self, cmd_id: str, now: datetime) -> bool:
        command = self.commands.get(cmd_id)
        if command is None or command.status != "pending":
            return False
        self.commands[cmd_id] = replace(command, status="sent", sent_at=now)
        return True

    def expire_commands(self, now: datetime) -> list[ExpiredCommand]:
        expired: list[ExpiredCommand] = []
        for cmd_id, command in list(self.commands.items()):
            if command.status in ("pending", "sent") and command.expires_at <= now:
                self.commands[cmd_id] = replace(
                    command,
                    status="expired",
                    completed_at=now,
                    reason_code=COMMAND_EXPIRED_CODE,
                )
                expired.append(
                    ExpiredCommand(
                        id=cmd_id, site_id=command.site_id, device_id=command.device_id
                    )
                )
        expired.sort(key=lambda item: item.id)
        return expired

    def fail_timed_out_commands(self, now: datetime) -> list[TimedOutCommand]:
        timed_out: list[TimedOutCommand] = []
        for cmd_id, command in list(self.commands.items()):
            if (
                command.status != "accepted"
                or command.completed_at is not None
                or command.acked_at is None
            ):
                continue
            grace_s = 30
            if command.type == "run_actuator":
                duration = command.params.get("duration_s", 0)
                grace_s += duration if isinstance(duration, int) and not isinstance(duration, bool) else 0
            if now > command.acked_at + timedelta(seconds=grace_s):
                self.commands[cmd_id] = replace(
                    command,
                    status="failed",
                    completed_at=now,
                    reason_code=COMPLETION_TIMEOUT_CODE,
                )
                timed_out.append(
                    TimedOutCommand(
                        id=cmd_id, site_id=command.site_id, device_id=command.device_id
                    )
                )
        timed_out.sort(key=lambda item: item.id)
        return timed_out

    def sweep_offline_devices(
        self, now: datetime, *, site_id: str | None = None, stale_after_s: int = 90
    ) -> list[OfflineTransition]:
        threshold = now - timedelta(seconds=stale_after_s)
        transitions: list[OfflineTransition] = []
        for device in list(self.devices.values()):
            if not device.online:
                continue
            if site_id is not None and device.site_id != site_id:
                continue
            if device.last_seen_at is not None and device.last_seen_at >= threshold:
                continue
            site = self.sites.get(device.site_id)
            if site is None:
                continue
            self.devices[device.id] = replace(device, online=False)
            severity = offline_alert_severity(site.livestock_mode)
            spec = AlertSpec(
                site_id=device.site_id,
                device_id=device.id,
                code=DEVICE_OFFLINE_CODE,
                severity=severity,
                source="worker",
                dedupe_key=offline_dedupe_key(device.id),
                context={
                    "last_seen_at": iso_z(device.last_seen_at)
                    if device.last_seen_at is not None
                    else None
                },
            )
            self._upsert_alert(spec, now)
            transitions.append(
                OfflineTransition(
                    device_id=device.id,
                    site_id=device.site_id,
                    last_seen_at=device.last_seen_at,
                    severity=severity,
                )
            )
        transitions.sort(key=lambda item: item.device_id)
        return transitions

    def list_out_of_sync_online_devices(
        self, *, site_id: str | None = None
    ) -> list[OutOfSyncDevice]:
        result: list[OutOfSyncDevice] = []
        for device_id in sorted(self.devices):
            device = self.devices[device_id]
            desired = self.desired.get(device_id)
            if desired is None or not device.online:
                continue
            if site_id is not None and device.site_id != site_id:
                continue
            if (
                device.config_applied_version != desired.config_version
                or device.config_applied_hash != desired.config_hash
            ):
                result.append(
                    OutOfSyncDevice(
                        device_id=device_id, site_id=device.site_id, desired=desired
                    )
                )
        return result

    def close(self) -> None:
        self.closed = True
