"""Direct-Postgres repository for the worker (psycopg 3 + ``DATABASE_URL``).

SQL matches docs/05 §8.2 and ``supabase/migrations/0001_schema.sql``. Each
worker thread gets its own connection (thread-local); every write runs inside
a transaction. The worker never exposes a service-role HTTP client.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row

from .alerts import WATER_ALERT_CODES, offline_alert_severity, offline_dedupe_key
from .constants import (
    COMMAND_EXPIRED_CODE,
    COMPLETION_TIMEOUT_CODE,
    CONDITION_CLEARED_NOTE,
    DEVICE_OFFLINE_CODE,
    DEVICE_ONLINE_RESOLUTION_NOTE,
    NON_TERMINAL_COMMAND_STATUSES,
)
from .repository import (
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
from .serialize import json_text
from .state_machine import ack_transition
from .timeutil import ensure_utc, iso_z

DEVICE_COLUMNS = (
    "id, site_id, online, last_seen_at, firmware_version, "
    "config_applied_version, config_applied_hash, source"
)
COMMAND_COLUMNS = (
    "id, site_id, device_id, type, target, params, status, reason_code, issued_by, "
    "issued_at, expires_at, sent_at, acked_at, completed_at"
)
ALERT_COLUMNS = (
    "id, site_id, device_id, code, severity, status, source, dedupe_key, opened_at, "
    "last_seen_at, resolved_at, resolution_note, context"
)

_UPSERT_ALERT_SQL = f"""
INSERT INTO alerts (
    site_id, device_id, code, severity, status, source, dedupe_key,
    opened_at, last_seen_at, context
)
VALUES (%s::uuid, %s, %s, %s, 'open', %s, %s, %s, %s, %s::jsonb)
ON CONFLICT (site_id, dedupe_key) WHERE status <> 'resolved'
DO UPDATE SET
    last_seen_at = EXCLUDED.last_seen_at,
    severity = EXCLUDED.severity,
    context = EXCLUDED.context
RETURNING {ALERT_COLUMNS}
"""

_RESOLVE_ALERT_SQL = f"""
UPDATE alerts
SET status = 'resolved',
    resolved_at = %s,
    resolution_note = %s,
    context = context || %s::jsonb
WHERE site_id = %s::uuid
  AND dedupe_key = %s
  AND status <> 'resolved'
