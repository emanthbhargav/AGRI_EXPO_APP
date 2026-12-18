"""Pydantic models for the frozen schema-1 MQTT payloads (docs/05 §4–§6).

Unknown extra fields are ignored (forward compatibility, docs/05 §1.1). Scalar
types are strict: numeric strings, floats where integers are required, and
booleans where integers are required are rejected instead of coerced.
"""

from __future__ import annotations

import warnings
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

# Every schema-1 payload carries a top-level "schema" field (docs/05 §1.2);
# pydantic warns that it shadows BaseModel.schema, which is harmless here.
warnings.filterwarnings(
    "ignore", message='Field name "schema".*shadows an attribute', category=UserWarning
)

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

Source = Literal["device", "simulator"]
CommandMode = Literal["AUTO", "MANUAL", "MAINTENANCE"]
LivestockMode = Literal["model", "live"]
ActuatorSource = Literal["off", "auto", "manual"]
AckStatus = Literal["accepted", "completed", "rejected", "failed"]
ConfigAckStatus = Literal["applied", "rejected"]
AlertSeverity = Literal["critical", "warning", "info"]

IrrigationBlock = Literal[
    "LOW_RAIN_WATER",
    "E_STOP_ENGAGED",
    "IO_EXPANDER_FAULT",
    "SENSOR_INVALID",
    "DAILY_LIMIT",
    "COOLDOWN",
]
MistBlock = Literal["DHT_INVALID", "E_STOP_ENGAGED", "IO_EXPANDER_FAULT", "DAILY_LIMIT"]
ReturnPumpBlock = Literal["SUMP_LOW", "E_STOP_ENGAGED", "IO_EXPANDER_FAULT"]
ReturnPumpSource = Literal["auto", "maintenance", "off"]
ConfigReasonCode = Literal[
    "CONFIG_INVALID",
    "CONFIG_OUT_OF_RANGE",
    "CONFIG_VERSION_CONFLICT",
    "STORAGE_ERROR",
    "STALE_CONFIG",
]

ALLOWED_ACTUATOR_TARGETS = frozenset(
    {
        "irrigation.zone.1",
        "irrigation.zone.2",
        "irrigation.zone.3",
        "irrigation.zone.4",
        "mist",
        "return_pump",
        "aerator",
    }
)
ActuatorEventAction = Literal["started", "stopped", "completed"]
ACTUATOR_EVENT_ACTIONS: dict[str, ActuatorEventAction] = {
    "actuator.started": "started",
    "actuator.stopped": "stopped",
    "actuator.completed": "completed",
}
ALARM_EVENT_TYPES = frozenset({"alarm.raised", "alarm.cleared"})


def _require_json_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a JSON number")
    return value


Number = Annotated[float, BeforeValidator(_require_json_number), Field(allow_inf_nan=False)]
DeviceIdStr = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{3,32}$", strict=True)]
ShortStr = Annotated[str, StringConstraints(min_length=1, max_length=64, strict=True)]
LabelStr = Annotated[str, StringConstraints(min_length=1, max_length=128, strict=True)]
Hex8 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}$", strict=True)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


# ---------------------------------------------------------------------------
# State snapshot (docs/05 §4)
# ---------------------------------------------------------------------------


class WifiInfo(_Model):
    rssi_dbm: Number | None = None


class SoilSensor(_Model):
    zone: StrictInt = Field(ge=1, le=4)
    raw: StrictInt = Field(ge=0, le=4095)
    pct: Number = Field(ge=0, le=100)
    valid: StrictBool


class AirSensor(_Model):
    temp_c: Number | None
    rh_pct: Number | None
    valid: StrictBool


class TankWaterSensor(_Model):
    temp_c: Number | None
    valid: StrictBool


class RainTankSensor(_Model):
    low: StrictBool
    valid: StrictBool


class SumpSensor(_Model):
    low: StrictBool
    valid: StrictBool


class EstopSensor(_Model):
    engaged: StrictBool
    valid: StrictBool


class IrSensor(_Model):
    zone: StrictInt = Field(ge=1, le=4)
    detected: StrictBool
    valid: StrictBool


class Sensors(_Model):
    soil: list[SoilSensor]
    air: AirSensor
    tank_water: TankWaterSensor
    rain_tank: RainTankSensor
    sump: SumpSensor
    estop: EstopSensor
    ir: list[IrSensor]


