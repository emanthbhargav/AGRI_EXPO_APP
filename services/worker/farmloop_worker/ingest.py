"""MQTT ingest handlers (docs/05 §10.2): state, status, events, ack, config_ack.

Every handler validates the payload with a strict Pydantic model, verifies that
the device exists in the database and matches the topic, and never logs payload
bodies or secrets (only IDs, codes, counts and validation field locations).
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, ValidationError

from .alerts import (
    catalog_severity,
    default_alarm_context,
    device_dedupe_key,
    offline_alert_severity,
    offline_dedupe_key,
)
from .config_sync import ConfigPublisher
from .constants import (
    CONDITION_CLEARED_NOTE,
    DEVICE_OFFLINE_CODE,
    LWT_FRESH_STATE_WINDOW_S,
)
from .logging_setup import log_event
from .models import (
    ACTUATOR_EVENT_ACTIONS,
    AckMessage,
    ActuatorEventAction,
    ConfigAckMessage,
    EventMessage,
    StateMessage,
    StatusMessage,
    summarize_validation_error,
)
from .registry import DeviceRegistry
from .repository import (
    ActuatorDailyRow,
    ActuatorEventRow,
    AlertSpec,
    DeviceRow,
    Repository,
    StateIngest,
)
from .timeutil import ensure_utc, iso_z, utcnow
from .topics import TopicRef

ModelT = TypeVar("ModelT", bound=BaseModel)


@dataclass
class IngestResult:
    kind: str
    outcome: str
    detail: dict[str, Any] = field(default_factory=dict)


class IngestHandlers:
    def __init__(
        self,
        repo: Repository,
        config_publisher: ConfigPublisher,
        *,
        site_id: str | None = None,
        clock: Callable[[], datetime] = utcnow,
        logger: logging.Logger | None = None,
    ) -> None:
        self._repo = repo
        self._config = config_publisher
        self._site_id = site_id
        self._clock = clock
        self._logger = logger or logging.getLogger("farmloop_worker.ingest")
        self._registry = DeviceRegistry(repo)
        self._last_seq: dict[str, tuple[str, int]] = {}
        self._seq_lock = threading.Lock()

    # -- shared helpers ----------------------------------------------------
    def _site_allowed(self, topic: TopicRef) -> bool:
        return self._site_id is None or topic.site_id == self._site_id

    def _parse(
        self, kind: str, raw: bytes | str, model_cls: type[ModelT], topic: TopicRef
    ) -> tuple[ModelT | None, IngestResult | None]:
        if isinstance(raw, (bytes, bytearray)):
            try:
                text = bytes(raw).decode("utf-8")
            except UnicodeDecodeError:
                log_event(
                    self._logger,
                    logging.WARNING,
                    f"{kind}_rejected",
                    device_id=topic.device_id,
                    site_id=topic.site_id,
                    reason="invalid_encoding",
                )
                return None, IngestResult(kind, "rejected", {"reason": "invalid_encoding"})
        else:
            text = raw
        try:
            decoded = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            log_event(
                self._logger,
                logging.WARNING,
                f"{kind}_rejected",
                device_id=topic.device_id,
                site_id=topic.site_id,
                reason="invalid_json",
            )
            return None, IngestResult(kind, "rejected", {"reason": "invalid_json"})
        if not isinstance(decoded, dict):
            log_event(
                self._logger,
                logging.WARNING,
                f"{kind}_rejected",
                device_id=topic.device_id,
                site_id=topic.site_id,
                reason="not_an_object",
            )
            return None, IngestResult(kind, "rejected", {"reason": "not_an_object"})
        try:
            model = model_cls.model_validate(decoded)
        except ValidationError as exc:
            errors = summarize_validation_error(exc)
            log_event(
                self._logger,
                logging.WARNING,
                f"{kind}_rejected",
                device_id=topic.device_id,
                site_id=topic.site_id,
                reason="validation_error",
                errors=errors[:8],
            )
            return None, IngestResult(
                kind, "rejected", {"reason": "validation_error", "errors": errors[:8]}
            )
        return model, None

    def _resolve_device(
        self, topic: TopicRef, *, refresh: bool = False
    ) -> tuple[DeviceRow | None, IngestResult | None]:
        device = self._registry.lookup(topic.device_id, refresh=refresh)
        if device is None:
            log_event(
                self._logger,
                logging.WARNING,
                "unknown_device",
                device_id=topic.device_id,
                site_id=topic.site_id,
                channel=topic.channel,
            )
            return None, IngestResult(
                topic.channel, "ignored", {"reason": "unknown_device"}
            )
        if device.site_id != topic.site_id:
            log_event(
                self._logger,
                logging.WARNING,
                "device_site_mismatch",
                device_id=topic.device_id,
                topic_site_id=topic.site_id,
                device_site_id=device.site_id,
                channel=topic.channel,
            )
            return None, IngestResult(
                topic.channel, "ignored", {"reason": "device_site_mismatch"}
            )
        return device, None

    def _payload_device_mismatch(
        self, kind: str, topic: TopicRef, payload_device_id: str
    ) -> IngestResult:
        log_event(
            self._logger,
            logging.WARNING,
            f"{kind}_rejected",
            device_id=topic.device_id,
            site_id=topic.site_id,
            reason="payload_device_mismatch",
        )
        return IngestResult(kind, "rejected", {"reason": "payload_device_mismatch"})

    # -- state (docs/05 §10.2) --------------------------------------------
    def handle_state(
        self, topic: TopicRef, raw: bytes | str, *, now: datetime | None = None
    ) -> IngestResult:
        moment = now or self._clock()
        if not self._site_allowed(topic):
            return IngestResult("state", "ignored", {"reason": "site_filtered"})
        msg, failure = self._parse("state", raw, StateMessage, topic)
        if failure is not None:
            return failure
        assert msg is not None
        if msg.device_id != topic.device_id:
            return self._payload_device_mismatch("state", topic, msg.device_id)
        device, failure = self._resolve_device(topic)
        if failure is not None:
            return failure
        assert device is not None

        with self._seq_lock:
            previous = self._last_seq.get(device.id)
        if previous is not None and previous[0] == msg.boot_id and msg.seq <= previous[1]:
            log_event(
                self._logger,
                logging.DEBUG,
                "state_duplicate",
                device_id=device.id,
                boot_id=msg.boot_id,
                seq=msg.seq,
                last_seq=previous[1],
            )
            return IngestResult(
                "state",
                "duplicate",
                {"reason": "boot_id_seq", "seq": msg.seq, "last_seq": previous[1]},
            )

        desired_body: dict[str, Any] | None = None
        if any(code in ("TANK_TEMP_HIGH", "TANK_TEMP_LOW") for code in msg.alarms):
            desired = self._repo.get_desired_config(device.id)
            desired_body = desired.config if desired is not None else None

        alarm_specs: list[AlertSpec] = []
        for code in msg.alarms:
            severity = catalog_severity(code)
            if severity is None:
                log_event(
                    self._logger,
                    logging.WARNING,
                    "unknown_alarm_code",
                    device_id=device.id,
                    code=code,
                )
                severity = "warning"
            alarm_specs.append(
                AlertSpec(
                    site_id=device.site_id,
                    device_id=device.id,
                    code=code,
                    severity=severity,
                    source=msg.source,
                    dedupe_key=device_dedupe_key(device.id, code),
                    context=default_alarm_context(code, msg, desired_body),
                )
            )

        daily_day = msg.day if msg.clock_synced and msg.day is not None else None
        daily_rows: tuple[ActuatorDailyRow, ...] = ()
        if daily_day is not None:
            rows = [
                ActuatorDailyRow(
                    day=daily_day,
                    actuator=f"irrigation.zone.{zone.zone}",
                    runtime_s=zone.today_runtime_s,
                )
                for zone in msg.actuators.irrigation
            ]
            rows.append(
                ActuatorDailyRow(
                    day=daily_day,
                    actuator="mist",
                    runtime_s=msg.actuators.mist.today_runtime_s,
                )
            )
            daily_rows = tuple(rows)

        ingest = StateIngest(
            device_id=device.id,
            site_id=device.site_id,
            boot_id=msg.boot_id,
            seq=msg.seq,
            device_ts=ensure_utc(msg.ts_utc) if msg.ts_utc is not None else None,
            received_at=moment,
            source=msg.source,
            state=msg.model_dump(mode="json"),
            firmware_version=msg.fw,
            config_applied_version=msg.config_version,
            config_applied_hash=msg.config_hash,
            alarms=tuple(alarm_specs),
            active_alarm_codes=tuple(msg.alarms),
            daily_day=daily_day,
            daily_rows=daily_rows,
        )
        result = self._repo.ingest_state(ingest)
        self._registry.remember(result.device)
        with self._seq_lock:
            self._last_seq[device.id] = (msg.boot_id, msg.seq)

        log_event(
            self._logger,
            logging.INFO,
            "state_ingested",
            device_id=device.id,
            site_id=device.site_id,
            source=msg.source,
            boot_id=msg.boot_id,
            seq=msg.seq,
            config_version=msg.config_version,
            alarms=len(msg.alarms),
            resolved=len(result.resolved_codes),
            daily_updated=daily_day is not None,
        )
        return IngestResult(
            "state",
            "processed",
            {
                "device_id": device.id,
                "boot_id": msg.boot_id,
                "seq": msg.seq,
                "opened_codes": list(result.opened_codes),
                "resolved_codes": list(result.resolved_codes),
                "daily_updated": daily_day is not None,
            },
        )

    # -- status (docs/05 §10.2) -------------------------------------------
    def handle_status(
        self, topic: TopicRef, raw: bytes | str, *, now: datetime | None = None
    ) -> IngestResult:
        moment = now or self._clock()
        if not self._site_allowed(topic):
            return IngestResult("status", "ignored", {"reason": "site_filtered"})
        msg, failure = self._parse("status", raw, StatusMessage, topic)
        if failure is not None:
            return failure
        assert msg is not None
        if msg.device_id != topic.device_id:
            return self._payload_device_mismatch("status", topic, msg.device_id)
        device, failure = self._resolve_device(topic, refresh=True)
        if failure is not None:
            return failure
        assert device is not None

        if msg.online:
            updated = self._repo.establish_device_online(
                device.id,
                source=msg.source,
                firmware_version=msg.fw,
                now=moment,
            )
            self._registry.remember(updated)
            published = self._config.ensure_synced(updated, now=moment)
            log_event(
                self._logger,
                logging.INFO,
                "status_online",
                device_id=device.id,
                site_id=device.site_id,
                config_published=published,
            )
            return IngestResult(
                "status", "processed", {"online": True, "config_published": published}
            )

        # LWT that races with fresh state (< 5 s) is ignored; the sweeper
        # settles the real state. Explicit graceful shutdown is always applied.
        if msg.reason == "lwt" and device.last_seen_at is not None:
            if moment - device.last_seen_at < timedelta(seconds=LWT_FRESH_STATE_WINDOW_S):
                log_event(
                    self._logger,
                    logging.INFO,
                    "status_lwt_ignored_fresh_state",
                    device_id=device.id,
                    site_id=device.site_id,
                )
                return IngestResult(
                    "status", "ignored", {"reason": "stale_lwt_fresh_state"}
                )

        site = self._repo.get_site(device.site_id)
        if site is None:
            log_event(
                self._logger,
                logging.WARNING,
                "site_missing",
                device_id=device.id,
                site_id=device.site_id,
            )
            return IngestResult("status", "ignored", {"reason": "site_missing"})

        severity = offline_alert_severity(site.livestock_mode)
        alert = AlertSpec(
            site_id=device.site_id,
            device_id=device.id,
            code=DEVICE_OFFLINE_CODE,
            severity=severity,
            source="worker",
            dedupe_key=offline_dedupe_key(device.id),
            context={
                "last_seen_at": iso_z(device.last_seen_at)
                if device.last_seen_at is not None
                else None,
                "reason": msg.reason,
            },
        )
        updated = self._repo.establish_device_offline(device.id, alert=alert, now=moment)
        self._registry.remember(updated)
        log_event(
            self._logger,
            logging.WARNING,
            "status_offline",
            device_id=device.id,
            site_id=device.site_id,
            reason=msg.reason,
            severity=severity,
        )
        return IngestResult(
            "status",
            "processed",
            {"online": False, "severity": severity, "reason": msg.reason},
        )

    # -- events (docs/05 §10.2) -------------------------------------------
    def handle_events(
        self, topic: TopicRef, raw: bytes | str, *, now: datetime | None = None
    ) -> IngestResult:
        moment = now or self._clock()
        if not self._site_allowed(topic):
            return IngestResult("events", "ignored", {"reason": "site_filtered"})
        msg, failure = self._parse("events", raw, EventMessage, topic)
        if failure is not None:
            return failure
        assert msg is not None
        if msg.device_id != topic.device_id:
            return self._payload_device_mismatch("events", topic, msg.device_id)
        device, failure = self._resolve_device(topic)
        if failure is not None:
            return failure
        assert device is not None
        event_type = msg.type

        if event_type == "alarm.raised":
            code = msg.code or ""
            catalog = catalog_severity(code)
            if catalog is None:
                log_event(
                    self._logger,
                    logging.WARNING,
                    "unknown_alarm_code",
                    device_id=device.id,
                    code=code,
                )
                severity = msg.severity or "warning"
            else:
                severity = catalog
                if msg.severity is not None and msg.severity != catalog:
                    log_event(
                        self._logger,
                        logging.WARNING,
                        "alarm_severity_mismatch",
                        device_id=device.id,
                        code=code,
                        reported=msg.severity,
                        catalog=catalog,
                    )
            alert = AlertSpec(
                site_id=device.site_id,
                device_id=device.id,
                code=code,
                severity=severity,
                source=msg.source,
                dedupe_key=device_dedupe_key(device.id, code),
                context=dict(msg.data),
            )
            row = self._repo.upsert_alert(alert, moment)
            log_event(
                self._logger,
                logging.INFO,
                "alarm_raised",
                device_id=device.id,
                site_id=device.site_id,
                code=code,
                severity=severity,
                alert_status=row.status,
            )
            return IngestResult(
                "events",
                "processed",
                {
                    "event_type": event_type,
                    "code": code,
                    "severity": severity,
                    "alert_id": row.id,
                    "alert_status": row.status,
                },
            )

        if event_type == "alarm.cleared":
            code = msg.code or ""
            resolved = self._repo.resolve_alert(
                device.site_id,
                device_dedupe_key(device.id, code),
                note=CONDITION_CLEARED_NOTE,
                now=moment,
                context_merge=dict(msg.data),
            )
            log_event(
                self._logger,
                logging.INFO,
                "alarm_cleared",
                device_id=device.id,
                site_id=device.site_id,
                code=code,
                resolved=resolved,
            )
            return IngestResult(
                "events",
                "processed",
                {"event_type": event_type, "code": code, "resolved": resolved},
            )

        if event_type in ACTUATOR_EVENT_ACTIONS:
            action: ActuatorEventAction = ACTUATOR_EVENT_ACTIONS[event_type]
            data = dict(msg.data)
            raw_runtime = data.get("runtime_s")
            runtime_s = (
                raw_runtime
                if isinstance(raw_runtime, int) and not isinstance(raw_runtime, bool)
                else None
            )
            raw_source = data.get("source")
            event_row = ActuatorEventRow(
                event_id=msg.event_id,
                site_id=device.site_id,
                device_id=device.id,
                ts=ensure_utc(msg.ts_utc) if msg.ts_utc is not None else moment,
                actuator=msg.target or "",
                action=action,
                reason_code=msg.reason_code,
                source=raw_source if isinstance(raw_source, str) else None,
                cmd_id=str(msg.cmd_id) if msg.cmd_id is not None else None,
                runtime_s=runtime_s,
                data=data,
            )
            inserted = self._repo.insert_actuator_event(event_row)
            if not inserted:
                log_event(
                    self._logger,
                    logging.DEBUG,
                    "actuator_event_duplicate",
                    device_id=device.id,
                    event_id=msg.event_id,
                    action=action,
                )
                return IngestResult(
                    "events",
                    "duplicate",
                    {"event_type": event_type, "event_id": msg.event_id},
                )
            log_event(
                self._logger,
                logging.INFO,
                "actuator_event",
                device_id=device.id,
                site_id=device.site_id,
                actuator=event_row.actuator,
                action=action,
                runtime_s=runtime_s,
            )
            return IngestResult(
                "events",
                "processed",
                {"event_type": event_type, "event_id": msg.event_id, "inserted": True},
            )

        if event_type == "command.rejected":
            cmd_id = str(msg.cmd_id)
            updated = self._repo.reject_command_from_event(
                cmd_id, device.id, msg.reason_code, moment
            )
            log_event(
                self._logger,
                logging.INFO,
                "command_rejected_event",
                device_id=device.id,
                cmd_id=cmd_id,
                reason_code=msg.reason_code,
                updated=updated,
            )
            return IngestResult(
                "events",
                "processed",
                {
                    "event_type": event_type,
                    "cmd_id": cmd_id,
                    "reason_code": msg.reason_code,
                    "updated": updated,
                },
            )

        if event_type == "boot":
            updated = self._repo.establish_device_online(
                device.id, source=msg.source, firmware_version=None, now=moment
            )
            self._registry.remember(updated)
            reset_cause = msg.data.get("reset_cause")
            log_event(
                self._logger,
                logging.INFO,
                "device_boot",
                device_id=device.id,
                site_id=device.site_id,
                reset_cause=reset_cause if isinstance(reset_cause, str) else None,
            )
            return IngestResult(
                "events",
                "processed",
                {"event_type": event_type, "online": True},
            )

        # mode.changed, config.applied, config.rejected, maintenance.aborted_on_boot,
        # ir.detected and unknown future types are logged only.
        log_event(
            self._logger,
            logging.INFO,
            "event_logged",
            device_id=device.id,
            site_id=device.site_id,
            event_type=event_type,
            code=msg.code,
        )
        return IngestResult("events", "logged", {"event_type": event_type})

    # -- ack (docs/05 §10.2) ----------------------------------------------
    def handle_ack(
        self, topic: TopicRef, raw: bytes | str, *, now: datetime | None = None
    ) -> IngestResult:
        moment = now or self._clock()
        if not self._site_allowed(topic):
            return IngestResult("ack", "ignored", {"reason": "site_filtered"})
        msg, failure = self._parse("ack", raw, AckMessage, topic)
        if failure is not None:
            return failure
        assert msg is not None
        if msg.device_id != topic.device_id:
            return self._payload_device_mismatch("ack", topic, msg.device_id)
        device, failure = self._resolve_device(topic)
        if failure is not None:
            return failure
        assert device is not None
        cmd_id = str(msg.cmd_id)
        reason_code = msg.reason_code if msg.status in ("rejected", "failed") else None
        result = self._repo.apply_command_ack(
            cmd_id, device.id, msg.status, reason_code, moment
        )
        if result.outcome == "applied":
            log_event(
                self._logger,
                logging.INFO,
                "command_ack_applied",
                device_id=device.id,
                cmd_id=cmd_id,
                ack_status=msg.status,
                previous_status=result.previous_status,
                new_status=result.new_status,
            )
            return IngestResult(
                "ack",
                "processed",
                {
                    "cmd_id": cmd_id,
                    "ack_status": msg.status,
                    "previous_status": result.previous_status,
                    "new_status": result.new_status,
                },
            )
        if result.outcome == "noop":
            log_event(
                self._logger,
                logging.INFO,
                "command_ack_noop",
                device_id=device.id,
                cmd_id=cmd_id,
                ack_status=msg.status,
                current_status=result.previous_status,
            )
            return IngestResult(
                "ack",
                "ignored",
                {
                    "reason": "noop",
                    "cmd_id": cmd_id,
                    "ack_status": msg.status,
                    "current_status": result.previous_status,
                },
            )
        if result.outcome == "device_mismatch":
            log_event(
                self._logger,
                logging.WARNING,
                "command_ack_device_mismatch",
                device_id=device.id,
                cmd_id=cmd_id,
            )
            return IngestResult(
                "ack", "ignored", {"reason": "device_mismatch", "cmd_id": cmd_id}
            )
        log_event(
            self._logger,
            logging.WARNING,
            "command_ack_unknown_command",
            device_id=device.id,
            cmd_id=cmd_id,
        )
        return IngestResult("ack", "ignored", {"reason": "not_found", "cmd_id": cmd_id})

    # -- config_ack (docs/05 §10.2) ---------------------------------------
    def handle_config_ack(
        self, topic: TopicRef, raw: bytes | str, *, now: datetime | None = None
    ) -> IngestResult:
        moment = now or self._clock()
        if not self._site_allowed(topic):
            return IngestResult("config_ack", "ignored", {"reason": "site_filtered"})
        msg, failure = self._parse("config_ack", raw, ConfigAckMessage, topic)
        if failure is not None:
            return failure
        assert msg is not None
        if msg.device_id != topic.device_id:
            return self._payload_device_mismatch("config_ack", topic, msg.device_id)
        device, failure = self._resolve_device(topic, refresh=True)
        if failure is not None:
            return failure
        assert device is not None

        if msg.status == "applied":
            updated = self._repo.update_config_applied(
                device.id, msg.applied_version, msg.applied_hash, moment
            )
            self._registry.remember(updated)
            desired = self._config.desired_for(device.id)
            in_sync = self._config.is_in_sync(updated, desired)
            scheduled = False
            if in_sync:
                self._config.cancel_republish(device.id)
            else:
                self._config.schedule_republish(device.id, now=moment)
                scheduled = True
            log_event(
                self._logger,
                logging.INFO,
                "config_applied",
                device_id=device.id,
                site_id=device.site_id,
                applied_version=msg.applied_version,
                applied_hash=msg.applied_hash,
                in_sync=in_sync,
                republish_scheduled=scheduled,
            )
            return IngestResult(
                "config_ack",
                "processed",
                {
                    "status": "applied",
                    "applied_version": msg.applied_version,
                    "applied_hash": msg.applied_hash,
                    "in_sync": in_sync,
                    "republish_scheduled": scheduled,
                },
            )

        # H0: rejected config is a bug worth surfacing, but no applied fields
        # change and no H1 CONFIG_REJECTED alert is raised.
        log_event(
            self._logger,
            logging.WARNING,
            "config_rejected",
            device_id=device.id,
            site_id=device.site_id,
            attempted_version=msg.attempted_version,
            reason_code=msg.reason_code,
            applied_version=msg.applied_version,
            applied_hash=msg.applied_hash,
        )
        return IngestResult(
            "config_ack",
            "processed",
            {
                "status": "rejected",
                "reason_code": msg.reason_code,
                "attempted_version": msg.attempted_version,
                "applied_version": msg.applied_version,
                "applied_hash": msg.applied_hash,
            },
        )