RETURNING {ALERT_COLUMNS}
"""


def _opt_utc(value: datetime | None) -> datetime | None:
    return ensure_utc(value) if value is not None else None


def _device_from_row(row: dict[str, Any]) -> DeviceRow:
    return DeviceRow(
        id=row["id"],
        site_id=str(row["site_id"]),
        online=bool(row["online"]),
        last_seen_at=_opt_utc(row["last_seen_at"]),
        firmware_version=row["firmware_version"],
        config_applied_version=row["config_applied_version"],
        config_applied_hash=row["config_applied_hash"],
        source=row["source"],
    )


def _command_from_row(row: dict[str, Any]) -> CommandRow:
    return CommandRow(
        id=str(row["id"]),
        site_id=str(row["site_id"]),
        device_id=row["device_id"],
        type=row["type"],
        target=row["target"],
        params=dict(row["params"] or {}),
        status=row["status"],
        reason_code=row["reason_code"],
        issued_by=str(row["issued_by"]),
        issued_at=ensure_utc(row["issued_at"]),
        expires_at=ensure_utc(row["expires_at"]),
        sent_at=_opt_utc(row["sent_at"]),
        acked_at=_opt_utc(row["acked_at"]),
        completed_at=_opt_utc(row["completed_at"]),
    )


def _alert_from_row(row: dict[str, Any]) -> AlertRow:
    return AlertRow(
        id=str(row["id"]),
        site_id=str(row["site_id"]),
        device_id=row["device_id"],
        code=row["code"],
        severity=row["severity"],
        status=row["status"],
        source=row["source"],
        dedupe_key=row["dedupe_key"],
        opened_at=ensure_utc(row["opened_at"]),
        last_seen_at=ensure_utc(row["last_seen_at"]),
        resolved_at=_opt_utc(row["resolved_at"]),
        resolution_note=row["resolution_note"],
        context=dict(row["context"] or {}),
    )


def _desired_from_row(row: dict[str, Any]) -> DesiredConfigRow:
    return DesiredConfigRow(
        device_id=row["device_id"],
        site_id=str(row["site_id"]),
        config_version=row["config_version"],
        config_hash=row["config_hash"],
        config=dict(row["config"] or {}),
    )


class PostgresRepository:
    """Thread-safe repository backed by direct Postgres connections."""

    def __init__(self, database_url: str, *, connect_timeout: int = 10) -> None:
        self._database_url = database_url
        self._connect_timeout = connect_timeout
        self._local = threading.local()
        self._lock = threading.Lock()
        self._connections: list[psycopg.Connection[Any]] = []

    # -- connection handling ----------------------------------------------
    def _connection(self) -> psycopg.Connection[Any]:
        conn: psycopg.Connection[Any] | None = getattr(self._local, "conn", None)
        if conn is not None and not conn.closed and not conn.broken:
            return conn
        conn = psycopg.connect(
            self._database_url,
            connect_timeout=self._connect_timeout,
            row_factory=dict_row,
        )
        self._local.conn = conn
        with self._lock:
            self._connections.append(conn)
        return conn

    def _drop_connection(self, conn: psycopg.Connection[Any]) -> None:
        if getattr(self._local, "conn", None) is conn:
            self._local.conn = None
        with self._lock:
            if conn in self._connections:
                self._connections.remove(conn)
        try:
            conn.close()
        except Exception:  # pragma: no cover - best-effort cleanup
            pass

    @contextmanager
    def _transaction(self) -> Iterator[psycopg.Connection[Any]]:
        conn = self._connection()
        try:
            with conn.transaction():
                yield conn
        except psycopg.OperationalError:
            self._drop_connection(conn)
            raise

    def close(self) -> None:
        with self._lock:
            connections = list(self._connections)
            self._connections.clear()
        for conn in connections:
            try:
                conn.close()
            except Exception:  # pragma: no cover - best-effort cleanup
                pass
        self._local = threading.local()

    # -- shared SQL helpers ------------------------------------------------
    def _upsert_alert_tx(
        self, conn: psycopg.Connection[Any], alert: AlertSpec, now: datetime
    ) -> AlertRow:
        row = conn.execute(
            _UPSERT_ALERT_SQL,
            (
                alert.site_id,
                alert.device_id,
                alert.code,
                alert.severity,
                alert.source,
                alert.dedupe_key,
                now,
                now,
                json_text(alert.context),
            ),
        ).fetchone()
        if row is None:  # pragma: no cover - INSERT ... RETURNING always yields a row
            raise RepositoryError("alert_upsert_failed")
        return _alert_from_row(row)

    def _resolve_alert_tx(
        self,
        conn: psycopg.Connection[Any],
        site_id: str,
        dedupe_key: str,
        *,
        note: str,
        now: datetime,
        context_merge: dict[str, Any] | None = None,
    ) -> bool:
        row = conn.execute(
            _RESOLVE_ALERT_SQL,
            (now, note, json_text(context_merge or {}), site_id, dedupe_key),
        ).fetchone()
        return row is not None

    # -- lookups -----------------------------------------------------------
    def get_device(self, device_id: str) -> DeviceRow | None:
        with self._transaction() as conn:
            row = conn.execute(
                f"SELECT {DEVICE_COLUMNS} FROM devices WHERE id = %s", (device_id,)
            ).fetchone()
        return _device_from_row(row) if row is not None else None

    def get_site(self, site_id: str) -> SiteRow | None:
        with self._transaction() as conn:
            row = conn.execute(
                "SELECT id, livestock_mode FROM sites WHERE id = %s::uuid", (site_id,)
            ).fetchone()
        if row is None:
            return None
        return SiteRow(id=str(row["id"]), livestock_mode=row["livestock_mode"])

    def get_desired_config(self, device_id: str) -> DesiredConfigRow | None:
        with self._transaction() as conn:
            row = conn.execute(
                "SELECT device_id, site_id, config_version, config_hash, config "
                "FROM device_configs WHERE device_id = %s",
                (device_id,),
            ).fetchone()
        return _desired_from_row(row) if row is not None else None

    def get_command(self, cmd_id: str) -> CommandRow | None:
        with self._transaction() as conn:
            row = conn.execute(
                f"SELECT {COMMAND_COLUMNS} FROM commands WHERE id = %s::uuid", (cmd_id,)
            ).fetchone()
        return _command_from_row(row) if row is not None else None

    # -- ingest writes -----------------------------------------------------
    def ingest_state(self, ingest: StateIngest) -> StateIngestResult:
        state_json = json_text(ingest.state)
        with self._transaction() as conn:
            conn.execute(
                """
                INSERT INTO device_state_latest (
                    device_id, site_id, boot_id, seq, device_ts, received_at, source, state
                )
                VALUES (%s, %s::uuid, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (device_id) DO UPDATE SET
                    site_id = EXCLUDED.site_id,
                    boot_id = EXCLUDED.boot_id,
                    seq = EXCLUDED.seq,
                    device_ts = EXCLUDED.device_ts,
                    received_at = EXCLUDED.received_at,
                    source = EXCLUDED.source,
                    state = EXCLUDED.state
                """,
                (
                    ingest.device_id,
                    ingest.site_id,
                    ingest.boot_id,
                    ingest.seq,
                    ingest.device_ts,
                    ingest.received_at,
                    ingest.source,
                    state_json,
                ),
            )

            device_row = conn.execute(
                f"""
                UPDATE devices
                SET online = true,
                    last_seen_at = %s,
                    firmware_version = %s,
                    config_applied_version = %s,
                    config_applied_hash = %s,
                    source = %s,
                    updated_at = %s
                WHERE id = %s
                RETURNING {DEVICE_COLUMNS}
                """,
                (
                    ingest.received_at,
                    ingest.firmware_version,
                    ingest.config_applied_version,
                    ingest.config_applied_hash,
                    ingest.source,
                    ingest.received_at,
                    ingest.device_id,
                ),
            ).fetchone()
            if device_row is None:
                raise RepositoryError("device_not_found")
            device = _device_from_row(device_row)

            # Any fresh state proves the device is online: resolve DEVICE_OFFLINE.
            self._resolve_alert_tx(
                conn,
                device.site_id,
                offline_dedupe_key(device.id),
                note=DEVICE_ONLINE_RESOLUTION_NOTE,
                now=ingest.received_at,
            )

            if ingest.daily_day is not None and ingest.daily_rows:
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO actuator_daily (
                            site_id, device_id, day, actuator, runtime_s, source, updated_at
                        )
                        VALUES (%s::uuid, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (site_id, device_id, day, actuator) DO UPDATE SET
                            runtime_s = EXCLUDED.runtime_s,
                            source = EXCLUDED.source,
                            updated_at = EXCLUDED.updated_at
                        """,
                        [
                            (
                                device.site_id,
                                device.id,
                                row.day,
                                row.actuator,
                                row.runtime_s,
                                ingest.source,
                                ingest.received_at,
                            )
                            for row in ingest.daily_rows
                        ],
                    )

            for spec in ingest.alarms:
                self._upsert_alert_tx(conn, spec, ingest.received_at)

            resolved_rows = conn.execute(
                """
                UPDATE alerts
                SET status = 'resolved',
                    resolved_at = %s,
                    resolution_note = %s
                WHERE site_id = %s::uuid
                  AND device_id = %s
                  AND status <> 'resolved'
                  AND dedupe_key LIKE %s
                  AND code <> %s
                  AND NOT (code = ANY(%s::text[]))
                  AND NOT (code = ANY(%s::text[]))
                RETURNING code
                """,
                (
                    ingest.received_at,
                    CONDITION_CLEARED_NOTE,
                    device.site_id,
                    device.id,
                    f"device:{device.id}:%",
                    DEVICE_OFFLINE_CODE,
                    list(ingest.active_alarm_codes),
                    sorted(WATER_ALERT_CODES),
                ),
            ).fetchall()
            resolved_codes = tuple(sorted(row["code"] for row in resolved_rows))

            touched_row = conn.execute(
                """
                UPDATE alerts
                SET last_seen_at = %s
                WHERE site_id = %s::uuid
                  AND device_id = %s
                  AND status <> 'resolved'
                """,
                (ingest.received_at, device.site_id, device.id),
            )
            alerts_touched = max(touched_row.rowcount, 0)

        return StateIngestResult(
            device=device,
            opened_codes=tuple(spec.code for spec in ingest.alarms),
            resolved_codes=resolved_codes,
            alerts_touched=alerts_touched,
        )

    def establish_device_online(
        self,
        device_id: str,
        *,
        source: str | None,
        firmware_version: str | None,
        now: datetime,
    ) -> DeviceRow:
        with self._transaction() as conn:
            row = conn.execute(
                f"""
                UPDATE devices
                SET online = true,
                    last_seen_at = %s,
                    firmware_version = COALESCE(%s, firmware_version),
                    source = COALESCE(%s, source),
                    updated_at = %s
                WHERE id = %s
                RETURNING {DEVICE_COLUMNS}
                """,
                (now, firmware_version, source, now, device_id),
            ).fetchone()
            if row is None:
                raise RepositoryError("device_not_found")
            device = _device_from_row(row)
            self._resolve_alert_tx(
                conn,
                device.site_id,
                offline_dedupe_key(device.id),
                note=DEVICE_ONLINE_RESOLUTION_NOTE,
                now=now,
            )
        return device

    def establish_device_offline(
        self, device_id: str, *, alert: AlertSpec, now: datetime
    ) -> DeviceRow:
        with self._transaction() as conn:
            row = conn.execute(
                f"""
                UPDATE devices
                SET online = false, updated_at = %s
                WHERE id = %s
                RETURNING {DEVICE_COLUMNS}
                """,
                (now, device_id),
            ).fetchone()
            if row is None:
                raise RepositoryError("device_not_found")
            self._upsert_alert_tx(conn, alert, now)
            device = _device_from_row(row)
        return device

    def upsert_alert(self, alert: AlertSpec, now: datetime) -> AlertRow:
        with self._transaction() as conn:
            return self._upsert_alert_tx(conn, alert, now)

    def resolve_alert(
        self,
        site_id: str,
        dedupe_key: str,
        *,
        note: str,
        now: datetime,
        context_merge: dict[str, Any] | None = None,
    ) -> bool:
        with self._transaction() as conn:
            return self._resolve_alert_tx(
                conn,
                site_id,
                dedupe_key,
                note=note,
                now=now,
                context_merge=context_merge,
            )

    def reject_command_from_event(
        self, cmd_id: str, device_id: str, reason_code: str | None, now: datetime
    ) -> bool:
        with self._transaction() as conn:
            result = conn.execute(
                """
                UPDATE commands
                SET status = 'rejected', reason_code = %s, completed_at = %s
                WHERE id = %s::uuid
                  AND device_id = %s
                  AND status = ANY(%s::text[])
                """,
                (
                    reason_code,
                    now,
                    cmd_id,
                    device_id,
                    sorted(NON_TERMINAL_COMMAND_STATUSES),
                ),
            )
            return result.rowcount > 0

    def insert_actuator_event(self, event: ActuatorEventRow) -> bool:
        with self._transaction() as conn:
            row = conn.execute(
                """
                INSERT INTO actuator_events (
                    event_id, site_id, device_id, ts, actuator, action,
                    reason_code, source, cmd_id, runtime_s, data
                )
                VALUES (%s, %s::uuid, %s, %s, %s, %s, %s, %s, %s::uuid, %s, %s::jsonb)
                ON CONFLICT (event_id) DO NOTHING
                RETURNING id
                """,
                (
                    event.event_id,
                    event.site_id,
                    event.device_id,
                    event.ts,
                    event.actuator,
                    event.action,
                    event.reason_code,
                    event.source,
                    event.cmd_id,
                    event.runtime_s,
                    json_text(event.data),
                ),
            ).fetchone()
        return row is not None

    def apply_command_ack(
        self,
        cmd_id: str,
        device_id: str,
        ack_status: str,
        reason_code: str | None,
        now: datetime,
    ) -> AckResult:
        with self._transaction() as conn:
            row = conn.execute(
                f"SELECT {COMMAND_COLUMNS} FROM commands WHERE id = %s::uuid FOR UPDATE",
                (cmd_id,),
            ).fetchone()
            if row is None:
                return AckResult(outcome="not_found")
            command = _command_from_row(row)
            if command.device_id != device_id:
                return AckResult(
                    outcome="device_mismatch",
                    previous_status=command.status,
                    command=command,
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
                updated = conn.execute(
                    f"""
                    UPDATE commands
                    SET status = 'accepted', acked_at = %s, reason_code = NULL
                    WHERE id = %s::uuid
                    RETURNING {COMMAND_COLUMNS}
                    """,
                    (now, cmd_id),
                ).fetchone()
            elif new_status == "completed":
                updated = conn.execute(
                    f"""
                    UPDATE commands
                    SET status = 'completed',
                        acked_at = COALESCE(acked_at, %s),
                        completed_at = %s,
                        reason_code = NULL
                    WHERE id = %s::uuid
                    RETURNING {COMMAND_COLUMNS}
                    """,
                    (now, now, cmd_id),
                ).fetchone()
            else:
                updated = conn.execute(
                    f"""
                    UPDATE commands
                    SET status = %s,
                        reason_code = %s,
                        acked_at = COALESCE(acked_at, %s),
                        completed_at = %s
                    WHERE id = %s::uuid
                    RETURNING {COMMAND_COLUMNS}
                    """,
                    (new_status, reason_code, now, now, cmd_id),
                ).fetchone()
            if updated is None:  # pragma: no cover - row is locked above
                raise RepositoryError("command_update_failed")
        return AckResult(
            outcome="applied",
            previous_status=command.status,
            new_status=new_status,
            command=_command_from_row(updated),
        )

    def update_config_applied(
        self, device_id: str, version: int, config_hash: str, now: datetime
    ) -> DeviceRow:
        with self._transaction() as conn:
            row = conn.execute(
                f"""
                UPDATE devices
                SET config_applied_version = %s,
                    config_applied_hash = %s,
                    updated_at = %s
                WHERE id = %s
                RETURNING {DEVICE_COLUMNS}
                """,
                (version, config_hash, now, device_id),
            ).fetchone()
        if row is None:
            raise RepositoryError("device_not_found")
        return _device_from_row(row)

    # -- command dispatch / sweepers --------------------------------------
    def fetch_dispatchable_commands(
        self, now: datetime, *, site_id: str | None = None, limit: int = 10
    ) -> list[CommandRow]:
        sql = (
            f"SELECT {COMMAND_COLUMNS} FROM commands "
            "WHERE status = 'pending' AND expires_at > %s"
        )
        params: list[Any] = [now]
        if site_id is not None:
            sql += " AND site_id = %s::uuid"
            params.append(site_id)
        sql += " ORDER BY issued_at ASC, id ASC LIMIT %s"
        params.append(limit)
        with self._transaction() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [_command_from_row(row) for row in rows]

    def mark_command_sent(self, cmd_id: str, now: datetime) -> bool:
        with self._transaction() as conn:
            row = conn.execute(
                """
                UPDATE commands
                SET status = 'sent', sent_at = %s
                WHERE id = %s::uuid AND status = 'pending'
                RETURNING id
                """,
                (now, cmd_id),
            ).fetchone()
        return row is not None

    def expire_commands(self, now: datetime) -> list[ExpiredCommand]:
        with self._transaction() as conn:
            rows = conn.execute(
                """
                UPDATE commands
                SET status = 'expired', completed_at = %s, reason_code = %s
                WHERE status IN ('pending', 'sent') AND expires_at <= %s
                RETURNING id, site_id, device_id
                """,
                (now, COMMAND_EXPIRED_CODE, now),
            ).fetchall()
        return [
            ExpiredCommand(id=str(row["id"]), site_id=str(row["site_id"]), device_id=row["device_id"])
            for row in rows
        ]

    def fail_timed_out_commands(self, now: datetime) -> list[TimedOutCommand]:
        with self._transaction() as conn:
            rows = conn.execute(
                """
                UPDATE commands
                SET status = 'failed', completed_at = %s, reason_code = %s
                WHERE status = 'accepted'
                  AND completed_at IS NULL
                  AND acked_at IS NOT NULL
                  AND %s::timestamptz > acked_at + (
                      CASE WHEN type = 'run_actuator'
                           THEN make_interval(
                               secs => COALESCE((params->>'duration_s')::int, 0) + %s
                           )
                           ELSE make_interval(secs => %s)
                      END
                  )
                RETURNING id, site_id, device_id
                """,
                (now, COMPLETION_TIMEOUT_CODE, now, 30, 30),
            ).fetchall()
        return [
            TimedOutCommand(
                id=str(row["id"]), site_id=str(row["site_id"]), device_id=row["device_id"]
            )
            for row in rows
        ]

    def sweep_offline_devices(
        self, now: datetime, *, site_id: str | None = None, stale_after_s: int = 90
    ) -> list[OfflineTransition]:
        sql = """
            UPDATE devices d
            SET online = false, updated_at = %s
            FROM sites s
            WHERE s.id = d.site_id
              AND d.online = true
              AND (
                  d.last_seen_at IS NULL
                  OR d.last_seen_at < %s::timestamptz - make_interval(secs => %s)
              )
        """
        params: list[Any] = [now, now, stale_after_s]
        if site_id is not None:
            sql += " AND d.site_id = %s::uuid"
            params.append(site_id)
        sql += " RETURNING d.id, d.site_id, d.last_seen_at, s.livestock_mode"

        transitions: list[OfflineTransition] = []
        with self._transaction() as conn:
            rows = conn.execute(sql, params).fetchall()
            for row in rows:
                device_id = row["id"]
                row_site_id = str(row["site_id"])
                last_seen = _opt_utc(row["last_seen_at"])
                severity = offline_alert_severity(row["livestock_mode"])
                alert = AlertSpec(
                    site_id=row_site_id,
                    device_id=device_id,
                    code=DEVICE_OFFLINE_CODE,
                    severity=severity,
                    source="worker",
                    dedupe_key=offline_dedupe_key(device_id),
                    context={"last_seen_at": iso_z(last_seen) if last_seen is not None else None},
                )
                self._upsert_alert_tx(conn, alert, now)
                transitions.append(
                    OfflineTransition(
                        device_id=device_id,
                        site_id=row_site_id,
                        last_seen_at=last_seen,
                        severity=severity,
                    )
                )
        return transitions

    def list_out_of_sync_online_devices(
        self, *, site_id: str | None = None
    ) -> list[OutOfSyncDevice]:
        sql = """
            SELECT dc.device_id, dc.site_id, dc.config_version, dc.config_hash, dc.config
            FROM devices d
            JOIN device_configs dc ON dc.device_id = d.id
            WHERE d.online = true
              AND (
                  d.config_applied_version IS DISTINCT FROM dc.config_version
                  OR d.config_applied_hash IS DISTINCT FROM dc.config_hash
              )
        """
        params: list[Any] = []
        if site_id is not None:
            sql += " AND d.site_id = %s::uuid"
            params.append(site_id)
        sql += " ORDER BY d.id"
        with self._transaction() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            OutOfSyncDevice(
                device_id=row["device_id"],
                site_id=str(row["site_id"]),
                desired=_desired_from_row(row),
            )
            for row in rows
        ]