class IrrigationActuator(_Model):
    zone: StrictInt = Field(ge=1, le=4)
    on: StrictBool
    source: ActuatorSource
    remaining_s: StrictInt = Field(ge=0)
    today_runtime_s: StrictInt = Field(ge=0)
    blocked_by: IrrigationBlock | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> "IrrigationActuator":
        if self.on and self.source == "off":
            raise ValueError("irrigation on=true requires a non-off source")
        if self.on and self.blocked_by is not None:
            raise ValueError("irrigation on=true cannot be blocked")
        return self


class MistActuator(_Model):
    on: StrictBool
    source: ActuatorSource
    remaining_s: StrictInt = Field(ge=0)
    today_runtime_s: StrictInt = Field(ge=0)
    blocked_by: MistBlock | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> "MistActuator":
        if self.on and self.source == "off":
            raise ValueError("mist on=true requires a non-off source")
        if self.on and self.blocked_by is not None:
            raise ValueError("mist on=true cannot be blocked")
        return self


class ReturnPumpActuator(_Model):
    on: StrictBool
    source: ReturnPumpSource
    remaining_s: StrictInt = Field(ge=0)
    blocked_by: ReturnPumpBlock | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> "ReturnPumpActuator":
        if self.on and self.source == "off":
            raise ValueError("return_pump on=true requires a non-off source")
        if self.on and self.blocked_by is not None:
            raise ValueError("return_pump on=true cannot be blocked")
        return self


class AeratorActuator(_Model):
    on: StrictBool
    paused: StrictBool
    remaining_s: StrictInt = Field(ge=0)


class Actuators(_Model):
    irrigation: list[IrrigationActuator]
    mist: MistActuator
    return_pump: ReturnPumpActuator
    aerator: AeratorActuator


class StateMessage(_Model):
    schema: Literal[1]
    source: Source
    device_id: DeviceIdStr
    hardware_rev: ShortStr
    fw: ShortStr
    boot_id: ShortStr
    seq: StrictInt = Field(ge=0)
    ts_utc: AwareDatetime | None
    uptime_ms: StrictInt = Field(ge=0)
    clock_synced: StrictBool
    day: date | None
    mode: CommandMode
    livestock_mode: LivestockMode
    config_version: StrictInt = Field(ge=0)
    config_hash: Hex8
    wifi: WifiInfo
    sensors: Sensors
    actuators: Actuators
    alarms: list[ShortStr]

    @field_validator("alarms")
    @classmethod
    def _dedupe_alarms(cls, value: list[str]) -> list[str]:
        unique: list[str] = []
        for code in value:
            if code not in unique:
                unique.append(code)
        if len(unique) > 32:
            raise ValueError("too many alarm codes")
        return unique

    @model_validator(mode="after")
    def _check_invariants(self) -> "StateMessage":
        if self.clock_synced and self.ts_utc is None:
            raise ValueError("ts_utc is required when clock_synced is true")
        if self.clock_synced and self.day is None:
            raise ValueError("day is required when clock_synced is true")

        zones = [1, 2, 3, 4]
        if [entry.zone for entry in self.sensors.soil] != zones:
            raise ValueError("sensors.soil must contain zones 1..4 in order")
        if [entry.zone for entry in self.sensors.ir] != zones:
            raise ValueError("sensors.ir must contain zones 1..4 in order")
        irrigation = self.actuators.irrigation
        if [entry.zone for entry in irrigation] != zones:
            raise ValueError("actuators.irrigation must contain zones 1..4 in order")

        if self.sensors.rain_tank.low:
            allowed = {"LOW_RAIN_WATER", "E_STOP_ENGAGED", "IO_EXPANDER_FAULT"}
            for entry in irrigation:
                if entry.on or entry.blocked_by not in allowed:
                    raise ValueError(
                        "rain_tank.low requires every irrigation zone off and blocked"
                    )

        estop_active = bool(self.sensors.estop.engaged) or not self.sensors.estop.valid
        if estop_active:
            for entry in irrigation:
                if entry.on or entry.blocked_by is None:
                    raise ValueError("estop requires irrigation off and blocked")
            if self.actuators.mist.on or self.actuators.mist.blocked_by is None:
                raise ValueError("estop requires mist off and blocked")
            pump = self.actuators.return_pump
            if pump.on or pump.blocked_by is None:
                raise ValueError("estop requires return_pump off and blocked")

        if self.sensors.sump.low:
            pump = self.actuators.return_pump
            allowed = {"SUMP_LOW", "E_STOP_ENGAGED", "IO_EXPANDER_FAULT"}
            if pump.on or pump.blocked_by not in allowed:
                raise ValueError("sump.low requires return_pump off and blocked")

        aerator = self.actuators.aerator
        if not aerator.on:
            if (
                not aerator.paused
                or aerator.remaining_s <= 0
                or self.mode != "MAINTENANCE"
                or self.livestock_mode != "model"
            ):
                raise ValueError(
                    "aerator off is only valid while paused in MAINTENANCE on a model site"
                )
        return self


# ---------------------------------------------------------------------------
# Status (docs/05 §5.1)
# ---------------------------------------------------------------------------


class StatusMessage(_Model):
    schema: Literal[1]
    device_id: DeviceIdStr
    online: StrictBool
    reason: ShortStr | None = None
    source: Source | None = None
    fw: ShortStr | None = None
    ts_utc: AwareDatetime | None = None


# ---------------------------------------------------------------------------
# Events (docs/05 §5.2)
# ---------------------------------------------------------------------------


class EventMessage(_Model):
    schema: Literal[1]
    event_id: LabelStr
    source: Source
    device_id: DeviceIdStr
    boot_id: ShortStr
    seq: StrictInt = Field(ge=0)
    ts_utc: AwareDatetime | None = None
    type: ShortStr
    severity: AlertSeverity | None = None
    code: ShortStr | None = None
    target: ShortStr | None = None
    cmd_id: UUID | None = None
    reason_code: ShortStr | None = None
    data: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_event_fields(self) -> "EventMessage":
        if self.type in ALARM_EVENT_TYPES and not self.code:
            raise ValueError("code is required for alarm events")
        if self.type in ACTUATOR_EVENT_ACTIONS:
            if self.target not in ALLOWED_ACTUATOR_TARGETS:
                raise ValueError("target is not an allowed actuator target")
            data = self.data
            runtime_s = data.get("runtime_s")
            if runtime_s is not None:
                if isinstance(runtime_s, bool) or not isinstance(runtime_s, int) or runtime_s < 0:
                    raise ValueError("data.runtime_s must be a non-negative integer")
            for key in ("source", "reason"):
                value = data.get(key)
                if value is not None and not isinstance(value, str):
                    raise ValueError(f"data.{key} must be a string")
        if self.type == "command.rejected":
            if self.cmd_id is None:
                raise ValueError("cmd_id is required for command.rejected")
            if not self.reason_code:
                raise ValueError("reason_code is required for command.rejected")
        return self


# ---------------------------------------------------------------------------
# Command ack (docs/05 §5.3)
# ---------------------------------------------------------------------------


class AckMessage(_Model):
    schema: Literal[1]
    device_id: DeviceIdStr
    cmd_id: UUID
    status: AckStatus
    reason_code: ShortStr | None = None
    ts_utc: AwareDatetime | None = None

    @model_validator(mode="after")
    def _check_reason(self) -> "AckMessage":
        if self.status in ("rejected", "failed") and not self.reason_code:
            raise ValueError("reason_code is required for rejected/failed acks")
        return self


# ---------------------------------------------------------------------------
# Config ack (docs/05 §5.4)
# ---------------------------------------------------------------------------


class ConfigAckMessage(_Model):
    schema: Literal[1]
    device_id: DeviceIdStr
    attempted_version: StrictInt = Field(ge=1)
    status: ConfigAckStatus
    reason_code: ConfigReasonCode | None = None
    applied_version: StrictInt = Field(ge=0)
    applied_hash: Hex8
    ts_utc: AwareDatetime | None = None

    @model_validator(mode="after")
    def _check_reason(self) -> "ConfigAckMessage":
        if self.status == "rejected" and self.reason_code is None:
            raise ValueError("reason_code is required when config_ack status is rejected")
        return self


def summarize_validation_error(exc: ValidationError) -> list[str]:
    """Return ``loc:type`` strings only; never echo payload values into logs."""
    summary: list[str] = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ())) or "<root>"
        summary.append(f"{location}:{error.get('type', 'invalid')}")
    return summary
